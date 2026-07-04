from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WeightsSchema(BaseModel):
    w1: float = Field(0.40, description="Weight for Confidence")
    w2: float = Field(0.35, description="Weight for Novelty")
    w3: float = Field(0.25, description="Weight for Risk")


class HypothesisGenerateRequestSchema(BaseModel):
    query: str = Field(..., description="Target property or problem")
    weights: WeightsSchema = Field(default_factory=WeightsSchema, description="Weights for ranking")
    similarity_threshold: float = Field(0.85, description="Threshold for semantic search")


class PathEdgeSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_entity: str = Field(...)
    rel: str = Field(...)
    to_entity: str = Field(...)
    value: str | None = Field(None)
    confidence: float = Field(...)


class SourceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str = Field(...)
    filename: str = Field(...)
    page: int = Field(...)


class UncertaintySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Literal["low", "medium", "high"] = Field(...)
    factors: list[str] = Field(...)
    missing_data: list[str] = Field(...)


class VerificationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    experiment_type: str = Field(...)
    success_criteria: str = Field(...)
    failure_criteria: str = Field(...)
    estimated_resources: str = Field(...)


class ScoreBreakdownSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    confidence: float = Field(...)
    novelty: float = Field(...)
    risk: float = Field(...)


class HypothesisResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rank: int = Field(...)
    score: float = Field(...)
    score_breakdown: ScoreBreakdownSchema = Field(...)
    title: str = Field(...)
    reasoning: str = Field(...)
    risks: str = Field(...)
    uncertainty: UncertaintySchema = Field(...)
    verification: VerificationSchema = Field(...)
    path: list[PathEdgeSchema] = Field(...)
    sources: list[SourceSchema] = Field(...)


class HypothesisListResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hypotheses: list[HypothesisResponseSchema] = Field(...)
    query: str = Field(...)
    total: int = Field(...)


class HypothesisTaskAcceptedSchema(BaseModel):
    """Ответ при принятии запроса на генерацию гипотез."""

    task_id: str = Field(..., description="ID фоновой задачи")
    status: str = Field("accepted", description="Статус принятия")


class HypothesisTaskStatusSchema(BaseModel):
    """Статус фоновой задачи генерации гипотез."""

    model_config = ConfigDict(from_attributes=True)

    task_id: str = Field(...)
    status: Literal["queued", "processing", "completed", "failed"] = Field(...)
    result: HypothesisListResponseSchema | None = Field(None, description="Результат генерации")
    error: str | None = Field(None, description="Описание ошибки")
