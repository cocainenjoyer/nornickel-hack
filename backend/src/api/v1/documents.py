"""Эндпоинты для работы с документами."""

import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, UploadFile, status
from typing import Annotated, List

from src.api.dependencies import IndexingServiceDep
from src.schemas.document import DocumentUploadResponseSchema, TaskStatusResponseSchema
from src.exceptions import TaskNotFoundException
from src.logger import setup_logger

logger = setup_logger(__name__)

router = APIRouter(tags=["documents"])

# Разрешенные MIME-типы
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.post(
    "/upload",
    response_model=DocumentUploadResponseSchema,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Загрузка и индексация документов",
)
async def upload_documents(
    request: Request,
    background_tasks: BackgroundTasks,
    indexing_service: IndexingServiceDep,
    files: List[UploadFile] = File(description="Files to upload"),
) -> DocumentUploadResponseSchema:
    """
    Загрузка PDF, DOCX, XLSX файлов для извлечения знаний.
    Возвращает task_id для отслеживания статуса.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    file_data_list: list[tuple[bytes, str, str]] = []
    filenames: list[str] = []

    for file in files:
        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type: {file.content_type}. Allowed: PDF, DOCX, XLSX",
            )
        
        file_bytes = await file.read()
        file_data_list.append((file_bytes, file.filename or "unknown", file.content_type))
        filenames.append(file.filename or "unknown")

    task_id = str(uuid.uuid4())
    
    # Инициализация task_store, если его нет
    if not hasattr(request.app.state, "task_store"):
        request.app.state.task_store = {}
        
    request.app.state.task_store[task_id] = {
        "task_id": task_id,
        "status": "queued",
        "stats": None,
    }

    # Запуск фоновой задачи
    background_tasks.add_task(
        indexing_service.process_batch,
        files=file_data_list,
        task_id=task_id,
        task_store=request.app.state.task_store,
    )

    logger.info("Task %s queued for %d files", task_id, len(files))

    return DocumentUploadResponseSchema(task_id=task_id, filenames=filenames)


@router.get(
    "/status/{task_id}",
    response_model=TaskStatusResponseSchema,
    summary="Статус задачи индексации",
)
async def get_task_status(request: Request, task_id: str) -> TaskStatusResponseSchema:
    """Получение статуса фоновой задачи индексации."""
    if not hasattr(request.app.state, "task_store"):
        request.app.state.task_store = {}
        
    task_data = request.app.state.task_store.get(task_id)
    if not task_data:
        raise TaskNotFoundException()

    return TaskStatusResponseSchema(**task_data)
