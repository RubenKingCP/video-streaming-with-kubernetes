# Mimetypes
import mimetypes

# Collections
from collections.abc import Awaitable, Callable

import uvicorn

# Fastapi
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Prometheus Client
from prometheus_client import Counter, Histogram, make_asgi_app

from video_server.config import STATIC_DIR, VIDEOS_DIR

# Common
from video_server.routers import healthz, readyz, videos

# HLS CONTENT TYPES
mimetypes.add_type("application/vnd.apple.mpegurl", ".m3u8")
mimetypes.add_type("video/mp2t", ".ts")

# Prometheus Metrics
SKIP_PATHS = {"/healthz", "/readyz"}

REQUEST_COUNT = Counter(
    "video_server_requests_total",
    "Total HTTP requests, by method, route group and status.",
    ["method", "route", "http_status"],
)
REQUEST_LATENCY = Histogram(
    "video_server_request_duration_seconds",
    "HTTP request latency in seconds, by method and route group.",
    ["method", "route"],
)


app = FastAPI()

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/hls", StaticFiles(directory=VIDEOS_DIR, check_dir=False), name="videos")

# Mount Prometheus metrics endpoint
app.mount("/metrics", make_asgi_app(), name="metrics")


# Include routers
app.include_router(videos.router)
app.include_router(healthz.router)
app.include_router(readyz.router)


@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


@app.middleware("http")
async def metrics_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    path = request.url.path
    if path.startswith("/metrics") or path in SKIP_PATHS:
        return await call_next(request)

    endpoint = path_group(path)
    with REQUEST_LATENCY.labels(request.method, endpoint).time():
        response = await call_next(request)
    REQUEST_COUNT.labels(request.method, endpoint, str(response.status_code)).inc()
    return response


def path_group(path: str) -> str:
    if path.endswith(".m3u8"):
        return "/hls/playlist"
    elif path.endswith(".ts"):
        return "/hls/segment"
    elif path == "/videos" or path.startswith("/videos/"):
        return "/videos"
    elif path.startswith("/static/"):
        return "/static"
    elif path == "/":
        return "/"
    else:
        return "other"


def start():
    uvicorn.run("video_server.main:app", reload=True)


if __name__ == "__main__":
    start()
