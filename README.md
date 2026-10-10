# Growfolio Wealth Studio

A personal finance platform covering net worth, investments, goals, insurance, tax planning, 33 calculators, a marketplace with a wallet, content, and an AI copilot. It rewrites the legacy Empower Future Finances portal as a secure, AI-native modular monolith.

- **Frontend:** React, TypeScript, Vite, TanStack Router and Query, Tailwind, shadcn/ui
- **Backend:** FastAPI, Pydantic, async SQLAlchemy, Alembic, PostgreSQL, Redis, Celery
- **AI:** Agno agents through LiteLLM. Every number comes from tested Python, never from the model.
- **Operations:** Docker, OpenTelemetry, Prometheus, Grafana

## Quick start

```bash
cp .env.example .env
```

```bash
docker compose --profile app up --build -d
```

Open http://localhost:8081. Add `--profile observability` for Prometheus (http://localhost:9090) and Grafana (http://localhost:3000). For hot-reload development, see [local development](docs/local-development.md).

## Documentation

| Doc | What's in it |
|---|---|
| [Architecture](docs/architecture.md) | Components, modules, security model, data model, technology choices |
| [Local development](docs/local-development.md) | Setup, everyday commands, tests, troubleshooting |
| [Environment](docs/environment.md) | Every configuration variable |
| [API](docs/api.md) | Auth, errors, conventions, endpoint index |
| [Database migrations](docs/database-migrations.md) | Alembic workflow and zero-downtime rules |
| [Deployment](docs/deployment.md) | Release order, scaling, observability, backups, security checklist |
| [AI agents](docs/ai-agents.md) | Insights and copilot agents, tools, guardrails, cost tracking |
| [Commerce](docs/commerce.md) | Marketplace, coupons, wallet ledger, checkout |
| [Migration plan](docs/migration-plan.md) and [legacy audit](docs/legacy-audit.md) | How the rewrite was scoped and phased |
