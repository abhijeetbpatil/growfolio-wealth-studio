# Plan: making Growfolio AI-native (Phases 9–14)

## Context

Phases 0–8 shipped the platform on the new stack. Today AI is a **side feature**. There are two read-only agents, both behind `app/ai/gateway.py`:

- **Insights:** rule signals, rewritten by AI and grounding-checked.
- **Copilot:** a chat with read-only tools.

The brief (`docs/prompt.txt` §3) asks for AI-native: agents, tool calling, structured outputs and explainable recommendations "wherever they add genuine business value", with all financial math kept in tested Python.

**Goal:** AI becomes the primary way users get things done:
- understand their numbers;
- enter data;
- act on problems;
- explore decisions.

Admins get AI help with content, support, cost and quality.

**Your answers:**
- all four user pillars:
  - a copilot that acts, writing only after the user confirms;
  - document intelligence;
  - proactive nudges;
  - a what-if planner;
- all four admin items: content drafting, a help bot, budgets and controls, feedback and evals;
- new technology only when justified, and approved per phase.

## Principles (apply to every phase)

1. **The model proposes, Python decides.**
   - Every number comes from domain services: `modules/*/domain`, the calculators registry and the tax engine.
   - Every AI output is a Pydantic schema, grounding-checked with `guardrails.grounded_set` and `guardrails.ungrounded`.
2. **The AI never writes without a click.**
   - Agents can only create *proposals*. Execution goes through the existing application services (e.g. `wealth/application/goals.py:create_goal`) in the user's own request, with an audit entry.
   - **Money movement (wallet, checkout) and deletes are never AI actions.**
3. **Scoping stays structural.** Tools are per-request closures over `CurrentUser`, and no tool takes a user ID. Reuse the `tools_for` pattern in `app/ai/agents/copilot.py:76`.
4. **One gateway.**
   - Every call goes through `gateway.run`, which records usage, cost and audit.
   - Each new feature adds a value to `Purpose` (`gateway.py:27`), which drives model routing, budgets and reporting.
5. **It degrades to rules.** With AI off or the budget spent, every surface still works on rules or shows a clear "AI is off" state, as Insights does now.
6. **Compliance.**
   - Outputs are informational. No security or product recommendations (SEBI).
   - Consent and purge for documents, plus purpose limitation, under India's DPDP Act 2023.
   - The existing `DISCLAIMER` appears on every AI surface.

---

## Phase 9: AI platform foundations

Everything later depends on this, so it comes first.

**Budgets and controls**
- New `ai_tenant_settings` table:
  - `monthly_budget_usd`;
  - `per_user_daily_calls`;
  - `features` (JSON, one on/off flag per purpose).
- A super-admin global kill switch in the same table, on the platform row.
- `gateway.run` gains a pre-check:
  - month-to-date spend comes from `ai_usage`, cached in Redis for 60 s;
  - it raises the new `AIBudgetExhausted` error (`429`, `ai_budget_exhausted`);
  - callers fall back to rules.
- New permission `ai.manage`:
  - a tenant admin manages their own tenant;
  - a super admin also controls the global switch.
- The admin page `/admin/ai-usage` gains a budget meter and feature toggles.

**Model fallback**
- `model_for` passes LiteLLM `fallbacks` (for example `gpt-4o` → `gpt-4o-mini`), configured by `AI_FALLBACK_MODEL`.
- No new library is needed.

**Purposes**
- Extend `Purpose` with `explain`, `scenario`, `document`, `digest`, `help` and `content`.
- Each gets a model setting, using the cheap model by default.

**Feedback**
- New `ai_feedback` table: target type and ID, rating, a reason enum, an optional scrubbed comment, and a `shared` consent flag.
- New endpoint `POST /ai/feedback`.
- Admins see aggregate rates per purpose. They see the answer text only when the user ticked "share this answer".

**Prompt versions**
- A `PROMPT_VERSION` constant per agent, recorded on `ai_usage` and `ai_messages`, so feedback and evals tie to a prompt.

**Live progress (SSE)**
- `POST /ai/copilot/stream` uses FastAPI `StreamingResponse` and emits `tool_started` events (for example "Looking at your goals…") and then the final answer.
- **Answer text is still sent only after grounding**, keeping the decision recorded in `ai-agents.md`.
- The frontend reads it with `fetch` + `ReadableStream`, because `EventSource` can't send POST or the auth header.

