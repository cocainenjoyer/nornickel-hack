"""
GET    /graph/subgraph?entity_name=...            — подграф для визуализации.
DELETE /graph/relationship?source=&target=&type=  — удаление связи (экспертная корректировка).
GET    /graph/stats                               — счётчики графа.
"""

import logging

from fastapi import APIRouter, HTTPException, Query

from src.graph.backend import get_backend
from src.schemas.graph import Subgraph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/graph", tags=["graph"])

_ALLOWED_RELS = {"INCREASES", "DECREASES", "CONTAINS", "AFFECTS"}


@router.get("/subgraph", response_model=Subgraph)
async def get_subgraph(
    entity_name: str = Query(..., description="Имя сущности-центра"),
    max_hops: int = Query(1, ge=1, le=3),
) -> Subgraph:
    """Подграф вокруг сущности (nodes + edges) для визуализации на фронтенде."""
    backend = get_backend()
    data = backend.get_subgraph(entity_name, max_hops=max_hops)
    return Subgraph(**data)


@router.delete("/relationship")
async def delete_relationship(
    source: str = Query(...),
    target: str = Query(...),
    type: str = Query(..., description="INCREASES|DECREASES|CONTAINS|AFFECTS"),
) -> dict:
    """Физическое удаление ошибочной связи из графа."""
    if type not in _ALLOWED_RELS:
        raise HTTPException(status_code=400, detail=f"Недопустимый тип связи: {type}")
    backend = get_backend()
    removed = backend.delete_relationship(source, target, type)
    return {"removed": removed, "source": source, "target": target, "type": type}


@router.get("/stats")
async def get_stats() -> dict:
    """Счётчики узлов/связей/документов/чанков в графе."""
    return get_backend().count_graph()
