# Architecture

Growfolio Wealth Studio is a personal finance platform: net worth, investments, goals, SIP and loan planning, income tax, a research marketplace with a wallet, and an AI copilot. It replaces the legacy `empower-future-finances` portal. See [legacy-audit.md](legacy-audit.md) for what was wrong with the old system and [migration-plan.md](migration-plan.md) for the decisions and phases.

Related docs:

- [api.md](api.md) covers conventions and the endpoint index.
- [ai-agents.md](ai-agents.md) covers the AI layer.
- [commerce.md](commerce.md) covers the marketplace and wallet.
- [environment.md](environment.md), [local-development.md](local-development.md), [database-migrations.md](database-migrations.md) and [deployment.md](deployment.md) cover running it.

## System overview

```
                     ┌────────────────────────────── docker compose ──────────────────────────────┐
 Browser ──https──▶  │  gws-frontend (nginx, SPA) ──/api──▶ gws-api (FastAPI, uvicorn)              │
 (React SPA)         │                                       │                                     │
                     │                    PostgreSQL ◀───────┤ async SQLAlchemy                    │
                     │                    (source of truth)  │                                     │
                     │                                       ├──▶ Redis: rate limits, Celery broker│
                     │                                       │                                     │
                     │   gws-worker (Celery) ◀── queue ──────┘   gws-beat (Celery schedules)       │
                     │        │                                                                    │
                     │        └──▶ LLM provider via LiteLLM (also called by gws-api for Copilot)    │
                     │                                                                             │
                     │   gws-prometheus ──scrapes /metrics──▶ gws-api     (profile: observability) │
                     │   gws-grafana ──queries──▶ gws-prometheus                                   │
                     │   traces ──OTLP/HTTP──▶ any collector, if OTEL_EXPORTER_OTLP_ENDPOINT is set│
                     └─────────────────────────────────────────────────────────────────────────────┘
```

- **One backend image** runs four ways: `gws-migrate` (one-shot Alembic + seed), `gws-api`, `gws-worker` and `gws-beat`. They share code, so a worker task calls the same application services as an endpoint.
- **The SPA is same-origin with the API.** nginx serves the built app and proxies `/api`. This keeps the refresh cookie `SameSite=Strict` and leaves no CORS surface in production.
- **Postgres is the only source of truth.** Redis holds nothing that can't be lost: rate-limit counters and the Celery queue. Insights are cached in Postgres, not Redis, so they survive restarts.

## Backend

A modular monolith in `backend/app`:

| Path | What lives there |
|---|---|
| `core/` | Process-wide plumbing: settings (`config.py`), async engine and `Base` (`db.py`), JSON logging, Redis client, password and JWT helpers (`security.py`), OpenTelemetry (`telemetry.py`). |
| `shared/` | The error envelope (`errors.py`), request-id and security-header middleware, PATCH helper, shared Pydantic types (`HttpsUrl`, …). |
| `platform/` | Cross-cutting features every module uses: `identity` (users, OAuth 2.0 tokens, password reset, admin user management), `tenancy`, `audit`, `rbac.py`, `rate_limit.py`, and `deps.py` (the `Authenticated` and `require(permission)` dependencies). |
| `modules/<name>/` | Business modules: `calculators`, `wealth` (net worth, portfolio, goals, insurance), `tax_planner`, `dashboard`, `profile`, `marketplace`, `wallet`, `content`. Each one has `api/ application/ domain/ infrastructure/ schemas/`. |
| `ai/` | LiteLLM `gateway`, Agno `agents` (insights, copilot), `guardrails`, `facts` (the user snapshot agents get to see), and usage metering. |
| `worker/` | `celery_app.py` (config and beat schedule) and `tasks.py`. |
| `models.py` | Imports every ORM model so Alembic and the app see one metadata, and lists the routers mounted under `/api/v1`. |

Rules the layout enforces:

- **Layering inside a module.** `api` validates input and calls `application`. `application` holds use cases and transactions. `domain` is pure Python with no I/O: the financial maths, which is unit-tested exhaustively. `infrastructure` holds ORM models and queries.
- **Modules talk through `application` services**, never through another module's ORM models. For example, checkout calls the wallet service to debit; it doesn't insert ledger rows itself.
- **Financial maths is deterministic Python.** SIP, EMI, XIRR, CAGR, tax slabs, rebates and cess all live in `domain/` modules. AI agents call them as tools and are never asked to do arithmetic.

### Request lifecycle

