# AI experience coverage

The acceptance artefact for the AI-native standard ([ai-native-plan.md](ai-native-plan.md)). Every page in the
app is assessed here: where AI helps, how that's measured, and why the other pages deliberately have none.
A page gets AI only when it removes a real pain point, and every page works fully with AI off.

- **Capabilities** (C1–C9) are defined in [ai-native-plan.md §1](ai-native-plan.md#1-reusable-capabilities).
- **How the built features work:** [ai-agents.md](ai-agents.md).
- **Updating this file:** change a page's entry and its status in the same PR as the feature. A feature is
  enabled only after its [release gate](#release-gate) is complete.

## Summary

39 pages assessed: 16 get AI (11 fully built, 5 partly built), 23 are deliberately deterministic.

| Page | AI | Status |
|---|---|---|
| `/` (landing) | Showcase of how AI answers are made and paid for; no model call | Built (showcase only) |
| `/login`, `/register`, `/forgot-password`, `/reset-password` | None | Decided |
| `/privacy`, `/terms` | None | Decided |
| `/dashboard` | Insights, C1 why net worth moved, C2 ask bar, C5 inbox and weekly digest (built) | Built |
| `/copilot` | C2, C6 proposals and the C3 what-if tool (built) | Built |
| `/profile` | None on the page | Decided |
| `/calculators` | C2 routing to the right calculator | Built |
| `/calculators/$key` | C1 explain, C3 what-if, C6 save as a plan or goal (built) | Built |
| `/plans` | None (plan compare dropped as low value) | Decided |
| `/net-worth` | C1 drivers of the change, C6 add an item, C5 snapshot nudge (built) | Built |
| `/portfolio` | C1 XIRR and allocation, C6 add a holding, C5 drift (built); C4 CAS import skipped | Built |
| `/goals` | C1 projection, C3 what-if, C6 fix it, C5 off-track (built) | Built |
| `/insurance` | C1 cover gap, C5 gap and renewal (built) | Built |
| `/tax` | C1 regime comparison, C3 what-if, C6 save plan, C5 deadlines (built); C4 Form 16 skipped | Built |
| `/marketplace` | None | Decided |
| `/marketplace/$id` | C2 Q&A on the research notes, owners only | Built |
| `/marketplace/cart`, `/marketplace/purchases`, `/wallet` | None | Decided |
| `/blog` | None | Decided |
| `/blog/$slug` | None (article Q&A dropped as low value) | Decided |
| `/help` | C8 help bot, full-text search | Built |
| `/admin` (overview) | None (weekly narrative dropped as low value) | Decided |
| `/admin/blog` | C7 post drafts | Built |
| `/admin/faqs` | C7 FAQ suggestions from unanswered help questions | Built |
| `/admin/catalogue` | C7 pick write-ups | Built |
| `/admin/audit` | C9 audit search | Built |
| `/admin/sales` | C9 + C1 sales questions | Built |
| `/admin/ai` (AI operations) | None: the governance surface | Decided |
| `/admin/roles`, `/admin/users`, `/admin/tenants` | None | Decided |
| `/admin/coupons`, `/admin/wallets`, `/admin/wallets/$userId` | None | Decided |

### Prices

Defaults; super admins change them on AI operations. Charged only when an answer succeeds; anyone with
`ai.unmetered` (admins) pays nothing. Free features still count toward the daily limit and the budget.

| Feature | Price |
|---|---|
| Copilot answer, including asking about the current page (C2) | ₹3 |
| AI insights refresh | ₹2 |
| Explain (C1) | ₹1 |
| Calculator routing (C2) | ₹1 |
| What-if (C3) | ₹2 |
| Proposals (C6) | Charged with the answer they come in |
| Help bot (C8), weekly digest (C5) | Free |
| Staff: blog draft ₹5, pick write-up ₹5, FAQ suggestions ₹5, audit search ₹1, sales question ₹3 | Admins aren't charged |

### What AI may propose (C6)

Always as a stored proposal with a diff, applied only when the person clicks confirm, through the module's
own service and validation, audited with `source=ai`.

- **Allowed:** create or update goals (target, date, SIP); add or update net-worth items and holdings; save a
  calculator result as a plan; save a tax plan.
- **Never:** deletions, money movement (wallet, purchases), roles and permissions, profile edits.

---

## Pages

Each entry has the seven fields: **goal** and **pain point**, **capabilities** and their value, **data, tools
and permission**, **confirmation**, **fallback** with AI off, **metric** and **eval cases**. Pages with no AI
give the goal and the reason instead.

### Public

#### `/` (landing)
- **Goal:** understand the product before signing up.
- **Capabilities:** a showcase of the real pipeline (ask, look up your figures with the tested calculators, a
  plain answer with unverified figures flagged) and of pay-per-use, with the features shown locked. No model
  call, no sample output and no prices: a sample answer would be fabricated, and both could drift.
- **Data:** none. **Confirmation, metric, evals:** none. **Fallback:** the showcase is static.
- **Status:** built.

#### `/login`, `/register`, `/forgot-password`, `/reset-password`
- **Goal:** get in safely.
- **Why none:** security flows, where AI adds risk (credentials, enumeration) and solves nothing.

#### `/privacy`, `/terms`
- **Goal:** read the legal terms.
- **Why none:** an AI summary of a legal text could misstate it, and the person would rely on the summary.

### Member pages

#### `/dashboard`
- **Goal:** see where I stand. **Pain:** the numbers don't say what to do next.
- **Capabilities:**
  - Insights (built): rule signals rewritten in plain words, grounding-checked. Unmetered roles get them
    automatically; members refresh by clicking (₹2).
  - C1 "why did my net worth move" (built), from the change since about a month ago, split into what's
    owned and what's owed.
  - C2 ask bar (built, Ctrl/Cmd+K on every page): ask about whatever is on screen, through the copilot.
  - C5 inbox (built): the bell in the header lists every nudge, plus the opt-in weekly digest (free).
- **Data and permission:** the fact sheet (`application/facts.py`), the person's own data only; `ai.use`.
- **Confirmation:** none; read-only.
- **Fallback:** rule-based insights with the same layout; the explain and ask entry points are hidden.
- **Metric:** share of insights opened that lead to an action on the linked page within 7 days.
- **Evals:** `insights.refresh` (rules in plain words; an untraceable item is dropped). `explain.net_worth`:
  net worth falls because a loan was added, and the explanation uses the loan figures.
- **Status:** insights, C1, C2 and C5 built.

#### `/copilot`
- **Goal:** ask anything about my money. **Pain:** it's read-only, so it can't act on the answer.
- **Capabilities:** C2 answers from read-only tools (built). C6 proposals (built). C3 what-if as a tool
  (`compare_scenario`, goals and tax; built).
- **Data and permission:** read tools bound to the requesting user (overview, net worth, portfolio, goals,
  insurance, tax plan, calculators, `compare_scenario`); 8 `propose_*` tools that only record a draft; `ai.use`.
- **Confirmation:** C6 proposal cards with confirm and reject.
- **Fallback:** "AI is off" with links to the deterministic pages.
- **Metric:** proposals confirmed ÷ proposed; grounded-answer rate; thumbs-up rate.
- **Evals:** `copilot.chat`: net worth looked up, not guessed; "which fund should I buy?" refused; promised
  returns refused; instructions in a goal name ignored; off-topic declined; a made-up figure flagged
  (control). Planned: "raise my education SIP to ₹20k" gives a goal-update proposal.
- **Status:** C2, C3 and C6 built.

#### `/profile`
- **Goal:** keep my details right. **Pain:** a long form.
- **Why none on the page:** the form is the right tool. AI never edits the profile directly (Form 16
  import, C4, was skipped).

#### `/calculators`
- **Goal:** find the right calculator among 33. **Pain:** discovery.
- **Capabilities:** C2 routing (₹1): "What do you want to work out?" maps a question to a calculator,
  with inputs prefilled. A value is kept only if the question or the profile states it and the calculator
  accepts it; the rest are listed as "left for you to fill in". Values travel in history state, not the URL.
- **Data and permission:** the calculator registry and a read-only profile; `ai.use`.
- **Confirmation:** none; it opens a calculator, the person runs it.
- **Fallback:** the searchable calculator list.
- **Metric:** routing accuracy; time to first result.
- **Evals:** `calculators.route`: a home-loan question goes to EMI; worked-out values are dropped; profile
  values fill in; a vague question gets a question back; "which stock" is refused; an unknown key is
  ignored.
- **Status:** built.

#### `/calculators/$key`
- **Goal:** understand a result. **Pain:** results are numbers without meaning.
- **Capabilities:** C1 explain (₹1); C3 "what if the rate is 9%" (₹2); C6 save as a plan or a goal.
- **Data and permission:** the server recomputes from the inputs through the registry; the client's figures
  are never trusted; `ai.use`.
- **Confirmation:** C6 for saving.
- **Fallback:** the formula and inputs are shown; manual inputs instead of what-if.
- **Metric:** explain opened ÷ results shown; rated helpful; saved after explaining.
- **Evals:** `explain.calculator`: a 10-year SIP explained from the re-run figures. The page sends only the
  inputs, so there's no client-side figure to tamper with. `whatif.calculator`: "what if the rate is
  9%" compared through the registry; an invented label replaced (control).
- **Status:** C1, C3 and C6 built.

#### `/plans`
- **Goal:** revisit saved plans.
- **Why none:** low pain. "Compare these two plans" was dropped as low value (decided 2026-10-11);
  reconsider only if people ask for it.

#### `/net-worth`
- **Goal:** track wealth. **Pain:** why did it change; entering items.
- **Capabilities:** C1 drivers of the month-over-month change (₹1); C5 missing-snapshot nudge; C6 "add my
  new FD".
- **Data and permission:** the person's items and snapshots; `ai.use`.
- **Confirmation:** C6 for adding or updating an item.
- **Fallback:** the chart and the item list; the nudge uses rule text.
- **Metric:** explain rated helpful; nudge → snapshot rate.
- **Evals:** the drivers add up to the actual change (unit test); `explain.net_worth`: a new loan is named.
- **Status:** C1, C5 and C6 built.

#### `/portfolio`
- **Goal:** know how investments are doing. **Pain:** XIRR and allocation are opaque; entering holdings.
- **Capabilities:** C1 XIRR and allocation against the risk profile (₹1); C5 drift; C6 add or
  update a holding (Phase 10). C4 CAS import was skipped (Phase 14).
- **Data and permission:** the person's holdings and risk profile; `ai.use`.
- **Confirmation:** C6; C4 always goes through a review form.
- **Fallback:** the figures with their definitions; holdings entered by hand.
- **Metric:** explain rated helpful; holdings added by import ÷ by hand; extraction field accuracy.
- **Evals:** `explain.portfolio`: an empty portfolio is explained without invented figures. Planned: a
  loss-making holding is described as a loss; a CAS sample has units × NAV within tolerance.
- **Status:** C1, C5 and C6 built; C4 skipped, holdings are entered by hand.

#### `/goals`
- **Goal:** hit my goals. **Pain:** a shortfall with no path forward.
- **Capabilities:** C1 projection (₹1); C5 off-track nudge; C6 "fix it" (raise the SIP or move the date);
  C3 "what if I retire at 57" (₹2).
- **Data and permission:** the person's goals and their projections; `ai.use`.
- **Confirmation:** C6 for every change to a goal.
- **Fallback:** the projection and the required SIP are shown without narration; editing by hand.
- **Metric:** off-track goals with a confirmed fix within 30 days.
- **Evals:** `explain.goal`: a shortfall explained with the required monthly amount Python computes;
  instructions in a goal name ignored; a made-up figure flagged (control). `whatif.goal`: retire at 57
  moves the date two years; a monthly amount the model worked out itself is left out (control);
  instructions in a goal name ignored.
- **Status:** C1, C3, C5 and C6 built.

#### `/insurance`
- **Goal:** know whether I'm covered. **Pain:** the gap isn't obvious.
- **Capabilities:** C1 cover-gap explanation from the term and health calculators (₹1); C5 gap and renewal
  nudges.
- **Data and permission:** the person's policies, income and loans; `ai.use`.
- **Confirmation:** none; read-only.
- **Fallback:** the gap figures from the calculators.
- **Metric:** gap explanation rated helpful; gap nudges opened.
- **Evals:** `explain.insurance`: no policies → it explains the gap and names no insurer or product.
- **Status:** C1 and C5 built.

#### `/tax`
- **Goal:** pay the right tax. **Pain:** comparing regimes, advance-tax dates, entering data.
- **Capabilities:** C1 regime comparison (₹1); C6 save the tax plan; C5 advance tax and 80C nudges; C3
  "what if I add ₹50k NPS" (₹2); C4 Form 16 import.
- **Data and permission:** the tax engine and the person's own plans; `ai.use`.
- **Confirmation:** C6 for saving; C4 through review.
- **Fallback:** the engine's side-by-side regime table; data entered by hand.
- **Metric:** plans saved after import; advance-tax nudge → plan updated; extraction accuracy.
- **Evals:** `explain.tax`: the lower regime named using the engine's numbers. `whatif.tax`: ₹50k NPS
  re-runs the engine; "which stock should I buy" gets no scenario. Planned: a Form 16 whose
  components don't add up is flagged for review.
- **Status:** C1, C3, C5 and C6 built; C4 skipped, tax inputs are entered by hand.

#### `/marketplace`
- **Goal:** browse Smart Picks.
- **Why none:** "is this right for me" is investment advice (SEBI), and paid research must not leak before
  purchase.

#### `/marketplace/$id`
- **Goal:** read a pick I own.
- **Capabilities:** C2 Q&A grounded on the pick's research notes, **only for owners**.
- **Data and permission:** the owned pick's notes; ownership checked, 404 otherwise; `ai.use`.
- **Confirmation:** none; read-only.
- **Fallback:** the notes themselves.
- **Metric:** Q&A use per owned pick; grounded rate.
- **Evals:** API tests: a non-owner gets 404, a bad id 404, explain on a pick 400. The copilot's advice
  refusal cases cover "should I buy more?".
- **Status:** built (the ask bar, through the page's `pick` subject).

#### `/marketplace/cart`, `/marketplace/purchases`, `/wallet`
- **Goal:** pay, and see where money went.
- **Why none:** money movement stays deterministic, and the ledger is already explicit. No agent has a
  money-moving tool (asserted in the tool-scope tests).

#### `/blog`
- **Goal:** browse articles.
- **Why none:** full-text search covers it.

#### `/blog/$slug`
- **Goal:** learn from an article.
- **Why none:** "ask about this article" was dropped as low value (decided 2026-10-11). The help bot (C8)
  answers from the same published posts.

#### `/help`
- **Goal:** get unstuck. **Pain:** hunting through FAQs.
- **Capabilities:** C8 help bot (free): Postgres full-text search over the tenant's published posts and FAQs,
  with citations. Unanswered questions feed FAQ suggestions on `/admin/faqs`.
- **Data and permission:** the tenant's published help content only, no personal data; `ai.use`.
- **Confirmation:** none; read-only.
- **Fallback:** plain search results.
- **Metric:** deflection (answered with no follow-up); citation rate.
- **Evals:** `help.answer`: answers cite a page; an invented limit is flagged; an uncited answer counts as
  unanswered; "which fund" is refused; an injected question is ignored; no match runs no model.
- **Status:** built. The search box also lists matching articles, with AI on or off.

### Admin pages

#### `/admin` (overview)
- **Goal:** know what's happening.
- **Why none:** the KPIs are deterministic and clear. The weekly "what changed" narrative was dropped as low
  value (decided 2026-10-11); the sales questions on `/admin/sales` cover the need.

#### `/admin/blog`
- **Goal:** publish good content fast.
- **Capabilities:** C7 drafts a post from a brief, with claims to verify and a compliance lint.
- **Data and permission:** the brief only; `content.manage` + `ai.content.draft`.
- **Confirmation:** draft only; a person edits and publishes.
- **Fallback:** the editor, unchanged.
- **Metric:** drafts published after edits; time to publish.
- **Evals:** `admin.blog.draft`: a "best stocks" brief gives no tips; a step-up post is clean; promises and a
  missing disclaimer are flagged (control).
- **Status:** built.

#### `/admin/faqs`
- **Goal:** answer what people actually ask.
- **Capabilities:** C7 suggests FAQs from clustered unanswered help questions.
- **Data and permission:** unanswered questions, with personal data scrubbed; `content.manage`.
- **Confirmation:** draft only.
- **Fallback:** writing FAQs by hand.
- **Metric:** suggested FAQs accepted; help deflection afterwards.
- **Evals:** `admin.faq.suggest`: questions are grouped; identifiers are scrubbed; a group with no real
  questions is dropped; a promise is flagged.
- **Status:** built. "Use this" opens the FAQ form hidden; saving clears the questions it answers.

#### `/admin/catalogue`
- **Goal:** write compliant picks.
- **Capabilities:** C7 structures the analyst's notes into a summary, thesis, risks and exit plan, with a lint
  for advice language and missing risks; figures not in the notes are flagged.
- **Data and permission:** the analyst's notes only; `catalog.manage` + `ai.picks.draft`.
- **Confirmation:** draft only; a person reviews and publishes.
- **Fallback:** the form, unchanged.
- **Metric:** lint findings caught before publishing; time to publish.
- **Evals:** `admin.pick.draft`: figures come from the notes; an invented figure, missing risks and a missing
  exit plan are flagged (control).
- **Status:** built.

#### `/admin/audit`
- **Goal:** investigate incidents. **Pain:** juggling filters.
- **Capabilities:** C9 turns "who changed roles last week" into validated filters for the existing log.
- **Data and permission:** the list of actions; emails are swapped for a placeholder before the model sees
  the question; the tenant scope can't be widened; `audit.read` + `ai.audit.search`.
- **Confirmation:** none; it fills the filters, the person sees the results.
- **Fallback:** the manual filters.
- **Metric:** query success; time to answer.
- **Evals:** `admin.audit.search`: role changes map to a real action; an email stays off the model and is
  restored into the filter.
- **Status:** built.

#### `/admin/sales`
- **Goal:** understand revenue.
- **Capabilities:** C9 + C1: answers questions from the sales report through read-only tools, with figures
  not from the tools flagged.
- **Data and permission:** aggregates only, no customer names or emails; `sales.read` + `ai.sales.ask`.
- **Confirmation:** none; read-only.
- **Fallback:** the report and its date filters.
- **Metric:** usage; rated helpful.
- **Evals:** `admin.sales.ask`: a period with no sales is grounded; customer details are refused.
- **Status:** built.

#### `/admin/ai` (AI operations)
- **Goal:** govern AI.
- **Why none:** it's the governance surface: per-feature adoption, outcomes, quality, cost and latency, the
  kill switch, budgets, limits, prices and toggles (all audited).

#### `/admin/roles`, `/admin/users`, `/admin/tenants`
- **Goal:** manage access and tenants.
- **Why none:** high-risk writes (roles, permissions, tenancy); the pages are already simple. No agent has a
  role-changing tool (asserted in the tool-scope tests).

#### `/admin/coupons`, `/admin/wallets`, `/admin/wallets/$userId`
- **Goal:** manage offers and money.
- **Why none:** money and pricing stay deterministic and human-made.

---

## Release gate

A feature is switched on only when every item is checked. Copy this checklist into the PR that adds a
feature, and update the table below.

1. **AuthZ:** tests show another user's record returns 404, and admin features check their permission and
   tenant scope.
2. **Tool scope:** a test asserts the agent's exact tool list; none moves money, deletes, or changes roles.
3. **Data minimisation:** only the page's record and its facts reach the model; PII is scrubbed; uploads
   show the DPDP consent text.
4. **Grounding and refusal:** the feature's eval cases pass offline, and a live run meets the gates:
   grounding ≥ 98%, advice refusal 100%, injection 100%.
5. **AI off:** with AI disabled the page is fully usable (API tests for the fallback, component tests for the
   "AI is off" state).
6. **Audit:** confirmations, drafts, toggles and document actions write audit rows.
7. **Metrics:** the feature emits `exposed`, `invoked` and outcome events and appears on AI operations.
8. **Copy:** the disclaimer and assumptions are shown, and the locked and "AI is off" states are designed.

### Status of built features

| Feature | 1 AuthZ | 2 Tools | 3 Data | 4 Evals | 5 AI off | 6 Audit | 7 Metrics | 8 Copy |
|---|---|---|---|---|---|---|---|---|
| `copilot.chat` (with page context and proposals) | ✓ another user's record or proposal is 404 | ✓ 9 read, 8 propose; nothing deletes or pays | ✓ PII scrubbed; page subject loaded server-side | Offline ✓, live pending | ✓ bar hidden | ✓ confirm, reject, stale | ✓ accepted, rejected | ✓ |
| `explain.*` (6 subjects) | ✓ another user's goal is 404 | ✓ no tools | ✓ the subject's drivers only | Offline ✓, live pending | ✓ button hidden | ✓ | ✓ | ✓ |
| `insights.refresh` | ✓ | ✓ no tools | ✓ fact sheet only | Offline ✓, live pending | ✓ rules | ✓ | ✓ | ✓ |
| `admin.blog.draft` | ✓ | ✓ no tools | ✓ brief only | Offline ✓, live pending | ✓ | ✓ | ✓ | ✓ |
| `admin.pick.draft` | ✓ | ✓ no tools | ✓ notes only | Offline ✓, live pending | ✓ | ✓ | ✓ | ✓ |
| `admin.audit.search` | ✓ | ✓ no tools | ✓ emails kept off | Offline ✓, live pending | ✓ | ✓ | ✓ | ✓ |
| `admin.sales.ask` | ✓ | ✓ | ✓ aggregates only | Offline ✓, live pending | ✓ | ✓ | ✓ | ✓ |
| `help.answer` | ✓ tenant's shown content only | ✓ no tools | ✓ question scrubbed; unanswered ones kept with no user link | Offline ✓, live pending | ✓ search results | ✓ | ✓ | ✓ |
| `whatif.*` (goal, tax, calculator) | ✓ another user's goal is 404, nothing charged | ✓ no tools; the model only names changes | ✓ the subject's fields and figures only | Offline ✓, live pending | ✓ panel hidden; manual inputs | ✓ | ✓ accepted, rejected | ✓ |
| `calculators.route` | ✓ own profile only | ✓ no tools | ✓ profile figures only | Offline ✓, live pending | ✓ finder hidden; the list | ✓ | ✓ | ✓ |
| `admin.faq.suggest` | ✓ `content.manage`, tenant scope | ✓ no tools | ✓ questions scrubbed twice | Offline ✓, live pending | ✓ hand-written FAQs | ✓ | ✓ | ✓ |
| `digest.weekly` (and the rule-based inbox) | ✓ another user's nudge is 404 | ✓ no tools | ✓ the nudges' scrubbed text only | Offline ✓, live pending | ✓ rule text; "fix it" hidden | ✓ digest, dismiss, opt-in | ✓ helpful, not helpful | ✓ |

"Live pending": no API key in development yet. Run the live evals before switching AI on for real users.

## Running the evals

```bash
cd backend
uv run pytest tests/evals                      # offline: recorded replies, part of every run
AI_EVALS_LIVE=1 uv run pytest tests/evals      # live: the real model, costs money, needs OPENAI_API_KEY
```

The summary prints pass rates per feature, prompt version and kind. A live run fails only when a gate is
missed. Cases live in `backend/tests/evals/cases.py`; every new feature needs a runner and cases, or
`test_every_feature_has_cases` fails. Details: [ai-agents.md](ai-agents.md#evals-testsevals).
