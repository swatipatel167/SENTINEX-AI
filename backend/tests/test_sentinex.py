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


def test_five_domain_supplier_to_customer_propagation(client: TestClient):
    from app.agents.graph import run_sentinex_pipeline

    base_signals = {
        "supplier": {"vendor_count": 12, "avg_lead_time_days": 7.0, "lead_time_drift_days": 1.0, "on_time_delivery_pct": 95.0},
        "inventory": {"stock_cover_days": 6.0, "low_stock_skus": 20, "total_active_skus": 100},
        "sales": {"weekly_actual_revenue_inr": 600000, "weekly_baseline_revenue_inr": 700000, "order_change_pct": -10.0, "unfulfilled_orders": 20},
        "finance": {"receivables_overdue_inr": 150000, "collection_lag_days": 12, "cash_gap_inr": 80000},
        "customer_signals": {"csat_score": 76.0, "open_tickets": 12, "churn_risk_pct": 12.0, "ltv_at_risk_inr": 60000},
    }
    high_drift_signals = {
        **base_signals,
        "supplier": {"vendor_count": 12, "avg_lead_time_days": 7.0, "lead_time_drift_days": 10.0, "on_time_delivery_pct": 60.0},
    }
    all_agents = ["supplier_agent", "inventory_agent", "sales_agent", "finance_agent", "customer_agent", "risk_orchestrator"]
    series = [
        {"week": "W1", "actual_lakhs": 7.0, "baseline_lakhs": 7.0},
        {"week": "W2", "actual_lakhs": 6.6, "baseline_lakhs": 7.0},
        {"week": "W3", "actual_lakhs": 6.2, "baseline_lakhs": 7.0},
        {"week": "W4", "actual_lakhs": 5.8, "baseline_lakhs": 7.0},
    ]

    low_res = run_sentinex_pipeline(
        client_id="prop-test",
        scoped_payload={"selected_domains": list(base_signals.keys()), "signals": base_signals},
        selected_agents=all_agents,
        weekly_revenue_series=series,
    )
    high_res = run_sentinex_pipeline(
        client_id="prop-test",
        scoped_payload={"selected_domains": list(high_drift_signals.keys()), "signals": high_drift_signals},
        selected_agents=all_agents,
        weekly_revenue_series=series,
    )

    # Every downstream domain must reflect upstream supplier shock propagation
    assert high_res["supplier_findings"]["probability_pct"] > low_res["supplier_findings"]["probability_pct"]
    assert high_res["inventory_findings"]["probability_pct"] > low_res["inventory_findings"]["probability_pct"]
    assert high_res["sales_findings"]["probability_pct"] > low_res["sales_findings"]["probability_pct"]
    assert high_res["finance_findings"]["probability_pct"] > low_res["finance_findings"]["probability_pct"]
    assert high_res["customer_findings"]["probability_pct"] > low_res["customer_findings"]["probability_pct"]
    assert high_res["revenue_at_risk_lakhs"] > low_res["revenue_at_risk_lakhs"]

    # Causal chain contains all 5 active domains in supplier -> customer order
    chain = high_res["correlated_chains"][0]
    assert [n["domain"] for n in chain] == ["supplier", "inventory", "sales", "finance", "customer_signals"]
    assert high_res["correlation_meta"]["propagation_links"] == 4
    assert high_res["correlation_meta"]["pearson_r"] == -1.0
    assert all(ri["title"] != "Packaging Cost Drift" for ri in high_res["risk_items"])


