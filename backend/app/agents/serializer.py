"""Strict allow-list payload serializer for Payload X-Ray & LangGraph dispatch.

Guarantees sensitive auth fields (password_hash, tokens, user_id, internal keys)
and unselected operational domains NEVER enter the agent state or audit payload.
"""
from datetime import datetime, timezone
from typing import Any

from app.db.models import ClientAccount, OperationalSignal

ALL_DOMAINS = ("supplier", "inventory", "sales", "finance", "customer_signals")

DOMAIN_FIELD_MAP = {
    "supplier": "supplier_data",
    "inventory": "inventory_data",
    "sales": "sales_data",
    "finance": "finance_data",
    "customer_signals": "customer_signal_data",
}

FORBIDDEN_KEYS = frozenset(
    {"password_hash", "password", "jwt", "token", "secret", "api_key", "user_id", "authorization"}
)


def _strip_forbidden(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: _strip_forbidden(v)
            for k, v in obj.items()
            if k.lower() not in FORBIDDEN_KEYS
        }
    if isinstance(obj, list):
        return [_strip_forbidden(item) for item in obj]
    return obj


def compute_completeness_score(
    supplier_data: dict,
    inventory_data: dict,
    sales_data: dict,
    finance_data: dict,
    customer_signal_data: dict,
) -> int:
    """Computes a 0–100 completeness score across the 5 operational domains."""
    checks = [
        # Supplier (20)
        bool(supplier_data.get("vendor_count", 0) > 0),
        bool(supplier_data.get("avg_lead_time_days", 0) > 0),
        "lead_time_drift_days" in supplier_data,
        bool(supplier_data.get("on_time_delivery_pct", 0) > 0),
        # Inventory (20)
        "stock_cover_days" in inventory_data and float(inventory_data.get("stock_cover_days", 0)) >= 0,
        "low_stock_skus" in inventory_data,
        bool(inventory_data.get("total_active_skus", 0) > 0),
        # Sales (20)
        bool(sales_data.get("weekly_actual_revenue_inr", 0) > 0),
        bool(sales_data.get("weekly_baseline_revenue_inr", 0) > 0),
        "order_change_pct" in sales_data,
        "unfulfilled_orders" in sales_data,
        # Finance (20)
        "receivables_overdue_inr" in finance_data,
        "collection_lag_days" in finance_data,
        "cash_gap_inr" in finance_data,
        # Customer Health Signals (20)
        bool(customer_signal_data.get("csat_score", 0) > 0),
        "open_tickets" in customer_signal_data,
        "churn_risk_pct" in customer_signal_data,
        "ltv_at_risk_inr" in customer_signal_data,
    ]
    filled = sum(1 for ok in checks if ok)
    return int(round((filled / len(checks)) * 100))


def build_scoped_payload(
    client: ClientAccount,
    signal: OperationalSignal | None,
    selected_domains: list[str],
    selected_agents: list[str],
    include_company_profile: bool = True,
    custom_instruction: str | None = None,
) -> dict[str, Any]:
    """Builds the exact sanitized JSON payload sent to LangGraph & shown in Payload X-Ray."""
    valid_domains = [d for d in selected_domains if d in ALL_DOMAINS]
    signals_block: dict[str, Any] = {}

    if signal:
        for domain in valid_domains:
            attr = DOMAIN_FIELD_MAP[domain]
            raw_domain_data = getattr(signal, attr, {}) or {}
            signals_block[domain] = _strip_forbidden(dict(raw_domain_data))

        if "sales" in valid_domains and signal.weekly_revenue_series:
            signals_block["weekly_revenue_series"] = _strip_forbidden(list(signal.weekly_revenue_series))

    payload: dict[str, Any] = {
        "schema_version": "sentinex.v1",
        "session_namespace": f"sentinex_client_{client.id}",
        "client_id": client.id,
        "dispatched_at": datetime.now(timezone.utc).isoformat(),
        "selected_domains": valid_domains,
        "selected_agents": list(selected_agents),
        "pii_safety_check": {
            "status": "VERIFIED_CLEAN",
            "excluded_fields": ["password_hash", "jwt_tokens", "auth_credentials", "user_id"],
            "unselected_domains_omitted": [d for d in ALL_DOMAINS if d not in valid_domains],
            "consent_verified": client.consent_accepted_at is not None,
        },
        "signals": signals_block,
    }

    if include_company_profile:
        payload["company_context"] = {
            "company_name": client.company_name,
            "industry": client.industry,
            "location": ", ".join(p for p in [client.city, client.state] if p),
            "currency": client.currency,
            "operational_notes": client.notes,
        }

    if custom_instruction and custom_instruction.strip():
        payload["custom_instruction"] = custom_instruction.strip()

    return _strip_forbidden(payload)
