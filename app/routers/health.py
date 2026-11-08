from fastapi import APIRouter
from fastapi.responses import JSONResponse

from config import INSTANCE_NAME, VIDEOS_DIR

router = APIRouter(prefix="/health", tags=["health"])


def videos_available() -> bool:
    """True if at least one finished video (a folder with index.m3u8) exists."""
    return VIDEOS_DIR.is_dir() and any(VIDEOS_DIR.glob("*/index.m3u8"))


# Liveness: if the process can answer at all, it is alive.
# Kubernetes restarts the container when this fails.
@router.get("/live")
async def live():
    return {"status": "alive", "instance": INSTANCE_NAME}


# Readiness: can this instance actually serve videos?
# 503 makes Kubernetes stop sending traffic to the Pod (without restarting it),
# e.g. when the video volume is empty or not mounted.
@router.get("/ready")
async def ready():
    if videos_available():
        return {"status": "ready", "instance": INSTANCE_NAME}
    return JSONResponse(
        {"status": "not ready", "reason": "no videos found", "instance": INSTANCE_NAME},
        status_code=503,
    )
