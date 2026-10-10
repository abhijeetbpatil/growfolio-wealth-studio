from fastapi import APIRouter, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import SessionFactory
from app.core.logging import configure_logging
from app.core.redis import redis
from app.core.telemetry import configure_telemetry, instrument_app
from app.models import ROUTERS
from app.shared.errors import register_error_handlers
from app.shared.middleware import RequestContextMiddleware


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    configure_telemetry("growfolio-api", metrics_endpoint=True)
    app = FastAPI(
        title=s.app_name,
        version="1.0.0",
        docs_url=None if s.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if s.is_production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    instrument_app(app)

    api = APIRouter(prefix="/api/v1")
    for r in ROUTERS:
        api.include_router(r)
    app.include_router(api)

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    async def readyz() -> dict[str, str]:
        async with SessionFactory() as session:
            await session.execute(text("select 1"))
        await redis.ping()
        return {"status": "ready"}

    # Prometheus scrape target. The web container only proxies /api, so this stays off the public site;
    # keep the API port itself private in production.
    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
