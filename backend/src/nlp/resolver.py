"""
Entity Resolver: ExtractionResult + chunk_id → запись в Neo4j без дублей.

Алгоритм:
  1. Для каждого узла: лемматизация → эмбеддинг → cosine similarity с существующими
  2. Если sim > threshold → синоним (мёрж в существующий узел)
     Иначе → новый узел через upsert_entity
  3. Строим map {исходное_имя_LLM → каноническое_имя_в_графе}
  4. Для каждой связи: заменяем source/target через map → write_relationship
  5. Для обоих концов связи: link_entity_to_chunk

Возвращает (nodes_written, rels_written).
"""

import logging

import numpy as np

from src.nlp.lemmatizer import lemmatize
from src.schemas.extraction import ExtractionResult
from src.settings import get_settings

logger = logging.getLogger(__name__)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Вычисляет косинусное сходство между двумя векторами."""
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def _get_neo4j_functions():
    """Реализация графа согласно settings.USE_MOCK_NEO4J (mock / реальный Neo4j)."""
    from src.graph.backend import get_backend

    return get_backend()


def _get_embed_fn():
    """Функция эмбеддинга (Модуль 1, Артём)."""
    from src.parsing.embedder import embed

    return embed


# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def resolve_and_write(
    extraction: ExtractionResult,
    chunk_id: str,
    threshold: float | None = None,
) -> tuple[int, int]:
    """
    Лемматизирует, выполняет entity resolution и записывает граф в Neo4j.

    Args:
        extraction:  Результат LLM-экстракции (NodeOut + RelOut).
        chunk_id:    ID чанка-источника для связи EXTRACTED_FROM.
        threshold:   Порог cosine similarity для слияния (default из settings).

    Returns:
        (nodes_written, rels_written) — количество записанных узлов и связей.
    """
    if threshold is None:
        threshold = get_settings().SIMILARITY_THRESHOLD

    neo4j = _get_neo4j_functions()
    embed = _get_embed_fn()

    # --- Шаг 1: обработка узлов, построение name_map ---
    name_map: dict[str, str] = {}  # {исходное_имя_LLM → каноническое_имя_в_графе}
    nodes_written = 0

    for node in extraction.nodes:
        lemma = lemmatize(node.name)
        synonyms_lower = [s.lower() for s in node.synonyms]

        # Эмбеддинг для "{name}: {description}"
        embed_text = f"{lemma}: {node.description}"
        try:
            vec = embed(embed_text, kind="passage")
        except Exception as e:
            logger.error("Ошибка эмбеддинга для '%s': %s", lemma, e)
            vec = []

        # Поиск кандидатов той же метки
        canonical_name: str
        if vec:
            candidates = neo4j.vector_search(vec, label=node.label, top_k=20)
            best = candidates[0] if candidates else None
            best_sim = best["similarity"] if best else 0.0
        else:
            best = None
            best_sim = 0.0

        if best and best_sim > threshold:
            # --- Entity resolution: синоним существующего узла ---
            canonical_name = best["name"]
            neo4j.add_synonym_to_entity(canonical_name, lemma)
            if node.name.lower() != lemma:
                neo4j.add_synonym_to_entity(canonical_name, node.name.lower())
            logger.info(
                "Entity resolution: '%s' → '%s' (sim=%.3f)",
                node.name, canonical_name, best_sim,
            )
        else:
            # --- Новый узел ---
            canonical_name = neo4j.upsert_entity(
                name=lemma,
                label=node.label,
                description=node.description,
                synonyms=synonyms_lower,
                embedding=vec,
            )
            nodes_written += 1
            logger.debug("Новый узел: '%s' [%s]", canonical_name, node.label)

        name_map[node.name] = canonical_name

    # --- Шаг 2: запись связей ---
    rels_written = 0

    for rel in extraction.relationships:
        canonical_source = name_map.get(rel.source)
        canonical_target = name_map.get(rel.target)

        if not canonical_source:
            logger.warning(
                "resolve_and_write: source '%s' не найден в name_map, пропускаем связь",
                rel.source,
            )
            continue
        if not canonical_target:
            logger.warning(
                "resolve_and_write: target '%s' не найден в name_map, пропускаем связь",
                rel.target,
            )
            continue

        neo4j.write_relationship(
            source=canonical_source,
            target=canonical_target,
            rel_type=rel.type,
            value=rel.value,
            condition=rel.condition,
            concentration=rel.concentration,
            raw_relation=rel.raw_relation,
            confidence=rel.confidence,
        )
        neo4j.link_entity_to_chunk(canonical_source, chunk_id)
        neo4j.link_entity_to_chunk(canonical_target, chunk_id)
        rels_written += 1

    logger.info(
        "resolve_and_write: chunk='%s' → %d узлов, %d связей записано",
        chunk_id, nodes_written, rels_written,
    )
    return nodes_written, rels_written
