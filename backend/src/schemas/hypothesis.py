"""
Схемы Модуля 4: итоговый ответ фабрики гипотез.
Структура одной гипотезы соответствует спецификации (Модуль 4, пример JSON).
"""

from typing import Literal

from pydantic import BaseModel, Field


class PathEdge(BaseModel):
    """Одно ребро найденного пути в графе знаний."""

    from_: str = Field(..., alias="from")
    rel: str
    to: str
    value: str | None = None
    confidence: float = 1.0

    model_config = {"populate_by_name": True}


class Source(BaseModel):
    """Ссылка на фрагмент документа-источника."""

    text: str
    filename: str
    page: int


class ScoreBreakdown(BaseModel):
    """Разложение композитного скора на составляющие."""

    confidence: float
    novelty: float
    risk: float


class Uncertainty(BaseModel):
    """Оценка неопределённости гипотезы (считается на стороне Python + LLM)."""

    level: Literal["low", "medium", "high"] = "medium"
    factors: list[str] = []
    missing_data: list[str] = []


class Verification(BaseModel):
    """План верификации гипотезы (генерирует LLM)."""

    experiment_type: str = ""
    success_criteria: str = ""
    failure_criteria: str = ""
    estimated_resources: str = ""


class Hypothesis(BaseModel):
    """Итоговая гипотеза для фронтенда."""

    rank: int
    score: float
    score_breakdown: ScoreBreakdown | None = None
    title: str
    reasoning: str
    risks: str
    uncertainty: Uncertainty | None = None
    verification: Verification | None = None
    path: list[dict] = []       # [{"from","rel","to","value","confidence"}]
    sources: list[dict] = []    # [{"text","filename","page"}]


class GenerateRequest(BaseModel):
    """Тело запроса POST /hypotheses/generate."""

    query: str
    weights: dict[str, float] = {"w1": 0.40, "w2": 0.35, "w3": 0.25}
    similarity_threshold: float = 0.85
    top_k: int = 5


class GenerateResponse(BaseModel):
    """Ответ POST /hypotheses/generate."""

    query: str
    count: int
    hypotheses: list[Hypothesis]