**Eval harness** (`backend/evals/`)
- Cases are YAML files with:
  - a fixture user;
  - a question;
  - the expected tools;
  - text that must not appear;
  - whether grounding must pass;
  - whether a refusal is expected (advice requests, injected instructions in goal names).
- **Offline mode:** mocked responses (the existing `mock_response` pattern) run inside pytest.
- **Live mode:** a nightly CI job with an API key secret. It's never run on PRs, to control cost.
- It reports tool-selection accuracy, grounding pass rate and refusal accuracy.

---

## Phase 10: a copilot that acts, plus "Explain this"

### Action proposals

**Data**
- New `ai_action_proposals` table:
  - `user_id`, `conversation_id`;
  - `kind`, `payload` (JSON), `preview` (a before/after diff);
  - `status`: `proposed`, `confirmed`, `rejected`, `expired` or `failed`;
  - `expires_at` (15 minutes), `executed_at`, `result_ref`.

**Action kinds in v1**

| Kind | Validated by | Executed through |
|---|---|---|
| `goal.create` / `goal.update` | `wealth/schemas/goals.py` | `wealth/application/goals.py` |
| `holding.create` / `holding.update` | `wealth/schemas/portfolio.py` | `wealth/application/portfolio.py` |
| `networth_item.create` / `update` | `wealth/schemas/networth.py` | `wealth/application/networth.py` |
| `insurance_policy.create` | `wealth/schemas/insurance.py` | `wealth/application/insurance.py` |
| `tax_plan.save` | `tax_planner` schemas | `tax_planner/application/service.py:save_plan` |
| `saved_plan.create` | `calculators` schemas | `calculators/application/service.py` |
| `profile.update` | `profile` schemas | `profile` application service |

**Tools**
- Tools such as `propose_goal(...)` validate against the module's existing Create or Update schema and store a proposal.
- They return a proposal ID and summary to the model. **There is no execute tool.**

**API**
- `POST /ai/actions/{id}/confirm`:
  - locks the row, re-validates it, and runs the service inside the user's transaction;
  - writes the audit event `ai.action.confirmed` with `source=copilot`;
  - is idempotent: confirming twice returns the first result.
- `POST /ai/actions/{id}/reject`.
- Ownership failures return 404. Expired proposals return 409.

**UI**
- The chat shows an action card with the diff and Confirm or Dismiss buttons.
- A confirmed card links to the record it created or changed.

### "Explain this"

**API**
- `POST /ai/explain {subject, ref | inputs}`. Subjects:
  - a calculator result;
  - a tax comparison;
  - portfolio XIRR and allocation;
  - a goal projection;
  - a net-worth change.
- **The server recomputes the result** and never trusts numbers sent by the client.
- The output is `ExplainDraft {summary, steps[], drivers[], caveats[]}`, grounding-checked.
- It is cached in Redis by a hash of subject, inputs and result for 7 days, so repeat views are free.

**UI**
- An "Explain" button on every result panel opens a side sheet.
- Rules fallback: show the formula and inputs without prose.

### Context and command bar

**Contextual asking**
- An "Ask about this" button on goals, holdings, the tax plan and others sends `{context: {kind, id}}`.
- The server loads that record with its ownership check and gives it to the agent as context.

**Command bar**
- `Ctrl/⌘+K` opens a global "Ask or do anything" bar that routes to the copilot with the current page as context.

**Specialist split (only if evals say so)**
- With actions added, the copilot will have about 20 tools.
- If Phase 9 evals show tool-selection accuracy below target, convert the copilot to an **Agno Team**: a coordinator plus Wealth, Tax and Planning specialists, each with a narrower toolset.
- Agno is already installed.

---

## Phase 11: proactive agent, inbox and weekly digest

**New module `modules/notifications`** (`api/ application/ domain/ infrastructure/ schemas/`)

**Triggers**
- Pure, tested functions in `domain/triggers.py`, reusing `dashboard/domain/signals.py`. Each returns `(key, severity, facts)`.

| Trigger | Fires when |
|---|---|
| Goal off track | The projected shortfall crosses a threshold |
| Advance-tax due | 7 days before 15 Jun, 15 Sep, 15 Dec and 15 Mar |
| 80C headroom | From February, while 80C headroom remains |
| Insurance gap | Cover is below the suggested amount |
| Emergency fund | Below 3 months of expenses |
| Allocation drift | Allocation has drifted from the user's risk profile |
| Missing snapshot | No net-worth snapshot this month |
| Policy renewal | A policy renews soon, where the date is known |

