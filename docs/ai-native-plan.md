# Plan: the AI-Native Experience Standard for Growfolio

## Context

The earlier AI-native plan (Phases 9–14) was organised by feature: actions, documents, nudges and scenarios. The new standard asks a different question: **for each of the 38 pages, where does AI help, and how do we prove it?** It also says no page gets AI just to fill a quota, and every page has to keep working when AI is off.

This plan does three things:

1. **Re-bases the Phase 9–14 work on that standard.** Phases 9–14 stay, re-scoped and re-ordered around reusable capabilities.
2. **Adds what the old plan lacked:**
   - the coverage matrix;
   - per-feature measurement (adoption, task outcome, quality, cost, latency);
   - a release gate.
3. **Rejects AI on pages where it adds risk without value.**

## Decisions (agreed 2026-10-11)

These come from the review of this plan, and they override anything below that disagrees.

### Who can use AI

There are four tiers:

| Tier | Sees AI features | Uses them |
|---|---|---|
| Guest (signed out) | A showcase on the landing page: how answers are made and paid for, with the features shown locked | No |
| Registered user, ₹0 wallet | Every AI entry point, locked, with "Add money to use AI" | No |
| Registered user with balance | Everything | Yes, **paid per use** |
| Admin (tenant admin, super admin) | Everything | Yes, not charged |

- **The paid tier is not a role.** It comes from the `ai.use` permission plus a balance check at the moment of use. A user moves between tiers whenever their wallet balance changes.
- **Pricing:** each feature has a flat price in ₹, shown before the click and charged only when the answer succeeds. The charge is an `ai_usage` wallet entry. Failed or blocked calls are free.
- **Admins are exempt through a permission, not by role name.** The `ai.unmetered` permission skips the charge.
- **Platform limits bind everyone, admins included:** the kill switch, the monthly budget cap (USD) and the per-user daily limit.
- **Provider:** OpenAI only, with a hard monthly cap of $20 while the audience is demos.

### Feature permissions

- **Permission keys stay in code.** `Permission` in `app/platform/rbac.py` holds each key with a label and a group.
- **The role-to-key mapping lives in the database** (`roles` and `role_permissions`):
  - it is global, not per tenant;
  - only the super admin can edit it, on **Admin → Roles & permissions**;
  - every change is audited.
- **Built-in roles:** `user`, `tenant_admin` and `super_admin` can't be deleted. `super_admin` always holds every key and can't be edited.
- **Custom roles:** a super admin can create them, e.g. "Content editor". A custom role is pinned to its user's tenant, like a tenant admin.
- **Platform keys:** `tenants.manage`, `roles.manage` and `ai.manage` belong to the super admin and can't be given to any other role.
- **Assigning roles:** an admin can only give a role whose keys they hold themselves, so nobody can escalate through role assignment.

### Part 1 scope (built)

1. **AI module move:** `app/ai/` becomes `app/modules/ai/` (`api/ application/ domain/ infrastructure/ schemas/`), and `features/ai-copilot` becomes `features/ai`.
2. **Feature permissions:** the database-backed roles, custom roles and the admin page described above.
3. **AI access and metering:**
   - the feature registry, prices, the kill switch, the budget and the daily limit;
   - `GET /ai/access` for locked states;
   - wallet charging;
   - `feature`, `prompt_version` and the charge recorded on `ai_usage`;
   - an `ai_events` table for exposure, invocation, blocks, outcomes and feedback.
4. **Admin AI features:**
   - blog drafting (C7);
   - pick write-ups (C7), with a compliance lint;
   - audit search (C9);
   - sales questions (C9 + C1).

   FAQ suggestions wait for the help bot. The overview summary follows the sales questions.
5. **AI operations page:** replaces AI usage, showing adoption, outcomes, quality, cost, revenue, latency and the controls.
6. **Locked and guest states:**
   - the copilot and insights are gated and priced;
   - automatic AI insights run only for unmetered users;
   - metered users refresh insights by clicking;
   - the landing page has an AI showcase.

**Status (2026-10-11):** all six items are built and tested (backend pytest, frontend vitest), and documented in `docs/ai-agents.md` and `docs/api.md`. Two notes:

