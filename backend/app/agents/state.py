from typing import Any, TypedDict


class SentinexState(TypedDict, total=False):
    client_id: str
    session_namespace: str
    mode: str
    agent_modes: dict[str, str]
    execution_modes: dict[str, str]
    selected_agents: list[str]
    scoped_payload: dict[str, Any]
    weekly_revenue_series: list[dict[str, Any]]
    custom_instruction: str | None

    # Specialist outputs
    supplier_findings: dict[str, Any]
    inventory_findings: dict[str, Any]
    sales_findings: dict[str, Any]
    finance_findings: dict[str, Any]
    customer_findings: dict[str, Any]

    # Orchestrator synthesis
    correlated_chains: list[dict[str, Any]]
    risk_items: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    health_score: int
    health_delta: float
    revenue_at_risk_lakhs: float
    exposure_window_days: int
    correlation_meta: dict[str, Any]
    execution_trace: list[dict[str, Any]]
    executive_summary: str
