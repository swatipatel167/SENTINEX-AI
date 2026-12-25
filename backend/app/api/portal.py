"""Customer (SME Client) Portal API — STRICT ROW-LEVEL ISOLATION.

Every route derives the client workspace from the authenticated JWT's user_id.
Query params or request bodies can NEVER access another client's data.
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.serializer import compute_completeness_score
from app.core.deps import get_current_client_account, require_customer
from app.db.models import AnalysisRun, ClientAccount, OperationalSignal, User
from app.db.session import get_db
from app.schemas.models import (
    AnalysisRunOut,
    ClientProfileUpdate,
    OperationalSignalOut,
    OperationalSignalsSubmit,
)

router = APIRouter(prefix="/api/portal", tags=["portal"])


def _serialize_client_profile(client: ClientAccount, db: Session) -> dict:
    latest_sig = (
        db.query(OperationalSignal)
        .filter(OperationalSignal.client_id == client.id)
        .order_by(OperationalSignal.version.desc())
        .first()
    )
    latest_shared_run = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.client_id == client.id,
            AnalysisRun.visible_to_customer.is_(True),
            AnalysisRun.status == "completed",
        )
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    return {
        "id": client.id,
        "company_name": client.company_name,
        "contact_name": client.contact_name,
        "phone": client.phone,
        "email": client.email,
        "industry": client.industry,
        "city": client.city,
        "state": client.state,
        "currency": client.currency,
        "notes": client.notes,
        "consent_accepted_at": client.consent_accepted_at,
        "review_requested": client.review_requested,
        "completeness_score": latest_sig.completeness_score if latest_sig else 0,
        "latest_signal_version": latest_sig.version if latest_sig else 0,
        "last_submitted_at": latest_sig.created_at if latest_sig else None,
        "latest_shared_health_score": latest_shared_run.health_score if latest_shared_run else None,
        "latest_shared_run_at": latest_shared_run.completed_at if latest_shared_run else None,
        "updated_at": client.updated_at,
    }


@router.get("/profile")
def get_profile(
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
    return _serialize_client_profile(client, db)


@router.put("/profile")
def update_profile(
    payload: ClientProfileUpdate,
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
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
    return _serialize_client_profile(client, db)


@router.get("/signals", response_model=OperationalSignalOut | None)
def get_latest_signals(
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
    return (
        db.query(OperationalSignal)
        .filter(OperationalSignal.client_id == client.id)
        .order_by(OperationalSignal.version.desc())
        .first()
    )


@router.post("/signals", response_model=OperationalSignalOut, status_code=status.HTTP_201_CREATED)
def submit_signals(
    payload: OperationalSignalsSubmit,
    current_user: User = Depends(require_customer),
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
    latest = (
        db.query(OperationalSignal)
        .filter(OperationalSignal.client_id == client.id)
        .order_by(OperationalSignal.version.desc())
        .first()
    )
    next_version = (latest.version + 1) if latest else 1

    sup = payload.supplier_data.model_dump()
    inv = payload.inventory_data.model_dump()
    sal = payload.sales_data.model_dump()
    fin = payload.finance_data.model_dump()
    cust = payload.customer_signal_data.model_dump()
    series = [p.model_dump() for p in payload.weekly_revenue_series]

    if not series and (sal.get("weekly_actual_revenue_inr", 0) > 0 or sal.get("weekly_baseline_revenue_inr", 0) > 0):
        actual_l = round(sal["weekly_actual_revenue_inr"] / 100000.0, 2)
        base_l = round(sal["weekly_baseline_revenue_inr"] / 100000.0, 2)
        series = [
            {"week": f"W{i}", "actual_lakhs": round(base_l - (base_l - actual_l) * (i / 4.0), 2), "baseline_lakhs": base_l}
            for i in range(1, 5)
        ]

    completeness = compute_completeness_score(sup, inv, sal, fin, cust)

    snapshot = OperationalSignal(
        client_id=client.id,
        version=next_version,
        supplier_data=sup,
        inventory_data=inv,
        sales_data=sal,
        finance_data=fin,
        customer_signal_data=cust,
        weekly_revenue_series=series,
        completeness_score=completeness,
        submitted_by=current_user.id,
    )
    db.add(snapshot)

    if payload.consent_accepted:
        client.consent_accepted_at = client.consent_accepted_at or datetime.now(timezone.utc)

    db.commit()
    db.refresh(snapshot)
    return snapshot


@router.get("/briefings", response_model=list[AnalysisRunOut])
def get_shared_briefings(
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
    """Returns ONLY runs explicitly shared by Platform Owner (visible_to_customer=True)."""
    runs = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.client_id == client.id,
            AnalysisRun.visible_to_customer.is_(True),
            AnalysisRun.status == "completed",
        )
        .order_by(AnalysisRun.created_at.desc())
        .all()
    )
    result = []
    for r in runs:
        out = AnalysisRunOut.model_validate(r)
        out.client_name = client.company_name
        result.append(out)
    return result


@router.post("/request-review")
def request_risk_review(
    client: ClientAccount = Depends(get_current_client_account),
    db: Session = Depends(get_db),
):
    client.review_requested = True
    db.commit()
    return {"ok": True, "review_requested": True}


# Explicit guard endpoint verifying tenant isolation on direct ID lookup attempts
@router.get("/clients/{target_client_id}")
def get_other_client_blocked(
    target_client_id: str,
    client: ClientAccount = Depends(get_current_client_account),
):
    if target_client_id != client.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: strict row-level client isolation enforced.",
        )
    return {"id": client.id, "company_name": client.company_name}
