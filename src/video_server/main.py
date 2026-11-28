# Mimetypes
import mimetypes

import uvicorn

# Fastapi
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from video_server.config import STATIC_DIR, VIDEOS_DIR

# Common
from video_server.routers import healthz, readyz, videos

# HLS CONTENT TYPES
mimetypes.add_type("application/vnd.apple.mpegurl", ".m3u8")
mimetypes.add_type("video/mp2t", ".ts")


app = FastAPI()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/hls", StaticFiles(directory=VIDEOS_DIR, check_dir=False), name="videos")

app.include_router(videos.router)
app.include_router(healthz.router)
app.include_router(readyz.router)


@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


def start():
    uvicorn.run("main:app", reload=True)


if __name__ == "__main__":
    start()
