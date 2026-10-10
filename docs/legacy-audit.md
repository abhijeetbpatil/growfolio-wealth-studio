# Legacy Audit: empower-future-finances

Source: `.raw-code/empower-future-finances-main/` (reference only).
Method: graphify AST knowledge graph (`graphify-out/`, 441 code files, 1,789 nodes, 82 communities), plus a manual read of the SQL migrations, edge functions, routes and auth code. graphify can't parse SQL, so the schema was read by hand.

## 1. What the app is

A Lovable-generated React 18 + Vite + Supabase SPA for Indian retail investors. All amounts are in INR, and the tax logic follows Indian rules (FY 2025-26 slabs). There is no custom backend. The browser talks to Supabase directly through RLS, plus two Deno edge functions.

| Area | Legacy features | Notes |
|---|---|---|
| Auth | Email/password sign-up, login, forgot password (Supabase Auth) | A profile row is created by a DB trigger on sign-up. |
| Profile | Personal, location, employment, income/expenses, risk appetite, investment style, language | Used for completion prompts and insights. |
| Dashboard | KPI cards, action cards, "Smart Picks" teaser, AI insights | Data comes from the `get-dashboard-data` and `get-user-financial-summary` edge functions. |
| Wealth planner (persisted) | Net worth (assets/liabilities JSON), financial goals (with templates), FIRE number, budget builder, emergency fund, insurance cover (life/health/accident/vehicle needs + policy tracker), investment portfolio, tax planner (old/new regime) | One table per tool, mostly a single row per user with JSONB blobs. |
| Financial tools (stateless, ~30) | SIP, lumpsum, goal-based SIP, CAGR, investment simulator, retirement, FIRE, NPS, PPF, EPF, FD/RD, gratuity, HRA, capital gains, tax saving, insurance needs, term insurance, emergency fund, debt repayment, savings goal, education planner, financial health checkup, budget builder, net worth, rent vs buy, ULIP vs MF, pension gap, gold/SGB, quick calculators | Pure TS functions in `*/utils/calculations.ts` (about 4,600 LOC of calculation code). Any result can be saved to `saved_plans`. |
| Marketplace ("Smart Picks") | Paid investment recommendations (SIP/STOCK/IPO/GOLD/GOV_BOND/ASSETS), cart, coupons, purchases, purchase history | Payment is simulated. See the security findings. |
| Wallet | User wallet balance + transactions; admin credits, debits and adjustments; KPIs; Excel export | Balance is kept by a DB trigger. |
| Admin control panel | Tenants (white-label), recommendation types, recommendations, blogs, FAQs, coupons, users list, role assignment, sales dashboard | Roles: Guest, Subscriber, Admin, Super Admin. |
| Content | Public blog list/detail, privacy policy, terms | |

## 2. Data model (Supabase / PostgreSQL)

28 relations in total: 22 tables are created by migrations, 4 exist **only** in the generated types (schema drift: migrations are missing), and there is 1 view.

- **Identity & access:** `user_profile`, `roles`, `user_roles`, `admin_users`, `tenants`
- **Wealth planner:** `user_networth`\*, `user_financialgoals`\*, `goal_templates`\*, `user_firenumber`\*, `user_budgets`, `user_emergency_fund`, `user_insurance_policies`, `user_insurance_calculations`, `user_investments`, `user_taxplanner`, `saved_plans`, `user_financial_insights`
- **Commerce:** `recommendation_types`, `recommendations`, `cart_items`, `purchases`, `coupons`, `coupon_usage`
- **Wallet:** `user_wallets`, `wallet_transactions`, view `wallet_user_info`
- **Content:** `blogs`, `faqs`
- **Enums:** gender, marital status, employment/employer type, income frequency, risk appetite, investment style, goal type (12 values), goal priority, goal duration

\* No migration exists in the repo for these tables.

## 3. Business logic worth preserving

