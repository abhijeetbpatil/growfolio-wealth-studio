# Database migrations

Schema changes go through Alembic, in `backend/alembic`. Models are the source of truth. `app/models.py` imports every model, so `Base.metadata` is complete for autogenerate, and `alembic/env.py` reads the database URL from the app settings (`DATABASE_URL`).

Run every command below from `backend/`.

## Everyday workflow

1. Change or add ORM models in the module's `infrastructure/models.py`. If it's a new module, import its models in `app/models.py`.
2. Generate a revision against an up-to-date local database:

   ```bash
   uv run alembic upgrade head
   ```

   ```bash
   uv run alembic revision --autogenerate -m "short description"
   ```

   Files are named `YYYYMMDD_<rev>_<slug>.py`.
3. **Read the generated file.** Autogenerate misses or mangles:
   - renames, which appear as a drop plus an add and lose data; rewrite them with `op.alter_column(..., new_column_name=...)` or `op.rename_table`;
   - server defaults and `CHECK` constraints, so compare them with the model;
   - data backfills, which you have to write by hand with `op.execute(...)`;
   - enum changes: enums are stored as plain `VARCHAR` and validated by Python `StrEnum`s, so adding a value needs no migration, but removing or renaming one needs a data migration for existing rows.
4. Apply it and confirm that models and schema agree:

   ```bash
   uv run alembic upgrade head
   ```

   ```bash
   uv run alembic check
   ```
5. Write a working `downgrade()`. Every revision so far has one.
6. Run the tests. pytest builds the test database by running `alembic upgrade head`, so the migration itself is exercised:

   ```bash
   uv run pytest -q
   ```

CI runs `alembic upgrade head` then `alembic check` on a fresh Postgres. A model change without a migration fails the build.

## Conventions

- **Naming:** constraints and indexes follow the naming convention in `app/core/db.py` (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`), so names are stable and downgrades can drop them by name.
- **Types:**
  - Primary keys are UUIDs.
  - Money is `NUMERIC(18,2)`, through the `Decimal` annotation. Never use floats for money.
  - Timestamps are `timestamptz`, through the `datetime` annotation.
- **Ownership columns:**
  - User-owned tables have a non-null `user_id` referencing `users.id` with `ON DELETE CASCADE`. Records that must outlive the account don't cascade: `ai_usage.user_id` is `SET NULL`, and `audit_logs.actor_id` has no foreign key at all.
  - Tenant-owned tables have `tenant_id`.
  - Isolation is enforced in queries, so these columns must exist and lead an index, on their own or as the first column of a composite or unique index.
- **Ledgers are append-only.** Never write a migration that updates or deletes `wallet_entries` or `audit_logs` rows. Corrections are new entries.
- **One revision per feature** while it's unreleased. Once a revision has reached any shared environment, never edit it; add a new one.

## Zero-downtime changes

New app containers start while old ones are still serving traffic, so each migration must work with both the old and the new code:

- **Adding:** add nullable columns, or columns with a server default. Make a column `NOT NULL` in a later release, after a backfill.
- **Renaming or removing:** use expand and contract. Release 1 adds the new column and writes to both. Release 2 reads the new column. Release 3 drops the old one.
- **Indexes on big tables:** create them with `postgresql_concurrently=True` inside `with op.get_context().autocommit_block():`.
- **Long backfills** belong in a Celery task or a one-off script, not in a migration that holds locks.

## How migrations run when deploying

- **Docker Compose:** `gws-migrate` runs `alembic upgrade head && python -m app.seed` once. `gws-api`, `gws-worker` and `gws-beat` start only after it exits successfully, so several API replicas never race to migrate.
- **Other platforms:** run the same image as a one-off job before rolling out the new version:

  ```bash
  docker run --rm --env-file .env growfolio-api:<tag> sh -c "alembic upgrade head && python -m app.seed"
  ```

The seed is idempotent and safe on every deploy.

## Rolling back

- **Prefer rolling forward:** ship a new revision that fixes the problem.
- **To undo the last revision:** run `uv run alembic downgrade -1`, then deploy the previous image. Check the downgrade first: dropping a column drops its data.
- **Take a backup before any release** that drops or rewrites data. See [deployment.md](deployment.md#backups).

## Current revisions

| Revision | File | Adds |
|---|---|---|
| `0e239318be40` | `identity_platform` | tenants, users, refresh and reset tokens, audit log |
| `3fd87a96fddd` | `user_profiles` | user profiles |
| `014dd481b92d` | `saved_plans` | saved calculator plans |
| `bbe444b63d1e` | `wealth_planner` | net worth items and snapshots, holdings, goals, insurance policies |
| `96dfe1083a6d` | `tax_planner` | tax plans per financial year |
| `4971c08285ae` | `ai` | insights, conversations, messages, usage |
| `f44fcb67e5af` | `commerce` | catalogue, cart, coupons, orders, wallets, ledger |
| `6da655d49fbc` | `content` | blog posts, FAQs (head) |

## Useful commands

| Task | Command |
|---|---|
| Show the current revision | `uv run alembic current` |
| Show history | `uv run alembic history --verbose` |
| Print SQL without running it (for a DBA review) | `uv run alembic upgrade <from>:<to> --sql` |
| Reset a local database | `docker compose down -v` (drops every volume, including Grafana's), then `docker compose up -d`, then `uv run alembic upgrade head` |
