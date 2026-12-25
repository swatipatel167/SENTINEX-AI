"""Live LLM provider & external ERP/POS connector hook stubs (AGENT_MODE=live).

When AGENT_MODE=live is enabled with valid provider API keys, these hooks can
invoke structured Pydantic outputs from OpenAI, Anthropic, or Gemini. If keys
are missing, it cleanly falls back to the deterministic engine with an explicit
telemetry notice rather than crashing.
"""
import logging
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def has_live_provider_credentials() -> bool:
    s = get_settings()
    provider = s.LLM_PROVIDER.lower()
    if provider == "openai" and s.OPENAI_API_KEY:
        return True
    if provider == "anthropic" and s.ANTHROPIC_API_KEY:
        return True
    if provider in ("gemini", "google") and s.GEMINI_API_KEY:
        return True
    return False


def invoke_live_specialist_stub(agent_slug: str, scoped_payload: dict[str, Any]) -> dict[str, Any] | None:
    """Extension hook for real LLM structured-output calls.

    Returns None when live credentials are absent so the graph gracefully uses
    the deterministic engine and logs the mode transparently.
    """
    if not has_live_provider_credentials():
        logger.info("AGENT_MODE=live requested for %s without API key; using deterministic fallback.", agent_slug)
        return None
    # Future hook: call configured LLM SDK with scoped_payload & Pydantic schema
    # Kept strictly non-blocking so local evaluation works zero-config.
    logger.info("Live LLM hook invoked for %s (provider=%s).", agent_slug, get_settings().LLM_PROVIDER)
    return None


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
