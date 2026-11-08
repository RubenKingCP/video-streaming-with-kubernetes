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
VIDEOS_DIR = STATIC_DIR / "media/rendered"


app = FastAPI()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/rendered", StaticFiles(directory=VIDEOS_DIR), name="rendered")

@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")



def start():
    uvicorn.run("main:app", reload=True)

if __name__ == "__main__":
    start()