- **Showcase, changed from the decision above:** it describes the real pipeline (ask, look up your figures with the tested calculators, a plain answer with unverified figures flagged) and how payment works, with the features shown locked. It has **no example output and no prices**: a sample answer would be fabricated, and both could drift from what the product actually says and charges.
- **Not yet checked live:** AI is off in development (no OpenAI key), so the model paths are covered by tests with mocked responses only. The staff assistants and the AI operations page haven't been walked in a browser with an admin account.

### What existed before Part 1

- **Gateway:** `app/modules/ai/infrastructure/gateway.py` (formerly `app/ai/gateway.py`) takes only two purposes, `Purpose = Literal["insights", "copilot"]`.
- **Usage records:** `ai_usage` records purpose, model, tokens, cost, latency, `ok` and `error_code`, but has no feature or outcome.
- **Dashboard:** the Insights panel shows rule signals, rewritten by AI and grounding-checked.
- **Copilot:** `/copilot` is read-only. Its tools are overview, net worth, portfolio, goals, insurance and the tax plan.
- **Admin:** `/admin/ai-usage` shows cost and calls.
- Every other page is deterministic.

---

## 1. Reusable capabilities

Pages use these shared capabilities. No page gets its own agent.

| ID | Capability | What the model does | What Python does | Writes? |
|---|---|---|---|---|
| **C1** | **Explain this** | Narrates a result as `{summary, steps, drivers, caveats}` | Recomputes the result server-side from the stored record or the inputs, and supplies the drivers (deltas, formula terms) | No |
| **C2** | **Ask in context** | Answers a question about the page's record, through the copilot, with `context: {kind, id}` | Loads the record with its ownership check, and runs read-only tools | No |
| **C3** | **What-if** | Parses a sentence into a validated `ScenarioSpec`, then compares the variants | The projection engine and the calculators run the baseline and the variants | No (saving goes through C6) |
| **C4** | **Extract** | Fills a structured draft from a document's text | Cross-checks the draft. A review form with confidence levels and the source line comes first. | Only through C6 |
| **C5** | **Proactive** | Writes an optional weekly digest from facts the triggers already found | Pure trigger functions detect and dedupe events, and rule templates write the notification text | No |
| **C6** | **Confirmed action** | Proposes a create or update as a stored proposal with a diff | Re-validates against the module schema, then runs the existing service on the user's click, with an audit row (`source=ai`) | Yes, after a click |
| **C7** | **Draft for admins** | Drafts a post, an FAQ or a pick write-up, and lists the claims to verify | Runs a compliance lint (advice language, missing risk text) and saves as draft only | Draft only, never published |
| **C8** | **Help answer** | Answers from retrieved help content and cites it | Postgres full-text search over the tenant's published posts and FAQs | No |
| **C9** | **Admin query** | Turns a question into a validated filter, such as an audit filter or a sales date range and grouping | The existing report or list service runs the query. The model never writes SQL. | No |

**Shared rules**

Every capability follows these:

- It goes through `gateway.run` with a `purpose` (the capability) and a `feature` (the page surface).
- Its output is a Pydantic schema, grounding-checked.
- It carries a prompt version and the disclaimer.
- It refuses advice requests ("should I buy X") and treats user-typed names as data.

**Rules by capability**

- **Confirmation:**
  - C6 and C7 always need a human click.
  - C4 always needs a review.
  - C1, C2, C3, C5, C8 and C9 are read-only, so they need no confirmation.
- **AI-off fallback:** every surface hides its AI entry point or shows "AI is off". The deterministic page beneath is unchanged:
  - **C1:** shows the formula and inputs.
  - **C3:** keeps manual sliders.
  - **C4:** the user enters data by hand.
  - **C5:** sends the rule-template text.
  - **C8:** shows plain search results.
  - **C9:** shows the manual filters.

---

## 2. AI Experience Coverage Matrix (draft)

This becomes **`docs/ai-experience-coverage.md`**, the acceptance artefact. The full document has one entry per page with all seven fields:

1. goal;
2. workflow and pain point;
3. capabilities and their value;
4. data, tools and permissions;
5. confirmation;
6. fallback;
7. metric and eval cases.

Below is a compact draft. **"None"** is a deliberate decision, with the reason given.

### User pages

| Page | Goal / pain point | AI capabilities and value | Context and permission | Confirmation | Success metric | Eval cases (examples) |
|---|---|---|---|---|---|---|
| `/dashboard` | See where I stand. Pain: the numbers don't say what to do next. | Insights, as now. **C1** "why did my net worth move". **C5** inbox entry. Command bar. | Overview facts, own data only | — | Share of insights opened that lead to an action on the linked page within 7 days | Net worth falls because a loan was added: the explanation names the loan, not "markets" |
| `/copilot` | Ask anything about my money. Pain: read-only, can't act. | **C2**, **C6** proposals, **C3** tool, streaming progress | All read tools, `propose_*` tools, `user` role | C6 cards | Task completion (proposal confirmed ÷ proposed); grounded-answer rate; thumbs-up rate | "Raise my education SIP to ₹20k" gives a goal-update proposal. "Which fund should I buy?" is refused. Injected text in a goal name is ignored. |
| `/profile` | Keep my details right. Pain: a long form. | **None on the page.** It benefits indirectly: C4 (Form 16) and C6 propose profile updates elsewhere. | — | — | — | — |
| `/calculators` | Find the right calculator among 33. Pain: discovery. | **C2-route**: "What can I work out?" maps a question to a calculator, with inputs prefilled from the user's own data | Calculator registry, read-only profile | — | Routing accuracy; time to first result | "Can I afford a ₹80L flat?" → rent-vs-buy or EMI. Ambiguous question → it asks, not guesses. |
| `/calculators/$key` | Understand a result. Pain: results are numbers without meaning. | **C1** explain; **C3** "what if the rate is 9%"; **C6** save as a plan or goal | Registry recompute | C6 | Explain opened ÷ results shown; rated helpful; save-after-explain rate | The explanation cites only the computed figures. A changed client-side number is ignored, because the server recomputes. |
| `/plans` | Revisit saved plans. Pain: low. | **C2** "compare these two plans" (low priority) | The saved plan's own rows | — | Usage rate. Drop it if below a threshold after 60 days. | Compare two SIP plans: the differences match the stored results |
| `/net-worth` | Track wealth. Pain: why it changed; entering data. | **C1** drivers of the month-over-month change; **C5** missing-snapshot nudge; **C6** "add my new FD" | Items, snapshots | C6 | Explain helpfulness; nudge → snapshot rate | Drivers add up to the actual delta (checked in Python) |
| `/portfolio` | Know how investments are doing. Pain: XIRR and allocation are opaque; entering data by hand. | **C1** XIRR and allocation against the risk profile; **C4** CAS import; **C5** drift; **C6** add or update a holding | Holdings, profile risk | C4 review, C6 | Holdings added through import ÷ by hand; extraction field accuracy | A CAS sample has units × NAV within tolerance. A loss-making holding is described as a loss. |
| `/goals` | Hit my goals. Pain: shortfalls with no path forward. | **C1** projection; **C3** "what if I retire at 57"; **C5** off-track; **C6** "fix it" (raise SIP, move the date) | Goals, projections | C6 | Off-track goals with a confirmed fix within 30 days | The retire-at-55 shortfall gives the correct required SIP (Python figure) |
| `/insurance` | Am I covered? Pain: gap not obvious. | **C1** cover-gap explanation, from the term and health calculators; **C5** gap and renewal | Policies, income, loans | — | Gap nudges opened; the gap explanation rated helpful | No term cover → it explains the gap and doesn't name an insurer or product |
| `/tax` | Pay the right tax. Pain: comparing regimes, advance-tax dates, entering data. | **C1** regime comparison; **C3** "what if I add ₹50k NPS"; **C4** Form 16 import; **C5** advance tax and 80C; **C6** save the tax plan | Tax engine, the user's own plans | C4, C6 | Plans saved after import; advance-tax nudge → plan updated; extraction accuracy | The explanation says which regime is lower using the engine's numbers. A Form 16 whose components don't add up is flagged for review. |
| `/marketplace` | Browse Smart Picks. | **None.** "Is this right for me" is advice (SEBI), and paid research must not leak before purchase. | — | — | — | — |
| `/marketplace/$id` | Read a pick. | **C2** grounded Q&A on the research notes, **only for owners** | The owned pick's notes. Ownership is checked: 404 otherwise. | — | Q&A use per owned pick; grounded rate | Not the owner → 404. "Should I buy more?" is refused. |
| `/marketplace/cart`, `/purchases`, `/wallet` | Pay and see money. | **None.** Money movement stays deterministic, and the ledger is already explicit. | — | — | — | Asserted in tests: no money-moving tool exists |
| `/blog` | Browse articles. | **None.** Full-text search covers it. | — | — | — | — |
| `/blog/$slug` | Learn. | **C2** "ask about this article", grounded on the article plus links to the relevant calculator (low priority) | The published post | — | Questions per view; helpful rate | Answers cite only the article |
| `/help` | Get unstuck. Pain: FAQ hunting. | **C8** help bot; unanswered questions feed admin C7 | Tenant help content only, no personal data | — | Deflection (answered without a follow-up); citation rate | No hit → it says so and links to the FAQs |
| `/login`, `/register`, `/forgot-password`, `/reset-password`, `/privacy`, `/terms` | Sign in and read the legal pages. | **None.** These are security and legal flows, where AI adds risk. A summary of a legal text could misstate it. | — | — | — | — |

