"""Эндпоинты для генерации гипотез."""

import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from src.api.dependencies import InferenceServiceDep
from src.logger import setup_logger
from src.schemas.hypothesis import (
    HypothesisGenerateRequestSchema,
    HypothesisTaskAcceptedSchema,
    HypothesisTaskStatusSchema,
)

logger = setup_logger(__name__)

router = APIRouter(tags=["hypotheses"])


async def _run_hypothesis_generation(
    inference_service,
    request_data: HypothesisGenerateRequestSchema,
    task_id: str,
    task_store: dict,
) -> None:
    """Фоновая задача генерации гипотез."""
    try:
        task_store[task_id]["status"] = "processing"
        logger.info("Hypothesis generation started: %s", task_id)

        result = await inference_service.generate_hypotheses(request_data)

        task_store[task_id]["status"] = "completed"
        task_store[task_id]["result"] = result.model_dump()
        logger.info("Hypothesis generation completed: %s (%d hypotheses)", task_id, result.total)
    except Exception as e:
        logger.error("Hypothesis generation failed: %s — %s", task_id, str(e))
        task_store[task_id]["status"] = "failed"
        task_store[task_id]["error"] = str(e)


@router.post(
    "/generate",
    response_model=HypothesisTaskAcceptedSchema,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Запуск генерации гипотез",
)
async def generate_hypotheses(
    request_body: HypothesisGenerateRequestSchema,
    inference_service: InferenceServiceDep,
    background_tasks: BackgroundTasks,
    request: Request,
) -> HypothesisTaskAcceptedSchema:
    """
    Принимает запрос на генерацию гипотез и запускает пайплайн в фоне.
    Возвращает task_id для отслеживания статуса через GET /hypotheses/status/{task_id}.
    """
    task_id = str(uuid.uuid4())

    if not hasattr(request.app.state, "task_store"):
        request.app.state.task_store = {}

    request.app.state.task_store[task_id] = {
        "task_id": task_id,
        "status": "queued",
        "result": None,
        "error": None,
    }

    background_tasks.add_task(
        _run_hypothesis_generation,
        inference_service=inference_service,
        request_data=request_body,
        task_id=task_id,
        task_store=request.app.state.task_store,
    )

    logger.info("Hypothesis task %s queued for query: %s", task_id, request_body.query)

    return HypothesisTaskAcceptedSchema(task_id=task_id)


@router.get(
    "/status/{task_id}",
    response_model=HypothesisTaskStatusSchema,
    summary="Статус задачи генерации гипотез",
)
async def get_hypothesis_status(
    request: Request,
    task_id: str,
) -> HypothesisTaskStatusSchema:
    """Получение статуса и результата фоновой задачи генерации гипотез."""
    if not hasattr(request.app.state, "task_store"):
        request.app.state.task_store = {}

    task_data = request.app.state.task_store.get(task_id)
    if not task_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    return HypothesisTaskStatusSchema(**task_data)
