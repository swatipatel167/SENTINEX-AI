from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# -------------------- Auth Schemas --------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)
    expected_portal: Optional[Literal["admin", "customer"]] = None


class SignupRequest(BaseModel):
    # Strictly customer-only signup; role is NEVER trusted from client input
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    company_name: str = Field(min_length=2, max_length=200)
    industry: str = Field(default="General SME", max_length=120)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    phone: str = Field(default="", max_length=40)
    # Optional field caught solely to reject privilege escalation attempts loudly
    role: Optional[str] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    role: str
    full_name: str
    client_id: Optional[str] = None
    company_name: Optional[str] = None
    created_at: datetime


# -------------------- 5-Domain Operational Signals --------------------

class SupplierSignalData(BaseModel):
    vendor_count: int = Field(default=0, ge=0)
    avg_lead_time_days: float = Field(default=0, ge=0)
    lead_time_drift_days: float = Field(default=0, ge=0)
    on_time_delivery_pct: float = Field(default=95, ge=0, le=100)
    notes: str = ""


class InventorySignalData(BaseModel):
    stock_cover_days: float = Field(default=0, ge=0)
    low_stock_skus: int = Field(default=0, ge=0)
    total_active_skus: int = Field(default=0, ge=0)
    notes: str = ""


class SalesSignalData(BaseModel):
    weekly_actual_revenue_inr: float = Field(default=0, ge=0)
    weekly_baseline_revenue_inr: float = Field(default=0, ge=0)
    order_change_pct: float = Field(default=0, ge=-100, le=500)
    unfulfilled_orders: int = Field(default=0, ge=0)
    notes: str = ""


class FinanceSignalData(BaseModel):
    receivables_overdue_inr: float = Field(default=0, ge=0)
    collection_lag_days: float = Field(default=0, ge=0)
    cash_gap_inr: float = Field(default=0, ge=0)
    notes: str = ""


class CustomerSignalData(BaseModel):
    """5th operational risk domain (CSAT, tickets, churn, LTV). Distinct from client_accounts."""
    csat_score: float = Field(default=80, ge=0, le=100)
    open_tickets: int = Field(default=0, ge=0)
    churn_risk_pct: float = Field(default=0, ge=0, le=100)
    ltv_at_risk_inr: float = Field(default=0, ge=0)
    notes: str = ""


class WeeklyRevenuePoint(BaseModel):
    week: str
    actual_lakhs: float = Field(ge=0)
    baseline_lakhs: float = Field(ge=0)


class OperationalSignalsSubmit(BaseModel):
    supplier_data: SupplierSignalData
    inventory_data: InventorySignalData
    sales_data: SalesSignalData
    finance_data: FinanceSignalData
    customer_signal_data: CustomerSignalData
    weekly_revenue_series: list[WeeklyRevenuePoint] = Field(default_factory=list)
    consent_accepted: bool = False


class OperationalSignalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    client_id: str
    version: int
    supplier_data: dict[str, Any]
    inventory_data: dict[str, Any]
    sales_data: dict[str, Any]
    finance_data: dict[str, Any]
    customer_signal_data: dict[str, Any]
    weekly_revenue_series: list[dict[str, Any]]
    completeness_score: int
    created_at: datetime


# -------------------- Client Accounts --------------------

class ClientProfileUpdate(BaseModel):
    company_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    contact_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    industry: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    currency: Optional[str] = Field(default=None, max_length=10)
    notes: Optional[str] = None
    consent_accepted: Optional[bool] = None


class AdminClientCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    contact_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(default="", max_length=40)
    industry: str = Field(default="General SME", max_length=120)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    currency: str = Field(default="INR", max_length=10)
    notes: str = ""
    consent_accepted: bool = False
    signals: Optional[OperationalSignalsSubmit] = None


class AdminClientSummary(BaseModel):
    id: str
    user_id: Optional[str]
    is_offline: bool
    company_name: str
    contact_name: str
    phone: str
    email: str
    industry: str
    city: str
    state: str
    currency: str
    notes: str
    consent_accepted_at: Optional[datetime]
    review_requested: bool
    completeness_score: int
    latest_signal_version: int
    latest_health_score: Optional[int]
    latest_health_delta: Optional[float]
    latest_revenue_at_risk_lakhs: Optional[float]
    latest_run_status: Optional[str]
    latest_run_at: Optional[datetime]
    high_risk_count: int
    active_risk_count: int
    created_at: datetime
    updated_at: datetime


# -------------------- Agents & Analysis Runs --------------------

class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    slug: str
    name: str
    domain: str
    description: str
    default_signal_domains: list[str]
    mode: str
    is_active: bool
    run_count: int = 0


class AgentUpdate(BaseModel):
    is_active: Optional[bool] = None
    mode: Optional[Literal["mock", "live"]] = None


class DispatchPayloadPreviewRequest(BaseModel):
    selected_domains: list[str] = Field(
        default_factory=lambda: ["supplier", "inventory", "sales", "finance", "customer_signals"]
    )
    selected_agents: list[str] = Field(
        default_factory=lambda: [
            "supplier_agent",
            "inventory_agent",
            "sales_agent",
            "finance_agent",
            "customer_agent",
            "risk_orchestrator",
        ]
    )
    include_company_profile: bool = True
    custom_instruction: Optional[str] = None


class DispatchRunRequest(DispatchPayloadPreviewRequest):
    client_id: str
    visible_to_customer: bool = False


class BulkDispatchRequest(BaseModel):
    client_ids: list[str] = Field(min_length=1)
    selected_domains: list[str] = Field(
        default_factory=lambda: ["supplier", "inventory", "sales", "finance", "customer_signals"]
    )
    selected_agents: list[str] = Field(
        default_factory=lambda: [
            "supplier_agent",
            "inventory_agent",
            "sales_agent",
            "finance_agent",
            "customer_agent",
            "risk_orchestrator",
        ]
    )
    custom_instruction: Optional[str] = None


class RiskItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    run_id: str
    client_id: str
    title: str
    domain: str
    department: str
    severity: str
    probability_pct: int
    impact_amount_inr: float
    impact_summary: str
    forecast_horizon: str
    contributing_signals: list[str]
    cascade_chain: list[dict[str, Any]]
    created_at: datetime


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    run_id: str
    risk_item_id: Optional[str]
    client_id: str
    title: str
    rationale: str
    suggested_action: str
    owner_role: str
    priority: str
    estimated_protected_inr: float
    status: str
    created_at: datetime
    updated_at: datetime


class RecommendationStatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "completed"]


class RunVisibilityUpdate(BaseModel):
    visible_to_customer: bool


class AnalysisRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    client_id: str
    client_name: str = ""
    signal_snapshot_id: Optional[str]
    triggered_by: Optional[str]
    selected_agents: list[str]
    session_namespace: str
    payload_sent: dict[str, Any]
    custom_instruction: Optional[str]
    mode: str
    status: str
    execution_trace: list[dict[str, Any]]
    health_score: int
    health_delta: float
    revenue_at_risk_lakhs: float
    exposure_window_days: int
    agent_outputs: dict[str, Any]
    error_message: Optional[str]
    visible_to_customer: bool
    created_at: datetime
    completed_at: Optional[datetime]
    risk_items: list[RiskItemOut] = []
    recommendations: list[RecommendationOut] = []
