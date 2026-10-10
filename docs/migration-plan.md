# Migration Plan: Empower Future Finances → Growfolio Wealth Studio

Inputs: [legacy-audit.md](legacy-audit.md), [prompt.txt](prompt.txt), [code structure.md](code%20structure.md).

## Decisions (2026-10-10)

| Topic | Decision |
|---|---|
| Scope | **Full parity** with every legacy module, rebuilt securely. Duplicate legacy modules are merged (2 tax planners → 1, 2 budget builders → 1, and so on). |
| Identity | **Custom user store + OAuth 2.0**, with FastAPI as the authorization server. Token verification sits behind one interface so an external OIDC IdP can replace it later with config only. |
| LLM | **OpenAI** as the default, routed through LiteLLM. The model is set per agent via env vars. |
| Data | Greenfield. No ETL. Seed data covers roles, the default tenant, goal templates, FY tax rules and a demo user. |

## Target architecture

```
                 ┌──────────────────────────── Docker Compose ───────────────────────────┐
 Browser ──────▶ │ frontend (Vite build, nginx) ──/api──▶ api (FastAPI, uvicorn)          │
 (React SPA)     │                                         │  ├─ platform: auth, RBAC,     │
                 │                                         │  │  tenancy, audit, rate limit│
                 │                                         │  ├─ modules/* (domain)        │
                 │                                         │  └─ ai/ (Agno agents, gateway)│
                 │                                         ▼                               │
                 │   PostgreSQL ◀── SQLAlchemy async ── api / worker ──▶ Redis ◀── Celery  │
                 │   (source of truth)                     (cache, rate limit, broker)     │
                 │                                    worker (Celery) + beat (schedules)   │
                 │   api /metrics ◀─── Prometheus ─▶ Grafana (optional `observability`)    │
                 └────────────────────────────────────────────────────────────────────────┘
```

- **Modular monolith.** Each `backend/app/modules/<name>` owns its `api/`, `application/`, `domain/`, `infrastructure/` and `schemas/` layers. Modules talk to each other only through `application` services, never through another module's ORM models. Tests live in `backend/tests/{unit,integration}/<module>`, not per module, so one pytest config covers everything.
- **Versioned REST** under `/api/v1`. OpenAPI is the contract. The frontend's typed client is generated from it (`contracts/openapi.json`).
- **Deterministic finance.** Every formula lives in pure, unit-tested Python (`modules/calculators/domain`, `modules/tax_planner/domain`, …). AI agents call these as **tools** and never do arithmetic themselves.
- **AI layer** (`app/ai`):
  - `gateway`: a LiteLLM wrapper. It handles model routing, timeouts, retries, and records token usage and cost to `ai_usage`.
  - `agents`: an Insights agent with structured output, and a Copilot agent that does tool calling over the user's own data and the calculators.
  - `guardrails`: PII minimisation, prompt-injection-safe tool scoping, a "not investment advice" disclaimer, and output schema validation.
  - Every agent call is authorised as the requesting user. Tools receive the user context from the server, never from the model.
- **Worker:** Celery shares the backend package (`app/worker`) and Docker image, so tasks reuse the same services. This is a deliberate change from the separate top-level `worker/` in the structure doc, which would need path hacks to import shared code. Jobs: weekly insight refresh, coupon/recommendation expiry, password-reset emails, net-worth snapshots.

### Security model (fixes S1–S8 from the audit)

- **AuthN:** OAuth 2.0 password grant (`POST /api/v1/auth/token`, `grant_type=password|refresh_token`).
  - Access token: a 15-minute JWT, kept in memory on the client.
  - Refresh token: opaque, stored as a SHA-256 hash, rotated on every use with reuse detection that revokes the whole token family. It's sent as an `httpOnly; Secure; SameSite=Strict` cookie scoped to `/api/v1/auth`.
  - Passwords are hashed with Argon2id. Login is rate-limited per IP+email in Redis. Password reset uses a single-use hashed token.
- **AuthZ (RBAC):** roles are `user`, `tenant_admin` and `super_admin`. Each role maps to a static permission set in code (`platform/rbac.py`). Every endpoint declares its permission, and the frontend only hides UI as a convenience.
- **Data isolation:**
  - User-owned rows are always queried with `user_id = current_user.id` in repositories. Cross-user access returns 404, and integration tests cover this.
  - Tenant content is scoped by `tenant_id`. Tenant admins are confined to their own tenant; super admins can reach all of them.
