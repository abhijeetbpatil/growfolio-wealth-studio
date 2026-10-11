"""The only way agents reach a model. Routes each feature's tier to its configured model through LiteLLM,
applies timeouts and retries, and records tokens and cost for every call, failed ones included. Access and
charging are the caller's job (application/metering.py)."""

import logging
import os
import time
import uuid
from decimal import Decimal
from typing import Any

# Use LiteLLM's bundled price list instead of fetching it from GitHub at import.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import litellm
from agno.agent import Agent
from agno.models.litellm import LiteLLM
from agno.run.agent import RunOutput
from agno.run.base import RunStatus
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.ai.domain.features import Feature, Tier
from app.modules.ai.infrastructure.models import AIUsage
from app.platform.deps import CurrentUser
from app.shared.errors import ServiceUnavailable

log = logging.getLogger(__name__)


class AIUnavailable(ServiceUnavailable):
    code = "ai_unavailable"


def enabled() -> bool:
    return get_settings().openai_api_key is not None


def model_for(tier: Tier) -> LiteLLM:
    s = get_settings()
    if s.openai_api_key is None:
        raise AIUnavailable("The AI assistant isn't set up on this server.")
    params: dict[str, Any] = {"timeout": s.ai_request_timeout_seconds, "num_retries": 2}
    model = s.ai_insights_model if tier == "fast" else s.ai_copilot_model
    if model != s.ai_insights_model:
        # When the stronger model is down or rate-limited, LiteLLM retries on the cheaper one. Only in
        # that direction, so the cost recorded at the primary model's price stays an upper bound.
        params["fallbacks"] = [s.ai_insights_model]
    return LiteLLM(
        id=model,
        api_key=s.openai_api_key.get_secret_value(),
        temperature=0.2,
        max_tokens=1500,
        request_params=params,
    )


def agent(feature: Feature, **kwargs: Any) -> Agent:
    # telemetry=False: Agno otherwise reports runs to its own servers.
    return Agent(model=model_for(feature.tier), telemetry=False, markdown=False, **kwargs)


def _cost(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    try:
        prompt, completion = litellm.cost_per_token(
            model=model, prompt_tokens=input_tokens, completion_tokens=output_tokens
        )
    except Exception:  # unknown model in the price list: record tokens, cost unknown
        return Decimal(0)
    return Decimal(str(prompt + completion)).quantize(Decimal("0.000001"))


async def run(
    session: AsyncSession, user: CurrentUser, feature: Feature, a: Agent, message: Any
) -> tuple[RunOutput, AIUsage]:
    """Runs an agent and records its usage in the caller's transaction. Raises AIUnavailable on failure
    so callers can fall back; the provider's error text never reaches the user."""
    model_id = a.model.id if a.model else "unknown"
    started = time.perf_counter()
    try:
        out = await a.arun(message)
    except Exception as e:  # Agno normally reports errors on the run, but don't trust that blindly
        log.warning("ai_run_raised", extra={"feature": feature.key, "error": type(e).__name__})
        out = None
    latency = int((time.perf_counter() - started) * 1000)
    m = out.metrics if out else None
    tokens_in, tokens_out = (m.input_tokens, m.output_tokens) if m else (0, 0)
    ok = out is not None and out.status == RunStatus.completed
    usage = AIUsage(
        id=uuid.uuid4(),
        user_id=user.id,
        tenant_id=user.tenant_id,
        feature=feature.key,
        purpose=feature.capability,
        prompt_version=feature.prompt_version,
        model=model_id,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_usd=_cost(model_id, tokens_in, tokens_out),
        latency_ms=latency,
        ok=ok,
        error_code=None if ok else "run_failed" if out else "exception",
        charge_inr=Decimal(0),
    )
    session.add(usage)
    if not ok or out is None:
        log.warning("ai_run_failed", extra={"feature": feature.key, "model": model_id})
        await session.commit()  # a failed call still costs tokens; keep its usage row
        raise AIUnavailable("The AI assistant couldn't answer just now. Try again in a minute.")
    return out, usage
