"""Idempotent seed script for SENTINEX AI (SheNex Buildathon 2026).

Creates:
- 1 Platform Owner (admin) account (configurable via .env)
- 6 Agent registry entries (5 specialist agents + 1 Risk Orchestrator)
- 4 SME Client Accounts (3 portal-linked + 1 offline owner-added)
  matching the exact pitch-deck numbers on Aarav Retail & Supply Co.
- Historical analysis_runs across completed, processing, queued, and failed states.
"""
from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy.orm import Session

from app.agents.serializer import build_scoped_payload, compute_completeness_score
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    Agent,
    AnalysisRun,
    ClientAccount,
    OperationalSignal,
    Recommendation,
    RiskItem,
    User,
)

logger = logging.getLogger(__name__)
settings = get_settings()


def _ago(**kwargs) -> datetime:
    return datetime.now(timezone.utc) - timedelta(**kwargs)


AGENT_DEFINITIONS = [
    {
        "slug": "supplier_agent",
        "name": "Supplier Risk Agent",
        "domain": "supplier",
        "description": "Monitors vendor lead-time drift, on-time delivery variance, and lane disruptions.",
        "default_signal_domains": ["supplier"],
    },
    {
        "slug": "inventory_agent",
        "name": "Inventory Cover Agent",
        "domain": "inventory",
        "description": "Tracks days of stock cover, low-stock SKU concentration, and warehouse stock-out velocity.",
        "default_signal_domains": ["inventory", "supplier"],
    },
    {
        "slug": "sales_agent",
        "name": "Sales Velocity Agent",
        "domain": "sales",
        "description": "Evaluates actual vs baseline revenue trends, order drops, and unfulfilled backlogs.",
        "default_signal_domains": ["sales", "inventory"],
    },
    {
        "slug": "finance_agent",
        "name": "Finance Liquidity Agent",
        "domain": "finance",
        "description": "Flags overdue receivables, collection lag expansion, and working-capital gaps.",
        "default_signal_domains": ["finance"],
    },
    {
        "slug": "customer_agent",
        "name": "Customer Health Agent",
        "domain": "customer_signals",
        "description": "Analyzes CSAT erosion, open escalations, churn probability, and recurring LTV exposure.",
        "default_signal_domains": ["customer_signals", "sales"],
    },
    {
        "slug": "risk_orchestrator",
        "name": "Risk Orchestrator",
        "domain": "orchestrator",
        "description": "Correlates all 5 specialist agents into causal chains, Business Health score, and ranked actions.",
        "default_signal_domains": ["supplier", "inventory", "sales", "finance", "customer_signals"],
    },
]


