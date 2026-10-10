# Commerce

Phase 6 covers the paid side of Growfolio:

| Feature | Where | What it does |
|---|---|---|
| **Smart Picks** | `/marketplace` | Paid investment research, grouped into shelves. Buyers unlock the research notes. |
| **Cart and checkout** | `/marketplace/cart` | Up to 20 picks, one optional coupon, paid from the wallet. |
| **Purchases** | `/marketplace/purchases` | The user's orders. Bought picks stay readable after they stop being sold. |
| **Wallet** | `/wallet` | The user's balance and statement. |
| **Admin** | `/admin/{tenants,catalogue,coupons,wallets,sales}` | Tenants, the catalogue, coupons, wallet funding and the sales dashboard. |

There is **no payment gateway**. Wallets are funded only by admins (a credit entry), as in the legacy app.
Adding a gateway later means one new entry kind posted by a webhook handler. The checkout path stays as it is.

Code:

```
backend/app/modules/marketplace/
  domain/pricing.py        pure pricing, coupon and allocation rules
  application/catalog.py   shelves and picks (shopper + admin)
  application/orders.py    cart, checkout, purchases
  application/coupons.py   coupon admin
  application/sales.py     sales report and order list
  api/router.py            /marketplace, /admin/marketplace, /admin/sales
backend/app/modules/wallet/
  domain/ledger.py         entry kinds, references, the movement rule
  application/service.py   lock_wallet, post_entry, admin entries, CSV export
  api/router.py            /wallet, /admin/wallets
backend/app/platform/tenancy/admin_router.py   /admin/tenants
frontend/src/features/{marketplace,wallet,admin-tenants}/
```

Migration: `backend/alembic/versions/20261010_f44fcb67e5af_commerce.py`.

## Tables

| Table | Notes |
|---|---|
| `tenants` | White-label tenants. Every user, shelf, pick, coupon and wallet belongs to one. |
| `recommendation_types` | Shelves (SIP, stock, IPO, gold, government bond, assets). Name is unique per tenant. |
| `recommendations` | Picks: list price, offer price, publish and expiry dates, and premium fields (instrument, research notes, links). |
| `cart_items` | One row per user and pick. |
| `coupons` | Percent off, optional cap, optional use limit, expiry, optional email allow-list. Code is unique per tenant. |
| `coupon_redemptions` | One row per order that used a coupon. Unique on (coupon, user): **one use per user**. |
| `orders`, `order_items` | What was bought, at what price. Items carry the list price, the offer price and what was actually paid after the coupon. |
| `wallets` | One per user. Holds the cached balance, which always equals the last entry's `balance_after`. |
| `wallet_entries` | The append-only ledger. |

Money columns are `numeric(18,2)` (`core/db.py`). The legacy app used `numeric(10,2)`, which capped at about ₹10 crore.

## Who sees what

| Permission | User | Tenant admin | Super admin | Pages |
|---|---|---|---|---|
| (signed in) | ✓ | ✓ | ✓ | Smart Picks, cart, purchases, wallet |
| `catalog.manage` | | ✓ | ✓ | Admin › Catalogue, Admin › Coupons |
| `wallet.manage` | | ✓ | ✓ | Admin › Wallets |
| `sales.read` | | ✓ | ✓ | Admin › Sales |
| `tenants.manage` | | | ✓ | Admin › Tenants |

- Every check runs on the server (`require(Permission.…)`). The frontend route guards only hide pages.
- A tenant admin works only on their own tenant. A super admin can pick any tenant (`tenant_id` query
  parameter, `TenantPicker` in the UI). Another tenant's row returns 404, not 403.
- Shoppers only ever see their own tenant's catalogue, their own cart, orders and wallet.

## Pricing (`domain/pricing.py`)

Pure functions with no I/O, so the cart preview and checkout can't disagree.

- **Prices always come from the database** at the moment of pricing. The client never sends a price.
- **Coupon discount:** `subtotal × percent_off / 100`, rounded half-up to the paisa, capped at `max_discount`,
  and never more than the subtotal.
- **Allocation:** the discount is spread across lines in proportion to price, so per-item revenue adds up to
  the order total exactly. Rounding leftovers go to the most expensive line.
- **Quote:** list total, savings (list minus offer), subtotal, coupon discount, total, and what each line costs.

## Coupons

- **Eligibility** (`coupon_problem`), checked in this order:
  1. switched off or not on the allow-list → "This coupon code isn't valid";
  2. past `expires_on` → "This coupon has expired";
  3. already used by this user → "You've already used this coupon";
  4. `uses ≥ max_uses` → "This coupon has been fully used".
- Unknown, inactive and not-for-you codes share one message, so codes can't be probed.
- Coupon checks in the cart preview are rate-limited to **30 per user per 10 minutes** (Redis).
- At checkout the coupon row is locked `FOR UPDATE`, so two buyers can't both take the last use.
- `uses` only changes inside checkout. The legacy app let clients call `increment_coupon_usage` directly.
- The code can't be changed after creation. Allow-list emails are stored lowercased.

