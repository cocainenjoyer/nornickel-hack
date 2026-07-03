"""
LLM-экстрактор: текст чанка → ExtractionResult.

Устойчивость к разным моделям (YandexGPT / Qwen / др.):
  1. Вызов LLM.
  2. Очистка ответа: снятие <think>…</think>, ```json```-обёрток, выделение
     сбалансированного JSON-объекта из «болтливого» ответа.
  3. Поэлементная валидация: каждый узел/связь валидируется ОТДЕЛЬНО. Невалидные
     (метка/тип вне белого списка, битые поля) — пропускаются с логом, а НЕ роняют
     весь результат. Раньше строгая валидация всего объекта теряла все узлы из-за
     одного плохого — теперь такого нет.
  4. Нормализация меток/типов: частые синонимы (Metal→Material, RAISES→INCREASES…)
     приводятся к онтологии.
  5. При JSON-ошибке — 1 ретрай с явным требованием чистого JSON.
"""

import json
import logging
import re

from pydantic import ValidationError

from src.clients.llm_client import LLMError, llm_complete
from src.prompts.extraction import EXTRACTION_SYSTEM_PROMPT, RETRY_SUFFIX
from src.schemas.extraction import ExtractionResult, NodeOut, RelOut

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)

# Онтология (белые списки) + нормализация частых вариаций от разных моделей.
_LABELS = {"Element", "Material", "Property", "Process", "Equipment"}
_LABEL_ALIASES = {
    "element": "Element", "элемент": "Element", "chemicalelement": "Element",
    "material": "Material", "материал": "Material", "metal": "Material",
    "alloy": "Material", "сплав": "Material", "chemical": "Material",
    "substance": "Material", "compound": "Material", "вещество": "Material",
    "property": "Property", "свойство": "Property", "characteristic": "Property",
    "parameter": "Property", "параметр": "Property",
    "process": "Process", "процесс": "Process", "method": "Process",
    "reaction": "Process", "operation": "Process",
    "equipment": "Equipment", "оборудование": "Equipment", "device": "Equipment",
    "tool": "Equipment", "machine": "Equipment", "apparatus": "Equipment",
}
_TYPES = {"INCREASES", "DECREASES", "CONTAINS", "AFFECTS"}
_TYPE_ALIASES = {
    "increases": "INCREASES", "increase": "INCREASES", "raises": "INCREASES",
    "improves": "INCREASES", "enhances": "INCREASES", "boosts": "INCREASES",
    "повышает": "INCREASES", "увеличивает": "INCREASES",
    "decreases": "DECREASES", "decrease": "DECREASES", "reduces": "DECREASES",
    "lowers": "DECREASES", "worsens": "DECREASES", "снижает": "DECREASES",
    "уменьшает": "DECREASES",
    "contains": "CONTAINS", "contain": "CONTAINS", "includes": "CONTAINS",
    "consistsof": "CONTAINS", "содержит": "CONTAINS",
    "affects": "AFFECTS", "affect": "AFFECTS", "influences": "AFFECTS",
    "impacts": "AFFECTS", "changes": "AFFECTS", "влияет": "AFFECTS",
}


def _norm_key(s: str) -> str:
    return re.sub(r"[\s_\-]", "", str(s).strip().lower())


def _normalize_label(label) -> str | None:
    if not isinstance(label, str):
        return None
    if label in _LABELS:
        return label
    return _LABEL_ALIASES.get(_norm_key(label))


def _normalize_type(rel_type) -> str | None:
    if not isinstance(rel_type, str):
        return None
    up = rel_type.strip().upper()
    if up in _TYPES:
        return up
    return _TYPE_ALIASES.get(_norm_key(rel_type))


def _extract_json_object(text: str) -> str:
    """Выделяет первый сбалансированный JSON-объект из текста (учитывая строки)."""
    start = text.find("{")
    if start == -1:
        return text
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    return text[start:]


def _clean_json(raw: str) -> str:
    """Снимает <think>, markdown-обёртку и выделяет JSON-объект."""
    raw = _THINK_RE.sub("", raw)
    fence = _FENCE_RE.search(raw)
    if fence:
        raw = fence.group(1)
    return _extract_json_object(raw).strip()


