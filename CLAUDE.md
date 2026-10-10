# Growfolio Wealth Studio

An AI-native rewrite of the legacy `empower-future-finances` portal: a personal finance platform covering net worth, investments, SIP planning, goal planning, loans, taxes and an AI copilot.

- Full brief and tech stack: `docs/prompt.txt`
- Target folder layout and module conventions: `docs/code structure.md`
- Legacy source (reference only, never copy blindly, never commit): `.raw-code/empower-future-finances-main/`

## Stack at a glance

- **Frontend:** React + TypeScript + Vite, TanStack Router, TanStack Query, Tailwind, shadcn/ui, Lucide. pnpm. Vitest + RTL.
- **Backend:** Python 3.12+, FastAPI, Pydantic, async SQLAlchemy, Alembic, PostgreSQL. uv. Pytest.
- **Async/infra:** Redis (cache + Celery broker), Celery + Beat, Docker Compose, OpenTelemetry, Prometheus/Grafana.
- **AI:** Agno agents behind a LiteLLM (or custom) gateway. Financial math stays in deterministic, tested Python services, never in the LLM.
- **Architecture:** modular monolith, versioned REST (`/api/v1`), OpenAPI contracts, OAuth2/OIDC, RBAC, per-user data isolation, audit trails.

This is **not** a Next.js app. There are no server components, server actions or `next/*` APIs.

---

## Skills: when to use which

Repo skills live in `.agents/skills/` (symlinked into `.claude/skills/`, pinned in `skills-lock.json`). Before starting any task, check this table and invoke every skill that applies via the Skill tool. Do this before exploring code or asking clarifying questions. Briefly announce which skill you're using and why.

| Situation | Skill(s) | Notes |
|---|---|---|
| Start of any task / unsure what applies | `using-superpowers` | Sets the "check skills first" discipline. See the overrides below. |
| Understanding the codebase or legacy app: architecture, "where is X", "what calls Y", tracing data flow, auditing `.raw-code` | `graphify` | See the graphify rules below. Use it before grepping across many files. |
| Any code change (backend, frontend, worker, infra, scripts) | `ponytail` (default level `lite`) | Keeps scope tight and avoids speculative abstractions. See the guardrails below. |
| Building or restyling UI: pages, layouts, dashboards, theming, landing/marketing screens | `frontend-design` | Gives a distinctive visual direction for a wealth/finance product. Use it before writing JSX/CSS for new screens. |
| Writing, reviewing or refactoring React code: components, hooks, TanStack Query data fetching, bundle splitting, re-render issues | `vercel-react-best-practices` | Apply the framework-agnostic rules (`async-*`, `bundle-*`, `client-*`, `rerender-*`, `rendering-*`, `js-*`). Skip `server-*` and any Next.js-specific advice (`next/dynamic` → use `React.lazy` + TanStack Router lazy routes). |
| A plan, architecture or feature design needs to be stress-tested before building | `grill-me` | **User-invoked only** (`/grill-me`, `disable-model-invocation`). Suggest it to the user before big designs like a module, an AI agent, a schema or a migration phase. Don't call it yourself. |
| The user wants a capability no installed skill covers, or asks "is there a skill for…" | `find-skills` | Search and propose a skill. Ask before installing. After installing, add it to this table. |

### Typical combinations

- **New frontend feature** (e.g. `features/sip-planner`): `frontend-design` for look and UX, then `vercel-react-best-practices` while writing components/hooks, with `ponytail` for scope.
- **New backend module** (e.g. `modules/loan_planner`): `graphify` on the legacy logic in `.raw-code`, then implement with `ponytail`, following the module layout in `docs/code structure.md`.
- **Porting a legacy feature:** `graphify` (query/path/explain the legacy feature), then the backend/frontend combos above.
- **Code review of React changes:** `vercel-react-best-practices` + `ponytail` (review mode flags over-engineering).
- **Big design decision:** draft it, then suggest `/grill-me` to the user before implementing.

### Overrides and guardrails (this file takes precedence over skills)

**using-superpowers**
- It references `superpowers:brainstorming` and `superpowers:systematic-debugging`, which are **not installed** in this repo. Don't fail on them. Use whatever equivalent is available in the session (e.g. a brainstorm or debugging skill from user-level plugins). If there's none, brainstorm or debug inline in a structured way.
- Don't follow the "1% chance → MUST invoke" rule literally. Invoke a skill when it plausibly changes the output. Skip it for trivial questions, one-line edits or pure lookups.

**ponytail**
- "Minimal" means no speculative features, layers or dependencies. It never means skipping project requirements. These are always in scope:
  - authN/authZ checks and RBAC
  - per-user data isolation
  - Pydantic validation
  - error handling
  - audit logging
  - tests for financial calculations and API endpoints
  - Alembic migrations for schema changes
- Follow the mandated module/feature folder structure even when a flatter layout would be shorter.
- Before adding any technology not listed in `docs/prompt.txt`, justify it to the user first. ponytail's "prefer stdlib/native" bias applies here too.

**graphify**
- Graph output goes to `graphify-out/` at the repo root. Don't commit it unless the user asks; add it to `.gitignore`.
- If `graphify-out/graph.json` exists, answer codebase questions with `graphify query "<question>"` first. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for single concepts. These return a scoped subgraph that is much smaller than grep output.
- If `graphify-out/wiki/index.md` exists, use it for broad navigation. Read `graphify-out/GRAPH_REPORT.md` only for wide architecture reviews.
- If there's no graph yet and the task needs broad understanding (e.g. the initial legacy audit), build one: `/graphify .raw-code/empower-future-finances-main`. After significant code changes, refresh it with `graphify update .` (AST-only, no API cost).
- This is a Windows machine. Use the Bash tool (Git Bash) for graphify's shell snippets.

**frontend-design**
- Keep the house stack: Tailwind + shadcn/ui + Lucide. Express the aesthetic through tokens, typography, layout and composition, not new UI libraries.
- Put light and dark theme tokens in `themes/theme-light/variables.css` and `themes/theme-dark/variables.css`, per `docs/code structure.md`.
- Finance UI must stay legible and trustworthy: tabular numerals for money, clear gain/loss semantics that don't rely on color alone, and WCAG AA contrast.

---

## Project rules

- **Legacy code:** the folder is `.raw-code/` (the docs say `.rawcode`; same thing). Reference only. It must be in `.gitignore` and never tracked.
- **Financial calculations** (SIP, XIRR, EMI, tax, net worth) live in pure, unit-tested Python domain services. AI agents call them as tools and must not compute numbers themselves.
- **AI outputs** are structured (Pydantic schemas), explainable and guardrailed. Agents never access data outside the requesting user's scope.
- **Backend modules** follow `api/ application/ domain/ infrastructure/ schemas/ tests/`. **Frontend features** follow `components/ pages/ hooks/ services/ types.ts`.
- **Workflow:** audit → plan → implement module by module, with tests for each module. Don't stop at scaffolding.
