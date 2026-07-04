from fastapi import APIRouter

from src.api.v1 import documents, graph, hypotheses

v1_router = APIRouter()

v1_router.include_router(documents.router, prefix="/documents")
v1_router.include_router(hypotheses.router, prefix="/hypotheses")
v1_router.include_router(graph.router, prefix="/graph")

@v1_router.get("/status")
async def api_status():
    """Статус API v1."""
    return {"status": "ok", "version": "v1"}