**Data**
- `notifications`: `user_id`, `kind`, `severity`, `title`, `body`, `link`, `dedupe_key` (unique per user and period), `read_at`.
- `notification_preferences`: a flag per category, plus a digest on/off flag.

**Jobs**
- A daily Beat job evaluates active users in chunks, using the same pattern as `refresh_stale_insights`.
- Notification text comes from **rule templates**, so the daily job costs no AI.

**Weekly digest**
- One cheap-model call per user per week (purpose `digest`, budget-checked) turns the week's triggers into a short, prioritised note.
- It is grounding-checked, falls back to rules, and is emailed through the existing `send_email` task. It's opt-in.

**UI**
- A bell with an unread count in the app header and an inbox page.
- Each item offers:
  - **Open** (deep link);
  - **Ask Growfolio** (copilot with this notification as context);
  - **Fix it**, which asks the copilot for an action proposal, such as raising a goal's SIP or saving an updated tax plan.

---

## Phase 12: help bot and admin content drafting

**Help search**
- Postgres full-text search: generated `tsvector` columns plus GIN indexes on `blog_posts` and `faqs`, added in a migration.
- `content/application/search.py` returns the top 5 published results for the tenant.

**Help bot** (purpose `help`)
- Lives on `/help`. It's a cheap-model agent whose only tool is `search_help`, and it can't see personal data.
- The answer must cite results it retrieved. With no hits it says so and links to the FAQs.
- The copilot also gets the `search_help` tool for product questions.

**Unanswered questions to FAQs**
- Questions the bot couldn't answer are stored scrubbed in `help_queries` (tenant, text, `answered`).
- In the admin FAQ page, "Suggest FAQs" clusters recent unanswered questions into draft FAQ entries for review.

**Content drafting** (purpose `content`, permission `content.manage`)
- In the post editor, "Draft with AI" takes a brief, an audience and key points.
- It returns `PostDraft {title, excerpt, body_markdown, tags[], claims_to_verify[]}`.
- The output fills the editor and is **never published automatically**.
- Every number or factual claim is listed under "Verify before publishing".
- Rules: no product recommendations, and the disclaimer is added.
- Audit event: `ai.content.drafted`.

---

## Phase 13: scenario and what-if planner

**New module `modules/scenarios`**
- `domain/projection.py` is a **pure, tested** year-by-year engine, reusing the existing calculator formulas. It models:
  - income growth;
  - expenses and inflation;
  - SIP with an annual step-up;
  - returns by asset class from the risk profile;
  - lump sums and goals;
  - retirement and drawdown.
- It outputs a yearly series plus a summary: corpus at retirement, how long money lasts, and goal hit or miss.

**Flow**
- This is an orchestrated workflow, not free-form chat:
  1. **Parser agent** (purpose `scenario`): the user's text becomes `ScenarioSpec`, a Pydantic model of changes relative to the user's current figures, such as `retire_age=50` or `sip_step_up_pct=10`. Ambiguous or missing values come back as questions, not guesses.
  2. **Python** runs the baseline and up to 3 variants.
  3. **Explainer agent** compares them in `ScenarioNarrative {headline, differences[], tradeoffs[], assumptions[]}`. It's grounding-checked.
- The spec is shown as editable chips, so users can adjust any assumption without retyping.

**Data and API**
- `scenarios` table: `user_id`, `name`, `spec`, `result_snapshot`, `created_at`.
- CRUD endpoints. "Save as goal" creates a goal through an action proposal.

**UI**
- A `/planner/what-if` page with a prompt box, the spec chips, an overlay chart (Recharts) and a comparison table with tabular numerals.
- The copilot gets a `run_scenario` tool.

**Framing**
- Results are projections under the stated assumptions, not advice. Assumptions are always visible.

---

## Phase 14: document intelligence

This is the biggest phase, with the most privacy risk and the only new libraries.

**Documents in v1**

| Document | Fills in | Extraction |
|---|---|---|
| Form 16 / salary slip | Tax plan inputs and profile income | pypdf text, PII-scrubbed, then the LLM returns a structured `Form16Draft` |
| CAMS/KFintech CAS | Portfolio holdings | **Deterministic** with `casparser` (no LLM), or the LLM if the spike rejects it |

Bank statements are deferred: they carry the most PII and have no clear target module yet.

**Flow**
1. Upload with consent: "this document is processed to fill your data; the file is deleted after extraction".
   - Checks: magic bytes, PDF/PNG/JPEG only, 10 MB and 20 pages at most.
   - A PDF password is held in memory only and never stored.
