# Local development

There are two ways to run Growfolio on your machine:

- **Hybrid (day-to-day):** Postgres, Redis and Mailpit run in Docker. The API, worker and Vite run on your machine, so you get hot reload and a debugger.
- **Full stack in Docker:** the same images as production, behind nginx. Use it to check a release, the CSP or the observability stack.

## Prerequisites

| Tool | Version | Used for |
|---|---|---|
| Docker with Compose v2 | recent | Postgres, Redis, Mailpit, and the full stack |
| [uv](https://docs.astral.sh/uv/) | 0.9+ | The backend (Python 3.12+; uv installs it if you don't have it). The images use 3.13. |
| Node.js | 22+ | The frontend |
| pnpm | 12+ | The frontend. Run `corepack enable` once to get the version pinned in `package.json`. |

## First run

1. Create your environment file at the repo root:

   ```bash
   cp .env.example .env
   ```

   Change `JWT_SECRET`, and the seed passwords if you like. [environment.md](environment.md) explains every variable.
2. Start the infrastructure:

   ```bash
   docker compose up -d
   ```

   Without a profile this starts only `gws-postgres` (5432), `gws-redis` (6379) and `gws-mailpit` (SMTP 1025, UI 8025). The Postgres container also creates the `growfolio_test` database on its first start.
3. Install the backend, migrate and seed (from `backend/`):

   ```bash
   uv sync
   ```

   ```bash
   uv run alembic upgrade head
   ```

   ```bash
   uv run python -m app.seed
   ```

   The seed creates the default tenant, a sample catalogue, blog post and FAQs, and the admin and demo users when their `SEED_*` variables are set. It's idempotent.
4. Install the frontend (from `frontend/`):

   ```bash
   pnpm install
   ```

## Everyday commands

Run each in its own terminal.

| What | Where | Command |
|---|---|---|
| API with reload, on port 8000 | `backend/` | `uv run uvicorn app.main:app --reload --port 8000` |
| Celery worker (emails, insight refreshes, scheduled jobs) | `backend/` | `uv run celery -A app.worker.celery_app worker --loglevel=INFO --pool=solo` |
| Celery beat (only needed to test scheduled jobs) | `backend/` | `uv run celery -A app.worker.celery_app beat --loglevel=INFO` |
| Web app at http://localhost:5173 | `frontend/` | `pnpm dev` |

- `--pool=solo` is for Windows, where Celery's default prefork pool doesn't work. Leave it out on macOS and Linux.
- Vite proxies `/api` to `http://localhost:8000`. If your API runs elsewhere, set `API_PROXY_TARGET` first, for example `API_PROXY_TARGET=http://localhost:8001 pnpm dev`.
- Emails, such as password resets, land in Mailpit at http://localhost:8025.
- API docs are at http://localhost:8000/docs, and metrics at http://localhost:8000/metrics.
- AI features stay switched off until you set `OPENAI_API_KEY`. Everything else works without it.

## Tests and checks

These are the same commands CI runs.

**Backend** (from `backend/`; needs the compose Postgres and Redis):

```bash
uv run pytest -q
```

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy app
```

```bash
uv run alembic check
```

pytest migrates `growfolio_test` itself and flushes Redis database 15 between tests, so your dev data is never touched.

**Frontend** (from `frontend/`):

```bash
pnpm test
```

```bash
pnpm typecheck && pnpm lint && pnpm format:check
```

**API contract:** after changing a route or schema, regenerate the OpenAPI document and the client types. CI fails if they're stale. See [api.md](api.md#changing-the-api).

**Schema changes:** see [database-migrations.md](database-migrations.md).

## Full stack in Docker

```bash
docker compose --profile app up --build -d
```

| Service | URL | Notes |
|---|---|---|
| Web app (nginx) | http://localhost:8081 | Same-origin `/api`, CSP and security headers as in production |
| API | http://localhost:8002 | `/docs`, `/metrics` and direct calls |
| Mailpit | http://localhost:8025 | |

- `gws-migrate` runs the migrations and seed first. The API, worker and beat wait for it.
- If the hybrid API is also running, both share the same database and Redis. That's fine, but stop the local worker so jobs don't run twice.
- The images run as non-root users with read-only code, so you can't edit files inside them. Rebuild with `--build` after changing code.

### Observability

Add the `observability` profile to get Prometheus and Grafana:

```bash
docker compose --profile app --profile observability up --build -d
```

- **Prometheus** at http://localhost:9090. **Status → Targets** should show `growfolio-api` as up.
- **Grafana** at http://localhost:3000. It opens with the **Growfolio → Growfolio API** dashboard: request rate, error ratio, p95 latency by route, in-flight requests and the DB pool. It signs in with `GRAFANA_ADMIN_USER` and `GRAFANA_ADMIN_PASSWORD`, which default to `admin` / `admin` and should be changed anywhere but your own machine.
- Prometheus scrapes only the containerised API. To graph the hybrid API, point a scrape job at `host.docker.internal:8000` in `infra/observability/prometheus/prometheus.yml`.
- Traces are exported only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. See [deployment.md](deployment.md#traces). Every log line carries a `trace_id` either way.

The host ports are configurable through `GWS_WEB_PORT`, `GWS_API_PORT`, `GWS_PROMETHEUS_PORT` and `GWS_GRAFANA_PORT`.

## Resetting

| To | Run |
|---|---|
| Stop everything, keep data | `docker compose --profile app --profile observability down` |
| Wipe all data (database, Prometheus, Grafana) | `docker compose --profile app --profile observability down -v`, then repeat the first-run steps |
| Downgrade one migration | `uv run alembic downgrade -1` (from `backend/`) |

## Troubleshooting

| Symptom | Fix |
|---|---|
| A port is already in use | Another project holds it. Change the host port in `.env` (`GWS_*_PORT`) or run uvicorn and Vite on another port, and set `API_PROXY_TARGET` to match. |
| Sign-in works but you're signed out on reload | On plain http, `COOKIE_SECURE` must be `false` so the browser keeps the refresh cookie. |
| `curl localhost:...` hangs on Windows | Use `127.0.0.1`. `localhost` can resolve to IPv6 first. |
| Vite shows "new dependencies optimized" and reloads, or a blank page after `pnpm install` | That's Vite prebundling. Wait for the reload, or restart `pnpm dev` with `--force`. |
| `alembic check` reports changes you didn't make | Your local database is behind. Run `uv run alembic upgrade head` first. |
| The API returns 503 for AI | `OPENAI_API_KEY` isn't set. That's expected. |
| No emails arrive | Check that the worker is running and look in Mailpit. Emails are sent by Celery, not by the API. |
