"""Admin / Platform Owner Command Center API — STRICT RBAC (require_admin)."""
import asyncio
import csv
from datetime import datetime, timezone
import io
import json
import threading
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents.serializer import build_scoped_payload, compute_completeness_score
from app.core.config import get_settings
from app.core.deps import require_admin
from app.db.models import (
    Agent,
    AnalysisRun,
    ClientAccount,
    OperationalSignal,
    Recommendation,
    RiskItem,
    User,
)
from app.db.session import SessionLocal, get_db
from app.schemas.models import (
    AdminClientCreate,
    AdminClientSummary,
    AgentOut,
    AgentUpdate,
    AnalysisRunOut,
    BulkDispatchRequest,
    ClientProfileUpdate,
    DispatchPayloadPreviewRequest,
    DispatchRunRequest,
    OperationalSignalOut,
    OperationalSignalsSubmit,
    RecommendationOut,
    RecommendationStatusUpdate,
    RunVisibilityUpdate,
)
from app.services.analysis_service import execute_analysis_run, get_latest_signal

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])
settings = get_settings()


def _client_summary(client: ClientAccount, db: Session) -> AdminClientSummary:
    latest_sig = get_latest_signal(db, client.id)
    latest_run = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.client_id == client.id)
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    latest_completed = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.client_id == client.id, AnalysisRun.status == "completed")
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    high_cnt = 0
    active_cnt = 0
    if latest_completed:
        risks = db.query(RiskItem).filter(RiskItem.run_id == latest_completed.id).all()
        active_cnt = len(risks)
        high_cnt = sum(1 for r in risks if r.severity == "HIGH")

    return AdminClientSummary(
        id=client.id,
        user_id=client.user_id,
        is_offline=client.user_id is None,
        company_name=client.company_name,
        contact_name=client.contact_name,
        phone=client.phone,
        email=client.email,
        industry=client.industry,
        city=client.city,
        state=client.state,
        currency=client.currency,
        notes=client.notes,
        consent_accepted_at=client.consent_accepted_at,
        review_requested=client.review_requested,
        completeness_score=latest_sig.completeness_score if latest_sig else 0,
        latest_signal_version=latest_sig.version if latest_sig else 0,
        latest_health_score=latest_completed.health_score if latest_completed else None,
        latest_health_delta=latest_completed.health_delta if latest_completed else None,
        latest_revenue_at_risk_lakhs=latest_completed.revenue_at_risk_lakhs if latest_completed else None,
        latest_run_status=latest_run.status if latest_run else None,
        latest_run_at=latest_run.created_at if latest_run else None,
        high_risk_count=high_cnt,
        active_risk_count=active_cnt,
        created_at=client.created_at,
        updated_at=client.updated_at,
    )


def _run_to_out(run: AnalysisRun, db: Session) -> AnalysisRunOut:
    client = db.query(ClientAccount).filter(ClientAccount.id == run.client_id).first()
    out = AnalysisRunOut.model_validate(run)
    out.client_name = client.company_name if client else "Unknown Client"
    return out


# -------------------- Clients Directory --------------------

@router.get("/clients", response_model=list[AdminClientSummary])
def list_clients(
    search: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    consent: str | None = Query(default=None),
    review_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    q = db.query(ClientAccount)
    if industry and industry != "all":
        q = q.filter(ClientAccount.industry == industry)
    if consent == "accepted":
        q = q.filter(ClientAccount.consent_accepted_at.is_not(None))
    elif consent == "pending":
        q = q.filter(ClientAccount.consent_accepted_at.is_(None))
    if review_only:
        q = q.filter(ClientAccount.review_requested.is_(True))
    clients = q.order_by(ClientAccount.created_at.asc()).all()

    if search and search.strip():
        s = search.strip().lower()
        clients = [
            c for c in clients
            if s in c.company_name.lower() or s in c.contact_name.lower() or s in c.email.lower() or s in c.city.lower()
        ]
    return [_client_summary(c, db) for c in clients]


@router.get("/clients/{client_id}")
def get_client_detail(client_id: str, db: Session = Depends(get_db)):
    client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    latest_sig = get_latest_signal(db, client.id)
    signal_history = (
        db.query(OperationalSignal)
        .filter(OperationalSignal.client_id == client.id)
        .order_by(OperationalSignal.version.desc())
        .limit(10)
        .all()
    )
    latest_completed = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.client_id == client.id, AnalysisRun.status == "completed")
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    return {
        "client": _client_summary(client, db),
        "latest_signal": OperationalSignalOut.model_validate(latest_sig) if latest_sig else None,
        "signal_history": [OperationalSignalOut.model_validate(s) for s in signal_history],
        "latest_completed_run": _run_to_out(latest_completed, db) if latest_completed else None,
    }


