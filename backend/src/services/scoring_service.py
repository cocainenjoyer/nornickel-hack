"""
Модуль 4 — скоринг путей графа.

Композитный скор пути:  score = w1*Confidence + w2*Novelty − w3*Risk
  - Confidence — произведение confidence рёбер пути (0..1).
  - Novelty    — длина пути × число уникальных документов-источников (нормировано).
  - Risk       — штраф за рёбра DECREASES (особенно к целевым KPI пользователя).

Веса по умолчанию: w1=0.40, w2=0.35, w3=0.25 (из спецификации).
"""

import logging

from src.settings import get_settings

logger = logging.getLogger(__name__)

# Масштаб нормировки новизны: 2 шага × ~3 документа
_NOVELTY_SCALE = 6.0


def _confidence(edges: list[dict]) -> float:
    """Произведение confidence рёбер пути."""
    if not edges:
        return 0.0
    product = 1.0
    for e in edges:
        product *= float(e.get("confidence", 1.0))
    return product


def _novelty(edges: list[dict], documents: list[str]) -> float:
    """Нормированная новизна: длина пути × число уникальных документов."""
    n_docs = max(1, len(documents))
    raw = len(edges) * n_docs
    return min(1.0, raw / _NOVELTY_SCALE)


def _risk(edges: list[dict], user_kpis: list[str]) -> float:
    """Штраф за побочные эффекты: рёбра DECREASES (сильнее — если бьют по KPI)."""
    if not edges:
        return 0.0
    kpis_lower = {k.lower() for k in user_kpis}
    penalty = 0.0
    for e in edges:
        if e.get("rel") == "DECREASES":
            target = str(e.get("to", "")).lower()
            penalty += 1.0 if target in kpis_lower else 0.5
    return min(1.0, penalty / len(edges))


def score_path(
    path: dict,
    weights: dict[str, float] | None = None,
    user_kpis: list[str] | None = None,
) -> tuple[float, dict]:
    """
    Считает композитный скор пути.

    Args:
        path: {"edges": [...], "documents": [...], "entities": [...]}.
        weights: {"w1","w2","w3"} — при None берутся из settings.
        user_kpis: целевые показатели пользователя (для оценки Risk).

    Returns:
        (score, breakdown) где breakdown = {"confidence","novelty","risk"}.
    """
    settings = get_settings()
    if weights is None:
        weights = {"w1": settings.SCORE_W1, "w2": settings.SCORE_W2, "w3": settings.SCORE_W3}
    user_kpis = user_kpis or []

    edges = path.get("edges", [])
    documents = path.get("documents", [])

    confidence = _confidence(edges)
    novelty = _novelty(edges, documents)
    risk = _risk(edges, user_kpis)

    w1 = weights.get("w1", settings.SCORE_W1)
    w2 = weights.get("w2", settings.SCORE_W2)
    w3 = weights.get("w3", settings.SCORE_W3)

    score = w1 * confidence + w2 * novelty - w3 * risk
    breakdown = {
        "confidence": round(confidence, 4),
        "novelty": round(novelty, 4),
        "risk": round(risk, 4),
    }
    return round(score, 4), breakdown


if __name__ == "__main__":  # быстрая проверка на фейковых путях
    fake = {
        "edges": [
            {"from": "Ниобий", "rel": "INCREASES", "to": "Предел текучести", "confidence": 0.95},
            {"from": "Ниобий", "rel": "DECREASES", "to": "Пластичность", "confidence": 0.70},
        ],
        "documents": ["отчет_2023.pdf"],
        "entities": ["Ниобий", "Предел текучести", "Пластичность"],
    }
    print(score_path(fake, user_kpis=["пластичность"]))
