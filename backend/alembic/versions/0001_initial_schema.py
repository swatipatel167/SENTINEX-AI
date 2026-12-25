"""Initial SENTINEX AI schema matching app/db/models.py

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25 21:50:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "agents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("default_signal_domains", sa.JSON(), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agents_slug", "agents", ["slug"], unique=True)

    op.create_table(
        "client_accounts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column("contact_name", sa.String(length=160), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("industry", sa.String(length=120), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("consent_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_requested", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_client_accounts_user_id", "client_accounts", ["user_id"], unique=True)
    op.create_index("ix_client_accounts_company_name", "client_accounts", ["company_name"], unique=False)
    op.create_index("ix_client_accounts_email", "client_accounts", ["email"], unique=False)

    op.create_table(
        "operational_signals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("client_id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("supplier_data", sa.JSON(), nullable=False),
        sa.Column("inventory_data", sa.JSON(), nullable=False),
        sa.Column("sales_data", sa.JSON(), nullable=False),
        sa.Column("finance_data", sa.JSON(), nullable=False),
        sa.Column("customer_signal_data", sa.JSON(), nullable=False),
        sa.Column("weekly_revenue_series", sa.JSON(), nullable=False),
        sa.Column("completeness_score", sa.Integer(), nullable=False),
        sa.Column("submitted_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["client_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submitted_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_operational_signals_client_id", "operational_signals", ["client_id"], unique=False)
    op.create_index(
        "ix_operational_signals_client_version",
        "operational_signals",
        ["client_id", "version"],
        unique=False,
    )

    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("client_id", sa.String(length=36), nullable=False),
        sa.Column("signal_snapshot_id", sa.String(length=36), nullable=True),
        sa.Column("triggered_by", sa.String(length=36), nullable=True),
        sa.Column("selected_agents", sa.JSON(), nullable=False),
        sa.Column("session_namespace", sa.String(length=120), nullable=False),
        sa.Column("payload_sent", sa.JSON(), nullable=False),
        sa.Column("custom_instruction", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("execution_trace", sa.JSON(), nullable=False),
        sa.Column("health_score", sa.Integer(), nullable=False),
        sa.Column("health_delta", sa.Float(), nullable=False),
        sa.Column("revenue_at_risk_lakhs", sa.Float(), nullable=False),
        sa.Column("exposure_window_days", sa.Integer(), nullable=False),
        sa.Column("agent_outputs", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("visible_to_customer", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["client_id"], ["client_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signal_snapshot_id"], ["operational_signals.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["triggered_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analysis_runs_client_id", "analysis_runs", ["client_id"], unique=False)
    op.create_index("ix_analysis_runs_session_namespace", "analysis_runs", ["session_namespace"], unique=False)
    op.create_index("ix_analysis_runs_status", "analysis_runs", ["status"], unique=False)
    op.create_index(
        "ix_analysis_runs_client_created",
        "analysis_runs",
        ["client_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "risk_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("client_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("domain", sa.String(length=60), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("probability_pct", sa.Integer(), nullable=False),
        sa.Column("impact_amount_inr", sa.Float(), nullable=False),
        sa.Column("impact_summary", sa.String(length=240), nullable=False),
        sa.Column("forecast_horizon", sa.String(length=80), nullable=False),
        sa.Column("contributing_signals", sa.JSON(), nullable=False),
        sa.Column("cascade_chain", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["client_id"], ["client_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_items_run_id", "risk_items", ["run_id"], unique=False)
    op.create_index("ix_risk_items_client_id", "risk_items", ["client_id"], unique=False)
    op.create_index("ix_risk_items_severity", "risk_items", ["severity"], unique=False)

    op.create_table(
        "recommendations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("risk_item_id", sa.String(length=36), nullable=True),
        sa.Column("client_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("suggested_action", sa.Text(), nullable=False),
        sa.Column("owner_role", sa.String(length=100), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("estimated_protected_inr", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["risk_item_id"], ["risk_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["client_id"], ["client_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recommendations_run_id", "recommendations", ["run_id"], unique=False)
    op.create_index("ix_recommendations_client_id", "recommendations", ["client_id"], unique=False)
    op.create_index("ix_recommendations_status", "recommendations", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_recommendations_status", table_name="recommendations")
    op.drop_index("ix_recommendations_client_id", table_name="recommendations")
    op.drop_index("ix_recommendations_run_id", table_name="recommendations")
    op.drop_table("recommendations")

    op.drop_index("ix_risk_items_severity", table_name="risk_items")
    op.drop_index("ix_risk_items_client_id", table_name="risk_items")
    op.drop_index("ix_risk_items_run_id", table_name="risk_items")
    op.drop_table("risk_items")

    op.drop_index("ix_analysis_runs_client_created", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_status", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_session_namespace", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_client_id", table_name="analysis_runs")
    op.drop_table("analysis_runs")

    op.drop_index("ix_operational_signals_client_version", table_name="operational_signals")
    op.drop_index("ix_operational_signals_client_id", table_name="operational_signals")
    op.drop_table("operational_signals")

    op.drop_index("ix_client_accounts_email", table_name="client_accounts")
    op.drop_index("ix_client_accounts_company_name", table_name="client_accounts")
    op.drop_index("ix_client_accounts_user_id", table_name="client_accounts")
    op.drop_table("client_accounts")

    op.drop_index("ix_agents_slug", table_name="agents")
    op.drop_table("agents")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
