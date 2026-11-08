# Mimetypes
import mimetypes

# Fastapi
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import uvicorn

# Common
from routers import videos, health
from config import STATIC_DIR, VIDEOS_DIR, INSTANCE_NAME
from metrics import metrics_middleware


# HLS CONTENT TYPES
mimetypes.add_type("application/vnd.apple.mpegurl", ".m3u8")
mimetypes.add_type("video/mp2t", ".ts")


app = FastAPI(title="Video Streaming with Kubernetes")


# Every response says which instance (Pod) served it, so load balancing
# across replicas is visible in the browser and in curl -I.
@app.middleware("http")
async def served_by_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Served-By"] = INSTANCE_NAME
    return response


# Registered last so it runs first (outermost) and times the whole request
app.middleware("http")(metrics_middleware)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
# check_dir=False: start even if no videos have been rendered/mounted yet
# (the video list is then empty and /health/ready reports 503 instead of crashing)
app.mount("/rendered", StaticFiles(directory=VIDEOS_DIR, check_dir=False), name="videos")


app.include_router(videos.router)
app.include_router(health.router)


# Prometheus scrapes this endpoint
@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse(STATIC_DIR / "index.html")


def start():
    uvicorn.run("main:app", reload=True)

if __name__ == "__main__":
    start()
