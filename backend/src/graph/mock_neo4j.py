"""
In-memory mock графа знаний — полный аналог Neo4j-слоя без Docker.

Хранит Document / Chunk / Entity / связи в обычных структурах Python.
Сигнатуры функций совпадают с neo4j_client.py — переключение через
settings.USE_MOCK_NEO4J (см. graph/backend.py). Используется для локальной
разработки, демо и тестов.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class _StoredEntity:
    name: str
    label: str
    description: str
    synonyms: list[str]
    embedding: list[float]
    linked_chunks: list[str] = field(default_factory=list)


@dataclass
class _StoredRelationship:
    source: str
    target: str
    rel_type: str
    value: str | None = None
    condition: str | None = None
    concentration: str | None = None
    raw_relation: str | None = None
    confidence: float = 0.5


@dataclass
class _StoredChunk:
    chunk_id: str
    text: str
    chunk_index: int
    page_number: int
    section: str | None
    source_filename: str


@dataclass
class _StoredDocument:
    filename: str
    filetype: str
    page_count: int
    uploaded_at: str
    authors: str | None = None
    publication_date: str | None = None


# --- In-memory хранилище (singleton на процесс) ---
_entities: dict[str, _StoredEntity] = {}
_relationships: list[_StoredRelationship] = []
_chunks: dict[str, _StoredChunk] = {}
_documents: dict[str, _StoredDocument] = {}


# ---------------------------------------------------------------------------
# Схема (no-op для mock)
# ---------------------------------------------------------------------------
def init_schema() -> None:
    logger.info("[mock] init_schema: in-memory граф готов")


# ---------------------------------------------------------------------------
# Запись: Document / Chunk
# ---------------------------------------------------------------------------
def merge_document(
    filename: str,
    filetype: str,
    page_count: int,
    authors: str | None = None,
    publication_date: str | None = None,
    uploaded_at: str | None = None,
) -> None:
    _documents[filename] = _StoredDocument(
        filename=filename,
        filetype=filetype,
        page_count=page_count,
        uploaded_at=uploaded_at or datetime.now(UTC).isoformat(),
        authors=authors,
        publication_date=publication_date,
    )
    logger.debug("[mock] merge_document: '%s'", filename)


def merge_chunk(
    chunk_id: str,
    text: str,
    chunk_index: int,
    page_number: int,
    section: str | None,
    source_filename: str,
) -> None:
    _chunks[chunk_id] = _StoredChunk(
        chunk_id=chunk_id,
        text=text,
        chunk_index=chunk_index,
        page_number=page_number,
        section=section,
        source_filename=source_filename,
    )
    logger.debug("[mock] merge_chunk: '%s'", chunk_id)


# ---------------------------------------------------------------------------
# Запись: Entity / связи
# ---------------------------------------------------------------------------
def upsert_entity(
    name: str,
    label: str,
    description: str,
    synonyms: list[str],
    embedding: list[float],
) -> str:
    synonyms = [s.lower() for s in synonyms]
    if name in _entities:
        existing = _entities[name]
        existing.synonyms = list(set(existing.synonyms) | set(synonyms))
        logger.debug("[mock] upsert_entity: обновил '%s'", name)
    else:
        _entities[name] = _StoredEntity(
            name=name,
            label=label,
            description=description,
            synonyms=synonyms,
            embedding=embedding,
        )
        logger.debug("[mock] upsert_entity: создал '%s' [%s]", name, label)
    return name


def write_relationship(
    source: str,
    target: str,
    rel_type: str,
    value: str | None = None,
    condition: str | None = None,
    concentration: str | None = None,
    raw_relation: str | None = None,
    confidence: float = 0.5,
) -> None:
    for rel in _relationships:
        if rel.source == source and rel.target == target and rel.rel_type == rel_type:
            rel.confidence = max(rel.confidence, confidence)
            return
    _relationships.append(
        _StoredRelationship(
            source, target, rel_type, value, condition, concentration, raw_relation, confidence
        )
    )
    logger.debug("[mock] write_relationship: %s -[%s]-> %s (%.2f)", source, rel_type, target, confidence)


def link_entity_to_chunk(entity_name: str, chunk_id: str) -> None:
    ent = _entities.get(entity_name)
    if ent is None:
        logger.warning("[mock] link_entity_to_chunk: сущность '%s' не найдена", entity_name)
        return
    if chunk_id not in ent.linked_chunks:
        ent.linked_chunks.append(chunk_id)


def add_synonym_to_entity(entity_name: str, synonym: str) -> None:
    ent = _entities.get(entity_name)
    if ent is None:
        logger.warning("[mock] add_synonym: сущность '%s' не найдена", entity_name)
        return
    if synonym.lower() not in ent.synonyms:
        ent.synonyms.append(synonym.lower())


# ---------------------------------------------------------------------------
# Поиск
# ---------------------------------------------------------------------------
def _cosine(a: list[float], b: list[float]) -> float:
    va, vb = np.array(a, dtype=np.float32), np.array(b, dtype=np.float32)
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))


def vector_search(embedding: list[float], top_k: int = 5, label: str | None = None) -> list[dict]:
    """Косинусный поиск ближайших сущностей (опц. фильтр по метке)."""
    results = []
    for ent in _entities.values():
        if label is not None and ent.label != label:
            continue
        if not ent.embedding:
            continue
        sim = _cosine(embedding, ent.embedding)
        results.append(
            {"name": ent.name, "label": ent.label, "score": sim, "similarity": sim}
        )
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def lexical_search(query_text: str, top_k: int = 5, label: str | None = None) -> list[dict]:
    """
    Лексический поиск сущностей: совпадение имени/синонима с текстом запроса.
    Упрощённый аналог BM25 по полю synonyms (полноценный BM25 — на Neo4j).
    """
    q = query_text.lower()
    q_tokens = set(re.findall(r"\w+", q))
    results = []
    for ent in _entities.values():
        if label is not None and ent.label != label:
            continue
        terms = [ent.name.lower()] + list(ent.synonyms)
        score = 0.0
        for term in terms:
            if not term:
                continue
            if term in q:  # синоним/имя целиком встречается в запросе
                score = max(score, 1.0)
            elif set(re.findall(r"\w+", term)) & q_tokens:  # частичное совпадение токенов
                score = max(score, 0.6)
        if score > 0:
            results.append({"name": ent.name, "label": ent.label, "score": score})
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def _entity_documents(entity_name: str) -> list[str]:
    """Уникальные имена документов, из чанков которых извлечена сущность."""
    ent = _entities.get(entity_name)
    if not ent:
        return []
    docs = {
        _chunks[cid].source_filename
        for cid in ent.linked_chunks
        if cid in _chunks
    }
    return sorted(docs)


def _edge_dict(rel: _StoredRelationship) -> dict:
    return {
        "from": rel.source,
        "rel": rel.rel_type,
        "to": rel.target,
        "value": rel.value,
        "confidence": rel.confidence,
        "concentration": rel.concentration,
        "condition": rel.condition,
    }


def find_paths(
    entry_names: list[str],
    max_hops: int = 2,
    confidence_floor: float = 0.4,
) -> list[dict]:
    """
    Ищет пути длиной до max_hops рёбер от точек входа.
    Рёбра с confidence < confidence_floor отсекаются.

    Возвращает список путей:
        {"edges": [edge, ...], "entities": [name, ...], "documents": [file, ...]}
    """
    # смежность по «хорошим» рёбрам
    adj: dict[str, list[_StoredRelationship]] = {}
    for rel in _relationships:
        if rel.confidence < confidence_floor:
            continue
        adj.setdefault(rel.source, []).append(rel)

    paths: list[dict] = []
    seen: set[tuple] = set()

    def walk(node: str, edges: list[_StoredRelationship], visited: set[str]) -> None:
        if edges:
            key = tuple((e.source, e.rel_type, e.target) for e in edges)
            if key not in seen:
                seen.add(key)
                entities = [edges[0].source] + [e.target for e in edges]
                docs = sorted({d for n in entities for d in _entity_documents(n)})
                paths.append(
                    {
                        "edges": [_edge_dict(e) for e in edges],
                        "entities": entities,
                        "documents": docs,
                    }
                )
        if len(edges) >= max_hops:
            return
        for rel in adj.get(node, []):
            if rel.target in visited:
                continue
            walk(rel.target, edges + [rel], visited | {rel.target})

    for start in entry_names:
        if start in _entities:
            walk(start, [], {start})
    return paths


def get_chunks_for_entities(entity_names: list[str]) -> list[dict]:
    """Тексты чанков-источников (по EXTRACTED_FROM) для набора сущностей."""
    seen: set[str] = set()
    out: list[dict] = []
    for name in entity_names:
        ent = _entities.get(name)
        if not ent:
            continue
        for cid in ent.linked_chunks:
            if cid in seen or cid not in _chunks:
                continue
            seen.add(cid)
            c = _chunks[cid]
            out.append(
                {
                    "chunk_id": c.chunk_id,
                    "text": c.text,
                    "filename": c.source_filename,
                    "page": c.page_number,
                    "section": c.section,
                }
            )
    return out


def get_subgraph(entity_name: str, max_hops: int = 1) -> dict:
    """Подграф вокруг сущности (для визуализации)."""
    if entity_name not in _entities:
        return {"nodes": [], "edges": []}

    included: set[str] = {entity_name}
    frontier = {entity_name}
    for _ in range(max_hops):
        nxt: set[str] = set()
        for rel in _relationships:
            if rel.source in frontier and rel.target not in included:
                nxt.add(rel.target)
            if rel.target in frontier and rel.source not in included:
                nxt.add(rel.source)
        included |= nxt
        frontier = nxt

    nodes = [
        {
            "id": e.name,
            "label": e.name,
            "group": e.label,
            "description": e.description,
        }
        for e in _entities.values()
        if e.name in included
    ]
    edges = [
        {
            "source": r.source,
            "target": r.target,
            "label": r.rel_type,
            "value": r.value,
            "confidence": r.confidence,
        }
        for r in _relationships
        if r.source in included and r.target in included
    ]
    return {"nodes": nodes, "edges": edges}


def delete_relationship(source: str, target: str, rel_type: str) -> int:
    """Удаляет смысловую связь (экспертная корректировка). Возвращает число удалённых."""
    global _relationships
    before = len(_relationships)
    _relationships = [
        r
        for r in _relationships
        if not (r.source == source and r.target == target and r.rel_type == rel_type)
    ]
    removed = before - len(_relationships)
    logger.info("[mock] delete_relationship: %s -[%s]-> %s (удалено %d)", source, rel_type, target, removed)
    return removed


def count_graph() -> dict:
    return {
        "entities": len(_entities),
        "relationships": len(_relationships),
        "documents": len(_documents),
        "chunks": len(_chunks),
    }


# ---------------------------------------------------------------------------
# Утилиты для тестов
# ---------------------------------------------------------------------------
def get_all_entities() -> dict[str, _StoredEntity]:
    return _entities


def get_all_relationships() -> list[_StoredRelationship]:
    return _relationships


def reset_storage() -> None:
    _entities.clear()
    _relationships.clear()
    _chunks.clear()
    _documents.clear()