- **Money:**
  - All amounts use `NUMERIC(18,2)`, with `Decimal` in Python.
  - The wallet is an **append-only ledger**: balance = sum of entries. Entries are written in a single transaction with `SELECT … FOR UPDATE` on the wallet row, and carry idempotency keys.
  - Checkout runs only on the server. It reprices from the DB, validates the coupon, debits the wallet and grants access atomically.
- **Audit:** an `audit_logs` row records every security-relevant or money-moving action: auth events, role changes, admin CRUD, wallet, purchases and AI calls. Each row is tagged with `request_id`.
- **Hygiene:** Pydantic validation on every input, uniform error envelope, structured JSON logs without PII, CORS allow-list, security headers, and secrets only via env.

## Technologies beyond the mandated stack

| Addition | Why it is needed |
|---|---|
| `pwdlib[argon2]` | Password hashing for the custom user store (Argon2id, OWASP-recommended). |
| `PyJWT` | Signing and verifying OAuth 2.0 access tokens. |
| `openapi-typescript` + `openapi-fetch` | A typed frontend client generated from the OpenAPI contract, so request/response types can't drift. |
| `recharts` | Charts. It's what shadcn/ui's chart component is built on, and the legacy app already used it. |
| `react-hook-form` + `zod` | Forms. This is shadcn/ui's form pattern, with client-side validation mirroring the server. |
| Mailpit (dev only, Docker) | Lets you see password-reset emails locally. Production uses any SMTP. |
| `radix-ui`, `sonner`, `clsx`, `tailwind-merge`, `class-variance-authority` | Runtime dependencies of the shadcn/ui components themselves (primitives, toasts, `cn()` class merging, variants). Not separate choices. |
| `@fontsource-variable/bricolage-grotesque`, `@fontsource-variable/public-sans` | Self-hosted fonts, so there are no third-party font requests (better for privacy and CSP) and they work offline in dev. |
| nginx (frontend image only) | Serves the built SPA and proxies `/api` to the API, keeping the app same-origin so the `SameSite=Strict` refresh cookie works. |

Phases 7 and 8 added `react-markdown`, the OpenTelemetry SDK, exporters and instrumentations, and Prometheus and Grafana. They're justified in [architecture.md](architecture.md#technology-additions).

## Phased roadmap

Each phase ends with passing `pytest` + `vitest`, lint/type checks clean, and the feature working end to end in the browser.

**Status (2026-10-10):** all nine phases are complete.

| Phase | Deliverable | Legacy coverage |
|---|---|---|
| **0. Foundation** | Repo layout, git hygiene (`.raw-code` ignored and verified), docker-compose (Postgres, Redis, Mailpit), FastAPI core (settings, JSON logging, error envelope, request IDs, async DB, Alembic), CI workflow | — |
| **1. Identity & platform** | Users, tenants, OAuth 2.0 tokens + refresh rotation, password reset, RBAC, audit log, profile API; frontend shell (TanStack Router/Query, theme, auth pages, protected/admin routes, profile) | Auth, profile, roles, admin_users |
| **2. Calculators** | Calculator engine (~30 tools, one registry, `POST /calculators/{type}`), saved plans, tools catalogue UI with a shared form/result/chart kit | All `financial-tools/*`, saved plans |
| **3. Wealth planner** | Net worth (itemised assets/liabilities + snapshots), investments portfolio, goals + templates, FIRE, budget, emergency fund, insurance needs + policy tracker, loan/debt planner | All `wealth-planner/*` |
| **4. Tax planner** | FY-versioned rule tables (2025-26, 2026-27), old vs. new regime, deductions, 87A rebate, cess, advance tax schedule, saving recommendations | Both tax planners, HRA, capital gains, tax saving |
| **5. Dashboard & AI** | Dashboard aggregation, LiteLLM gateway, Insights agent (structured, cached, Celery refresh), Copilot chat with tools, usage/cost tracking, guardrails | Dashboard, AI insights |
| **6. Commerce** | Tenants admin, recommendation types/recommendations, cart, coupons, wallet ledger, server-side checkout, purchase history, admin wallet + sales dashboard | Marketplace, wallet, wallet-admin, coupons |
| **7. Content & admin** | Blogs, FAQs, public blog pages, users and role management, control panel | Blog, FAQ, control panel |
| **8. Operability** | OpenTelemetry traces/metrics, Prometheus + Grafana dashboards, production Dockerfiles, deployment guide, final docs | — |

## Documentation deliverables

`docs/architecture.md`, `docs/environment.md`, `docs/database-migrations.md`, `docs/api.md`, `docs/ai-agents.md`, `docs/commerce.md`, `docs/local-development.md`, `docs/deployment.md`. Each one is written in the phase that introduces its subject. All of them now exist.
