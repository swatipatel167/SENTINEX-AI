"""LangGraph StateGraph coordinating 5 specialist domain agents + 1 Risk Orchestrator.

Every run executes inside an isolated session_namespace = f"sentinex_client_{client_id}"
using only the allow-listed scoped_payload serialized by serializer.py.
"""
from datetime import datetime, timezone
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents import live_adapter, mock_engine
from app.agents.state import SentinexState


def _trace_event(node: str, label: str, detail: str, status: str = "completed") -> dict[str, Any]:
    return {
        "node": node,
        "label": label,
        "detail": detail,
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _append_trace(state: SentinexState, event: dict[str, Any]) -> list[dict[str, Any]]:
    return [*state.get("execution_trace", []), event]


def build_sentinex_graph(on_step: Callable[[dict[str, Any]], None] | None = None):
    def emit(event: dict[str, Any]):
        if on_step:
            on_step(event)

    def ingest_node(state: SentinexState) -> dict[str, Any]:
        ns = state["session_namespace"]
        domains = state.get("scoped_payload", {}).get("selected_domains", [])
        evt = _trace_event(
            "ingest",
            "Ingesting Client Record",
            f"Bound namespace {ns} with {len(domains)} scoped signal domains.",
        )
        emit(evt)
        return {"execution_trace": _append_trace(state, evt)}

    def supplier_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        signals = state.get("scoped_payload", {}).get("signals", {})
        if "supplier_agent" not in selected:
            findings = {"skipped": True, "agent": "supplier_agent", "summary": "Agent deselected by owner."}
        else:
            if state.get("mode") == "live":
                live_adapter.invoke_live_specialist_stub("supplier_agent", state.get("scoped_payload", {}))
            findings = mock_engine.analyze_supplier(signals)
        detail = findings.get("summary", "Supplier scan complete.")
        evt = _trace_event("supplier_agent", "Supplier Agent", detail, "skipped" if findings.get("skipped") else "completed")
        emit(evt)
        return {"supplier_findings": findings, "execution_trace": _append_trace(state, evt)}

    def inventory_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        signals = state.get("scoped_payload", {}).get("signals", {})
        if "inventory_agent" not in selected:
            findings = {"skipped": True, "agent": "inventory_agent", "summary": "Agent deselected by owner."}
        else:
            if state.get("mode") == "live":
                live_adapter.invoke_live_specialist_stub("inventory_agent", state.get("scoped_payload", {}))
            findings = mock_engine.analyze_inventory(signals, state.get("supplier_findings", {}))
        detail = findings.get("summary", "Inventory scan complete.")
        evt = _trace_event("inventory_agent", "Inventory Agent", detail, "skipped" if findings.get("skipped") else "completed")
        emit(evt)
        return {"inventory_findings": findings, "execution_trace": _append_trace(state, evt)}

    def sales_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        signals = state.get("scoped_payload", {}).get("signals", {})
        if "sales_agent" not in selected:
            findings = {"skipped": True, "agent": "sales_agent", "summary": "Agent deselected by owner."}
        else:
            if state.get("mode") == "live":
                live_adapter.invoke_live_specialist_stub("sales_agent", state.get("scoped_payload", {}))
            findings = mock_engine.analyze_sales(signals, state.get("inventory_findings", {}))
        detail = findings.get("summary", "Sales scan complete.")
        evt = _trace_event("sales_agent", "Sales Agent", detail, "skipped" if findings.get("skipped") else "completed")
        emit(evt)
        return {"sales_findings": findings, "execution_trace": _append_trace(state, evt)}

    def finance_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        signals = state.get("scoped_payload", {}).get("signals", {})
        if "finance_agent" not in selected:
            findings = {"skipped": True, "agent": "finance_agent", "summary": "Agent deselected by owner."}
        else:
            if state.get("mode") == "live":
                live_adapter.invoke_live_specialist_stub("finance_agent", state.get("scoped_payload", {}))
            findings = mock_engine.analyze_finance(signals)
        detail = findings.get("summary", "Finance scan complete.")
        evt = _trace_event("finance_agent", "Finance Agent", detail, "skipped" if findings.get("skipped") else "completed")
        emit(evt)
        return {"finance_findings": findings, "execution_trace": _append_trace(state, evt)}

    def customer_node(state: SentinexState) -> dict[str, Any]:
        selected = state.get("selected_agents", [])
        signals = state.get("scoped_payload", {}).get("signals", {})
        if "customer_agent" not in selected:
            findings = {"skipped": True, "agent": "customer_agent", "summary": "Agent deselected by owner."}
        else:
            if state.get("mode") == "live":
                live_adapter.invoke_live_specialist_stub("customer_agent", state.get("scoped_payload", {}))
            findings = mock_engine.analyze_customer_signals(signals, state.get("sales_findings", {}))
        detail = findings.get("summary", "Customer health signal scan complete.")
        evt = _trace_event("customer_agent", "Customer Agent", detail, "skipped" if findings.get("skipped") else "completed")
        emit(evt)
        return {"customer_findings": findings, "execution_trace": _append_trace(state, evt)}

    def orchestrator_node(state: SentinexState) -> dict[str, Any]:
        synth = mock_engine.orchestrate_risks(
            state.get("supplier_findings", {"skipped": True}),
            state.get("inventory_findings", {"skipped": True}),
            state.get("sales_findings", {"skipped": True}),
            state.get("finance_findings", {"skipped": True}),
            state.get("customer_findings", {"skipped": True}),
            state.get("custom_instruction"),
        )
        correlate_evt = _trace_event(
            "risk_orchestrator",
            "Orchestrator Correlating Risk Chain",
            f"Health {synth['health_score']}/100 • Correlated 14-day exposure ₹{synth['revenue_at_risk_lakhs']:.2f}L.",
        )
        prioritize_evt = _trace_event(
            "prioritize",
            "Prioritizing Recommendations",
            f"Emitted {len(synth['risk_items'])} ranked threats and {len(synth['recommendations'])} action items.",
        )
        emit(correlate_evt)
        emit(prioritize_evt)
        return {
            **synth,
            "execution_trace": [*state.get("execution_trace", []), correlate_evt, prioritize_evt],
        }

    graph = StateGraph(SentinexState)
    graph.add_node("ingest", ingest_node)
    graph.add_node("supplier_agent", supplier_node)
    graph.add_node("inventory_agent", inventory_node)
    graph.add_node("sales_agent", sales_node)
    graph.add_node("finance_agent", finance_node)
    graph.add_node("customer_agent", customer_node)
    graph.add_node("risk_orchestrator", orchestrator_node)

    # Sequential cascade topology preserves upstream dependency enrichment cleanly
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
    custom_instruction: str | None = None,
    on_step: Callable[[dict[str, Any]], None] | None = None,
) -> SentinexState:
    compiled = build_sentinex_graph(on_step=on_step)
    initial_state: SentinexState = {
        "client_id": client_id,
        "session_namespace": f"sentinex_client_{client_id}",
        "mode": mode,
        "selected_agents": selected_agents,
        "scoped_payload": scoped_payload,
        "custom_instruction": custom_instruction,
        "execution_trace": [],
    }
    return compiled.invoke(initial_state)