- **Calculators:** the formulas for all ~30 tools, including inflation adjustment, step-up SIP, the FIRE 4% rule and safe withdrawal rate, EMI/debt avalanche, HRA exemption, and capital gains holding periods.
- **Tax engine:** old vs. new regime slabs (individual/senior/super-senior), 87A rebate, cess, deduction limits (80C/80D/…), regime comparison, advance-tax quarterly schedule, and a rule-based saving recommendation engine.
- **Insurance needs:** separate life (HLV/expense-based), health, accident and vehicle cover models, with gap vs. existing policies.
- **Emergency fund:** target months adjusted by job stability, dependents, insurance and debt, plus an adequacy score.
- **Goal templates:** 12 goal types with default amount, timeline and priority.
- **Insights:** a rule-based insights generator (strengths, areas to improve, nudges), an optional GPT-4o summary cached for 7 days, and a structured shape (`summary`, `strengths`, `areas_for_improvement`, `personalized_insights`, `nudges_and_recommendations`).
- **Coupons:** percentage discount capped by `max_discount_amount`, open or user-specific (email allow-list), max usage, expiry.
- **Wallet:** credit/debit/adjustment semantics and 8-character human-readable transaction IDs.

## 4. Critical issues (must not be carried over)

| # | Severity | Finding |
|---|---|---|
| S1 | **Critical** | **Privilege escalation.** RLS on `roles`, `user_roles` and `admin_users` is `FOR ALL TO authenticated USING (true)`. Any signed-in user can grant themselves Admin or Super Admin. The same open policy covers recommendations, blogs, FAQs and recommendation types. |
| S2 | **Critical** | **IDOR in edge functions.** `get-dashboard-data` and `get-user-financial-summary` read `user_id` from the request body and query with the **service-role key**, with no JWT check. Anyone can fetch any user's full financial profile and trigger paid LLM calls. |
| S3 | **Critical** | **Free purchases.** Checkout runs entirely client-side. The client inserts `purchases` with `payment_status='completed'` by default, the wallet balance check happens in the browser, and the wallet is never debited (*"In a real implementation, wallet debit would happen server-side"*). |
| S4 | High | `get_user_wallet_kpis(p_user_id)` is `SECURITY DEFINER` and accepts any user ID, so one user can read another's wallet. `increment_coupon_usage` is callable by clients, which allows coupon-count tampering. |
| S5 | High | Admin access is enforced only by a client-side route guard (`useAdminAccess`). There are two parallel admin concepts (`admin_users` vs. `user_roles`). |
| S6 | Medium | Wallet balance is mutated by a trigger with no ledger invariants. `adjustment` overwrites the balance. `numeric(10,2)` caps at ₹99,999,999.99. There is no idempotency. |
| S7 | Medium | LLM prompt is sent raw PII and financial data. Output is parsed with `JSON.parse` and no schema validation. Errors are swallowed and console logs contain user IDs. |
| S8 | Medium | Tenancy is half-built: `user_profile.tenant_id` is `text` with no FK, and `coupons.tenant_id` has no FK. |

## 5. Architecture and code-quality issues

- Schema drift: 4 tables have no migrations.
- Duplicated features: 2 tax planners, 2 budget builders, 2 emergency-fund modules, 2 insurance-cover modules, and duplicate net-worth/FIRE in "tools" vs. "wealth planner".
- All financial math runs in the browser and is untested (no test files at all).
- Single-row JSONB blobs (`assets`, `liabilities`, `input_data`) prevent history, querying and validation.
- Tax rules are hard-coded constants for one FY, with no versioning. Today's date is 2026-10-10, so FY 2026-27 rules must be checked.
- The UI is built from Card, CardContent and Button primitives. These are the graph's top "god nodes" (329/326/254 edges), with weak feature cohesion (0.04–0.11) and no shared result or chart components across the 30 tools.
- `react-router-dom`, `localStorage` bits, and `console.log` debugging are spread throughout.

## 6. Mapping to the target structure

| Legacy | Target backend module | Target frontend feature |
|---|---|---|
| user_profile, roles, admin_users | `users`, `platform/` (auth, RBAC, audit) | `auth`, `profile` |
| user_networth (+ investments, policies as assets) | `assets`, `liabilities`, `net_worth` | `net-worth` |
| user_investments | `investments` | `investments` |
| SIP/lumpsum/goal-SIP/CAGR tools | `sip_planner` (+ shared `calculators`) | `sip-planner` |
| user_financialgoals, goal_templates, FIRE, emergency fund, education, retirement | `goal_planning` | `goal-planning` |
| debt repayment tool | `loan_planner` (new: EMI, prepayment, avalanche/snowball) | `loan-planner` |
| user_taxplanner (both planners merged), HRA, capital gains, tax saving | `tax_planner` (FY-versioned rules) | `tax-planner` |
| get-user-financial-summary + insights | `ai/` (Agno agents behind a gateway) | `ai-copilot`, `dashboard` |
| budgets, insurance, wallet, marketplace, blogs/FAQs, tenants | **Scope decision pending** | |