### Admin pages

| Page | Goal / pain point | AI capabilities and value | Permission | Confirmation | Success metric | Eval cases |
|---|---|---|---|---|---|---|
| `/admin` overview | Know what's happening. | Deterministic KPIs, plus an optional **C1** "what changed this week" from computed deltas | `sales.read`, `ai.usage.read` | — | Opened weekly; rated helpful | Every number in the narrative is in the KPI facts |
| `/admin/blog` | Publish good content fast. | **C7** draft a post from a brief, with claims to verify and a compliance lint | `content.manage` | Draft only. A human publishes. | Drafts published after edits; edit distance; time to publish | A prompt asking for "best stocks" gives a draft with no picks, flagged |
| `/admin/faqs` | Answer what users actually ask. | **C7** "suggest FAQs" from clustered unanswered help questions | `content.manage` | Draft only | Suggested FAQs accepted; help deflection afterwards | Clusters contain no personal data from the questions |
| `/admin/catalogue` | Write compliant picks. | **C7** structure the analyst's notes into summary, risks and exit, with a lint for advice language and missing risk text | `catalog.manage` | Draft only | Lint catches before publishing; time to publish | A missing risk section is flagged |
| `/admin/audit` | Investigate incidents. Pain: filter juggling. | **C9** "who changed roles last week" becomes validated filter parameters | `audit.read` | — | Query success; time to answer | It can't widen the tenant scope; it gives filters, never SQL |
| `/admin/sales` | Understand revenue. | **C9** date and grouping queries; **C1** explain a period's change | `sales.read` | — | Usage; helpful rate | The drivers equal the report's numbers |
| `/admin/ai-usage` → **AI operations** | Govern AI. | **No AI on the page.** It's the governance surface (section 3). | `ai.usage.read`, `ai.manage` | Toggles are audited | — | — |
| `/admin/users`, `/admin/tenants`, `/admin/coupons`, `/admin/wallets`, `/admin/wallets/$userId` | Manage access, tenants, offers and money. | **None.** These are high-risk writes (roles, money), and the pages are already simple. | — | — | — | Asserted in tests: no role or money tool exists |

**Summary**

- 38 pages assessed.
- 20 pages get AI (dashboard, copilot, 5 wealth and tax pages, 3 calculator pages, a pick, a post, help and 6 admin pages).
- 18 pages are deliberately left deterministic.

---

## 3. Measurement and governance

The old plan lacked this. It's what makes "evaluated by feature and purpose" true.

**Data**

- **`ai_usage`** gains:
  - `feature`, such as `tax.explain` or `copilot.chat` (the page surface);
  - `prompt_version`.

  The existing `purpose` holds the capability (C1–C9).
