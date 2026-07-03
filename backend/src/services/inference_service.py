"""
Модуль 4 — инференс: запрос → точки входа → обход графа → скоринг → LLM-синтез.

generate_hypotheses(query, weights, similarity_threshold, top_k) -> list[Hypothesis]

Пайплайн:
  1. Извлечение сущностей запроса (LLM, с лексическим fallback).
  2. Гибридный поиск точек входа: векторный (embed→vector_search) + лексический.
  3. Обход графа: find_paths (пути до 2 рёбер).
  4. Скоринг путей, сортировка, топ-K.
  5. Для каждого пути: тексты чанков-источников + расчёт uncertainty.
  6. LLM-синтез читаемой гипотезы (с шаблонным fallback).

Работает и без LLM (offline-демо): при недоступности LLM используются
эвристики для шагов 1 и 6.
"""

import json
import logging
import re

from src.clients.llm_client import LLMError, llm_complete
from src.graph.backend import get_backend
from src.parsing.embedder import embed
from src.prompts.synthesis import QUERY_ENTITIES_SYSTEM_PROMPT, SYNTHESIS_SYSTEM_PROMPT
from src.schemas.hypothesis import (
    Hypothesis,
    ScoreBreakdown,
    Uncertainty,
    Verification,
)
from src.services.scoring_service import score_path

logger = logging.getLogger(__name__)

_JSON_RE = re.compile(r"\{[\s\S]*\}")
_ENTRY_MIN_SCORE = 0.3


# ---------------------------------------------------------------------------
# Шаг 1: сущности запроса
# ---------------------------------------------------------------------------
def extract_query_entities(query: str) -> list[str]:
    """LLM извлекает сущности запроса; при сбое — эвристика по словам."""
    try:
        raw = llm_complete(QUERY_ENTITIES_SYSTEM_PROMPT, query)
        match = _JSON_RE.search(raw)
        if match:
            data = json.loads(match.group(0))
            entities = [str(e).strip() for e in data.get("entities", []) if str(e).strip()]
            if entities:
                return entities
    except (LLMError, json.JSONDecodeError, Exception) as e:  # noqa: BLE001
        logger.warning("extract_query_entities: LLM недоступен (%s), fallback на токены", e)
    # Fallback: значимые слова запроса (длиннее 3 символов)
    return [w for w in re.findall(r"\w+", query) if len(w) > 3]


# ---------------------------------------------------------------------------
# Шаг 2: гибридный поиск точек входа
# ---------------------------------------------------------------------------
def _find_entry_points(entities: list[str], backend, top_k: int = 5) -> list[str]:
    entry: dict[str, float] = {}

    for name in entities:
        # векторный поиск
        try:
            vec = embed(name, kind="query")
            for hit in backend.vector_search(vec, top_k=top_k):
                if hit["score"] >= _ENTRY_MIN_SCORE:
                    entry[hit["name"]] = max(entry.get(hit["name"], 0.0), hit["score"])
        except Exception as e:  # noqa: BLE001
            logger.debug("vector_search для '%s' не удался: %s", name, e)

    # лексический поиск по всему запросу-сущностям
    if hasattr(backend, "lexical_search"):
        for hit in backend.lexical_search(" ".join(entities), top_k=top_k * 2):
            entry[hit["name"]] = max(entry.get(hit["name"], 0.0), hit["score"])

    ranked = sorted(entry.items(), key=lambda kv: kv[1], reverse=True)
    return [name for name, _ in ranked]


# ---------------------------------------------------------------------------
# Расчёт uncertainty (Python, по правилам спецификации)
# ---------------------------------------------------------------------------
def compute_uncertainty(path: dict) -> Uncertainty:
    edges = path.get("edges", [])
    documents = path.get("documents", [])
    confs = [float(e.get("confidence", 1.0)) for e in edges] or [1.0]
    avg_conf = sum(confs) / len(confs)
    n_docs = len(documents)
    has_decrease = any(e.get("rel") == "DECREASES" for e in edges)

    if avg_conf >= 0.85 and n_docs >= 2:
        level = "low"
    elif avg_conf < 0.6 or (n_docs <= 1 and has_decrease):
        level = "high"
    else:
        level = "medium"

    factors: list[str] = []
    for e in edges:
        c = float(e.get("confidence", 1.0))
        if c < 0.7:
            factors.append(
                f"Связь {e.get('from')}→{e.get('to')} имеет confidence={c:.2f} (ниже среднего)"
            )
    if n_docs <= 1:
        factors.append(f"Данные получены из единственного источника ({n_docs} документ)")
    if has_decrease:
        factors.append("Путь содержит негативную связь (DECREASES) — возможен побочный эффект")

    return Uncertainty(level=level, factors=factors, missing_data=[])


