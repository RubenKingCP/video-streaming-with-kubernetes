# Mimetypes
import mimetypes

# Fastapi
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

# Common
from routers import videos, health
from config import STATIC_DIR, VIDEOS_DIR


# HLS CONTENT TYPES
mimetypes.add_type("application/vnd.apple.mpegurl", ".m3u8")
mimetypes.add_type("video/mp2t", ".ts")



app = FastAPI()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
# check_dir=False: start even if no videos have been rendered/mounted yet
# (the video list is then empty instead of the server crashing)
app.mount("/rendered", StaticFiles(directory=VIDEOS_DIR, check_dir=False), name="videos")


app.include_router(videos.router)
app.include_router(health.router)

@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")



def start():
    uvicorn.run("main:app", reload=True)

if __name__ == "__main__":
    start()