def seed_database(db: Session) -> None:
    """Seeds database idempotently. Safe to call on every server boot."""
    # 1. Seed Agents
    for adef in AGENT_DEFINITIONS:
        existing = db.query(Agent).filter(Agent.slug == adef["slug"]).first()
        if not existing:
            db.add(Agent(**adef, mode=settings.AGENT_MODE, is_active=True))
    db.flush()

    # 2. Seed Platform Owner (Admin)
    admin = db.query(User).filter(User.email == settings.ADMIN_SEED_EMAIL).first()
    if not admin:
        admin = User(
            email=settings.ADMIN_SEED_EMAIL,
            password_hash=hash_password(settings.ADMIN_SEED_PASSWORD),
            role="admin",
            full_name=settings.ADMIN_SEED_NAME,
        )
        db.add(admin)
        db.flush()

    # Check if primary demo client already exists -> skip duplicate seeding
    if db.query(ClientAccount).filter(ClientAccount.email == "aarav@aaravretail.in").first():
        db.commit()
        return

    # ------------------------------------------------------------------
    # CLIENT 1 — Aarav Retail & Supply Co. (PRIMARY PITCH-DECK WORKSPACE)
    # ------------------------------------------------------------------
    aarav_user = User(
        email="aarav@aaravretail.in",
        password_hash=hash_password("AaravDemo#2026"),
        role="customer",
        full_name="Aarav Mehta",
    )
    db.add(aarav_user)
    db.flush()

    aarav_client = ClientAccount(
        user_id=aarav_user.id,
        company_name="Aarav Retail & Supply Co.",
        contact_name="Aarav Mehta",
        phone="+91 98450 21409",
        email="aarav@aaravretail.in",
        industry="Omnichannel Retail & FMCG",
        city="Bengaluru",
        state="KA",
        currency="INR",
        notes="3 regional warehouses feeding 28 retail outlets & D2C storefront. Primary bottleneck: Tier-1 FMCG distributors from Mumbai corridor.",
        consent_accepted_at=_ago(days=12),
        review_requested=False,
        created_at=_ago(days=45),
    )
    db.add(aarav_client)
    db.flush()

    aarav_sup = {
        "vendor_count": 14,
        "avg_lead_time_days": 8.5,
        "lead_time_drift_days": 6.4,
        "on_time_delivery_pct": 71.2,
        "notes": "Two primary Tier-1 FMCG vendors reported port & fleet delays along NH-48.",
    }
    aarav_inv = {
        "stock_cover_days": 4.2,
        "low_stock_skus": 38,
        "total_active_skus": 165,
        "notes": "Top 20 fast-moving staples under 5-day buffer at Whitefield depot.",
    }
    aarav_sal = {
        "weekly_actual_revenue_inr": 605000,
        "weekly_baseline_revenue_inr": 725000,
        "order_change_pct": -16.5,
        "unfulfilled_orders": 42,
        "notes": "B2B replenishment orders stalled awaiting SKU allocation.",
    }
    aarav_fin = {
        "receivables_overdue_inr": 195000,
        "collection_lag_days": 18,
        "cash_gap_inr": 115000,
        "notes": "Five mid-tier distributors stretched net-30 invoices to 48 days.",
    }
    aarav_cust = {
        "csat_score": 74.5,
        "open_tickets": 19,
        "churn_risk_pct": 14.2,
        "ltv_at_risk_inr": 50000,
        "notes": "Escalations concentrated on delayed repeat wholesale shipments.",
    }
    aarav_series = [
        {"week": "W1", "actual_lakhs": 7.10, "baseline_lakhs": 7.20},
        {"week": "W2", "actual_lakhs": 7.35, "baseline_lakhs": 7.22},
        {"week": "W3", "actual_lakhs": 7.18, "baseline_lakhs": 7.25},
        {"week": "W4", "actual_lakhs": 6.92, "baseline_lakhs": 7.25},
        {"week": "W5", "actual_lakhs": 6.64, "baseline_lakhs": 7.26},
        {"week": "W6", "actual_lakhs": 6.38, "baseline_lakhs": 7.25},
        {"week": "W7", "actual_lakhs": 6.05, "baseline_lakhs": 7.25},
    ]

    aarav_signal = OperationalSignal(
        client_id=aarav_client.id,
        version=1,
        supplier_data=aarav_sup,
        inventory_data=aarav_inv,
        sales_data=aarav_sal,
        finance_data=aarav_fin,
        customer_signal_data=aarav_cust,
        weekly_revenue_series=aarav_series,
        completeness_score=compute_completeness_score(aarav_sup, aarav_inv, aarav_sal, aarav_fin, aarav_cust),
        submitted_by=aarav_user.id,
        created_at=_ago(hours=6),
    )
    db.add(aarav_signal)
    db.flush()

    all_agents = [a["slug"] for a in AGENT_DEFINITIONS]
    all_domains = ["supplier", "inventory", "sales", "finance", "customer_signals"]

    aarav_payload = build_scoped_payload(aarav_client, aarav_signal, all_domains, all_agents)
    aarav_chain = [
        {"step": 1, "node": "Supplier Delay", "domain": "supplier", "metric": "+6.4d lead-time drift", "status": "MEDIUM"},
        {"step": 2, "node": "Inventory Shortage", "domain": "inventory", "metric": "4.2d stock cover", "status": "HIGH"},
        {"step": 3, "node": "Missed Sales", "domain": "sales", "metric": "42 unfulfilled orders", "status": "HIGH"},
        {"step": 4, "node": "Revenue Decline", "domain": "sales", "metric": "₹4.50L exposure", "status": "HIGH"},
        {"step": 5, "node": "Churn Pressure", "domain": "customer_signals", "metric": "14.2% churn signal", "status": "MEDIUM"},
    ]

    aarav_trace = [
        {"node": "ingest", "label": "Ingesting Client Record", "detail": f"Bound namespace sentinex_client_{aarav_client.id} with 5 scoped signal domains.", "status": "completed", "timestamp": _ago(hours=4, minutes=3).isoformat()},
        {"node": "supplier_agent", "label": "Supplier Agent", "detail": "Detected +6.4d lead-time drift across 14 active vendors (71.2% OTD).", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=52).isoformat()},
        {"node": "inventory_agent", "label": "Inventory Agent", "detail": "Flagged 4.2d stock cover and 38 low-stock SKUs amplified by upstream delay.", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=44).isoformat()},
        {"node": "sales_agent", "label": "Sales Agent", "detail": "Orders down 16.5% with 42 unfulfilled orders and ₹1.20L weekly compression.", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=36).isoformat()},
        {"node": "finance_agent", "label": "Finance Agent", "detail": "Collection lag at 18 days creating ₹1.15L cash-flow timing gap.", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=28).isoformat()},
        {"node": "customer_agent", "label": "Customer Agent", "detail": "19 open escalations and 74.5 CSAT expose ₹50,000 recurring LTV.", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=20).isoformat()},
        {"node": "risk_orchestrator", "label": "Orchestrator Correlating Risk Chain", "detail": "Health 78/100 (-4.2 pts) • Correlated 14-day exposure ₹4.50L (92% demo confidence, r=0.86).", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=12).isoformat()},
        {"node": "prioritize", "label": "Prioritizing Recommendations", "detail": "Emitted 6 ranked risks (2 High, 3 Medium, 1 Low) and 12 action recommendations.", "status": "completed", "timestamp": _ago(hours=4, minutes=2, seconds=5).isoformat()},
    ]

    aarav_run = AnalysisRun(
        client_id=aarav_client.id,
        signal_snapshot_id=aarav_signal.id,
        triggered_by=admin.id,
        selected_agents=all_agents,
        session_namespace=f"sentinex_client_{aarav_client.id}",
        payload_sent=aarav_payload,
        mode="mock",
        status="completed",
        execution_trace=aarav_trace,
        health_score=78,
        health_delta=-4.2,
        revenue_at_risk_lakhs=4.5,
        exposure_window_days=14,
        agent_outputs={
            "executive_summary": (
                "Synthesized 5 specialist domains. Primary risk corridor traces Supplier Delay (+6.4d drift) "
                "→ Inventory Shortage (4.2d cover) → Missed Sales (42 unfulfilled orders) → Revenue Decline "
                "(₹4.5L correlated 14-day exposure, 92% demo confidence indicator, 14-day lag r = 0.86; "
                "illustrative simulated scenario data)."
            ),
            "correlated_chains": [aarav_chain],
            "correlation_meta": {"confidence_pct": 92, "lag_days": 14, "pearson_r": 0.86, "simulated": True},
        },
        visible_to_customer=True,
        created_at=_ago(hours=4, minutes=3),
        completed_at=_ago(hours=4, minutes=2),
    )
    db.add(aarav_run)
    db.flush()

    aarav_risk_specs = [
        {
            "title": "Inventory Shortage",
            "domain": "inventory",
            "department": "Inventory & Warehouse",
            "severity": "HIGH",
            "probability_pct": 87,
            "impact_amount_inr": 185000,
            "impact_summary": "₹1.85 Lakhs projected lost sales",
            "forecast_horizon": "Next 5–9 days",
            "contributing_signals": ["4.2 days stock cover remaining", "38 of 165 active SKUs below reorder point", "Amplified by +6.4d supplier lead-time drift"],
        },
        {
            "title": "Revenue Decline",
            "domain": "sales",
            "department": "Sales & Revenue",
            "severity": "HIGH",
            "probability_pct": 81,
            "impact_amount_inr": 120000,
            "impact_summary": "₹1.20 Lakhs weekly run-rate compression",
            "forecast_horizon": "Next 14 days",
            "contributing_signals": ["Orders down 16.5% vs baseline", "42 unfulfilled backorders awaiting allocation", "Weekly actual ₹6.05L vs ₹7.25L baseline"],
        },
        {
            "title": "Supplier Delay",
            "domain": "supplier",
            "department": "Procurement & Logistics",
            "severity": "MEDIUM",
            "probability_pct": 68,
            "impact_amount_inr": 95000,
            "impact_summary": "₹95,000 working-capital / fulfillment drag",
            "forecast_horizon": "Next 7–12 days",
            "contributing_signals": ["+6.4 days lead-time drift above baseline", "On-time delivery slipped to 71.2%", "NH-48 lane delays reported by 2 Tier-1 vendors"],
        },
        {
            "title": "Customer Churn",
            "domain": "customer_signals",
            "department": "Customer Success",
            "severity": "MEDIUM",
            "probability_pct": 64,
            "impact_amount_inr": 50000,
            "impact_summary": "₹50,000 recurring LTV at risk",
            "forecast_horizon": "Next 21 days",
            "contributing_signals": ["CSAT score dropped to 74.5/100", "19 open delivery escalations", "14.2% repeat-buyer churn risk signal"],
        },
        {
            "title": "Receivables Collection Lag",
            "domain": "finance",
            "department": "Finance & Treasury",
            "severity": "MEDIUM",
            "probability_pct": 59,
            "impact_amount_inr": 115000,
            "impact_summary": "₹1.15 Lakhs cash-flow timing gap",
            "forecast_horizon": "Next 15–30 days",
            "contributing_signals": ["₹1.95L overdue receivables past Net-30", "Average collection lag reached 18 days", "Working-capital timing gap of ₹1.15L"],
        },
        {
            "title": "Packaging Cost Drift",
            "domain": "supplier",
            "department": "Procurement & Ops",
            "severity": "LOW",
            "probability_pct": 31,
            "impact_amount_inr": 22000,
            "impact_summary": "₹22,000 margin variance",
            "forecast_horizon": "Next 30 days",
            "contributing_signals": ["Spot corrugated carton rate up ~4% QoQ", "Minor short-run freight surcharge on backup lots"],
        },
    ]

    risk_map: dict[str, str] = {}
    for spec in aarav_risk_specs:
        ri = RiskItem(run_id=aarav_run.id, client_id=aarav_client.id, cascade_chain=aarav_chain, **spec)
        db.add(ri)
        db.flush()
        risk_map[spec["title"]] = ri.id

    # Exactly 12 AI recommendations (0 of 12 completed initially) matching pitch deck!
    aarav_rec_specs = [
        ("Inventory Shortage", "Trigger emergency bridge PO for top 12 depleted FMCG SKUs", "4.2 days cover leaves minimal buffer ahead of weekend demand.", "Issue split PO to secondary Bengaluru distributor for 7-day cover.", "Inventory Lead", "HIGH", 115000),
        ("Inventory Shortage", "Raise dynamic safety-stock floor by +5 days on Tier-A SKUs", "Static reorder triggers under-respond to +6.4d vendor drift.", "Temporarily elevate reorder thresholds until OTD clears 90%.", "Operations Manager", "HIGH", 48000),
        ("Revenue Decline", "Allocate incoming bridge stock to top-decile LTV wholesale buyers", "Protects repeat run-rate against ₹1.20L weekly compression.", "Hold 60% of incoming lot for confirmed repeat retail partners.", "Sales Director", "HIGH", 72000),
        ("Revenue Decline", "Deploy equivalent-SKU substitution sheet to sales reps", "Retains order value when flagship pack sizes stock out.", "Circulate approved margin-safe substitutes for top 15 SKUs.", "Sales Operations", "MEDIUM", 34000),
        ("Supplier Delay", "Escalate SLA recovery plan with two delayed Tier-1 vendors", "NH-48 delays eroded on-time delivery to 71.2%.", "Demand binding dispatch schedule and divert 25% of next PO.", "Procurement Head", "HIGH", 55000),
        ("Supplier Delay", "Pre-qualify two regional backup suppliers for staple lines", "Eliminates single-corridor dependency across Whitefield hub.", "Complete onboarding & sample QC for <=4-day emergency dispatch.", "Procurement Head", "MEDIUM", 32000),
        ("Customer Churn", "Send proactive ETA briefings to all 19 escalated accounts", "Early transparency cuts avoidable churn cancellation rates.", "Trigger WhatsApp + email ETA notice with revised delivery windows.", "Customer Success Lead", "MEDIUM", 30000),
        ("Customer Churn", "Fast-track resolution of repeat-buyer tickets older than 48h", "CSAT at 74.5 risks spilling into next-month renewals.", "Assign senior desk owner with pre-approved freight-waiver credit.", "Customer Success Lead", "MEDIUM", 16000),
        ("Receivables Collection Lag", "Launch 72-hour AR collection sprint on top 5 overdue distributors", "₹1.95L overdue restricts emergency reorder liquidity.", "Offer 1% early-settlement rebate for wire cleared inside 3 days.", "Finance Controller", "MEDIUM", 68000),
        ("Receivables Collection Lag", "Align bridge-PO payable terms with incoming AR schedule", "Prevents short-term cash squeeze during restock window.", "Request 10-day payable cushion on expedited split order.", "Finance Controller", "MEDIUM", 38000),
        ("Inventory Shortage", "Throttle low-margin promo ads on SKUs under 6-day cover", "Avoids spending CAC on items likely to backorder.", "Pause paid placement on 11 flagged low-buffer SKUs.", "Growth Lead", "LOW", 18000),
        ("Packaging Cost Drift", "Lock 90-day rate card on corrugated cartons", "Spot pricing variance adds ₹22,000 projected margin drag.", "Bundle quarterly carton commitment with regional mill.", "Procurement Ops", "LOW", 14000),
    ]
    for r_title, title, rationale, action, owner, prio, est in aarav_rec_specs:
        db.add(
            Recommendation(
                run_id=aarav_run.id,
                risk_item_id=risk_map.get(r_title),
                client_id=aarav_client.id,
                title=title,
                rationale=rationale,
                suggested_action=action,
                owner_role=owner,
                priority=prio,
                estimated_protected_inr=est,
                status="open",
            )
        )

    # ------------------------------------------------------------------
    # CLIENT 2 — Kaveri Precision Textiles (review_requested = True)
    # ------------------------------------------------------------------
    kaveri_user = User(
        email="ops@kaveritextiles.in",
        password_hash=hash_password("KaveriDemo#2026"),
        role="customer",
        full_name="Priya Deshmukh",
    )
    db.add(kaveri_user)
    db.flush()

    kaveri_client = ClientAccount(
        user_id=kaveri_user.id,
        company_name="Kaveri Precision Textiles",
        contact_name="Priya Deshmukh",
        phone="+91 98251 77410",
        email="ops@kaveritextiles.in",
        industry="Manufacturing & B2B Export",
        city="Surat",
        state="GJ",
        currency="INR",
        notes="Yarn spinning & technical weave exporter serving EU & domestic garment houses.",
        consent_accepted_at=_ago(days=6),
        review_requested=True,
        created_at=_ago(days=28),
    )
    db.add(kaveri_client)
    db.flush()

    k_sup = {"vendor_count": 9, "avg_lead_time_days": 11.0, "lead_time_drift_days": 3.2, "on_time_delivery_pct": 84.5, "notes": "Imported dye batch delayed at customs."}
    k_inv = {"stock_cover_days": 9.8, "low_stock_skus": 14, "total_active_skus": 92, "notes": "Grey fabric rolls healthy; specialty dyes tighter."}
    k_sal = {"weekly_actual_revenue_inr": 890000, "weekly_baseline_revenue_inr": 940000, "order_change_pct": -5.3, "unfulfilled_orders": 11, "notes": "Export schedules holding steady."}
    k_fin = {"receivables_overdue_inr": 240000, "collection_lag_days": 14, "cash_gap_inr": 82000, "notes": "LC settlement timing slightly extended."}
    k_cust = {"csat_score": 84.0, "open_tickets": 6, "churn_risk_pct": 6.5, "ltv_at_risk_inr": 35000, "notes": "Key EU buyer asked for updated dye-lot ETA."}
    k_series = [
        {"week": "W1", "actual_lakhs": 9.25, "baseline_lakhs": 9.30},
        {"week": "W2", "actual_lakhs": 9.48, "baseline_lakhs": 9.35},
        {"week": "W3", "actual_lakhs": 9.30, "baseline_lakhs": 9.35},
        {"week": "W4", "actual_lakhs": 9.15, "baseline_lakhs": 9.38},
        {"week": "W5", "actual_lakhs": 9.02, "baseline_lakhs": 9.40},
        {"week": "W6", "actual_lakhs": 8.95, "baseline_lakhs": 9.40},
        {"week": "W7", "actual_lakhs": 8.90, "baseline_lakhs": 9.40},
    ]
    k_sig = OperationalSignal(
        client_id=kaveri_client.id,
        version=1,
        supplier_data=k_sup,
        inventory_data=k_inv,
        sales_data=k_sal,
        finance_data=k_fin,
        customer_signal_data=k_cust,
        weekly_revenue_series=k_series,
        completeness_score=compute_completeness_score(k_sup, k_inv, k_sal, k_fin, k_cust),
        submitted_by=kaveri_user.id,
        created_at=_ago(hours=2),
    )
    db.add(k_sig)
    db.flush()

    k_run = AnalysisRun(
        client_id=kaveri_client.id,
        signal_snapshot_id=k_sig.id,
        triggered_by=admin.id,
        selected_agents=all_agents,
        session_namespace=f"sentinex_client_{kaveri_client.id}",
        payload_sent=build_scoped_payload(kaveri_client, k_sig, all_domains, all_agents),
        mode="mock",
        status="completed",
        execution_trace=[{"node": "risk_orchestrator", "label": "Orchestrator Correlating Risk Chain", "detail": "Health 82/100 • Medium risk profile.", "status": "completed", "timestamp": _ago(days=1).isoformat()}],
        health_score=82,
        health_delta=-1.8,
        revenue_at_risk_lakhs=2.35,
        exposure_window_days=14,
        agent_outputs={"executive_summary": "Moderate supplier dye-lot drift (+3.2d) with cushioned 9.8d fabric cover. Overall health 82/100."},
        visible_to_customer=False,
        created_at=_ago(days=1),
        completed_at=_ago(days=1),
    )
    db.add(k_run)
    db.flush()
    db.add(RiskItem(run_id=k_run.id, client_id=kaveri_client.id, title="Supplier Delay", domain="supplier", department="Procurement & Logistics", severity="MEDIUM", probability_pct=58, impact_amount_inr=68000, impact_summary="₹68,000 export schedule cushion drag", forecast_horizon="Next 10–14 days", contributing_signals=["+3.2d dye-lot lead-time drift", "84.5% OTD"], cascade_chain=[{"step": 1, "node": "Supplier Delay", "domain": "supplier", "metric": "+3.2d drift", "status": "MEDIUM"}]))
    db.add(RiskItem(run_id=k_run.id, client_id=kaveri_client.id, title="Receivables Collection Lag", domain="finance", department="Finance & Treasury", severity="MEDIUM", probability_pct": 52, impact_amount_inr": 82000, impact_summary="₹82,000 LC timing gap", forecast_horizon="Next 15–30 days", contributing_signals=["14d lag on export LC settlement"], cascade_chain=[]))

    # ------------------------------------------------------------------
    # CLIENT 3 — Deccan Fresh ColdChain (elevated CSAT / cold-cover alerts)
    # ------------------------------------------------------------------
    deccan_user = User(
        email="desk@deccanfresh.in",
        password_hash=hash_password("DeccanDemo#2026"),
        role="customer",
        full_name="Rohan Kulkarni",
    )
    db.add(deccan_user)
    db.flush()

    deccan_client = ClientAccount(
        user_id=deccan_user.id,
        company_name="Deccan Fresh ColdChain",
        contact_name="Rohan Kulkarni",
        phone="+91 97640 33118",
        email="desk@deccanfresh.in",
        industry="Perishables & Distribution",
        city="Pune",
        state="MH",
        currency="INR",
        notes="Temperature-controlled dairy & produce distribution across Pune–Mumbai–Nashik.",
        consent_accepted_at=_ago(days=19),
        review_requested=False,
        created_at=_ago(days=34),
    )
    db.add(deccan_client)
    db.flush()

    d_sup = {"vendor_count": 21, "avg_lead_time_days": 3.0, "lead_time_drift_days": 4.8, "on_time_delivery_pct": 76.0, "notes": "Reefer fleet compressor downtime."}
    d_inv = {"stock_cover_days": 2.9, "low_stock_skus": 29, "total_active_skus": 110, "notes": "Perishable cold-storage cover critical."}
    d_sal = {"weekly_actual_revenue_inr": 480000, "weekly_baseline_revenue_inr": 590000, "order_change_pct": -18.6, "unfulfilled_orders": 51, "notes": "Missed morning HoReCa drops."}
    d_fin = {"receivables_overdue_inr": 165000, "collection_lag_days": 16, "cash_gap_inr": 102000, "notes": "Hotel chain billing cycle drifted."}
    d_cust = {"csat_score": 66.0, "open_tickets": 28, "churn_risk_pct": 21.5, "ltv_at_risk_inr": 145000, "notes": "Spoilage complaints & late-drop SLA credits."}
    d_series = [
        {"week": "W1", "actual_lakhs": 5.85, "baseline_lakhs": 5.90},
        {"week": "W2", "actual_lakhs": 5.72, "baseline_lakhs": 5.90},
        {"week": "W3", "actual_lakhs": 5.60, "baseline_lakhs": 5.90},
        {"week": "W4", "actual_lakhs": 5.42, "baseline_lakhs": 5.90},
        {"week": "W5", "actual_lakhs": 5.18, "baseline_lakhs": 5.90},
        {"week": "W6", "actual_lakhs": 4.95, "baseline_lakhs": 5.90},
        {"week": "W7", "actual_lakhs": 4.80, "baseline_lakhs": 5.90},
    ]
    d_sig = OperationalSignal(
        client_id=deccan_client.id,
        version=1,
        supplier_data=d_sup,
        inventory_data=d_inv,
        sales_data=d_sal,
        finance_data=d_fin,
        customer_signal_data=d_cust,
        weekly_revenue_series=d_series,
        completeness_score=compute_completeness_score(d_sup, d_inv, d_sal, d_fin, d_cust),
        submitted_by=deccan_user.id,
        created_at=_ago(days=2),
    )
    db.add(d_sig)
    db.flush()

    d_run = AnalysisRun(
        client_id=deccan_client.id,
        signal_snapshot_id=d_sig.id,
        triggered_by=admin.id,
        selected_agents=all_agents,
        session_namespace=f"sentinex_client_{deccan_client.id}",
        payload_sent=build_scoped_payload(deccan_client, d_sig, all_domains, all_agents),
        mode="mock",
        status="completed",
        execution_trace=[{"node": "risk_orchestrator", "label": "Orchestrator Correlating Risk Chain", "detail": "Health 71/100 • Cold-cover & churn alerts.", "status": "completed", "timestamp": _ago(days=2).isoformat()}],
        health_score=71,
        health_delta=-6.4,
        revenue_at_risk_lakhs=5.12,
        exposure_window_days=14,
        agent_outputs={"executive_summary": "Elevated CSAT erosion (66/100) and critical 2.9d perishable cover drive ₹5.12L exposure."},
        visible_to_customer=True,
        created_at=_ago(days=2),
        completed_at=_ago(days=2),
    )
    db.add(d_run)
    db.flush()
    db.add(RiskItem(run_id=d_run.id, client_id=deccan_client.id, title="Customer Churn", domain="customer_signals", department="Customer Success", severity="HIGH", probability_pct=84, impact_amount_inr": 145000, impact_summary="₹1.45 Lakhs recurring LTV at risk", forecast_horizon="Next 14 days", contributing_signals=["CSAT 66.0/100", "28 open tickets", "21.5% churn risk"], cascade_chain=[]))
    db.add(RiskItem(run_id=d_run.id, client_id=deccan_client.id, title="Inventory Shortage", domain="inventory", department="Inventory & Warehouse", severity="HIGH", probability_pct": 89, impact_amount_inr": 210000, impact_summary="₹2.10 Lakhs projected spoilage/lost drops", forecast_horizon="Next 3–5 days", contributing_signals=["2.9d cold-storage cover", "29 low-stock SKUs"], cascade_chain=[]))

    # ------------------------------------------------------------------
    # CLIENT 4 — Narmada Hardware Mart (OFFLINE owner-added, user_id=None)
    # ------------------------------------------------------------------
    narmada_client = ClientAccount(
        user_id=None,
        company_name="Narmada Hardware Mart",
        contact_name="Jignesh Patel",
        phone="+91 98980 55214",
        email="jignesh@narmadahardware.in",
        industry="Wholesale Supply",
        city="Ahmedabad",
        state="GJ",
        currency="INR",
        notes="Offline client onboarded via phone intake. Stored signals ready for first agent dispatch.",
        consent_accepted_at=_ago(days=3),
        review_requested=False,
        created_at=_ago(days=3),
    )
    db.add(narmada_client)
    db.flush()

    n_sup = {"vendor_count": 18, "avg_lead_time_days": 7.0, "lead_time_drift_days": 4.1, "on_time_delivery_pct": 81.0, "notes": "Fastener mill dispatch slipping."}
    n_inv = {"stock_cover_days": 6.4, "low_stock_skus": 22, "total_active_skus": 210, "notes": "SS bolts & plumbing valves running lean."}
    n_sal = {"weekly_actual_revenue_inr": 540000, "weekly_baseline_revenue_inr": 610000, "order_change_pct": -11.4, "unfulfilled_orders": 17, "notes": "Contractor bulk orders deferred."}
    n_fin = {"receivables_overdue_inr": 140000, "collection_lag_days": 12, "cash_gap_inr": 64000, "notes": "Standard hardware trade credit."}
    n_cust = {"csat_score": 81.0, "open_tickets": 8, "churn_risk_pct": 8.0, "ltv_at_risk_inr": 38000, "notes": "Price sensitivity rising."}
    n_sig = OperationalSignal(
        client_id=narmada_client.id,
        version=1,
        supplier_data=n_sup,
        inventory_data=n_inv,
        sales_data=n_sal,
        finance_data=n_fin,
        customer_signal_data=n_cust,
        weekly_revenue_series=[
            {"week": "W1", "actual_lakhs": 6.00, "baseline_lakhs": 6.10},
            {"week": "W2", "actual_lakhs": 5.95, "baseline_lakhs": 6.10},
            {"week": "W3", "actual_lakhs": 5.70, "baseline_lakhs": 6.10},
            {"week": "W4", "actual_lakhs": 5.40, "baseline_lakhs": 6.10},
        ],
        completeness_score=compute_completeness_score(n_sup, n_inv, n_sal, n_fin, n_cust),
        submitted_by=admin.id,
        created_at=_ago(days=1),
    )
    db.add(n_sig)
    db.flush()

    # Seed historical Audit Log runs spanning processing, queued, and failed states
    db.add(
        AnalysisRun(
            client_id=narmada_client.id,
            signal_snapshot_id=n_sig.id,
            triggered_by=admin.id,
            selected_agents=all_agents,
            session_namespace=f"sentinex_client_{narmada_client.id}",
            payload_sent=build_scoped_payload(narmada_client, n_sig, all_domains, all_agents),
            mode="mock",
            status="queued",
            execution_trace=[{"node": "queue", "label": "Queued for Dispatch", "detail": "Awaiting manual trigger from Owner Command Center.", "status": "queued", "timestamp": _ago(minutes=45).isoformat()}],
            health_score=0,
            health_delta=0.0,
            revenue_at_risk_lakhs=0.0,
            visible_to_customer=False,
            created_at=_ago(minutes=45),
        )
    )
    db.add(
        AnalysisRun(
            client_id=kaveri_client.id,
            signal_snapshot_id=k_sig.id,
            triggered_by=admin.id,
            selected_agents=["supplier_agent", "inventory_agent", "risk_orchestrator"],
            session_namespace=f"sentinex_client_{kaveri_client.id}",
            payload_sent=build_scoped_payload(kaveri_client, k_sig, ["supplier", "inventory"], ["supplier_agent", "inventory_agent", "risk_orchestrator"]),
            mode="mock",
            status="processing",
            execution_trace=[
                {"node": "ingest", "label": "Ingesting Client Record", "detail": f"Bound namespace sentinex_client_{kaveri_client.id}.", "status": "completed", "timestamp": _ago(minutes=18).isoformat()},
                {"node": "supplier_agent", "label": "Supplier Agent", "detail": "Evaluating customs dye-lot delay feed...", "status": "processing", "timestamp": _ago(minutes=17).isoformat()},
            ],
            health_score=0,
            health_delta=0.0,
            revenue_at_risk_lakhs=0.0,
            visible_to_customer=False,
            created_at=_ago(minutes=18),
        )
    )
    db.add(
        AnalysisRun(
            client_id=aarav_client.id,
            signal_snapshot_id=aarav_signal.id,
            triggered_by=admin.id,
            selected_agents=all_agents,
            session_namespace=f"sentinex_client_{aarav_client.id}",
            payload_sent=build_scoped_payload(aarav_client, aarav_signal, all_domains, all_agents),
            mode="live",
            status="failed",
            execution_trace=[
                {"node": "ingest", "label": "Ingesting Client Record", "detail": "Scoped payload validated.", "status": "completed", "timestamp": _ago(days=3).isoformat()},
                {"node": "supplier_agent", "label": "Supplier Agent", "detail": "Upstream ERP webhook timed out after 15s (simulated historical log).", "status": "failed", "timestamp": _ago(days=3).isoformat()},
            ],
            error_message="Simulated connector timeout (HTTP 504) while reaching ERP webhook stub. Retry in mock mode or configure ERP_WEBHOOK_URL.",
            health_score=0,
            health_delta=0.0,
            revenue_at_risk_lakhs=0.0,
            visible_to_customer=False,
            created_at=_ago(days=3),
            completed_at=_ago(days=3),
        )
    )

    db.commit()
    logger.info("Seeded SENTINEX AI database with 4 clients, 6 agents, and historical runs.")
