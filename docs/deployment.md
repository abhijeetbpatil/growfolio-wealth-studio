# Deployment

Growfolio ships as two images and a few runtime roles. `docker-compose.yml` is a working reference for wiring them together. The same images run on any container platform (ECS, Cloud Run, Kubernetes, a VM with Compose).

## What you deploy

| Image | Built from | Runs as | Roles |
|---|---|---|---|
| `growfolio-api` | `backend/Dockerfile` | uid 10001, read-only code | **api** (`uvicorn`, port 8000), **worker** (`celery … worker`), **beat** (`celery … beat`), **migrate** (one-off job) |
| `growfolio-web` | `frontend/Dockerfile` | nginx-unprivileged, port 8080 | Serves the SPA and proxies `/api/` to the API |

You also need:

- **PostgreSQL 16+** (managed is best: backups and point-in-time recovery come with it);
- **Redis 7+** for rate-limit counters and the Celery broker;
- an **SMTP relay** for password-reset emails;
- a **TLS-terminating load balancer or reverse proxy** in front of the web container;
- optionally, an **OTLP endpoint** for traces and a **Prometheus** to scrape metrics.

Build and tag the images with the commit SHA. Never deploy `latest`:

```bash
docker build -t registry.example.com/growfolio-api:$GIT_SHA ./backend
```

```bash
docker build -t registry.example.com/growfolio-web:$GIT_SHA ./frontend
```

## Configuration and secrets

- Every backend role reads the same environment. [environment.md](environment.md) lists every variable.
- Set `ENVIRONMENT=production`. The API then refuses to start with a weak `JWT_SECRET` or `COOKIE_SECURE=false`, and it hides `/docs` and `/openapi.json`.
- Inject `JWT_SECRET`, `DATABASE_URL`, `OPENAI_API_KEY` and SMTP credentials from your platform's secret store. Don't bake them into images or commit them.
- Leave `SEED_DEMO_*` unset. Set `SEED_ADMIN_*` for the first deploy only, sign in, change the password, then remove them.
- The web image has no configuration. It proxies `/api/` to the host `gws-api:8000`. If your API service has another name, change `proxy_pass` in `frontend/nginx.conf` and rebuild.

## Order of a release