1. `RequestContextMiddleware` assigns a request ID (it accepts a well-formed inbound `X-Request-ID`), adds security headers, and writes one structured access-log line. Probes and `/metrics` are not logged.
2. The OpenTelemetry ASGI middleware opens a server span and records `http_server_request_duration_seconds`, labelled by route template.
3. The `Authenticated` dependency verifies the access-token JWT and loads the user. `require(Permission.X)` gates admin endpoints.
4. The route's Pydantic schema validates the body. Failures return the uniform 422 envelope.
5. The application service runs in one transaction. User-owned queries always filter on `user_id`; tenant content is scoped through `scoped_tenant`. Money-moving and admin actions write an `audit_logs` row in the same transaction.
6. Errors raised as `AppError` subclasses map to `{"error": {code, message, details, request_id}}`. Unhandled exceptions are logged with a stack trace and return a generic 500 with the request ID.

### Security model

The full model is in [migration-plan.md](migration-plan.md#security-model-fixes-s1s8-from-the-audit). In brief:

- **Authentication** is an OAuth 2.0 password grant. The access token is a 15-minute JWT held in memory. The refresh token is opaque, hashed at rest, rotated on every use, and revoked as a family if one is reused. It's sent as an `httpOnly` cookie scoped to `/api/v1/auth`. Passwords use Argon2id.
- **Authorisation:**
  - Roles are `user`, `tenant_admin` and `super_admin`. Each maps to a static permission set in `platform/rbac.py`.
  - Tenant admins are pinned to their own tenant. Super admins can target any tenant, or all of them.
  - No one can move money in their own wallet: separation of duties, enforced in the wallet service.
- **Isolation:** a cross-user ID returns 404, never 403, so record existence doesn't leak. Integration tests cover every module.
- **Abuse limits** are Redis fixed-window counters on login, forgot-password, coupon attempts, Copilot messages and insight refreshes.
- **Audit:** `audit_logs` is append-only, and admins can read it at `/admin/audit`.

### Data model

Postgres 17. All tables use UUID primary keys. Amounts are `NUMERIC(18,2)`, mapped to `Decimal`. Timestamps are `timestamptz`, and constraint names follow one naming convention, so Alembic diffs are stable.

| Area | Main tables |
|---|---|
| Platform | `tenants`, `users`, `refresh_tokens`, `password_reset_tokens`, `audit_logs` |
| Profile and planning | `user_profiles`, `saved_plans`, `net_worth_items`, `net_worth_snapshots`, `holdings`, `goals`, `insurance_policies`, `tax_plans` |
| AI | `ai_insights`, `ai_conversations`, `ai_messages`, `ai_usage` |
| Commerce | `recommendation_types`, `recommendations`, `cart_items`, `coupons`, `coupon_redemptions`, `orders`, `order_items`, `wallets`, `wallet_entries` |
| Content | `blog_posts`, `faqs` (both per tenant) |

The wallet is an append-only ledger. The balance is the sum of entries, and every write locks the wallet row and carries an idempotency key. Details are in [commerce.md](commerce.md).

### Background jobs

Celery runs with Redis as the broker. It uses late acks and a prefetch of 1, so a crashed worker's task is redelivered rather than lost.

| Task | Trigger |
|---|---|
| `send_email` | Password reset and similar. Queued by the API. |
| `refresh_insights` | Queued when a user asks for fresh insights. |
| `refresh_stale_insights` | Beat, Sundays 22:00 UTC (Monday 03:30 IST). Queues `refresh_insights` for users whose insights are stale. |

## Frontend

React 19, TypeScript, Vite, TanStack Router and Query, Tailwind and shadcn/ui, all in `frontend/src`:

| Path | What lives there |
|---|---|
| `app/` | The root `App`, query client, and router instance. |
| `routes/` | `AppRoutes.tsx` (the route tree, loaders and guards) and `route-utils.ts` (`requireAuth`, `requirePermission`, `requireAnyPermission`). |
| `layouts/` | `UserLayout` and `AdminLayout` (sidebar plus top bar, built from the `nav.ts` model), `PublicLayout` (auth pages), and `DocumentLayout` (privacy and terms). |
| `features/<name>/` | `components/ pages/ hooks/ services/ types.ts` per feature: `auth`, `dashboard`, `calculators`, `wealth`, `tax-planner`, `ai`, `marketplace`, `wallet`, `content`, `legal`, `profile`, `admin-users`, `admin-tenants` and `admin-console`. |
| `components/ui`, `components/shared` | shadcn/ui primitives and app-wide pieces (`Logo`, `Pager`, form fields, …). |
| `lib/api/` | `openapi-fetch` client, with types generated from `contracts/openapi.json`. Handles the silent token refresh. |
| `themes/theme-{light,dark}/variables.css` | Design tokens. Components only use tokens. |

Conventions:

- **Data:**
  - Each feature exposes `queryOptions` factories from `hooks/`.
  - Route loaders prefetch with them, and pages read with `useSuspenseQuery`, so there are no request waterfalls.
  - Mutations invalidate by key prefix.
- **Forms** use react-hook-form with zod schemas that mirror the server's limits. Server 422 details are mapped back onto fields with `applyServerErrors`.
- **Code splitting:**
  - Every page is a lazy route.
  - Heavy, rarely used libraries load on demand: Recharts for charts, `react-markdown` for blog posts and the editor preview.
- **Permissions in the UI are convenience only.** Routes check `can(me, permission)` to avoid showing dead ends, but the API enforces everything.
- **Finance UI:**
  - Money uses tabular numerals (the `num` class).
  - Gains and losses carry a sign and a label, not just a colour.
  - Colour pairs meet WCAG AA.

## Content and admin console

- **Blog:**
  - Posts are Markdown, written by admins with a live preview. Readers see them at `/blog`.
  - They're rendered with `react-markdown` with raw HTML switched off, and the default URL filter strips `javascript:` links.
  - Cover images must be `https://` URLs. The API validates this and the CSP allows only https images.
- **FAQs** are grouped by section on the Help page.
- **Legal pages:** privacy and terms are static pages, readable without signing in. Their text is marked as a draft pending legal review.
- **Admin console** (`/admin`): an overview of the areas the admin can manage, plus users, tenants, catalogue, coupons, wallets, sales, blog, FAQs, the audit log and AI usage. Each entry is shown only to roles that hold its permission.

## Observability

| Signal | How |
|---|---|
| Logs | JSON lines on stdout: `ts`, `level`, `logger`, `msg`, `request_id`, plus `trace_id` when tracing is on. Request handling logs IDs, not emails or names; keep it that way. (The seed script logs the email of each account it creates.) |
| Metrics | OpenTelemetry SDK with the Prometheus exporter, exposed at `GET /metrics` on the API. It covers request rate, latency histograms and in-flight requests (labelled by route template, so IDs don't explode cardinality), DB pool usage, and Python runtime metrics. |
| Traces | OpenTelemetry auto-instrumentation for FastAPI, SQLAlchemy, Redis, httpx (LLM calls) and Celery, with producer-to-worker context propagation. Spans are exported over OTLP/HTTP only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. |
| Dashboards | `infra/observability`: Prometheus scrape config, plus Grafana with a provisioned datasource and the **Growfolio API** dashboard (traffic, error ratio, p95 by route, busiest routes, in-flight requests and DB pool). |

AI cost and usage are business data, not telemetry. They're stored in `ai_usage` and `ai_events` and shown on `/admin/ai` (AI operations).

## Technology additions

The mandated stack is in [prompt.txt](prompt.txt). Each addition and its justification:

- Phases 0–6: see the table in [migration-plan.md](migration-plan.md#technologies-beyond-the-mandated-stack).
- Phases 7–8:

| Addition | Why |
|---|---|
| `react-markdown` | Renders blog posts safely without `dangerouslySetInnerHTML`. Raw HTML is ignored and links are filtered. It's lazy-loaded, so only blog readers pay for it. |
| `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http` | The OpenTelemetry API the brief asks for, plus an exporter that works with any OTLP collector (Tempo, Jaeger, Honeycomb, Grafana Cloud, …) without code changes. |
| `opentelemetry-exporter-prometheus` (brings `prometheus-client`) | Exposes OTel metrics in Prometheus format, so one instrumentation API feeds the Prometheus and Grafana pair the brief names. |
| `opentelemetry-instrumentation-{fastapi,sqlalchemy,redis,celery,httpx}` | Automatic spans and metrics for each library, instead of hand-written timing code. |
| `prom/prometheus`, `grafana/grafana` (Docker, `observability` profile) | Metrics storage and dashboards, as named in the brief. They're optional, so a plain `docker compose up` stays lean. |
| `nginxinc/nginx-unprivileged` | Same nginx as before, but it runs as a non-root user. |

Considered and skipped:

- **A bundled tracing backend** (Tempo or Jaeger): traces go to whatever OTLP endpoint the deployment already has.
- **An OTel collector container:** the API exports directly, and Prometheus scrapes directly.
