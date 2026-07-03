"""
POST /documents/upload   — массовая загрузка PDF/DOCX/XLSX, индексация в фоне.
GET  /documents/status/{task_id} — статус фоновой задачи.
"""

import logging
import os
import tempfile

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from src.services import task_store
from src.services.indexing_service import index_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

_ALLOWED_MIME = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}
_ALLOWED_EXT = {".pdf", ".docx", ".xlsx"}


def _index_files(task_id: str, saved_paths: list[str]) -> None:
    """Фоновая индексация: обрабатывает каждый файл, обновляет статус, чистит temp."""
    task_store.set_status(task_id, "processing")
    try:
        for path in saved_paths:
            try:
                result = index_document(path)
                task_store.add_file_result(task_id, result)
            except Exception as e:  # noqa: BLE001 — один файл не должен ронять всю задачу
                logger.exception("Ошибка индексации %s", path)
                task_store.add_file_result(
                    task_id,
                    {"filename": os.path.basename(path), "error": str(e), "nodes": 0, "relationships": 0},
                )
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
        task_store.set_status(task_id, "completed")
    except Exception as e:  # noqa: BLE001
        logger.exception("Фоновая задача %s упала", task_id)
        task_store.set_error(task_id, str(e))


@router.post("/upload")
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
) -> dict:
    """Принимает файлы, сохраняет во временные, запускает индексацию в фоне."""
    if not files:
        raise HTTPException(status_code=400, detail="Файлы не переданы")

    saved_paths: list[str] = []
    for f in files:
        ext = os.path.splitext(f.filename or "")[1].lower()
        if f.content_type not in _ALLOWED_MIME and ext not in _ALLOWED_EXT:
            raise HTTPException(
                status_code=415,
                detail=f"Неподдерживаемый тип: {f.filename} ({f.content_type})",
            )
        content = await f.read()
        # сохраняем оригинальное имя (нужно для filename в графе), но в temp-каталоге
        tmp_dir = tempfile.mkdtemp(prefix="ingest_")
        safe_name = os.path.basename(f.filename or f"file{ext}")
        path = os.path.join(tmp_dir, safe_name)
        with open(path, "wb") as out:
            out.write(content)
        saved_paths.append(path)

    task_id = task_store.create_task(total_files=len(saved_paths))
    background_tasks.add_task(_index_files, task_id, saved_paths)
    logger.info("upload: принято %d файлов, task_id=%s", len(saved_paths), task_id)

    return {"task_id": task_id, "status": "accepted", "files_received": len(saved_paths)}


@router.get("/status/{task_id}")
async def get_status(task_id: str) -> dict:
    """Статус и статистика фоновой индексации."""
    task = task_store.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task_id не найден")
    return task.to_dict()