1. **Back up** the database if the release drops or rewrites data. See [Backups](#backups).
2. **Migrate:** run the API image once as a job. It must exit 0 before anything else rolls out:

   ```bash
   docker run --rm --env-file prod.env registry.example.com/growfolio-api:$GIT_SHA sh -c "alembic upgrade head && python -m app.seed"
   ```

   Migrations are written to work with the old and new code at once. See [database-migrations.md](database-migrations.md#zero-downtime-changes).
3. **Roll out** the api and worker, then beat, then web. Rolling updates are safe: the API is stateless, and money-moving requests are idempotent.
4. **Check** that `/readyz` is 200 on the new API tasks, the error ratio in Grafana is flat, and sign-in works.

## Running each role

### API

- **One uvicorn process per container.** Scale by adding containers, not workers per container: the platform then restarts, health-checks and load-balances each one.
- Health checks:
  - **liveness:** `GET /healthz`. It answers whenever the process is up. The image's `HEALTHCHECK` uses it.
  - **readiness:** `GET /readyz`. It checks Postgres and Redis. Point the load balancer at it, so a task that loses its database stops getting traffic instead of being restarted.
- **Client IPs:** login throttling and audit rows use the client IP, which uvicorn takes from `X-Forwarded-For` only when the request comes from an address in `FORWARDED_ALLOW_IPS`. Set it to your proxy's IP or subnet. `*` is safe only when the API is unreachable except through your proxy, as in Compose.
- **Timeouts:** AI calls can take up to `AI_REQUEST_TIMEOUT_SECONDS` (60). Keep every proxy's read timeout above it. The bundled nginx uses 90 seconds.

### Worker and beat

- Run as many workers as the email and insight load needs. Their healthcheck is `celery inspect ping`.
- **Run exactly one beat.** Two beats schedule every job twice. Beat keeps its schedule in `/tmp`, so it needs no volume.

### Web

- The container listens on 8080 and answers `GET /healthz` itself.
- It sends `Content-Security-Policy`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` and `X-Content-Type-Options`. Add **`Strict-Transport-Security`** at your TLS proxy. It doesn't belong in an image that may also be served over plain http locally.
- Hashed `/assets/` are cached forever and `index.html` never is, so a new release reaches users on their next navigation.

## Observability

### Metrics

- The API serves Prometheus metrics at `/metrics`: request rate, latency histograms per route template, in-flight requests, DB pool usage and Python runtime stats.
- **Keep `/metrics` private.** The bundled nginx doesn't proxy it. Scrape each API task directly on port 8000 from inside the network, using your platform's service discovery.
- The Grafana dashboard in `infra/observability/grafana/dashboards/growfolio-api.json` works against any Prometheus with the same job name (`growfolio-api`). Import it, or mount the provisioning folder as Compose does.

### Traces

- Set `OTEL_EXPORTER_OTLP_ENDPOINT` to an OTLP/HTTP endpoint, such as an OpenTelemetry Collector, Grafana Tempo, Honeycomb or Datadog. Add `OTEL_EXPORTER_OTLP_HEADERS` for vendor auth.
- The API and the worker both export spans for HTTP requests, SQL, Redis, outgoing httpx calls (including the model provider) and Celery tasks. A request that queues a task shows up as one trace.
- **Sample** under real traffic: `OTEL_TRACES_SAMPLER=parentbased_traceidratio` and `OTEL_TRACES_SAMPLER_ARG=0.1`.
- No collector container ships with Compose. Locally, metrics and `trace_id` in the logs cover debugging, and in production your tracing backend or its agent is the collector.

### Logs

- Every role logs JSON lines to stdout with `request_id` and, inside a span, `trace_id`, so a log line links to its trace.
- Ship stdout with your platform's log driver. Health checks and `/metrics` aren't logged.

### What to alert on

| Signal | Suggested threshold |
|---|---|
| API server error ratio | above 2% for 5 minutes |
| API p95 latency | above 1 second for 10 minutes, AI routes excluded |
| `up{job="growfolio-api"}` | any target down for 2 minutes |
| DB pool in use | at the pool size for 5 minutes |
| `/readyz` failing | on every task |
| AI cost | from the admin AI usage page, against your monthly budget |

## Backups

The database is the only stateful part. Redis holds only counters and queued jobs, which are safe to lose.

- **Use point-in-time recovery** if your database is managed (RDS, Cloud SQL, Azure, Neon and the like). Keep at least 7 days and test a restore every quarter.
- **Self-hosted:** take a nightly logical dump and copy it off the host:

  ```bash
  pg_dump --format=custom --no-owner "$DATABASE_URL_SYNC" > growfolio-$(date +%F).dump
  ```

  `DATABASE_URL_SYNC` is the plain `postgresql://` form of `DATABASE_URL`, without `+asyncpg`. Restore into an empty database with `pg_restore --no-owner -d <url> growfolio-<date>.dump`, then run `alembic upgrade head`.
- **Take an extra backup right before** any release whose migration drops or rewrites data.
- `wallet_entries` and `audit_logs` are append-only ledgers, so a restore loses everything after the backup. Prefer point-in-time recovery over nightly dumps once real money moves.

## Rolling back

- **Code only:** redeploy the previous image tag. Each migration works with the code before it, so this is always safe.
- **Code and schema:** roll back the code first, then run `alembic downgrade <revision>` from the previous image only if the new schema actually breaks it. Read the downgrade first, because dropping a column drops its data. Usually a fix-forward release is safer.
- **Data loss or corruption:** restore from point-in-time recovery to a new database, check it, then switch `DATABASE_URL`.

## Security checklist

- [ ] `ENVIRONMENT=production`, a fresh 48-byte `JWT_SECRET`, and `COOKIE_SECURE=true`
- [ ] TLS everywhere, with HSTS at the edge
- [ ] `CORS_ORIGINS=[]` unless the SPA lives on another origin
- [ ] `FORWARDED_ALLOW_IPS` set to your proxy, not `*`, unless the API is private
- [ ] `/metrics`, Postgres and Redis reachable only on the private network
- [ ] Redis with a password (`redis://:password@host:6379/0`) or network-isolated
- [ ] `SEED_DEMO_*` unset, and the seeded admin password changed
- [ ] Grafana's admin password changed, and Grafana not public
- [ ] Database backups or point-in-time recovery switched on and a restore tested
- [ ] The OpenAI key scoped to this project, with a spending limit
- [ ] Alerts wired to someone who will read them
