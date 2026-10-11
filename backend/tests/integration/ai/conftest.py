import json
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
from agno.models.litellm import LiteLLM
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.ai.infrastructure import gateway

Mock = Callable[[Any], None]


@pytest.fixture
def queued(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    from app.worker import tasks

    mock = MagicMock()
    monkeypatch.setattr(tasks.refresh_insights, "delay", mock)
    return mock


@pytest.fixture
def ai_on(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Turns AI on and sets what the 'model' replies: a dict (JSON), or a LiteLLM mock error string."""
    monkeypatch.setattr(get_settings(), "openai_api_key", SecretStr("sk-test"))
    reply: dict[str, Any] = {}

    def model_for(_: str) -> LiteLLM:
        r = reply["value"]
        return LiteLLM(
            id="openai/gpt-4o-mini",
            api_key="sk-test",
            request_params={"mock_response": r if isinstance(r, str) else json.dumps(r)},
        )

    monkeypatch.setattr(gateway, "model_for", model_for)
    return lambda value: reply.update(value=value)
