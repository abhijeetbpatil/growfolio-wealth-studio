from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# ponytail: one business timezone for day-based reports.
# Make it a tenant setting if a non-Indian tenant appears.
REPORT_TZ = "Asia/Kolkata"


class Settings(BaseSettings):
    # Blank values in .env (e.g. `OPENAI_API_KEY=`) mean "not set", not an empty string.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True)

    environment: Literal["local", "test", "staging", "production"] = "local"
    app_name: str = "Growfolio Wealth Studio"
    log_level: str = "INFO"
    # Traces go to this OTLP/HTTP collector when set (e.g. http://otel-collector:4318). Metrics are always on.
    otel_exporter_otlp_endpoint: str | None = None

    database_url: str = "postgresql+asyncpg://growfolio:growfolio@localhost:5432/growfolio"
    redis_url: str = "redis://localhost:6379/0"

    # OAuth 2.0 / tokens
    jwt_secret: SecretStr = SecretStr("change-me-in-env-at-least-32-bytes-long!!")
    jwt_issuer: str = "growfolio"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    password_reset_ttl_minutes: int = 30
    cookie_secure: bool = True

    # Login throttling: attempts per window per (ip, email)
    login_max_attempts: int = 10
    login_window_seconds: int = 900

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    frontend_url: str = "http://localhost:5173"
    default_tenant_slug: str = "growfolio"

    # Email (Mailpit locally)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "no-reply@growfolio.local"

    # AI gateway (LiteLLM model strings)
    openai_api_key: SecretStr | None = None
    ai_insights_model: str = "openai/gpt-4o-mini"
    ai_copilot_model: str = "openai/gpt-4o"
    ai_request_timeout_seconds: int = 60

    # Seed (python -m app.seed). Accounts are only created when both email and password are set.
    seed_admin_email: str | None = None
    seed_admin_password: SecretStr | None = None
    seed_demo_email: str | None = None
    seed_demo_password: SecretStr | None = None
    # The demo story (`python -m app.seed_demo`): a super admin and a member with a full household's data.
    demo_admin_email: str | None = None
    demo_admin_password: SecretStr | None = None
    demo_member_email: str | None = None
    demo_member_password: SecretStr | None = None

    @model_validator(mode="after")
    def _guard_production(self) -> "Settings":
        if self.environment in ("staging", "production"):
            secret = self.jwt_secret.get_secret_value()
            if secret.startswith("change-me") or len(secret) < 32:
                raise ValueError("JWT_SECRET must be set to a random value of at least 32 characters")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true outside local development")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
