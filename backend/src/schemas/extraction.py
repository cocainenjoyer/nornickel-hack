from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChunkSchema(BaseModel):
    """Модель данных для чанка текста."""

    model_config = ConfigDict(from_attributes=True)

    text: str = Field(description="Текст чанка")
    chunk_index: int = Field(description="Порядковый номер чанка")
    page_number: int = Field(description="Номер страницы")
    section: str | None = Field(None, description="Раздел документа")
    source_filename: str = Field(description="Имя исходного файла")


class EntitySchema(BaseModel):
    """Модель данных для сущности."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(description="Название сущности")
    label: Literal["Element", "Material", "Property", "Process", "Equipment"] = Field(
        description="Тип сущности"
    )
    description: str | None = Field(None, description="Описание сущности")
    synonyms: list[str] = Field(default_factory=list, description="Список синонимов")
    embedding: list[float] | None = Field(None, description="Векторное представление")


class RelationshipSchema(BaseModel):
    """Модель данных для связи между сущностями."""

    model_config = ConfigDict(from_attributes=True)

    source: str = Field(description="Имя исходной сущности")
    target: str = Field(description="Имя целевой сущности")
    type: Literal["INCREASES", "DECREASES", "CONTAINS", "AFFECTS"] = Field(
        description="Тип связи"
    )
    value: str | None = Field(None, description="Значение связи")
    condition: str | None = Field(None, description="Условие связи")
    concentration: str | None = Field(None, description="Концентрация")
    raw_relation: str | None = Field(None, description="Исходный текст связи")
    confidence: float = Field(description="Уверенность в извлечении (от 0 до 1)")


class ExtractionResultSchema(BaseModel):
    """Результат извлечения знаний из текста."""

    model_config = ConfigDict(from_attributes=True)

    nodes: list[EntitySchema] = Field(
        default_factory=list, description="Список извлеченных сущностей"
    )
    relationships: list[RelationshipSchema] = Field(
        default_factory=list, description="Список извлеченных связей"
    )


class DocumentMetaSchema(BaseModel):
    """Метаданные документа."""

    model_config = ConfigDict(from_attributes=True)

    filename: str = Field(description="Имя файла")
    filetype: str = Field(description="Тип файла")
    page_count: int = Field(description="Количество страниц")
    authors: str | None = Field(None, description="Авторы документа")
    publication_date: str | None = Field(None, description="Дата публикации")
    experiment_conditions: str | None = Field(None, description="Условия экспериментов")
    uploaded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Дата и время загрузки",
    )