def test_partial_domain_chain_and_agent_registry_override(client: TestClient):
    assert _login(client, "owner@sentinex.ai", "SentinexAdmin#2026", "admin").status_code == 200
    clients_list = client.get("/api/admin/clients").json()
    aarav = next(c for c in clients_list if c["email"] == "aarav@aaravretail.in")

    # 1. Partial domain run omits unselected domains from causal chain
    partial = client.post(
        "/api/admin/runs/dispatch",
        json={
            "client_id": aarav["id"],
            "selected_domains": ["supplier", "inventory"],
            "selected_agents": ["supplier_agent", "inventory_agent", "risk_orchestrator"],
        },
    ).json()
    chain = partial["agent_outputs"]["correlated_chains"][0]
    assert [n["domain"] for n in chain] == ["supplier", "inventory"]
    assert {r["domain"] for r in partial["risk_items"]} == {"supplier", "inventory"}

    # 2. Disable finance_agent in registry and verify dispatch honors it
    agents = client.get("/api/admin/agents").json()
    fin_agent = next(a for a in agents if a["slug"] == "finance_agent")
    assert client.patch(f"/api/admin/agents/{fin_agent['id']}", json={"is_active": False}).status_code == 200
    try:
        run_no_fin = client.post(
            "/api/admin/runs/dispatch",
            json={
                "client_id": aarav["id"],
                "selected_domains": ["supplier", "inventory", "sales", "finance", "customer_signals"],
                "selected_agents": ["supplier_agent", "inventory_agent", "sales_agent", "finance_agent", "customer_agent", "risk_orchestrator"],
            },
        ).json()
        assert "finance_agent" in run_no_fin["agent_outputs"]["inactive_agents_filtered"]
        assert "finance_agent" not in run_no_fin["selected_agents"]
        assert all(r["domain"] != "finance" for r in run_no_fin["risk_items"])
    finally:
        assert client.patch(f"/api/admin/agents/{fin_agent['id']}", json={"is_active": True}).status_code == 200

    # 3. Deselecting risk_orchestrator skips orchestrator synthesis cleanly
    no_orch = client.post(
        "/api/admin/runs/dispatch",
        json={
            "client_id": aarav["id"],
            "selected_domains": ["supplier", "inventory"],
            "selected_agents": ["supplier_agent", "inventory_agent"],
        },
    ).json()
    assert no_orch["recommendations"] == []
    assert no_orch["agent_outputs"]["execution_modes"]["risk_orchestrator"] == "skipped"


