from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class TaskStatsSchema(BaseModel):
    """Статистика выполнения задачи."""
    
    model_config = ConfigDict(from_attributes=True)
    
    nodes_created: int = Field(0, description="Количество созданных узлов")
    relationships_created: int = Field(0, description="Количество созданных связей")
    chunks_processed: int = Field(0, description="Количество обработанных чанков")
    errors: list[str] = Field(default_factory=list, description="Список ошибок")


class TaskStatusResponseSchema(BaseModel):
    """Статус задачи."""
    
    model_config = ConfigDict(from_attributes=True)
    
    task_id: str = Field(description="ID задачи")
    status: Literal["queued", "processing", "completed", "failed"] = Field(
        description="Текущий статус задачи"
    )
    stats: TaskStatsSchema | None = Field(None, description="Статистика выполнения")


class DocumentUploadResponseSchema(BaseModel):
    """Ответ на загрузку документов."""
    
    model_config = ConfigDict(from_attributes=True)
    
    task_id: str = Field(description="ID созданной задачи")
    status: str = Field("accepted", description="Статус принятия запроса")
    filenames: list[str] = Field(description="Список имен загруженных файлов")
