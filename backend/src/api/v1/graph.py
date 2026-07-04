from fastapi import APIRouter, HTTPException, Query, status

from src.api.dependencies import GraphRepoDep

router = APIRouter(tags=["graph"])


@router.delete(
    "/relationship",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_relationship(
    graph_repo: GraphRepoDep,
    source: str = Query(..., description="Имя исходной сущности"),
    target: str = Query(..., description="Имя целевой сущности"),
    type: str = Query(..., description="Тип связи (INCREASES, DECREASES, CONTAINS, AFFECTS)"),
) -> None:
    """Удаление связи между сущностями (экспертная корректировка)."""
    deleted = await graph_repo.delete_relationship(
        source=source,
        target=target,
        rel_type=type,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Связь {source} -[{type}]-> {target} не найдена",
        )
