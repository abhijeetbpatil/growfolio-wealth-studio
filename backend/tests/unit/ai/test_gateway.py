import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.ai.infrastructure import gateway


def test_only_the_stronger_model_falls_back_to_the_cheaper_one(monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "openai_api_key", SecretStr("sk-test"))

    smart = gateway.model_for("smart").request_params or {}
    fast = gateway.model_for("fast").request_params or {}

    assert smart["fallbacks"] == [s.ai_insights_model]
    assert "fallbacks" not in fast

    monkeypatch.setattr(s, "ai_copilot_model", s.ai_insights_model)
    assert "fallbacks" not in (gateway.model_for("smart").request_params or {})


def test_no_key_means_no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "openai_api_key", None)
    with pytest.raises(gateway.AIUnavailable):
        gateway.model_for("fast")