def test_live_openai_adapter_structured_output_and_fallback(client: TestClient, monkeypatch):
    import json
    from types import SimpleNamespace
    from app.agents import live_adapter
    from app.agents.graph import run_sentinex_pipeline
    from app.core.config import Settings

    signals = {
        "supplier": {"vendor_count": 8, "avg_lead_time_days": 6.0, "lead_time_drift_days": 5.0, "on_time_delivery_pct": 74.0},
        "inventory": {"stock_cover_days": 4.0, "low_stock_skus": 18, "total_active_skus": 90},
    }
    payload = {"selected_domains": ["supplier", "inventory"], "signals": signals}
    agents = ["supplier_agent", "inventory_agent", "risk_orchestrator"]

    # Case A: live mode requested with NO key -> transparent live_fallback
    monkeypatch.setattr(live_adapter, "get_settings", lambda: Settings(AGENT_MODE="live", LLM_PROVIDER="openai", OPENAI_API_KEY=""))
    fb_res = run_sentinex_pipeline("fb-1", payload, agents, mode="live")
    assert fb_res["execution_modes"]["supplier_agent"] == "live_fallback"
    assert fb_res["execution_modes"]["risk_orchestrator"] == "live_fallback"
    assert fb_res["correlation_meta"]["simulated"] is True

    # Case B: live mode with mocked OpenAI SDK returning valid structured JSON
    monkeypatch.setattr(
        live_adapter,
        "get_settings",
        lambda: Settings(AGENT_MODE="live", LLM_PROVIDER="openai", OPENAI_API_KEY="sk-test-123", LLM_MODEL="gpt-4o-mini"),
    )

    class _FakeCompletions:
        def create(self, model, temperature, messages, response_format):
            sys_msg = messages[0]["content"]
            if "Chief Risk Orchestrator" in sys_msg:
                body = {
                    "executive_summary": "Live OpenAI synthesis: supplier drift propagates into acute stock-out risk.",
                    "health_score": 61,
                    "revenue_at_risk_lakhs": 3.75,
                    "exposure_window_days": 10,
                    "recommendations": [
                        {
                            "title": "Expedite air-bridge replenishment",
                            "rationale": "LLM detected acute supplier-to-inventory cascade.",
                            "suggested_action": "Split PO across two regional vendors.",
                            "owner_role": "COO",
                            "priority": "HIGH",
                            "estimated_protected_inr": 190000,
                            "domain": "inventory",
                        }
                    ],
                }
            else:
                body = {
                    "title": "LLM Flagged Supply Bottleneck",
                    "severity": "HIGH",
                    "probability_pct": 88,
                    "impact_amount_inr": 175000,
                    "impact_summary": "INR 1.75L projected exposure",
                    "forecast_horizon": "Next 7 days",
                    "contributing_signals": ["Upstream drift +5.0d", "Low stock buffer"],
                    "summary": "Live OpenAI structured analysis completed.",
                }
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(body)))])

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))
    monkeypatch.setattr(live_adapter, "_create_openai_client", lambda: fake_client)

    live_res = run_sentinex_pipeline("live-1", payload, agents, mode="live")
    assert live_res["execution_modes"]["supplier_agent"] == "live"
    assert live_res["execution_modes"]["inventory_agent"] == "live"
    assert live_res["execution_modes"]["risk_orchestrator"] == "live"
    assert live_res["supplier_findings"]["title"] == "LLM Flagged Supply Bottleneck"
    assert live_res["supplier_findings"]["probability_pct"] == 88
    assert live_res["health_score"] == 61
    assert live_res["revenue_at_risk_lakhs"] == 3.75
    assert live_res["correlation_meta"]["simulated"] is False
    assert live_res["recommendations"][0]["title"] == "Expedite air-bridge replenishment"

    # Case C: OpenAI raises error -> resilient fallback without crashing
    class _BrokenCompletions:
        def create(self, **kwargs):
            raise RuntimeError("Upstream 429 rate limit")

    monkeypatch.setattr(live_adapter, "_create_openai_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=_BrokenCompletions())))
    err_res = run_sentinex_pipeline("err-1", payload, agents, mode="live")
    assert err_res["execution_modes"]["supplier_agent"] == "live_fallback"
    assert "429" in (err_res["supplier_findings"].get("fallback_reason") or "")


def test_non_blocking_sse_dispatch_streams_execution_modes(client: TestClient):
    import json

    assert _login(client, "owner@sentinex.ai", "SentinexAdmin#2026", "admin").status_code == 200
    clients_list = client.get("/api/admin/clients").json()
    aarav = next(c for c in clients_list if c["email"] == "aarav@aaravretail.in")

    with client.stream(
        "POST",
        "/api/admin/runs/dispatch-stream",
        json={
            "client_id": aarav["id"],
            "selected_domains": ["supplier", "inventory", "sales", "finance", "customer_signals"],
            "selected_agents": ["supplier_agent", "inventory_agent", "sales_agent", "finance_agent", "customer_agent", "risk_orchestrator"],
            "include_company_profile": True,
        },
    ) as stream:
        assert stream.status_code == 200
        steps = []
        completed_run = None
        for line in stream.iter_lines():
            if not line.startswith("data:"):
                continue
            pkt = json.loads(line[5:].strip())
            if pkt["type"] == "step":
                steps.append(pkt["step"])
            elif pkt["type"] == "complete":
                completed_run = pkt["run"]

    assert len(steps) >= 7
    assert all("execution_mode" in s for s in steps)
    assert completed_run is not None
    assert completed_run["status"] == "completed"
    assert completed_run["agent_outputs"]["correlation_meta"]["propagation_links"] == 4
