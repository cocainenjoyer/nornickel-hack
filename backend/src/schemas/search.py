from pydantic import BaseModel, ConfigDict, Field
from src.schemas.extraction import EntitySchema, ChunkSchema


class EntitySearchResponseSchema(EntitySchema):
    """Модель данных для ответа поиска сущности с указанием релевантности."""

    score: float | None = Field(None, description="Релевантность (уверенность) поиска")


class RelationshipPathSchema(BaseModel):
    """Модель данных для детализации связи в пути."""

    model_config = ConfigDict(from_attributes=True)

    type: str = Field(description="Тип связи (например, INCREASES, AFFECTS)")
    source: str = Field(description="Имя исходной сущности")
    target: str = Field(description="Имя целевой сущности")
    value: str | None = Field(None, description="Значение связи")
    condition: str | None = Field(None, description="Условие связи")
    confidence: float | None = Field(None, description="Уверенность в извлечении связи (от 0 до 1)")


class PathResponseSchema(BaseModel):
    """Модель данных для пути в графе."""

    model_config = ConfigDict(from_attributes=True)

    nodes: list[EntitySearchResponseSchema] = Field(description="Список узлов (сущностей), входящих в путь")
    relationships: list[RelationshipPathSchema] = Field(description="Список связей в пути")


class ChunkResponseSchema(ChunkSchema):
    """Модель данных для ответа с найденными чанками."""

    pass
