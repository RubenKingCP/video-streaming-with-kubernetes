# Pathlib
from pathlib import Path

# Fastapi
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn



# STATIC AND VIDEOS LOCATIONS
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"



app = FastAPI()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/videos/{video_id}")
async def get_video(video_id: int):
    return {"video_id": video_id}

def start():
    uvicorn.run("main:app", reload=True)

if __name__ == "__main__":
    start()