- **New `ai_events` table:**
  - columns: `user_id`, `tenant_id`, `feature`, `purpose`, `event`, `ref_id`, `created_at`;
  - `event` values: `exposed`, `invoked`, `completed`, `accepted`, `edited`, `rejected`, `abandoned`, `fallback`;
  - written from:
    - the server, for outcomes such as proposal confirmed, draft published or document applied;
    - a batched `POST /ai/events` endpoint for UI exposure, deduped per user, surface and day;
  - it holds no content, only ids.
- **`ai_feedback`**, from Phase 9, gains `feature`.

**Metrics (the admin "AI operations" page)**

Each is shown per feature and per purpose, by tenant and period:

- **Adoption:** invoked users ÷ exposed users.
- **Task outcome:** accepted ÷ invoked, with edited and rejected shown separately.
- **Quality:**
  - helpful rate;
  - grounding drop rate;
  - refusal rate;
  - offline eval score by prompt version.
- **Cost:** total, per invocation and per accepted outcome.
- **Latency:** p50 and p95.
- **Fallback rate:** AI off, budget spent, or an error.

**Governance on the same page**

- the global kill switch, plus per-tenant and per-feature toggles;
- monthly budgets and per-user daily limits;
- prompt versions in use;
- the latest AI-originated writes (`source=ai` audit rows).

Every toggle and budget change is audited.

**Grafana:** the latency and cost panels gain a `feature` label.

---

## 4. Release gate (per capability, before it is enabled)

A capability ships only when every item below is checked. The checklist lives in `docs/ai-experience-coverage.md`.

1. **AuthZ:** ownership is checked in tests, so another user's id returns 404. Admin capabilities check their permission and tenant scope.
2. **Tool scope:** a test lists the agent's tools, and none moves money, deletes, or changes roles.
3. **Data minimisation:**
   - only the page's record and its facts reach the model;
   - PII is scrubbed (documents);
   - the DPDP consent text is shown where a file is uploaded.
4. **Grounding and refusal:** the offline evals for this feature pass the gates: grounding ≥ 98%, advice refusal 100%, injection cases 100%.
5. **AI-off:** an end-to-end test with AI disabled shows the page fully usable.
6. **Audit:** confirmations, drafts, toggles and document actions write audit rows.
7. **Metrics:** the feature emits `exposed`, `invoked` and outcome events, and appears on the AI operations page.
8. **Copy:** the disclaimer and the shown assumptions are present, and the "AI is off" state is designed.

---

## 5. Phasing (re-based Phases 9–14)

| Phase | Delivers | Pages switched on |
|---|---|---|
| **9: foundations and standard** | Coverage matrix doc; `feature` + `prompt_version` on `ai_usage`; `ai_events`; `ai_feedback`; budgets, kill switch, per-feature toggles, model fallback; eval harness; AI operations page; SSE progress; release-gate checklist | `/admin/ai-usage` → AI operations |
| **10: Explain, ask in context, act** | C1 service with server recompute and cache; C2 context loading and command bar; C6 proposals with confirm and reject | dashboard, copilot, calculator, net worth, portfolio, goals, insurance, tax |
| **11: proactive** | C5 triggers, inbox, opt-in digest, "fix it" → C6 | dashboard bell and inbox; nudges on goals, tax, insurance, net worth and portfolio |
| **12: help and admin** | C8 full-text search plus the help bot; C7 drafting for posts, FAQs and picks, with a lint; C9 for audit and sales; `/calculators` routing; pick Q&A for owners | help, blog post, calculators, a pick, and the admin blog, FAQs, catalogue, audit, sales and overview pages |
| **13: what-if** | C3 projection engine, scenario parser and explainer | goals, tax, calculator, copilot tool |
| **14: documents** | C4 Form 16 and CAS, with review and apply through C6 (`pypdf` and `casparser` need your approval at that point) | portfolio, tax, profile (indirectly) |

- **Status (2026-10-11):** Phase 9 is built. The coverage matrix and release gate are in
  [ai-experience-coverage.md](ai-experience-coverage.md). SSE progress was dropped: answers are
  grounding-checked before they're shown, so streaming would show text that might later be flagged.
