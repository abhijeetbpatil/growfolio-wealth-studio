import json
import logging

from httpx import AsyncClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import JsonFormatter

# Tests run without an OTLP endpoint, so no tracer provider is set; install an in-memory one here.
exporter = InMemorySpanExporter()
_provider = TracerProvider()
_provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(_provider)


async def test_requests_and_sql_are_traced_and_logs_carry_the_trace_id(
    client: AsyncClient, session: AsyncSession
) -> None:
    exporter.clear()
    await client.get("/api/v1/content/blog/some-post")
    with trace.get_tracer("test").start_as_current_span("job") as span:
        await session.execute(text("select 1"))
        record = logging.LogRecord("t", logging.INFO, __file__, 1, "hello", None, None)
        line = json.loads(JsonFormatter().format(record))

    spans = exporter.get_finished_spans()
    assert any(s.name == "GET /api/v1/content/blog/{slug}" for s in spans), [s.name for s in spans]
    # SQLAlchemy is instrumented despite its version pin (see skip_dep_check in app.core.telemetry).
    assert any(s.attributes and s.attributes.get("db.statement") == "select 1" for s in spans)
    assert line["trace_id"] == format(span.get_span_context().trace_id, "032x")
