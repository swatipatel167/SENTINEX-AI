"""Analysis execution service: persists immutable audit snapshots and drives LangGraph."""
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.agents.graph import run_sentinex_pipeline
from app.agents.serializer import build_scoped_payload
from app.core.config import get_settings
from app.db.models import (
    Agent,
    AnalysisRun,
    ClientAccount,
    OperationalSignal,
    Recommendation,
    RiskItem,
)

settings = get_settings()


def get_latest_signal(db: Session, client_id: str) -> OperationalSignal | None:
    return (
        db.query(OperationalSignal)
        .filter(OperationalSignal.client_id == client_id)
        .order_by(OperationalSignal.version.desc())
        .first()
    )


def _resolve_registry_overrides(
    db: Session,
    selected_agents: list[str],
) -> tuple[list[str], dict[str, str], list[str]]:
    """Honors Agent.is_active and per-agent Agent.mode from DB registry."""
    registry = {a.slug: a for a in db.query(Agent).all()}
    effective_agents: list[str] = []
    agent_modes: dict[str, str] = {}
    inactive_filtered: list[str] = []

    for slug in selected_agents:
        agent = registry.get(slug)
        if agent is not None and not agent.is_active:
            inactive_filtered.append(slug)
            continue
        effective_agents.append(slug)
        if agent is not None and agent.mode == "live":
            agent_modes[slug] = "live"
        elif settings.AGENT_MODE == "live":
            agent_modes[slug] = "live"
        else:
            agent_modes[slug] = "mock"

    return effective_agents, agent_modes, inactive_filtered


def _summarize_run_mode(execution_modes: dict[str, str], default_mode: str) -> str:
    active_modes = [m for m in execution_modes.values() if m != "skipped"]
    if not active_modes:
        return default_mode
    if any(m == "live_fallback" for m in active_modes):
        return "live_fallback"
    if all(m == "live" for m in active_modes):
        return "live"
    if any(m == "live" for m in active_modes):
        return "hybrid_live"
    return "mock"


def execute_analysis_run(
    db: Session,
    client: ClientAccount,
    triggered_by_user_id: str | None,
    selected_domains: list[str],
    selected_agents: list[str],
    include_company_profile: bool = True,
    custom_instruction: str | None = None,
    visible_to_customer: bool = False,
    on_step: Callable[[dict[str, Any]], None] | None = None,
    existing_run: AnalysisRun | None = None,
) -> AnalysisRun:
    signal = get_latest_signal(db, client.id)
    effective_agents, agent_modes, inactive_filtered = _resolve_registry_overrides(db, selected_agents)

    scoped_payload = build_scoped_payload(
        client=client,
        signal=signal,
        selected_domains=selected_domains,
        selected_agents=effective_agents,
        include_company_profile=include_company_profile,
        custom_instruction=custom_instruction,
    )

    if existing_run is not None:
        run = existing_run
        run.status = "processing"
        run.error_message = None
        run.mode = settings.AGENT_MODE
        run.selected_agents = list(effective_agents)
        run.payload_sent = scoped_payload
        run.execution_trace = []
        db.query(Recommendation).filter(Recommendation.run_id == run.id).delete()
        db.query(RiskItem).filter(RiskItem.run_id == run.id).delete()
        db.flush()
    else:
        run = AnalysisRun(
            client_id=client.id,
            signal_snapshot_id=signal.id if signal else None,
            triggered_by=triggered_by_user_id,
            selected_agents=list(effective_agents),
            session_namespace=f"sentinex_client_{client.id}",
            payload_sent=scoped_payload,
            custom_instruction=custom_instruction,
            mode=settings.AGENT_MODE,
            status="processing",
            execution_trace=[],
            visible_to_customer=visible_to_customer,
        )
        db.add(run)
        db.flush()

    try:
        final_state = run_sentinex_pipeline(
            client_id=client.id,
            scoped_payload=scoped_payload,
            selected_agents=effective_agents,
            mode=settings.AGENT_MODE,
            agent_modes=agent_modes,
            weekly_revenue_series=(signal.weekly_revenue_series if signal else []),
            custom_instruction=custom_instruction,
            on_step=on_step,
        )

        execution_modes = final_state.get("execution_modes", {})
        run.mode = _summarize_run_mode(execution_modes, settings.AGENT_MODE)
        run.status = "completed"
        run.execution_trace = final_state.get("execution_trace", [])
        run.health_score = int(final_state.get("health_score", 80))
        run.health_delta = float(final_state.get("health_delta", 0.0))
        run.revenue_at_risk_lakhs = float(final_state.get("revenue_at_risk_lakhs", 0.0))
        run.exposure_window_days = int(final_state.get("exposure_window_days", 14))
        run.completed_at = datetime.now(timezone.utc)
        run.agent_outputs = {
            "executive_summary": final_state.get("executive_summary", ""),
            "correlated_chains": final_state.get("correlated_chains", []),
            "supplier_findings": final_state.get("supplier_findings", {}),
            "inventory_findings": final_state.get("inventory_findings", {}),
            "sales_findings": final_state.get("sales_findings", {}),
            "finance_findings": final_state.get("finance_findings", {}),
            "customer_findings": final_state.get("customer_findings", {}),
            "execution_modes": execution_modes,
            "inactive_agents_filtered": inactive_filtered,
            "correlation_meta": final_state.get("correlation_meta") or {
                "confidence_pct": 55,
                "lag_days": 14,
                "pearson_r": None,
                "propagation_links": 0,
                "simulated": run.mode != "live",
            },
        }

        domain_to_risk_id: dict[str, str] = {}
        for ri_data in final_state.get("risk_items", []):
            ri = RiskItem(
                run_id=run.id,
                client_id=client.id,
                title=ri_data["title"],
                domain=ri_data["domain"],
                department=ri_data["department"],
                severity=ri_data["severity"],
                probability_pct=int(ri_data["probability_pct"]),
                impact_amount_inr=float(ri_data["impact_amount_inr"]),
                impact_summary=ri_data["impact_summary"],
                forecast_horizon=ri_data["forecast_horizon"],
                contributing_signals=ri_data.get("contributing_signals", []),
                cascade_chain=ri_data.get("cascade_chain", []),
            )
            db.add(ri)
            db.flush()
            domain_to_risk_id.setdefault(ri.domain, ri.id)

        for rec_data in final_state.get("recommendations", []):
            db.add(
                Recommendation(
                    run_id=run.id,
                    risk_item_id=domain_to_risk_id.get(rec_data.get("domain", "")),
                    client_id=client.id,
                    title=rec_data["title"],
                    rationale=rec_data.get("rationale", ""),
                    suggested_action=rec_data.get("suggested_action", ""),
                    owner_role=rec_data.get("owner_role", "Operations Lead"),
                    priority=rec_data.get("priority", "MEDIUM"),
                    estimated_protected_inr=float(rec_data.get("estimated_protected_inr", 0.0)),
                    status="open",
                )
            )

        client.review_requested = False
        db.commit()
        db.refresh(run)
        return run

    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(run)
        return run
