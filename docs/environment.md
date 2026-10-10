# Environment variables

The backend reads its settings from the environment, then `.env` at the repo root, then `backend/.env` (see `backend/app/core/config.py`). Names are case-insensitive. A blank value (`OPENAI_API_KEY=`) means "not set". Start from [`.env.example`](../.env.example):

```bash
cp .env.example .env
```

In Docker Compose, every backend container loads `.env`, and compose then overrides the hostnames to point at the compose services (`DATABASE_URL`, `REDIS_URL`, `SMTP_HOST`, `FRONTEND_URL`).

**Never commit `.env`.** It's gitignored. In production, inject the values from your platform's secret store.

## Backend

### Core

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `ENVIRONMENT` | `local` | `production` | One of `local`, `test`, `staging`, `production`. `staging` and `production` refuse to start with a weak `JWT_SECRET` or `COOKIE_SECURE=false`. `production` also hides `/docs` and `/openapi.json`. |
| `APP_NAME` | `Growfolio Wealth Studio` | optional | The OpenAPI title. |
| `LOG_LEVEL` | `INFO` | `INFO` | The root log level. Logs are JSON on stdout. |
| `DATABASE_URL` | `postgresql+asyncpg://growfolio:growfolio@localhost:5432/growfolio` | **required** | The async SQLAlchemy URL. It must use the `postgresql+asyncpg` driver. |
| `REDIS_URL` | `redis://localhost:6379/0` | **required** | Rate-limit counters and the Celery broker and result backend. |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | `[]` or your web origin | A JSON list. Only needed when the SPA is served from a different origin than the API; with the bundled nginx it's same-origin. |
| `FRONTEND_URL` | `http://localhost:5173` | **required** | The base URL used in emails, such as the password-reset link. |
| `DEFAULT_TENANT_SLUG` | `growfolio` | optional | The tenant that self-registered users join and that the seed creates. |

### Authentication

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `JWT_SECRET` | a placeholder | **required**, 32+ random chars | Signs access tokens. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Rotating it signs everyone out. |
| `JWT_ISSUER` | `growfolio` | optional | The `iss` claim. |
| `ACCESS_TOKEN_TTL_MINUTES` | `15` | `15` | Access-token lifetime. |
| `REFRESH_TOKEN_TTL_DAYS` | `30` | `30` | Refresh-token lifetime. Tokens rotate on every use. |
| `PASSWORD_RESET_TTL_MINUTES` | `30` | `30` | How long a reset link is valid. |
| `COOKIE_SECURE` | `true` | `true` (enforced) | Sets `Secure` on the refresh cookie. Set it to `false` only for plain-http local dev. |
| `LOGIN_MAX_ATTEMPTS` | `10` | `10` | Login attempts allowed per IP and email in each window. |
| `LOGIN_WINDOW_SECONDS` | `900` | `900` | The login throttle window. |

### Email

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `SMTP_HOST` | `localhost` | **required** | Mailpit locally. Your provider's SMTP relay in production. |
| `SMTP_PORT` | `1025` | your provider's port | |
| `SMTP_FROM` | `no-reply@growfolio.local` | **required** | The From address. Use a domain with SPF and DKIM set up. |

### AI

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `OPENAI_API_KEY` | unset | optional | When unset, the AI features show as unavailable and everything else works. |
| `AI_INSIGHTS_MODEL` | `openai/gpt-4o-mini` | optional | The LiteLLM model string for dashboard insights. |
| `AI_COPILOT_MODEL` | `openai/gpt-4o` | optional | The LiteLLM model string for Ask Growfolio. |
| `AI_REQUEST_TIMEOUT_SECONDS` | `60` | optional | The per-call timeout to the model provider. Keep it under nginx's `proxy_read_timeout` (90s). |

### Seed

`python -m app.seed` runs inside `gws-migrate`. It's idempotent: it only creates what's missing.

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | unset | set once, then rotate | Creates a `super_admin` when both are set. Change the password after first sign-in. |
| `SEED_DEMO_EMAIL`, `SEED_DEMO_PASSWORD` | unset | **leave unset** | Creates a regular user with a ₹5,000 starter wallet balance, for trying the marketplace. Local only. |

The seed also creates the default tenant, and a sample catalogue, blog post and FAQs if the tenant has none. In production, edit or delete those from the admin console.

### Telemetry

| Variable | Default | Production | Purpose |
|---|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | unset | recommended | The base URL of an OTLP/HTTP collector, for example `http://otel-collector:4318`. Traces are sent to `<endpoint>/v1/traces`. When unset, no traces are exported; metrics at `/metrics` work either way. |
| `OTEL_EXPORTER_OTLP_HEADERS` | unset | per vendor | Auth headers for a hosted backend, such as `Authorization=Basic%20...`. The OTel SDK reads it straight from the process environment. |
| `OTEL_TRACES_SAMPLER`, `OTEL_TRACES_SAMPLER_ARG` | always on | e.g. `parentbased_traceidratio` and `0.1` | Standard OTel sampling. 10% is a sensible start under real traffic. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | your proxy's IP or subnet | Read by uvicorn. It decides whose `X-Forwarded-For` to trust, which affects the client IP in audit logs and login throttling. Compose sets `*` because nginx is the only way in. |

Service names are fixed in code: `growfolio-api` and `growfolio-worker`.

## Docker Compose only

These are read by `docker-compose.yml` from your shell or `.env`. The app doesn't use them.

| Variable | Default | Purpose |
|---|---|---|
| `GWS_WEB_PORT` | `8081` | Host port for the web app (nginx). |
| `GWS_API_PORT` | `8002` | Host port for the API: `/docs`, `/metrics` and direct calls. |
| `GWS_PROMETHEUS_PORT` | `9090` | Host port for Prometheus (`observability` profile). |
| `GWS_GRAFANA_PORT` | `3000` | Host port for Grafana (`observability` profile). |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | `admin` / `admin` | The Grafana sign-in. Change them anywhere other than your own machine. |

## Frontend

The SPA has no build-time secrets or env vars. It always calls `/api` on its own origin.

| Variable | Default | Purpose |
|---|---|---|
| `API_PROXY_TARGET` | `http://localhost:8000` | The Vite dev server only: where `/api` is proxied. For example, `http://localhost:8001` when the API runs on 8001. |

## Tests

| Variable | Default | Purpose |
|---|---|---|
| `TEST_DATABASE_URL` | `postgresql+asyncpg://growfolio:growfolio@localhost:5432/growfolio_test` | The database pytest migrates and uses. The compose Postgres creates it on first start. |
| `TEST_REDIS_URL` | `redis://localhost:6379/15` | The Redis database pytest flushes between tests. |
