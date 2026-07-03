"""
Простой in-memory реестр фоновых задач индексации.
Хранит статус и накопленную статистику по task_id.
Для MVP достаточно: один процесс, состояние в памяти.
"""

import threading
import uuid
from dataclasses import asdict, dataclass, field


@dataclass
class TaskStatus:
    task_id: str
    status: str = "queued"  # queued | processing | completed | failed
    total_files: int = 0
    processed_files: int = 0
    nodes: int = 0
    relationships: int = 0
    chunks: int = 0
    files: list[dict] = field(default_factory=list)  # [{filename, nodes, relationships, ...}]
    warnings: list[str] = field(default_factory=list)  # причины «пустого» результата
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


_tasks: dict[str, TaskStatus] = {}
_lock = threading.Lock()


def create_task(total_files: int) -> str:
    task_id = uuid.uuid4().hex
    with _lock:
        _tasks[task_id] = TaskStatus(task_id=task_id, total_files=total_files)
    return task_id


def get_task(task_id: str) -> TaskStatus | None:
    with _lock:
        return _tasks.get(task_id)


def set_status(task_id: str, status: str) -> None:
    with _lock:
        if task_id in _tasks:
            _tasks[task_id].status = status


def add_file_result(task_id: str, result: dict) -> None:
    with _lock:
        t = _tasks.get(task_id)
        if not t:
            return
        t.processed_files += 1
        t.nodes += result.get("nodes", 0)
        t.relationships += result.get("relationships", 0)
        t.chunks += result.get("chunks", 0)
        if result.get("warning"):
            t.warnings.append(f"{result.get('filename', '?')}: {result['warning']}")
        if result.get("error"):
            t.warnings.append(f"{result.get('filename', '?')}: {result['error']}")
        t.files.append(result)


def set_error(task_id: str, error: str) -> None:
    with _lock:
        if task_id in _tasks:
            _tasks[task_id].status = "failed"
            _tasks[task_id].error = error
