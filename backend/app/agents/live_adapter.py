"""Live OpenAI structured-output adapter (AGENT_MODE=live or per-agent live mode).

Invokes OpenAI Chat Completions with strict Pydantic JSON validation using only
the sanitized allow-listed scoped_payload. Returns (output_dict, None) on success
or (None, fallback_reason) on missing credentials, unsupported provider, or API
error so LangGraph transparently records `live_fallback` and stays resilient.
"""
from datetime import datetime, timezone
import json
import logging
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SpecialistLLMOutput(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    severity: Literal["HIGH", "MEDIUM", "LOW"]
    probability_pct: int = Field(ge=0, le=100)
    impact_amount_inr: float = Field(ge=0)
    impact_summary: str = Field(min_length=2, max_length=240)
    forecast_horizon: str = Field(min_length=2, max_length=80)
    contributing_signals: list[str] = Field(min_length=1, max_length=6)
    summary: str = Field(min_length=5, max_length=600)


class RecommendationLLMOutput(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    rationale: str = Field(default="", max_length=500)
    suggested_action: str = Field(min_length=2, max_length=600)
    owner_role: str = Field(default="Operations Lead", max_length=100)
    priority: Literal["HIGH", "MEDIUM", "LOW"]
    estimated_protected_inr: float = Field(ge=0)
    domain: str = Field(default="orchestrator", max_length=60)


class OrchestratorLLMOutput(BaseModel):
    executive_summary: str = Field(min_length=10, max_length=800)
    health_score: int = Field(ge=0, le=100)
    revenue_at_risk_lakhs: float = Field(ge=0)
    exposure_window_days: int = Field(ge=1, le=90)
    recommendations: list[RecommendationLLMOutput] = Field(default_factory=list, max_length=12)


SPECIALIST_META: dict[str, dict[str, str]] = {
    "supplier_agent": {
        "domain": "supplier",
        "department": "Procurement & Logistics",
        "role": "Supplier Risk Specialist evaluating vendor lead-time drift and OTD reliability.",
    },
    "inventory_agent": {
        "domain": "inventory",
        "department": "Inventory & Warehouse",
        "role": "Inventory Cover Specialist evaluating stock cover days, low-stock SKU concentration, and upstream supplier drift amplification.",
    },
    "sales_agent": {
        "domain": "sales",
        "department": "Sales & Revenue",
        "role": "Sales Velocity Specialist evaluating revenue vs baseline, unfulfilled orders, and upstream stock-out propagation.",
    },
    "finance_agent": {
        "domain": "finance",
        "department": "Finance & Treasury",
        "role": "Finance Liquidity Specialist evaluating overdue receivables, collection lag, cash gaps, and downstream billing drag from unfulfilled sales.",
    },
    "customer_agent": {
        "domain": "customer_signals",
        "department": "Customer Success",
        "role": "Customer Health Specialist evaluating CSAT, open tickets, churn risk, LTV exposure, and upstream delivery/fulfillment delays.",
    },
}


def has_live_provider_credentials() -> bool:
    s = get_settings()
    provider = s.LLM_PROVIDER.lower()
    if provider == "openai" and bool(s.OPENAI_API_KEY.strip()):
        return True
    if provider == "anthropic" and bool(s.ANTHROPIC_API_KEY.strip()):
        return True
    if provider in ("gemini", "google") and bool(s.GEMINI_API_KEY.strip()):
        return True
    return False


def _create_openai_client():
    from openai import OpenAI

    s = get_settings()
    return OpenAI(
        api_key=s.OPENAI_API_KEY.strip(),
        timeout=float(s.CONNECTOR_TIMEOUT_SECONDS),
    )


def _call_openai_structured(
    system_prompt: str,
    user_payload: dict[str, Any],
    schema_model: type[BaseModel],
) -> tuple[BaseModel | None, str | None]:
    s = get_settings()
    provider = s.LLM_PROVIDER.lower()
    if provider != "openai":
        return None, f"Provider '{provider}' live adapter not implemented; using deterministic fallback."
    if not s.OPENAI_API_KEY.strip():
        return None, "OPENAI_API_KEY not configured; using deterministic fallback."

    try:
        client = _create_openai_client()
        user_content = json.dumps(user_payload, ensure_ascii=False)
        schema_hint = json.dumps(schema_model.model_json_schema(), ensure_ascii=False)

        messages = [
            {
                "role": "system",
                "content": (
                    f"{system_prompt}\n"
                    "Respond ONLY with valid JSON matching this JSON Schema exactly (no markdown fences):\n"
                    f"{schema_hint}"
                ),
            },
            {"role": "user", "content": user_content},
        ]

        # Prefer native structured output parsing when supported by the installed SDK/model
        if hasattr(client, "beta") and hasattr(client.beta, "chat") and hasattr(client.beta.chat, "completions"):
            try:
                parsed_resp = client.beta.chat.completions.parse(
                    model=s.LLM_MODEL,
                    temperature=0.1,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    response_format=schema_model,
                )
                msg = parsed_resp.choices[0].message
                if getattr(msg, "parsed", None) is not None:
                    return msg.parsed, None
                if msg.content:
                    return schema_model.model_validate_json(msg.content), None
            except Exception as parse_exc:
                logger.info("Structured parse fallback to json_object mode: %s", parse_exc)

        resp = client.chat.completions.create(
            model=s.LLM_MODEL,
            temperature=0.1,
            messages=messages,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or ""
        return schema_model.model_validate_json(content), None
    except Exception as exc:
        logger.warning("OpenAI call failed for %s: %s", schema_model.__name__, exc)
        return None, f"OpenAI call failed ({type(exc).__name__}): {str(exc)[:180]}"


def invoke_live_specialist(
    agent_slug: str,
    scoped_payload: dict[str, Any],
    upstream_context: dict[str, Any] | None = None,
    baseline_metrics: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Invokes OpenAI for a single specialist risk agent and returns normalized finding."""
    meta = SPECIALIST_META.get(agent_slug)
    if not meta:
        return None, f"Unknown specialist agent '{agent_slug}'."

    domain = meta["domain"]
    domain_signals = (scoped_payload.get("signals") or {}).get(domain)
    if not domain_signals:
        return None, f"Domain '{domain}' omitted from scoped payload."

    system_prompt = (
        f"You are the SENTINEX AI {meta['role']} "
        "Analyze ONLY the provided sanitized operational metrics and upstream findings. "
        "Quantify financial impact in INR (not lakhs) and keep probability_pct grounded in the numbers. "
        "Explicitly mention upstream cross-functional propagation when upstream_findings are non-empty."
    )
    prompt_data: dict[str, Any] = {
        "domain": domain,
        "signals": domain_signals,
        "company_context": scoped_payload.get("company_context", {}),
        "upstream_findings": upstream_context or {},
    }
    if scoped_payload.get("custom_instruction"):
        prompt_data["custom_instruction"] = scoped_payload["custom_instruction"]

    parsed, err = _call_openai_structured(system_prompt, prompt_data, SpecialistLLMOutput)
    if parsed is None:
        return None, err

    data = parsed.model_dump()
    return (
        {
            "skipped": False,
            "agent": agent_slug,
            "domain": domain,
            "department": meta["department"],
            "title": data["title"],
            "severity": data["severity"],
            "probability_pct": data["probability_pct"],
            "impact_amount_inr": round(float(data["impact_amount_inr"]), 0),
            "impact_summary": data["impact_summary"],
            "forecast_horizon": data["forecast_horizon"],
            "metrics": dict(baseline_metrics or domain_signals),
            "contributing_signals": data["contributing_signals"],
            "summary": data["summary"],
            "execution_mode": "live",
            "model": get_settings().LLM_MODEL,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        None,
    )


def invoke_live_orchestrator(
    active_findings: list[dict[str, Any]],
    primary_chain: list[dict[str, Any]],
    baseline_synthesis: dict[str, Any],
    custom_instruction: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Invokes OpenAI to synthesize cross-functional risk correlation & prioritized actions."""
    system_prompt = (
        "You are the SENTINEX AI Chief Risk Orchestrator. "
        "Synthesize the active specialist agent findings and causal risk chain into an executive summary, "
        "calibrated Business Health Score (0-100), correlated revenue_at_risk_lakhs (avoid naive double-counting "
        "of overlapping cascading risks), exposure_window_days, and concrete prioritized recommendations. "
        "Use Indian Rupee units clearly."
    )
    prompt_data = {
        "active_findings": active_findings,
        "causal_chain": primary_chain,
        "deterministic_baseline": {
            "health_score": baseline_synthesis.get("health_score"),
            "revenue_at_risk_lakhs": baseline_synthesis.get("revenue_at_risk_lakhs"),
            "exposure_window_days": baseline_synthesis.get("exposure_window_days"),
        },
        "custom_instruction": custom_instruction or "",
    }
    parsed, err = _call_openai_structured(system_prompt, prompt_data, OrchestratorLLMOutput)
    if parsed is None:
        return None, err

    data = parsed.model_dump()
    return (
        {
            "executive_summary": data["executive_summary"],
            "health_score": data["health_score"],
            "revenue_at_risk_lakhs": round(float(data["revenue_at_risk_lakhs"]), 2),
            "exposure_window_days": int(data["exposure_window_days"]),
            "recommendations": data["recommendations"] or baseline_synthesis.get("recommendations", []),
            "model": get_settings().LLM_MODEL,
        },
        None,
    )


def invoke_live_specialist_stub(agent_slug: str, scoped_payload: dict[str, Any]) -> dict[str, Any] | None:
    """Backwards-compatible wrapper for callers referencing the original stub name."""
    result, _err = invoke_live_specialist(agent_slug, scoped_payload)
    return result


def fetch_external_connector_stub(connector_type: str, client_id: str) -> dict[str, Any]:
    """Optional webhook/ERP/POS connector stub."""
    s = get_settings()
    url = s.ERP_WEBHOOK_URL if connector_type == "erp" else s.POS_WEBHOOK_URL
    return {
        "connector": connector_type,
        "client_id": client_id,
        "configured": bool(url),
        "status": "ready" if url else "stub_not_configured",
    }
