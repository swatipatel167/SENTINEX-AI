"""End-to-end backend security & LangGraph dynamic orchestration tests."""
import os
import sys
from pathlib import Path

# Use an isolated temporary SQLite database for tests
TEST_DB_PATH = Path(__file__).parent / "test_sentinex.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["AGENT_MODE"] = "mock"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass


def _login(c: TestClient, email: str, password: str, portal: str | None = None):
    body = {"email": email, "password": password}
    if portal:
        body["expected_portal"] = portal
    return c.post("/api/auth/login", json=body)


def test_health_and_seed(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["agent_mode"] == "mock"


def test_public_signup_cannot_inject_admin_role(client: TestClient):
    res = client.post(
        "/api/auth/signup",
        json={
            "email": "attacker@example.com",
            "password": "StrongPassword#1",
            "full_name": "Evil Hacker",
            "company_name": "Hack Co",
            "role": "admin",
        },
    )
    assert res.status_code == 403
    assert "admin" in res.json()["detail"].lower()


def test_customer_cannot_access_admin_endpoints(client: TestClient):
    # Login as seeded customer Aarav
    login_res = _login(client, "aarav@aaravretail.in", "AaravDemo#2026", "customer")
    assert login_res.status_code == 200
    assert login_res.json()["role"] == "customer"

    # Attempt admin routes -> must be 403
    assert client.get("/api/admin/clients").status_code == 403
    assert client.get("/api/admin/portfolio").status_code == 403
    assert client.get("/api/admin/runs").status_code == 403

    # Attempting to log into Admin tab with customer account -> 403
    wrong_portal = _login(client, "aarav@aaravretail.in", "AaravDemo#2026", "admin")
    assert wrong_portal.status_code == 403


def test_customer_row_level_isolation(client: TestClient):
    # Sign up Client B
    signup_b = client.post(
        "/api/auth/signup",
        json={
            "email": "clientb@example.com",
            "password": "ClientBPassword#1",
            "full_name": "Client B",
            "company_name": "Beta Trading Co",
        },
    )
    assert signup_b.status_code == 201
    client_b_id = signup_b.json()["client_id"]
    assert client_b_id is not None

    # Switch to Customer A (Aarav)
    login_a = _login(client, "aarav@aaravretail.in", "AaravDemo#2026", "customer")
    assert login_a.status_code == 200
    assert login_a.json()["client_id"] != client_b_id

    # Customer A tries to access Customer B's record directly -> 403
    cross = client.get(f"/api/portal/clients/{client_b_id}")
    assert cross.status_code == 403

    # Customer A profile only returns Aarav
    prof = client.get("/api/portal/profile")
    assert prof.status_code == 200
    assert prof.json()["company_name"] == "Aarav Retail & Supply Co."


def test_dynamic_drift_updates_langgraph_and_payload_xray_is_clean(client: TestClient):
    # 1. Customer updates lead_time_drift from 6.4 -> 1.5 days
    assert _login(client, "aarav@aaravretail.in", "AaravDemo#2026", "customer").status_code == 200
    low_drift_payload = {
        "supplier_data": {"vendor_count": 14, "avg_lead_time_days": 8.0, "lead_time_drift_days": 1.5, "on_time_delivery_pct": 94.0, "notes": "Recovered"},
        "inventory_data": {"stock_cover_days": 11.0, "low_stock_skus": 5, "total_active_skus": 165, "notes": "Healthy"},
        "sales_data": {"weekly_actual_revenue_inr": 720000, "weekly_baseline_revenue_inr": 725000, "order_change_pct": -0.7, "unfulfilled_orders": 2, "notes": "Stable"},
        "finance_data": {"receivables_overdue_inr": 40000, "collection_lag_days": 5, "cash_gap_inr": 15000, "notes": "Clear"},
        "customer_signal_data": {"csat_score": 90, "open_tickets": 2, "churn_risk_pct": 2.0, "ltv_at_risk_inr": 12000, "notes": "Strong"},
        "consent_accepted": True,
    }
    assert client.post("/api/portal/signals", json=low_drift_payload).status_code == 201

    # 2. Admin logs in and checks Payload X-Ray with only supplier & inventory selected
    assert _login(client, "owner@sentinex.ai", "SentinexAdmin#2026", "admin").status_code == 200
    clients_list = client.get("/api/admin/clients").json()
    aarav = next(c for c in clients_list if c["email"] == "aarav@aaravretail.in")

    preview = client.post(
        f"/api/admin/clients/{aarav['id']}/payload-preview",
        json={
            "selected_domains": ["supplier", "inventory"],
            "selected_agents": ["supplier_agent", "inventory_agent", "risk_orchestrator"],
            "include_company_profile": True,
        },
    ).json()
    # Strip the metadata disclaimer list before substring check so real leaks are still caught loudly
    preview_without_meta = {
        k: ({mk: mv for mk, mv in v.items() if mk != "excluded_fields"} if k == "pii_safety_check" else v)
        for k, v in preview.items()
    }
    raw_str = str(preview_without_meta).lower()
    assert "password_hash" not in raw_str
    assert "password" not in raw_str
    assert "user_id" not in preview
    assert "finance" not in preview["signals"]
    assert "customer_signals" not in preview["signals"]
    assert "supplier" in preview["signals"]

    # 3. Dispatch low-drift run via LangGraph
    run_low = client.post(
        "/api/admin/runs/dispatch",
        json={
            "client_id": aarav["id"],
            "selected_domains": ["supplier", "inventory", "sales", "finance", "customer_signals"],
            "selected_agents": ["supplier_agent", "inventory_agent", "sales_agent", "finance_agent", "customer_agent", "risk_orchestrator"],
        },
    ).json()
    assert run_low["status"] == "completed"
    sup_low = next(r for r in run_low["risk_items"] if r["domain"] == "supplier")

    # 4. Now customer raises lead_time_drift to 9.5 days and re-dispatch
    assert _login(client, "aarav@aaravretail.in", "AaravDemo#2026", "customer").status_code == 200
    high_drift_payload = {
        **low_drift_payload,
        "supplier_data": {**low_drift_payload["supplier_data"], "lead_time_drift_days": 9.5, "on_time_delivery_pct": 62.0},
        "inventory_data": {**low_drift_payload["inventory_data"], "stock_cover_days": 2.4, "low_stock_skus": 54},
    }
    assert client.post("/api/portal/signals", json=high_drift_payload).status_code == 201

    assert _login(client, "owner@sentinex.ai", "SentinexAdmin#2026", "admin").status_code == 200
    run_high = client.post(
        "/api/admin/runs/dispatch",
        json={
            "client_id": aarav["id"],
            "selected_domains": ["supplier", "inventory", "sales", "finance", "customer_signals"],
            "selected_agents": ["supplier_agent", "inventory_agent", "sales_agent", "finance_agent", "customer_agent", "risk_orchestrator"],
        },
    ).json()
    sup_high = next(r for r in run_high["risk_items"] if r["domain"] == "supplier")

    # Dynamic risk engine MUST reflect the higher drift!
    assert sup_high["probability_pct"] > sup_low["probability_pct"]
    assert run_high["health_score"] < run_low["health_score"]
    assert run_high["session_namespace"] == f"sentinex_client_{aarav['id']}"