def _coerce_confidence(value) -> float:
    """Приводит confidence к float в [0,1]; при неудаче — 0.5."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return 0.5
    return min(1.0, max(0.0, f))


def _build_result(data: dict) -> ExtractionResult:
    """
    Поэлементно валидирует узлы/связи. Невалидные пропускает с логом.
    Принимает варианты ключей (nodes/entities, relationships/relations/edges).
    """
    nodes_raw = data.get("nodes") or data.get("entities") or []
    rels_raw = data.get("relationships") or data.get("relations") or data.get("edges") or []

    nodes: list[NodeOut] = []
    for n in nodes_raw:
        if not isinstance(n, dict):
            continue
        label = _normalize_label(n.get("label"))
        name = n.get("name")
        if not label or not name or not str(name).strip():
            logger.warning("extract: пропущен узел (метка/имя невалидны): %s", str(n)[:150])
            continue
        try:
            syn = n.get("synonyms") or []
            if not isinstance(syn, list):
                syn = [str(syn)]
            nodes.append(
                NodeOut(
                    name=str(name),
                    label=label,
                    description=str(n.get("description") or name),
                    synonyms=[str(s) for s in syn],
                )
            )
        except ValidationError as e:
            logger.warning("extract: узел не прошёл валидацию (%s): %s", e, str(n)[:150])

    rels: list[RelOut] = []
    for r in rels_raw:
        if not isinstance(r, dict):
            continue
        rtype = _normalize_type(r.get("type"))
        src = r.get("source") or r.get("from")
        tgt = r.get("target") or r.get("to")
        if not rtype or not src or not tgt:
            logger.warning("extract: пропущена связь (тип/концы невалидны): %s", str(r)[:150])
            continue
        try:
            rels.append(
                RelOut(
                    source=str(src),
                    target=str(tgt),
                    type=rtype,
                    raw_relation=(str(r["raw_relation"]) if r.get("raw_relation") else None),
                    value=(str(r["value"]) if r.get("value") else None),
                    condition=(str(r["condition"]) if r.get("condition") else None),
                    concentration=(str(r["concentration"]) if r.get("concentration") else None),
                    confidence=_coerce_confidence(r.get("confidence", 0.5)),
                )
            )
        except ValidationError as e:
            logger.warning("extract: связь не прошла валидацию (%s): %s", e, str(r)[:150])

    # Сводка: сколько было ДО фильтрации и сколько осталось ПОСЛЕ — чтобы потеря
    # данных на нормализации/валидации была видна, а не «немой».
    logger.info(
        "extract: узлы %d→%d, связи %d→%d (до→после фильтрации)",
        len(nodes_raw), len(nodes), len(rels_raw), len(rels),
    )
    if nodes_raw and not nodes:
        logger.warning(
            "extract: LLM вернул %d узлов, но ВСЕ отсеяны — метки вне онтологии? "
            "labels=%s", len(nodes_raw),
            [n.get("label") for n in nodes_raw if isinstance(n, dict)][:10],
        )
    return ExtractionResult(nodes=nodes, relationships=rels)


def _parse_response(raw: str) -> ExtractionResult:
    """Парсит ответ LLM в ExtractionResult. Raises: json.JSONDecodeError."""
    # Сырой ответ LLM — для отладки (включить logging DEBUG).
    logger.debug("extract: RAW LLM output (%d симв.): %s", len(raw), raw[:800])
    cleaned = _clean_json(raw)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise json.JSONDecodeError("ожидался JSON-объект", cleaned, 0)
    return _build_result(data)


def _call_llm(user_message: str) -> str:
    """Вызов LLM с системным промптом экстракции. Возвращает текст ответа."""
    return llm_complete(EXTRACTION_SYSTEM_PROMPT, user_message, temperature=0.0)


def extract(chunk_text: str) -> ExtractionResult:
    """
    Вытаскивает узлы и связи из текста чанка через LLM.

    Отказоустойчивость:
      - поэлементная валидация (плохой узел не роняет остальные);
      - 1 ретрай при JSON-ошибке;
      - при полном провале — пустой результат + logger.error (не «немой» сбой).
    """
    if not chunk_text.strip():
        logger.warning("extract(): пустой chunk_text — пропуск")
        return ExtractionResult()

    # --- Попытка 1 ---
    raw = ""
    try:
        raw = _call_llm(chunk_text)
        result = _parse_response(raw)
        logger.info("extract(): %d узлов, %d связей", len(result.nodes), len(result.relationships))
        return result
    except LLMError as e:
        logger.error("extract(): LLM недоступен: %s", e)
        return ExtractionResult()
    except (json.JSONDecodeError, ValueError) as first_err:
        logger.warning(
            "extract(): JSON не распарсился (%s). Сырой ответ (300): %s",
            first_err, raw[:300],
        )

    # --- Ретрай с явным требованием чистого JSON ---
    try:
        raw = _call_llm(chunk_text + RETRY_SUFFIX)
        result = _parse_response(raw)
        logger.info("extract(): ретрай ок — %d узлов, %d связей", len(result.nodes), len(result.relationships))
        return result
    except LLMError as e:
        logger.error("extract(): LLM недоступен на ретрае: %s", e)
        return ExtractionResult()
    except (json.JSONDecodeError, ValueError) as second_err:
        logger.error(
            "extract(): ретрай не распарсился (%s). Сырой ответ (500): %s. Пустой результат.",
            second_err, raw[:500],
        )
        return ExtractionResult()
