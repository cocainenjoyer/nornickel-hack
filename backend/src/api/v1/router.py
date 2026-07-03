from fastapi import APIRouter

v1_router = APIRouter()

@v1_router.get("/status")
async def api_status():
    """Статус API v1."""
    return {"status": "ok", "version": "v1"}
