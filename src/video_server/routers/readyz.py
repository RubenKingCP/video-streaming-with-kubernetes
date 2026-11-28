from fastapi import APIRouter
from fastapi.responses import Response

from video_server import config

router = APIRouter(tags=["readyz"])


# Return that the server is ready
@router.get("/readyz")
async def check_ready():
    if not config.VIDEOS_DIR.is_dir():
        return Response(status_code=503, content="Videos directory not found")
    if not any(config.VIDEOS_DIR.glob("*/manifest.json")):
        return Response(status_code=503, content="No videos found")
    return Response(status_code=200, content="Ready")