2. `documents` table: `user_id`, `kind`, `status` (`uploaded`, `processing`, `review`, `applied`, `discarded`, `failed`), a nullable `content` bytea, `draft` (JSON) and `expires_at`.
   - Bytes live in Postgres only until extraction, so no new storage service is needed.
3. A Celery task extracts the data.
   - Text-layer PDFs: text is extracted locally and scrubbed before any model call.
   - Scanned pages and images go to a vision model only with an explicit extra consent.
4. **Deterministic cross-checks** flag mismatches for review:
   - Form 16: gross salary equals the sum of its components; TDS against the tax engine's figure.
   - CAS: units × NAV ≈ value.
5. **Review UI:** editable fields, each with a confidence badge and the source snippet (page and line).
6. "Apply" creates **Phase 10 action proposals**, so there's one confirm, execute and audit path. The file bytes are purged.
7. A Beat cleanup job purges unprocessed bytes after 24 hours. Audit events: `document.uploaded`, `document.applied`, `document.discarded`.

**New technology** (each needs your approval when the phase starts)

| Library | Why | Alternative considered |
|---|---|---|
| `pypdf` (BSD, pure Python) | PDF text extraction and decryption of password-protected statements, done locally so raw PII isn't sent to the model | Sending the whole PDF to OpenAI: it sends all the PII |
| `casparser` (MIT) | Accurate, deterministic CAS parsing (folios, transactions, NAV), with no LLM cost or hallucination | LLM extraction from pypdf text, kept as the fallback if a 1-day spike finds it unmaintained or wrong |

Skipped:
- **S3 / MinIO:** bytes are transient and kept in Postgres.
- **pgvector:** full-text search is enough for a help corpus of hundreds of documents. Revisit beyond about 10,000.
- **python-magic:** a manual signature check is enough.
- **WebSockets:** SSE is enough.
- **Agno memory:** the profile already holds preferences, and free-text memory adds injection and PII risk. The copilot proposes profile updates instead.

---

## Cross-cutting changes per phase

- **Migrations:** one Alembic revision per phase:
  - `ai_platform`;
  - `ai_actions`;
  - `notifications`;
  - `help_search`;
  - `scenarios`;
  - `documents`.
- **RBAC** (`app/platform/rbac.py`): add `ai.manage` and `ai.feedback.read`. Content drafting reuses `content.manage`.
- **Audit:** every proposal confirmation, document action, budget or feature toggle, and content draft.
- **Contract:** regenerate `contracts/openapi.json` and `pnpm gen:api` in each phase.
- **Docs:**
  - extend `docs/ai-agents.md` with actions, explain, scenarios, documents, digest, help bot, budgets and evals;
  - update `architecture.md`, `environment.md` (new `AI_*_MODEL` and `AI_FALLBACK_MODEL` variables) and `api.md`.
- **Frontend features:**
  - new: `features/notifications`, `features/scenarios`, `features/documents`;
  - extended: `features/ai-copilot` (action cards, streaming, command bar) and `features/admin-console` (budgets, feedback, drafting).
- **Grafana:** add a panel for AI latency and cost by purpose. The data is already in `ai_usage` and OTel httpx spans.

## Verification (each phase)

- **pytest:**
  - domain unit tests for triggers, the projection engine, cross-checks and budget maths;
  - integration tests with mocked LiteLLM covering:
    - auth and 404 ownership;
    - an expired or double confirm;
    - budget exhaustion falling back to rules;
    - AI off;
    - grounding drops;
    - injection in user-typed names;
    - "no money-moving tool exists", asserted the same way as the current tool-scope test.
- **Evals:** the offline suite in CI and the live suite nightly. Gates:
  - grounding pass rate ≥ 98%;
  - tool selection ≥ 90%;
  - advice refusals at 100%.
- **vitest:** action card states, inbox, spec chips and the review form.
- **Browser:**
  - with AI off: every surface degrades cleanly;
  - with a key: ask → propose → confirm → the record appears and the audit row is written; upload a sample Form 16 → review → apply; run a what-if.
- **Docker:** the stack stays healthy, and the new purposes appear on the admin AI usage page and in Grafana.

## Suggested next step

This is a large design: six phases, two new libraries, and AI that writes data. Per `CLAUDE.md`, run **`/grill-me`** on it, especially Phase 10's action model and Phase 14's data handling, before Phase 9 starts.