# Build stage: resolve the locked dependencies into /app/.venv. uv itself stays out of the runtime image.
FROM python:3.13-slim AS build
# A slow network times out on large wheels at uv's 30s default; the cache mount keeps finished
# downloads across a failed build, so a retry resumes rather than starting over.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_HTTP_TIMEOUT=300
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY . .
RUN .venv/bin/python -m compileall -q app

# Runtime stage: code and venv are owned by root and read-only to the non-root app user.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /app /app
USER 10001
EXPOSE 8000
# One uvicorn process per container: scale with replicas, which also keeps /metrics single-process.
# Set FORWARDED_ALLOW_IPS to the reverse proxy's address so client IPs (login throttling, audit) are real.
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