# ---------------------------------------------------------------------------
# Шаг 6: LLM-синтез
# ---------------------------------------------------------------------------
def _format_context(path: dict, chunks: list[dict]) -> str:
    lines = ["Связи графа:"]
    for e in path.get("edges", []):
        val = f" [{e['value']}]" if e.get("value") else ""
        lines.append(f"  {e['from']} -[{e['rel']}{val}, conf={e.get('confidence', 1.0):.2f}]-> {e['to']}")
    lines.append("\nВыдержки из документов:")
    for c in chunks[:6]:
        lines.append(f"  [{c['filename']}, стр. {c['page']}]: {c['text'][:400]}")
    return "\n".join(lines)


def synthesize(path: dict, chunks: list[dict], query: str, uncertainty_level: str) -> dict:
    """LLM формирует title/reasoning/risks/missing_data/verification; fallback — шаблон."""
    context = _format_context(path, chunks)
    prompt = SYNTHESIS_SYSTEM_PROMPT.format(
        uncertainty_level=uncertainty_level, context=context, query=query
    )
    try:
        raw = llm_complete(prompt, query, temperature=0.3)
        match = _JSON_RE.search(raw)
        if match:
            data = json.loads(match.group(0))
            return {
                "title": str(data.get("title", "")).strip() or _fallback_title(path),
                "reasoning": str(data.get("reasoning", "")).strip(),
                "risks": str(data.get("risks", "")).strip(),
                "missing_data": [str(x) for x in data.get("missing_data", [])],
                "verification": data.get("verification", {}) or {},
            }
    except (LLMError, json.JSONDecodeError, Exception) as e:  # noqa: BLE001
        logger.warning("synthesize: LLM недоступен (%s), используем шаблон", e)

    return _fallback_synthesis(path, chunks)


def _fallback_title(path: dict) -> str:
    edges = path.get("edges", [])
    if edges:
        first, last = edges[0], edges[-1]
        return f"{first['from']} → {last['to']}"
    return "Гипотеза"


def _fallback_synthesis(path: dict, chunks: list[dict]) -> dict:
    edges = path.get("edges", [])
    steps = "; ".join(
        f"{e['from']} {e['rel']} {e['to']}" + (f" ({e['value']})" if e.get("value") else "")
        for e in edges
    )
    files = sorted({c["filename"] for c in chunks})
    reasoning = f"Граф знаний связывает: {steps}." if steps else "Прямых связей не найдено."
    if files:
        reasoning += f" Источники: {', '.join(files)}."
    risks = (
        "Путь содержит негативные связи (DECREASES) — возможны побочные эффекты."
        if any(e.get("rel") == "DECREASES" for e in edges)
        else "Явных рисков по графу не выявлено; требуется экспериментальная проверка."
    )
    return {
        "title": _fallback_title(path),
        "reasoning": reasoning,
        "risks": risks,
        "missing_data": ["Требуется экспериментальное подтверждение выявленных связей."],
        "verification": {},
    }


# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------
def generate_hypotheses(
    query: str,
    weights: dict[str, float] | None = None,
    similarity_threshold: float = 0.85,
    top_k: int = 5,
) -> list[Hypothesis]:
    backend = get_backend()

    entities = extract_query_entities(query)
    logger.info("generate_hypotheses: сущности запроса = %s", entities)

    entry_points = _find_entry_points(entities, backend)
    if not entry_points:
        logger.info("generate_hypotheses: точки входа не найдены")
        return []

    paths = backend.find_paths(entry_points, max_hops=2)
    if not paths:
        logger.info("generate_hypotheses: пути не найдены от %s", entry_points)
        return []

    # скоринг + сортировка
    scored = []
    for p in paths:
        score, breakdown = score_path(p, weights=weights, user_kpis=entities)
        scored.append((score, breakdown, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[: max(1, top_k)]

    hypotheses: list[Hypothesis] = []
    for rank, (score, breakdown, path) in enumerate(top, start=1):
        chunks = backend.get_chunks_for_entities(path.get("entities", []))
        uncertainty = compute_uncertainty(path)
        synth = synthesize(path, chunks, query, uncertainty.level)

        uncertainty.missing_data = synth.get("missing_data", [])
        verification = Verification(**{
            k: v for k, v in (synth.get("verification") or {}).items()
            if k in Verification.model_fields
        })

        sources = [
            {"text": c["text"][:300], "filename": c["filename"], "page": c["page"]}
            for c in chunks[:5]
        ]

        hypotheses.append(
            Hypothesis(
                rank=rank,
                score=score,
                score_breakdown=ScoreBreakdown(**breakdown),
                title=synth["title"],
                reasoning=synth["reasoning"],
                risks=synth["risks"],
                uncertainty=uncertainty,
                verification=verification,
                path=path.get("edges", []),
                sources=sources,
            )
        )

    logger.info("generate_hypotheses: сформировано %d гипотез", len(hypotheses))
    return hypotheses
