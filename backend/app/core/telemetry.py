"""OpenTelemetry wiring.

Metrics are always on and exposed for Prometheus at /metrics (API only). Traces are exported only when
OTEL_EXPORTER_OTLP_ENDPOINT is set, so local dev and tests pay nothing for them. Sampling and exporter
headers come from the standard OTEL_* variables (OTEL_TRACES_SAMPLER, OTEL_EXPORTER_OTLP_HEADERS).
"""

import os

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.config import get_settings
from app.core.db import engine

# Stable HTTP semantic conventions: http_server_request_duration_seconds rather than the legacy ms metric.
os.environ.setdefault("OTEL_SEMCONV_STABILITY_OPT_IN", "http")

_configured = False


def configure_telemetry(service_name: str, *, metrics_endpoint: bool) -> None:
    """Set the global providers and instrument libraries. Safe to call more than once per process."""
    global _configured
    if _configured:
        return
    _configured = True
    s = get_settings()
    resource = Resource.create(
        {"service.name": service_name, "service.version": "1.0.0", "deployment.environment": s.environment}
    )

    if metrics_endpoint:
        metrics.set_meter_provider(
            MeterProvider(resource=resource, metric_readers=[PrometheusMetricReader()])
        )

    if s.otel_exporter_otlp_endpoint:
        provider = TracerProvider(resource=resource)
        endpoint = f"{s.otel_exporter_otlp_endpoint.rstrip('/')}/v1/traces"
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)

    # Also wraps create_async_engine, so the worker's per-task engines are traced too.
    # ponytail: the instrumentor's pin stops at SQLAlchemy < 2.1 but it only uses the stable event API
    # (covered by test_telemetry). Drop skip_dep_check once a release widens the pin.
    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine, skip_dep_check=True)
    RedisInstrumentor().instrument()
    HTTPXClientInstrumentor().instrument()  # LiteLLM calls to the model provider
    CeleryInstrumentor().instrument()  # type: ignore[no-untyped-call]  # links a queued task's span to the request that queued it


def instrument_app(app: FastAPI) -> None:
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/healthz$,/readyz$,/metrics$")
