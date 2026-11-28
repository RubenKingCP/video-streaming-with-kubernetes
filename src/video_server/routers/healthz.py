from fastapi import APIRouter

router = APIRouter(tags=["healthz"])


# Return thta the server is healthy
@router.get("/healthz")
async def check_health():
    return {"status": "ok"}
