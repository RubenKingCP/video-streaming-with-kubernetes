from fastapi import APIRouter

router = APIRouter(prefix="/health", tags=["health"])

# Return thta the server is healthy
@router.get("")
async def check_health():
    return {"status": "ok"}