@router.post("/clients", response_model=AdminClientSummary, status_code=status.HTTP_201_CREATED)
def create_offline_client(
    payload: AdminClientCreate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = ClientAccount(
        user_id=None,  # Owner-added offline record
        company_name=payload.company_name.strip(),
        contact_name=payload.contact_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone.strip(),
        industry=payload.industry.strip() or "General SME",
        city=payload.city.strip(),
        state=payload.state.strip(),
        currency=payload.currency.strip() or "INR",
        notes=payload.notes.strip(),
        consent_accepted_at=datetime.now(timezone.utc) if payload.consent_accepted else None,
    )
    db.add(client)
    db.flush()

    if payload.signals:
        s = payload.signals
        sup = s.supplier_data.model_dump()
        inv = s.inventory_data.model_dump()
        sal = s.sales_data.model_dump()
        fin = s.finance_data.model_dump()
        cust = s.customer_signal_data.model_dump()
        series = [p.model_dump() for p in s.weekly_revenue_series]
        db.add(
            OperationalSignal(
                client_id=client.id,
                version=1,
                supplier_data=sup,
                inventory_data=inv,
                sales_data=sal,
                finance_data=fin,
                customer_signal_data=cust,
                weekly_revenue_series=series,
                completeness_score=compute_completeness_score(sup, inv, sal, fin, cust),
                submitted_by=admin_user.id,
            )
        )
    db.commit()
    db.refresh(client)
    return _client_summary(client, db)


@router.put("/clients/{client_id}", response_model=AdminClientSummary)
def update_client(
    client_id: str,
    payload: ClientProfileUpdate,
    db: Session = Depends(get_db),
):
    client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    data = payload.model_dump(exclude_unset=True)
    consent = data.pop("consent_accepted", None)
    for k, v in data.items():
        if v is not None:
            setattr(client, k, v.strip() if isinstance(v, str) else v)
    if consent is True and client.consent_accepted_at is None:
        client.consent_accepted_at = datetime.now(timezone.utc)
    elif consent is False:
        client.consent_accepted_at = None
    db.commit()
    db.refresh(client)
    return _client_summary(client, db)


@router.put("/clients/{client_id}/signals", response_model=OperationalSignalOut)
def admin_update_client_signals(
    client_id: str,
    payload: OperationalSignalsSubmit,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    latest = get_latest_signal(db, client.id)
    next_version = (latest.version + 1) if latest else 1
    sup = payload.supplier_data.model_dump()
    inv = payload.inventory_data.model_dump()
    sal = payload.sales_data.model_dump()
    fin = payload.finance_data.model_dump()
    cust = payload.customer_signal_data.model_dump()
    series = [p.model_dump() for p in payload.weekly_revenue_series]
    snap = OperationalSignal(
        client_id=client.id,
        version=next_version,
        supplier_data=sup,
        inventory_data=inv,
        sales_data=sal,
        finance_data=fin,
        customer_signal_data=cust,
        weekly_revenue_series=series,
        completeness_score=compute_completeness_score(sup, inv, sal, fin, cust),
        submitted_by=admin_user.id,
    )
    db.add(snap)
    if payload.consent_accepted:
        client.consent_accepted_at = client.consent_accepted_at or datetime.now(timezone.utc)
    db.commit()
    db.refresh(snap)
    return snap


# -------------------- Payload X-Ray Preview --------------------

@router.post("/clients/{client_id}/payload-preview")
def preview_dispatch_payload(
    client_id: str,
    payload: DispatchPayloadPreviewRequest,
    db: Session = Depends(get_db),
):
    client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    signal = get_latest_signal(db, client.id)
    return build_scoped_payload(
        client=client,
        signal=signal,
        selected_domains=payload.selected_domains,
        selected_agents=payload.selected_agents,
        include_company_profile=payload.include_company_profile,
        custom_instruction=payload.custom_instruction,
    )


# -------------------- Portfolio Overview & Analytics --------------------

@router.get("/portfolio")
def get_portfolio_summary(db: Session = Depends(get_db)):
    clients = db.query(ClientAccount).all()
    summaries = [_client_summary(c, db) for c in clients]
    scored = [s for s in summaries if s.latest_health_score is not None]
    avg_health = round(sum(s.latest_health_score for s in scored) / len(scored)) if scored else 0
    total_rar = round(sum(s.latest_revenue_at_risk_lakhs or 0.0 for s in scored), 2)
    total_active_risks = sum(s.active_risk_count for s in summaries)
    total_high_risks = sum(s.high_risk_count for s in summaries)
    review_waiting = sum(1 for s in summaries if s.review_requested)
    all_recs = db.query(Recommendation).all()
    completed_recs = sum(1 for r in all_recs if r.status == "completed")

    # Domain exposure breakdown across latest completed runs
    domain_exposure: dict[str, float] = {}
    severity_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    scatter_points = []
    for c in clients:
        run = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.client_id == c.id, AnalysisRun.status == "completed")
            .order_by(AnalysisRun.created_at.desc())
            .first()
        )
        sig = get_latest_signal(db, c.id)
        if sig:
            scatter_points.append(
                {
                    "client": c.company_name,
                    "lead_time_drift": float((sig.supplier_data or {}).get("lead_time_drift_days", 0)),
                    "stock_cover": float((sig.inventory_data or {}).get("stock_cover_days", 0)),
                    "health_score": run.health_score if run else 80,
                }
            )
        if run:
            for r in db.query(RiskItem).filter(RiskItem.run_id == run.id).all():
                domain_exposure[r.department] = round(
                    domain_exposure.get(r.department, 0.0) + (r.impact_amount_inr / 100000.0), 2
                )
                severity_counts[r.severity] = severity_counts.get(r.severity, 0) + 1

    return {
        "total_clients": len(clients),
        "avg_health_score": avg_health,
        "total_revenue_at_risk_lakhs": total_rar,
        "total_active_risks": total_active_risks,
        "total_high_risks": total_high_risks,
        "review_waiting_count": review_waiting,
        "total_recommendations": len(all_recs),
        "completed_recommendations": completed_recs,
        "mode": settings.AGENT_MODE,
        "clients": summaries,
        "domain_exposure": [{"department": k, "exposure_lakhs": v} for k, v in domain_exposure.items()],
        "severity_distribution": [{"severity": k, "count": v} for k, v in severity_counts.items()],
        "drift_vs_cover": scatter_points,
    }