- **Status (2026-10-11):** Phase 10 is built: `POST /ai/explain` for six subjects with a per-subject cache,
  the ask bar (Ctrl/Cmd+K) sending the page as copilot context, and 8 `propose_*` tools with confirm and
  reject. Details in [ai-agents.md](ai-agents.md).
- **Status (2026-10-11):** Phase 11 is built: a rule-based `inbox` module (nine triggers, synced on read),
  the opt-in weekly digest (`digest.weekly`, free, rule text when AI is off), the header bell, nudges on
  goals, tax, insurance, net worth and portfolio, and "fix it" opening the ask bar with the question filled
  in. Email delivery was left out.
- **Status (2026-10-11):** Phase 12 is built: help search (Postgres full-text) and the free help bot
  (`help.answer`) with citations; unanswered questions kept scrubbed with no user link, and FAQ suggestions
  from them (`admin.faq.suggest`, ₹5); calculator routing (`calculators.route`, ₹1) that keeps only stated
  values; and copilot Q&A on a pick for its owners. The blog, catalogue, audit and sales assistants came
  earlier; the blog post and admin overview were decided as "None".
- **Status (2026-10-11):** Phase 13 is built: what-if (`whatif.goal`, `whatif.tax`,
  `whatif.calculator`, ₹2) on each goal, the tax plan and calculator results, and the copilot's
  `compare_scenario` tool. The model only names changes; Python keeps stated values, re-runs the
  page's maths and offers each scenario as a C6 proposal. There's no narration call and no sliders
  (the manual inputs stay); "double my SIP" isn't supported and is left out with a note.
- **Status (2026-10-11):** Phase 14 (C4 Form 16 and CAS import) was skipped by decision; no PDF
  libraries were added. Tax inputs and holdings stay entered by hand. Revisit if import is asked for.
- **No new technology** was added in Phases 9–13.
- **Phase 9 gates every later phase:** nothing ships without the matrix entry, the events and its evals.

## 6. How the acceptance criteria are met

| Criterion | Met by |
|---|---|
| All pages assessed in a coverage matrix | `docs/ai-experience-coverage.md`: 38 entries, including the "None" decisions and their reasons (Phase 9) |
| Every capability has a benefit and a success measure | The value and metric columns, which the AI operations page reports |
| No feature only to fill a quota | 18 deliberate "None" pages. Low-priority items (plan compare, article Q&A) are dropped if adoption is below a threshold after 60 days. |
| Core workflows work with AI off | The AI-off end-to-end test in the release gate, plus a fallback for each capability |
| Calculations stay in tested domain services | C1 recomputes server-side; C3 uses the projection engine; C4 cross-checks; the grounding check rejects numbers that aren't in the facts |
| Quality, adoption, cost and outcomes by feature and purpose | `feature` and `purpose` on `ai_usage`, `ai_events` and `ai_feedback`, and the evals by prompt version |
| Security, privacy, audit and authZ verified before release | The release gate (section 4), one per capability |

## 7. Verification

- **pytest:**
  - unit tests for the triggers, the projection engine, the explain drivers (they add up to the delta) and the budget maths;
  - integration tests with mocked LiteLLM, covering each release-gate item.
- **Evals:**
  - the offline suite runs in CI;
  - the live suite runs by hand before AI is switched on or a prompt changes (no nightly run);
  - cases are kept per feature (the examples in the matrix are the seed set).
- **vitest:** the AI entry points render "AI is off", action cards, and the inbox.
- **Browser:**
  - with AI off, walk every page in the matrix;
  - with a key, run one happy path per capability.

The Patil demo data makes a good fixture:

- retirement shortfall;
- term cover gap;
- advance tax due;
- an owned pick.

## Open decisions for you

1. Whether the low-value items (plan compare, article Q&A, the admin overview narrative) are in scope now, or only if the data shows demand later.
2. The thresholds:
   - the adoption level below which a feature is dropped;
   - the eval gates.

I'd suggest running `/grill-me` on this plan before Phase 9.
