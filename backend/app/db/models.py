import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    """Authenticated portal or platform-owner account."""
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="customer", index=True)  # 'admin' | 'customer'
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    client_account: Mapped[Optional["ClientAccount"]] = relationship(
        back_populates="user",
        uselist=False,
        foreign_keys="ClientAccount.user_id",
    )


class ClientAccount(Base):
    """SME business client record (strictly separated from the customer_signals risk domain)."""
    __tablename__ = "client_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True, index=True
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(120), nullable=False, default="General SME")
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    state: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    consent_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[Optional[User]] = relationship(back_populates="client_account", foreign_keys=[user_id])
    signal_snapshots: Mapped[list["OperationalSignal"]] = relationship(
        back_populates="client", cascade="all, delete-orphan", order_by="desc(OperationalSignal.version)"
    )
    analysis_runs: Mapped[list["AnalysisRun"]] = relationship(
        back_populates="client", cascade="all, delete-orphan", order_by="desc(AnalysisRun.created_at)"
    )


class OperationalSignal(Base):
    """Versioned 5-domain operational signal snapshot for a client_account."""
    __tablename__ = "operational_signals"
    __table_args__ = (
        Index("ix_operational_signals_client_version", "client_id", "version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supplier_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    inventory_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    sales_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    finance_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    customer_signal_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    weekly_revenue_series: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    completeness_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    submitted_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    client: Mapped[ClientAccount] = relationship(back_populates="signal_snapshots")


class Agent(Base):
    """Registry entry for the 5 specialist AI agents + 1 Risk Orchestrator."""
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    default_signal_domains: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="mock")  # 'mock' | 'live'
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AnalysisRun(Base):
    """Immutable audit snapshot of a LangGraph multi-agent analysis run."""
    __tablename__ = "analysis_runs"
    __table_args__ = (
        Index("ix_analysis_runs_client_created", "client_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    client_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    signal_snapshot_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("operational_signals.id", ondelete="SET NULL"), nullable=True
    )
    triggered_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    selected_agents: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    session_namespace: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    payload_sent: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    custom_instruction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="mock")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", index=True)  # queued|processing|completed|failed
    execution_trace: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    health_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    health_delta: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    revenue_at_risk_lakhs: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    exposure_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    agent_outputs: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visible_to_customer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    client: Mapped[ClientAccount] = relationship(back_populates="analysis_runs")
    risk_items: Mapped[list["RiskItem"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="desc(RiskItem.probability_pct)"
    )
    recommendations: Mapped[list["Recommendation"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class RiskItem(Base):
    """Ranked operational risk emitted by an analysis run."""
    __tablename__ = "risk_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    domain: Mapped[str] = mapped_column(String(60), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # HIGH|MEDIUM|LOW
    probability_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    impact_amount_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    impact_summary: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    forecast_horizon: Mapped[str] = mapped_column(String(80), nullable=False, default="Next 14 days")
    contributing_signals: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    cascade_chain: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    run: Mapped[AnalysisRun] = relationship(back_populates="risk_items")


class Recommendation(Base):
    """Concrete, trackable next step linked to an analysis run and optional risk item."""
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    risk_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("risk_items.id", ondelete="SET NULL"), nullable=True
    )
    client_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("client_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    owner_role: Mapped[str] = mapped_column(String(100), nullable=False, default="Operations Lead")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")  # HIGH|MEDIUM|LOW
    estimated_protected_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)  # open|in_progress|completed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    run: Mapped[AnalysisRun] = relationship(back_populates="recommendations")
