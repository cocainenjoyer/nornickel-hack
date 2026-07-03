"""
Схемы данных Модуля 2: экстракция знаний.
Единственный источник правды — соответствует schemas.py в общем контракте.
"""

from typing import Literal

from pydantic import BaseModel, field_validator

# Белые списки — строго из контракта
NODE_LABELS = Literal["Element", "Material", "Property", "Process", "Equipment"]
RELATION_TYPES = Literal["INCREASES", "DECREASES", "CONTAINS", "AFFECTS"]


class NodeOut(BaseModel):
    """Узел графа знаний, возвращаемый LLM."""

    name: str
    label: NODE_LABELS
    description: str
    synonyms: list[str] = []

    @field_validator("name", "description")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Поле не может быть пустым")
        return v.strip()

    @field_validator("synonyms")
    @classmethod
    def _lowercase_synonyms(cls, v: list[str]) -> list[str]:
        """Все синонимы приводим к нижнему регистру (требование контракта)."""
        return [s.lower().strip() for s in v if s.strip()]


class RelOut(BaseModel):
    """Направленная смысловая связь между узлами графа."""

    source: str
    target: str
    type: RELATION_TYPES
    raw_relation: str | None = None
    value: str | None = None
    condition: str | None = None
    concentration: str | None = None
    confidence: float = 0.5

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"confidence должен быть в [0.0, 1.0], получено: {v}")
        return v

    @field_validator("source", "target")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("source/target не может быть пустым")
        return v.strip()


class ExtractionResult(BaseModel):
    """Результат LLM-экстракции для одного чанка: узлы + связи."""

    nodes: list[NodeOut] = []
    relationships: list[RelOut] = []

    @property
    def is_empty(self) -> bool:
        return not self.nodes and not self.relationships
