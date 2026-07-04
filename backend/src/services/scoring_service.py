import statistics
from dataclasses import dataclass

from src.schemas.hypothesis import (
    ScoreBreakdownSchema,
    UncertaintySchema,
    WeightsSchema,
)
from src.schemas.search import PathResponseSchema


@dataclass
class ScoredPath:
    path: PathResponseSchema
    score: float
    breakdown: ScoreBreakdownSchema
    uncertainty: UncertaintySchema
    source_count: int


class ScoringService:
    """Сервис для оценки и ранжирования путей (гипотез)."""

    def calculate_score(
        self, path: PathResponseSchema, weights: WeightsSchema, source_count: int
    ) -> ScoreBreakdownSchema:
        """
        Расчет компонентов оценки (score).
        Formula: w1 * Confidence + w2 * Novelty - w3 * Risk
        """
        # Confidence = произведение confidence рёбер пути
        confidence = 1.0
        for rel in path.relationships:
            if rel.confidence is not None:
                confidence *= rel.confidence
            else:
                # Если confidence нет, берем среднее значение 0.5
                confidence *= 0.5

        # Novelty = длина пути × количество уникальных документов-источников
        path_length = len(path.relationships)
        novelty = float(path_length * source_count)

        # Risk = штраф за рёбра DECREASES
        risk = 0.0
        for rel in path.relationships:
            if rel.type == "DECREASES":
                # Увеличиваем риск за каждое ребро DECREASES
                risk += 1.0

        return ScoreBreakdownSchema(confidence=confidence, novelty=novelty, risk=risk)

    def calculate_uncertainty(
        self, path: PathResponseSchema, source_count: int
    ) -> UncertaintySchema:
        """Расчет уровня неопределенности."""
        confidences = [
            rel.confidence for rel in path.relationships if rel.confidence is not None
        ]
        avg_confidence = statistics.mean(confidences) if confidences else 0.5

        has_decreases = any(rel.type == "DECREASES" for rel in path.relationships)

        level = "medium"
        factors = []

        if avg_confidence >= 0.85 and source_count >= 2:
            level = "low"
        elif avg_confidence < 0.6 or (source_count == 1 and has_decreases):
            level = "high"
        
        # Генерация факторов
        if avg_confidence < 0.7:
            factors.append("Средняя уверенность извлечения связей ниже 0.7")
        if source_count == 1:
            factors.append("Данные получены из единственного документа")
        if has_decreases:
            factors.append("Присутствуют связи, негативно влияющие на параметры (DECREASES)")

        return UncertaintySchema(
            level=level,  # type: ignore
            factors=factors,
            missing_data=[],  # Заполняется позже LLM
        )

    def _get_final_score(
        self, breakdown: ScoreBreakdownSchema, weights: WeightsSchema
    ) -> float:
        """Расчет итогового скора."""
        return (
            weights.w1 * breakdown.confidence
            + weights.w2 * breakdown.novelty
            - weights.w3 * breakdown.risk
        )

    def rank_paths(
        self,
        paths_with_source_counts: list[tuple[PathResponseSchema, int]],
        weights: WeightsSchema,
        top_n: int = 5,
    ) -> list[ScoredPath]:
        """Ранжирование путей."""
        scored_paths = []
        for path, source_count in paths_with_source_counts:
            breakdown = self.calculate_score(path, weights, source_count)
            uncertainty = self.calculate_uncertainty(path, source_count)
            score = self._get_final_score(breakdown, weights)
            scored_paths.append(
                ScoredPath(
                    path=path,
                    score=score,
                    breakdown=breakdown,
                    uncertainty=uncertainty,
                    source_count=source_count,
                )
            )

        # Сортировка по убыванию score
        scored_paths.sort(key=lambda x: x.score, reverse=True)
        return scored_paths[:top_n]
