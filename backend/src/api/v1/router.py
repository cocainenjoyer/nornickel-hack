"""Агрегирующий роутер API v1."""

from fastapi import APIRouter

from src.api.v1 import documents, graph, hypotheses

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(documents.router)
api_router.include_router(hypotheses.router)
api_router.include_router(graph.router)
