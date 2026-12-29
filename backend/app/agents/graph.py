"""LangGraph StateGraph coordinating 5 specialist domain agents + 1 Risk Orchestrator.

Propagation order:
  ingest -> supplier_agent -> inventory_agent -> sales_agent -> finance_agent -> customer_agent -> risk_orchestrator

Each node honors both `selected_agents` and per-agent `agent_modes` (`mock` | `live`),
invokes OpenAI structured outputs when live, and falls back transparently to the
deterministic engine when credentials are absent or an API call fails.
"""
from datetime import datetime, timezone
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents import live_adapter, mock_engine
from app.agents.state import SentinexState


def _trace_event(
    node: str,
    label: str,
    detail: str,
    status: str = "completed",
    execution_mode: str = "mock",
) -> dict[str, Any]:
    return {
        "node": node,
        "label": label,
        "detail": detail,
        "status": status,
        "execution_mode": execution_mode,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _append_trace(state: SentinexState, event: dict[str, Any]) -> list[dict[str, Any]]:
    return [*state.get("execution_trace", []), event]


def _set_exec_mode(state: SentinexState, agent_slug: str, mode: str) -> dict[str, str]:
    modes = dict(state.get("execution_modes", {}))
    modes[agent_slug] = mode
    return modes


def _effective_mode(state: SentinexState, agent_slug: str) -> str:
    agent_modes = state.get("agent_modes") or {}
    if agent_slug in agent_modes:
        return agent_modes[agent_slug]
    return state.get("mode", "mock")


def _compact_upstream(findings: dict[str, Any] | None) -> dict[str, Any]:
    if not findings or findings.get("skipped"):
        return {}
    return {
        "domain": findings.get("domain"),
        "title": findings.get("title"),
        "severity": findings.get("severity"),
        "probability_pct": findings.get("probability_pct"),
        "impact_amount_inr": findings.get("impact_amount_inr"),
        "metrics": findings.get("metrics", {}),
        "summary": findings.get("summary", ""),
    }


def build_sentinex_graph(on_step: Callable[[dict[str, Any]], None] | None = None):
    def emit(event: dict[str, Any]):
        if on_step:
            on_step(event)

    def _run_specialist(
        state: SentinexState,
        agent_slug: str,
        label: str,
        deterministic_fn: Callable[[], dict[str, Any]],
        upstream_context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any], str]:
        selected = state.get("selected_agents", [])
        if agent_slug not in selected:
            findings = {"skipped": True, "agent": agent_slug, "summary": "Agent deselected or disabled in registry."}
            evt = _trace_event(agent_slug, label, findings["summary"], "skipped", "skipped")
            emit(evt)
            return findings, evt, "skipped"

        baseline = deterministic_fn()
        if baseline.get("skipped"):
            evt = _trace_event(agent_slug, label, baseline.get("summary", "Domain omitted."), "skipped", "skipped")
            emit(evt)
            return baseline, evt, "skipped"

        requested_mode = _effective_mode(state, agent_slug)
        if requested_mode == "live":
            live_result, err = live_adapter.invoke_live_specialist(
                agent_slug=agent_slug,
                scoped_payload=state.get("scoped_payload", {}),
                upstream_context=upstream_context,
                baseline_metrics=baseline.get("metrics"),
            )
            if live_result is not None:
                detail = f"[LIVE {live_result.get('model', 'openai')}] {live_result.get('summary', '')}"
                evt = _trace_event(agent_slug, label, detail, "completed", "live")
                emit(evt)
                return live_result, evt, "live"
            # Transparent fallback to deterministic analytical engine
            baseline["execution_mode"] = "live_fallback"
            baseline["fallback_reason"] = err
            detail = f"[FALLBACK] {baseline.get('summary', '')} ({err})"
            evt = _trace_event(agent_slug, label, detail, "completed", "live_fallback")
            emit(evt)
            return baseline, evt, "live_fallback"

        baseline["execution_mode"] = "mock"
        evt = _trace_event(agent_slug, label, baseline.get("summary", "Scan complete."), "completed", "mock")
        emit(evt)
        return baseline, evt, "mock"

    def ingest_node(state: SentinexState) -> dict[str, Any]:
        ns = state["session_namespace"]
        domains = state.get("scoped_payload", {}).get("selected_domains", [])
        evt = _trace_event(
            "ingest",
            "Ingesting Client Record",
            f"Bound namespace {ns} with {len(domains)} scoped signal domain(s).",
            "completed",
            state.get("mode", "mock"),
        )
        emit(evt)
        return {"execution_trace": _append_trace(state, evt)}

    def supplier_node(state: SentinexState) -> dict[str, Any]:
        signals = state.get("scoped_payload", {}).get("signals", {})
        findings, evt, exec_mode = _run_specialist(
            state,
            "supplier_agent",
            "Supplier Agent",
            lambda: mock_engine.analyze_supplier(signals),
        )
        return {
            "supplier_findings": findings,
            "execution_trace": _append_trace(state, evt),
            "execution_modes": _set_exec_mode(state, "supplier_agent", exec_mode),
        }

    def inventory_node(state: SentinexState) -> dict[str, Any]:
        signals = state.get("scoped_payload", {}).get("signals", {})
        sup = state.get("supplier_findings", {"skipped": True})
        findings, evt, exec_mode = _run_specialist(
            state,
            "inventory_agent",
            "Inventory Agent",
            lambda: mock_engine.analyze_inventory(signals, sup),
            upstream_context={"supplier": _compact_upstream(sup)} if not sup.get("skipped") else {},
        )
        return {
            "inventory_findings": findings,
            "execution_trace": _append_trace(state, evt),
            "execution_modes": _set_exec_mode(state, "inventory_agent", exec_mode),
        }

    def sales_node(state: SentinexState) -> dict[str, Any]:
        signals = state.get("scoped_payload", {}).get("signals", {})
        inv = state.get("inventory_findings", {"skipped": True})
        findings, evt, exec_mode = _run_specialist(
            state,
            "sales_agent",
            "Sales Agent",
            lambda: mock_engine.analyze_sales(signals, inv),
            upstream_context={"inventory": _compact_upstream(inv)} if not inv.get("skipped") else {},
        )
        return {
            "sales_findings": findings,
            "execution_trace": _append_trace(state, evt),
            "execution_modes": _set_exec_mode(state, "sales_agent", exec_mode),
        }

    def finance_node(state: SentinexState) -> dict[str, Any]:
        signals = state.get("scoped_payload", {}).get("signals", {})
        sal = state.get("sales_findings", {"skipped": True})
        findings, evt, exec_mode = _run_specialist(
            state,
            "finance_agent",
            "Finance Agent",
            lambda: mock_engine.analyze_finance(signals, sal),
            upstream_context={"sales": _compact_upstream(sal)} if not sal.get("skipped") else {},
        )
        return {
            "finance_findings": findings,
            "execution_trace": _append_trace(state, evt),
            "execution_modes": _set_exec_mode(state, "finance_agent", exec_mode),
        }

    def customer_node(state: SentinexState) -> dict[str, Any]:
        signals = state.get("scoped_payload", {}).get("signals", {})
        sal = state.get("sales_findings", {"skipped": True})
        sup = state.get("supplier_findings", {"skipped": True})
        upstream = {}
        if not sal.get("skipped"):
            upstream["sales"] = _compact_upstream(sal)
        if not sup.get("skipped"):
            upstream["supplier"] = _compact_upstream(sup)
        findings, evt, exec_mode = _run_specialist(
            state,
            "customer_agent",
            "Customer Agent",
            lambda: mock_engine.analyze_customer_signals(signals, sal, sup),
            upstream_context=upstream,
        )
        return {
            "customer_findings": findings,
            "execution_trace": _append_trace(state, evt),
            "execution_modes": _set_exec_mode(state, "customer_agent", exec_mode),
        }

    def orchestrator_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        sup = state.get("supplier_findings", {"skipped": True})
        inv = state.get("inventory_findings", {"skipped": True})
        sal = state.get("sales_findings", {"skipped": True})
        fin = state.get("finance_findings", {"skipped": True})
        cust = state.get("customer_findings", {"skipped": True})

        weekly_series = state.get("weekly_revenue_series") or (
            state.get("scoped_payload", {}).get("signals", {}).get("weekly_revenue_series")
        )
        synth = mock_engine.orchestrate_risks(
            sup, inv, sal, fin, cust, state.get("custom_instruction"), weekly_series
        )

        if "risk_orchestrator" not in selected:
            # Skip cross-functional LLM orchestration when deselected/disabled while keeping raw specialist risks
            synth["recommendations"] = []
            synth["correlated_chains"] = []
            synth["correlation_meta"]["simulated"] = True
            synth["executive_summary"] = (
                f"Risk Orchestrator skipped (deselected/disabled). Emitted {len(synth['risk_items'])} "
                "raw specialist risk finding(s)."
            )
            skip_evt = _trace_event(
                "risk_orchestrator",
                "Risk Orchestrator",
                "Orchestrator deselected or disabled in registry; returning raw specialist findings.",
                "skipped",
                "skipped",
            )
            emit(skip_evt)
            return {
                **synth,
                "execution_trace": _append_trace(state, skip_evt),
                "execution_modes": _set_exec_mode(state, "risk_orchestrator", "skipped"),
            }

        exec_mode = "mock"
        requested_mode = _effective_mode(state, "risk_orchestrator")
        detail_prefix = ""
        if requested_mode == "live":
            active_findings = [f for f in [sup, inv, sal, fin, cust] if not f.get("skipped", True)]
            primary_chain = synth["correlated_chains"][0] if synth["correlated_chains"] else []
            live_synth, err = live_adapter.invoke_live_orchestrator(
                active_findings=active_findings,
                primary_chain=primary_chain,
                baseline_synthesis=synth,
                custom_instruction=state.get("custom_instruction"),
            )
            if live_synth is not None:
                exec_mode = "live"
                detail_prefix = f"[LIVE {live_synth.get('model', 'openai')}] "
                synth["executive_summary"] = live_synth["executive_summary"]
                synth["health_score"] = int(live_synth["health_score"])
                synth["revenue_at_risk_lakhs"] = float(live_synth["revenue_at_risk_lakhs"])
                synth["exposure_window_days"] = int(live_synth["exposure_window_days"])
                synth["recommendations"] = live_synth["recommendations"]
                synth["correlation_meta"]["simulated"] = False
            else:
                exec_mode = "live_fallback"
                detail_prefix = f"[FALLBACK] ({err}) "
                synth["correlation_meta"]["fallback_reason"] = err

        correlate_evt = _trace_event(
            "risk_orchestrator",
            "Orchestrator Correlating Risk Chain",
            f"{detail_prefix}Health {synth['health_score']}/100 • Correlated exposure ₹{synth['revenue_at_risk_lakhs']:.2f}L.",
            "completed",
            exec_mode,
        )
        prioritize_evt = _trace_event(
            "prioritize",
            "Prioritizing Recommendations",
            f"Emitted {len(synth['risk_items'])} ranked threat(s) and {len(synth['recommendations'])} action item(s).",
            "completed",
            exec_mode,
        )
        emit(correlate_evt)
        emit(prioritize_evt)
        return {
            **synth,
            "execution_trace": [*state.get("execution_trace", []), correlate_evt, prioritize_evt],
            "execution_modes": _set_exec_mode(state, "risk_orchestrator", exec_mode),
        }

    graph = StateGraph(SentinexState)
    graph.add_node("ingest", ingest_node)
    graph.add_node("supplier_agent", supplier_node)
    graph.add_node("inventory_agent", inventory_node)
    graph.add_node("sales_agent", sales_node)
    graph.add_node("finance_agent", finance_node)
    graph.add_node("customer_agent", customer_node)
    graph.add_node("risk_orchestrator", orchestrator_node)

    # Sequential cascade topology propagates supplier -> inventory -> sales -> finance -> customer_signals
    graph.add_edge(START, "ingest")
    graph.add_edge("ingest", "supplier_agent")
    graph.add_edge("supplier_agent", "inventory_agent")
    graph.add_edge("inventory_agent", "sales_agent")
    graph.add_edge("sales_agent", "finance_agent")
    graph.add_edge("finance_agent", "customer_agent")
    graph.add_edge("customer_agent", "risk_orchestrator")
    graph.add_edge("risk_orchestrator", END)

    return graph.compile()


def run_sentinex_pipeline(
    client_id: str,
    scoped_payload: dict[str, Any],
    selected_agents: list[str],
    mode: str = "mock",
    agent_modes: dict[str, str] | None = None,
    weekly_revenue_series: list[dict[str, Any]] | None = None,
    custom_instruction: str | None = None,
    on_step: Callable[[dict[str, Any]], None] | None = None,
) -> SentinexState:
    compiled = build_sentinex_graph(on_step=on_step)
    initial_state: SentinexState = {
        "client_id": client_id,
        "session_namespace": f"sentinex_client_{client_id}",
        "mode": mode,
        "agent_modes": dict(agent_modes or {}),
        "execution_modes": {},
        "selected_agents": selected_agents,
        "scoped_payload": scoped_payload,
        "weekly_revenue_series": list(weekly_revenue_series or []),
        "custom_instruction": custom_instruction,
        "execution_trace": [],
    }
    return compiled.invoke(initial_state)