## Checkout (`application/orders.py`)

`POST /api/v1/marketplace/checkout` with an `Idempotency-Key` header and body `{coupon_code, expected_total}`.
Everything below runs in **one database transaction**:

1. Lock the buyer's wallet (`SELECT … FOR UPDATE`).
2. **Idempotency:** if an order with this key exists for this user, return it. A retried request waits for the
   first one, then gets its order back. The money moves once.
3. Load the cart, leaving out picks that are no longer on sale or already owned (the cart preview drops them
   the same way). Nothing left → 400 `cart_empty`.
4. Re-price from the database. Lock and validate the coupon → 400 `coupon_invalid` with the reason.
5. **Price guard:** if the total differs from `expected_total` (what the user saw), return 409
   `price_changed` with `details.total`. The UI shows the new total and asks again, so nobody pays a price they
   didn't see.
6. If the total is above zero, post a `purchase` entry to the ledger. Not enough money → 400
   `insufficient_funds`.
7. Write the order and its items, the coupon redemption, and bump `uses`.
8. Clear the cart and write the audit row `marketplace.order_placed`.

The legacy app did all of this in the browser and never debited the wallet (audit finding S3).

**Premium content** (instrument, research notes, links) is returned only to buyers. Buyers keep access after a
pick stops being sold. For everyone else, an expired or switched-off pick returns 404.

## Wallet ledger (`domain/ledger.py`)

- **Append-only.** Entries are never edited or deleted. A mistake is fixed with another entry.
- Each entry has a signed `amount`, the `balance_after`, a reason, and an 8-character reference from an
  alphabet without look-alikes (no 0/O/1/I/L).
- **Kinds:** `credit`, `debit` and `adjustment` (admin only), and `purchase` (checkout only).
- **Adjustment** takes the *target balance*. The ledger stores the difference, so the history still adds up.
  The legacy app overwrote the balance.
- `movement()` rejects zero-change entries, negative amounts and anything that would take the balance below zero.
- All writes happen under the wallet row lock.
- Admin entries need an `Idempotency-Key`. Replaying a key returns the first entry. The admin form keeps
  its key across a network failure, so a retry can't post twice. It gets a fresh key once the server has
  answered.
- Every admin entry is audited (`wallet.credit`, `wallet.debit`, `wallet.adjustment`) with the actor, user and
  amount. CSV exports are audited too (`wallet.exported`).

**Known gap:** an admin can post entries to their own wallet. Blocking self-entries, or requiring a second
admin, is a policy decision that has not been made yet.

## Admin pages

- **Catalogue:** shelves and picks. A shelf with picks can't be deleted; switch it off instead. A pick that
  has been bought can't be deleted either. Deleting a pick removes it from carts.
- **Coupons:** status shows as Switched off, Expired, Used up or Usable.
- **Wallets:** totals (held, added, spent, wallets with money), search, an "only wallets with money" filter, and
  **CSV export** (`/admin/wallets/export.csv`). The legacy app exported Excel. CSV opens in Excel and needs no
  new library.
- **Sales:** revenue, orders, customers, items sold, average order and coupon discounts for a date range, plus a
  revenue-by-day chart, best sellers and the order list.
  - Days are bucketed in **Asia/Kolkata** (`REPORT_TZ`), so a 23:30 IST order counts on the right day.
  - The default range is the last 30 days. The longest is 366 days; anything else returns 400 `invalid_range`.
  - Revenue uses each item's paid amount, after the coupon.
- **Tenants:** create, rename, switch on or off. Super admins only.

All admin writes are audited: `catalog.type_*`, `catalog.recommendation_*`, `catalog.coupon_*`, `wallet.*` and
`tenant.*`. Each row carries the actor, the tenant and the request id.

## Sample data

`python -m app.seed` adds a sample catalogue to a tenant with no shelves yet: a few picks per shelf, marked
"Sample content… Not investment advice", and a `WELCOME10` coupon (10% off, up to ₹200, valid for a year).
The demo user gets a one-time ₹5,000 starter credit. Real funding is an admin credit.

## Frontend routes

| Route | Page |
|---|---|
| `/marketplace` | Shelves, filters (shelf, category, sort) and pick cards. Search state lives in the URL. |
| `/marketplace/$id` | Pick detail. Shows the premium content once bought. |
| `/marketplace/cart` | Cart, coupon, wallet shortfall warning and a confirm step before paying. |
| `/marketplace/purchases` | Orders. |
| `/wallet` | Balance and statement, filterable by kind. |
| `/admin/catalogue`, `/admin/coupons`, `/admin/wallets`, `/admin/wallets/$userId`, `/admin/sales`, `/admin/tenants` | Admin pages, each behind its own permission. |

The sales chart (recharts) is lazy-loaded with the page.

## Not built

- A payment gateway (see above).
- Tenant themes (`theme_name` is stored but no UI uses it yet).
- Refunds as a flow. An admin credit covers them today, with the reason on the statement.
