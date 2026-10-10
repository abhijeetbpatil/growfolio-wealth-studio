from httpx import AsyncClient


async def test_metrics_expose_request_latency_by_route_template(client: AsyncClient) -> None:
    await client.get("/api/v1/content/blog/no-such-post")
    r = await client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    lines = [ln for ln in r.text.splitlines() if ln.startswith("http_server_request_duration_seconds_count")]
    # Labelled by the route template, never the raw path, so slugs and ids can't explode cardinality.
    assert any('http_route="/api/v1/content/blog/{slug}"' in ln for ln in lines), lines
    assert not any("no-such-post" in ln for ln in lines)
    # Probes and the scrape itself stay out of the request metrics.
    assert not any('"/metrics"' in ln or '"/healthz"' in ln for ln in lines)