# -------------------- Agents Registry --------------------

@router.get("/agents", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db)):
    agents = db.query(Agent).all()
    runs = db.query(AnalysisRun).all()
    result = []
    for a in agents:
        cnt = sum(1 for r in runs if a.slug in (r.selected_agents or []))
        out = AgentOut.model_validate(a)
        out.run_count = cnt
        result.append(out)
    return result


@router.patch("/agents/{agent_id}", response_model=AgentOut)
def update_agent(agent_id: str, payload: AgentUpdate, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if payload.is_active is not None:
        agent.is_active = payload.is_active
    if payload.mode is not None:
        agent.mode = payload.mode
    db.commit()
    db.refresh(agent)
    runs = db.query(AnalysisRun).all()
    out = AgentOut.model_validate(agent)
    out.run_count = sum(1 for r in runs if agent.slug in (r.selected_agents or []))
    return out


# -------------------- Analysis Runs & LangGraph Dispatch --------------------

@router.get("/runs", response_model=list[AnalysisRunOut])
def list_runs(
    client_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    q = db.query(AnalysisRun)
    if client_id:
        q = q.filter(AnalysisRun.client_id == client_id)
    if status_filter and status_filter != "all":
        q = q.filter(AnalysisRun.status == status_filter)
    runs = q.order_by(AnalysisRun.created_at.desc()).all()
    return [_run_to_out(r, db) for r in runs]


@router.get("/runs/{run_id}", response_model=AnalysisRunOut)
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return _run_to_out(run, db)


@router.post("/runs/dispatch", response_model=AnalysisRunOut, status_code=status.HTTP_201_CREATED)
def dispatch_run(
    payload: DispatchRunRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.query(ClientAccount).filter(ClientAccount.id == payload.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")

    run = execute_analysis_run(
        db=db,
        client=client,
        triggered_by_user_id=admin_user.id,
        selected_domains=payload.selected_domains,
        selected_agents=payload.selected_agents,
        include_company_profile=payload.include_company_profile,
        custom_instruction=payload.custom_instruction,
        visible_to_customer=payload.visible_to_customer,
    )
    return _run_to_out(run, db)


@router.post("/runs/dispatch-stream")
async def dispatch_run_sse(
    payload: DispatchRunRequest,
    admin_user: User = Depends(require_admin),
):
    """Streams live LangGraph node events over SSE without blocking the event loop."""
    async def event_stream() -> AsyncGenerator[str, None]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict | None] = asyncio.Queue()
        step_index = 0
        expected_total = len(payload.selected_agents) + 2  # ingest + agents + prioritize

        def push(item: dict | None) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, item)

        def worker() -> None:
            db = SessionLocal()
            try:
                client = db.query(ClientAccount).filter(ClientAccount.id == payload.client_id).first()
                if not client:
                    push({"type": "error", "detail": "Client not found"})
                    return

                def on_step(evt: dict) -> None:
                    push({"type": "step_raw", "step": evt})

                run = execute_analysis_run(
                    db=db,
                    client=client,
                    triggered_by_user_id=admin_user.id,
                    selected_domains=payload.selected_domains,
                    selected_agents=payload.selected_agents,
                    include_company_profile=payload.include_company_profile,
                    custom_instruction=payload.custom_instruction,
                    visible_to_customer=payload.visible_to_customer,
                    on_step=on_step,
                )
                out = _run_to_out(run, db).model_dump(mode="json")
                push({"type": "complete", "run": out})
            except Exception as exc:
                push({"type": "error", "detail": str(exc)})
            finally:
                db.close()
                push(None)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        while True:
            msg = await queue.get()
            if msg is None:
                break
            if msg.get("type") == "step_raw":
                out_msg = {
                    "type": "step",
                    "index": step_index,
                    "total": max(expected_total, step_index + 1),
                    "step": msg["step"],
                }
                step_index += 1
                yield f"data: {json.dumps(out_msg)}\n\n"
            else:
                yield f"data: {json.dumps(msg)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/runs/bulk-dispatch", response_model=list[AnalysisRunOut])
def bulk_dispatch_runs(
    payload: BulkDispatchRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    results: list[AnalysisRunOut] = []
    for cid in payload.client_ids:
        client = db.query(ClientAccount).filter(ClientAccount.id == cid).first()
        if not client:
            continue
        run = execute_analysis_run(
            db=db,
            client=client,
            triggered_by_user_id=admin_user.id,
            selected_domains=payload.selected_domains,
            selected_agents=payload.selected_agents,
            custom_instruction=payload.custom_instruction,
        )
        results.append(_run_to_out(run, db))
    return results


@router.post("/runs/{run_id}/retry", response_model=AnalysisRunOut)
def retry_run(
    run_id: str,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    client = db.query(ClientAccount).filter(ClientAccount.id == run.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    domains = (run.payload_sent or {}).get(
        "selected_domains", ["supplier", "inventory", "sales", "finance", "customer_signals"]
    )
    agents = run.selected_agents or [
        "supplier_agent",
        "inventory_agent",
        "sales_agent",
        "finance_agent",
        "customer_agent",
        "risk_orchestrator",
    ]
    updated = execute_analysis_run(
        db=db,
        client=client,
        triggered_by_user_id=admin_user.id,
        selected_domains=domains,
        selected_agents=agents,
        custom_instruction=run.custom_instruction,
        existing_run=run,
    )
    return _run_to_out(updated, db)


@router.patch("/runs/{run_id}/visibility", response_model=AnalysisRunOut)
def toggle_run_visibility(
    run_id: str,
    payload: RunVisibilityUpdate,
    db: Session = Depends(get_db),
):
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run.visible_to_customer = payload.visible_to_customer
    db.commit()
    db.refresh(run)
    return _run_to_out(run, db)


# -------------------- Recommendations Workflow --------------------

@router.get("/recommendations", response_model=list[RecommendationOut])
def list_recommendations(
    client_id: str | None = Query(default=None),
    run_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Recommendation)
    if client_id:
        q = q.filter(Recommendation.client_id == client_id)
    if run_id:
        q = q.filter(Recommendation.run_id == run_id)
    elif client_id:
        latest_run = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.client_id == client_id, AnalysisRun.status == "completed")
            .order_by(AnalysisRun.created_at.desc())
            .first()
        )
        if latest_run:
            q = q.filter(Recommendation.run_id == latest_run.id)
    return q.order_by(Recommendation.created_at.desc()).all()


@router.patch("/recommendations/{rec_id}", response_model=RecommendationOut)
def update_recommendation_status(
    rec_id: str,
    payload: RecommendationStatusUpdate,
    db: Session = Depends(get_db),
):
    rec = db.query(Recommendation).filter(Recommendation.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    rec.status = payload.status
    db.commit()
    db.refresh(rec)
    return rec


# -------------------- CSV Export --------------------

@router.get("/export/csv")
def export_clients_csv(
    ids: str | None = Query(default=None, description="Comma-separated client IDs"),
    db: Session = Depends(get_db),
):
    q = db.query(ClientAccount)
    if ids:
        id_list = [x.strip() for x in ids.split(",") if x.strip()]
        if id_list:
            q = q.filter(ClientAccount.id.in_(id_list))
    clients = q.order_by(ClientAccount.created_at.asc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Company Name", "Contact Name", "Email", "Phone", "Industry", "City", "State",
        "Account Type", "Consent Accepted", "Review Requested", "Signal Completeness %",
        "Health Score", "Revenue at Risk (Lakhs)", "Active Risks", "High Risks",
        "Lead Time Drift (days)", "Stock Cover (days)", "Unfulfilled Orders", "CSAT Score",
    ])
    for c in clients:
        s = _client_summary(c, db)
        sig = get_latest_signal(db, c.id)
        writer.writerow([
            s.company_name,
            s.contact_name,
            s.email,
            s.phone,
            s.industry,
            s.city,
            s.state,
            "Offline" if s.is_offline else "Portal",
            "Yes" if s.consent_accepted_at else "Pending",
            "Yes" if s.review_requested else "No",
            s.completeness_score,
            s.latest_health_score if s.latest_health_score is not None else "",
            s.latest_revenue_at_risk_lakhs if s.latest_revenue_at_risk_lakhs is not None else "",
            s.active_risk_count,
            s.high_risk_count,
            (sig.supplier_data or {}).get("lead_time_drift_days", "") if sig else "",
            (sig.inventory_data or {}).get("stock_cover_days", "") if sig else "",
            (sig.sales_data or {}).get("unfulfilled_orders", "") if sig else "",
            (sig.customer_signal_data or {}).get("csat_score", "") if sig else "",
        ])

    buf.seek(0)
    filename = f"sentinex-clients-{datetime.now().strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
