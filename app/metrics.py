# Prometheus metrics for every HTTP request, exposed at GET /metrics
import time

from fastapi import Request
from prometheus_client import Counter, Gauge, Histogram

# Counter: only goes up. Gauge: goes up and down. Histogram: sorts values into buckets.

# Requests per method, route and status code
REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "path", "status"],
)

# Time until the last byte of the response has been sent
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Time to send the full HTTP response, in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Transfers in progress right now
REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "HTTP requests currently being served",
)

# Bytes sent per route (throughput)
BYTES_SENT_TOTAL = Counter(
    "http_response_bytes_total",
    "Total bytes sent to clients",
    ["path"],
)


def route_label(request: Request) -> str:
    """A low-cardinality label for the request: the route template, not the full URL."""
    path = request.url.path
    # Video files are served by a static mount, so there is no route template:
    # group them by file type instead of one label per segment.
    if path.startswith("/rendered/"):
        if path.endswith(".m3u8"):
            return "/rendered/{id}/index.m3u8"
        if path.endswith(".ts"):
            return "/rendered/{id}/seg_NNN.ts"
        return "/rendered/other"
    if path.startswith("/static/"):
        return "/static"
    route = request.scope.get("route")
    return route.path if route else "unmatched"


async def metrics_middleware(request: Request, call_next):
    # Don't measure the metrics endpoint itself
    if request.url.path == "/metrics":
        return await call_next(request)

    start = time.perf_counter()
    REQUESTS_IN_PROGRESS.inc()
    try:
        response = await call_next(request)
    except Exception:
        REQUESTS_IN_PROGRESS.dec()
        raise

    path = route_label(request)
    REQUESTS_TOTAL.labels(request.method, path, str(response.status_code)).inc()

    # The body is streamed in chunks: count bytes and stop the clock only when
    # the last chunk has been sent (or the client disconnected).
    original_body = response.body_iterator

    async def tracked_body():
        sent = 0
        try:
            async for chunk in original_body:
                sent += len(chunk)
                yield chunk
        finally:
            BYTES_SENT_TOTAL.labels(path).inc(sent)
            REQUEST_DURATION.labels(request.method, path).observe(time.perf_counter() - start)
            REQUESTS_IN_PROGRESS.dec()

    response.body_iterator = tracked_body()
    return response
