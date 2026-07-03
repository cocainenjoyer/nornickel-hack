"""
Реальный слой доступа к Neo4j (Модуль 3).

Реализует тот же публичный интерфейс, что и mock_neo4j.py, поэтому весь код
выше по стеку (resolver, services) работает без изменений при переключении
USE_MOCK_NEO4J. Динамические метки/типы связей валидируются по белым спискам
и только потом подставляются в f-строку (параметризовать их в Cypher нельзя).
"""

import logging
from datetime import UTC, datetime

from src.graph import queries as q
from src.graph.connection import get_session
from src.settings import get_settings

logger = logging.getLogger(__name__)

_ALLOWED_LABELS = {"Element", "Material", "Property", "Process", "Equipment"}
_ALLOWED_RELS = {"INCREASES", "DECREASES", "CONTAINS", "AFFECTS"}


def _run(query: str, **params):
    with get_session() as session:
        return list(session.run(query, **params))


# ---------------------------------------------------------------------------
# Схема
# ---------------------------------------------------------------------------
def init_schema() -> None:
    dim = get_settings().EMBEDDING_DIM
    with get_session() as session:
        for stmt in q.CONSTRAINTS:
            session.run(stmt)
        session.run(q.CREATE_VECTOR_INDEX, dim=dim)
        try:
            session.run(q.CREATE_FULLTEXT_INDEX)
        except Exception as e:  # full-text не критичен для MVP
            logger.warning("Full-text индекс не создан: %s", e)
    logger.info("Neo4j схема инициализирована (vector dim=%d)", dim)


# ---------------------------------------------------------------------------
# Document / Chunk
# ---------------------------------------------------------------------------
def merge_document(
    filename: str,
    filetype: str,
    page_count: int,
    authors: str | None = None,
    publication_date: str | None = None,
    uploaded_at: str | None = None,
) -> None:
    _run(
        q.MERGE_DOCUMENT,
        filename=filename,
        filetype=filetype,
        page_count=page_count,
        uploaded_at=uploaded_at or datetime.now(UTC).isoformat(),
        authors=authors,
        publication_date=publication_date,
    )


def merge_chunk(
    chunk_id: str,
    text: str,
    chunk_index: int,
    page_number: int,
    section: str | None,
    source_filename: str,
) -> None:
    _run(
        q.MERGE_CHUNK,
        chunk_id=chunk_id,
        text=text,
        chunk_index=chunk_index,
        page_number=page_number,
        section=section,
        source_filename=source_filename,
    )


# ---------------------------------------------------------------------------
# Entity / связи
# ---------------------------------------------------------------------------
def upsert_entity(
    name: str,
    label: str,
    description: str,
    synonyms: list[str],
    embedding: list[float],
) -> str:
    if label not in _ALLOWED_LABELS:
        raise ValueError(f"Недопустимая метка: {label}")
    query = q.MERGE_ENTITY.format(label=label)
    _run(
        query,
        name=name,
        description=description,
        synonyms=[s.lower() for s in synonyms],
        embedding=embedding,
    )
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
    if rel_type not in _ALLOWED_RELS:
        raise ValueError(f"Недопустимый тип связи: {rel_type}")
    query = q.MERGE_RELATIONSHIP.format(rel_type=rel_type)
    _run(
        query,
        source=source,
        target=target,
        value=value,
        condition=condition,
        concentration=concentration,
        raw_relation=raw_relation,
        confidence=confidence,
    )


def link_entity_to_chunk(entity_name: str, chunk_id: str) -> None:
    _run(q.LINK_EXTRACTED_FROM, entity_name=entity_name, chunk_id=chunk_id)


def add_synonym_to_entity(entity_name: str, synonym: str) -> None:
    _run(q.ADD_SYNONYM, name=entity_name, synonym=synonym.lower())


# ---------------------------------------------------------------------------
# Поиск / обход
# ---------------------------------------------------------------------------
def vector_search(embedding: list[float], top_k: int = 5, label: str | None = None) -> list[dict]:
    rows = _run(q.VECTOR_SEARCH, embedding=embedding, top_k=int(top_k))
    out = []
    for r in rows:
        labels = [lbl for lbl in r["labels"] if lbl != "Entity"]
        node_label = labels[0] if labels else "Entity"
        if label is not None and node_label != label:
            continue
        out.append(
            {"name": r["name"], "label": node_label, "score": r["score"], "similarity": r["score"]}
        )
    return out[:top_k]


def lexical_search(query_text: str, top_k: int = 5, label: str | None = None) -> list[dict]:
    """Лексический поиск (BM25) по full-text индексу synonyms/name; fallback — CONTAINS."""
    try:
        rows = _run(
            "CALL db.index.fulltext.queryNodes('entity_synonyms_index', $q) "
            "YIELD node, score RETURN node.name AS name, labels(node) AS labels, score AS score "
            "LIMIT $top_k",
            q=query_text,
            top_k=int(top_k) * 3,
        )
    except Exception:
        rows = _run(
            "MATCH (e:Entity) WHERE any(s IN e.synonyms WHERE toLower($q) CONTAINS s) "
            "OR toLower($q) CONTAINS toLower(e.name) "
            "RETURN e.name AS name, labels(e) AS labels, 1.0 AS score LIMIT $top_k",
            q=query_text,
            top_k=int(top_k) * 3,
        )
    out = []
    for r in rows:
        labels = [lbl for lbl in r["labels"] if lbl != "Entity"]
        node_label = labels[0] if labels else "Entity"
        if label is not None and node_label != label:
            continue
        out.append({"name": r["name"], "label": node_label, "score": r["score"]})
    return out[:top_k]


def find_paths(
    entry_names: list[str],
    max_hops: int = 2,
    confidence_floor: float = 0.4,
) -> list[dict]:
    max_hops = max(1, min(int(max_hops), 4))  # защитный предел + литерал в Cypher
    query = q.FIND_PATHS.replace("$max_hops", str(max_hops))
    rows = _run(query, entry_names=entry_names, confidence_floor=confidence_floor)
    paths = []
    for r in rows:
        edges = [dict(e) for e in r["edges"]]
        entities = list(r["entities"])
        paths.append({"edges": edges, "entities": entities, "documents": _documents_for(entities)})
    return paths


def _documents_for(entity_names: list[str]) -> list[str]:
    if not entity_names:
        return []
    rows = _run(
        "MATCH (e:Entity)-[:EXTRACTED_FROM]->(:Chunk)-[:FROM_DOCUMENT]->(d:Document) "
        "WHERE e.name IN $names RETURN DISTINCT d.filename AS f",
        names=entity_names,
    )
    return sorted(r["f"] for r in rows)


def get_chunks_for_entities(entity_names: list[str]) -> list[dict]:
    rows = _run(q.CHUNKS_FOR_ENTITIES, entity_names=entity_names)
    return [
        {
            "chunk_id": r["chunk_id"],
            "text": r["text"],
            "filename": r["filename"],
            "page": r["page"],
            "section": r["section"],
        }
        for r in rows
    ]


def get_subgraph(entity_name: str, max_hops: int = 1) -> dict:
    max_hops = max(1, min(int(max_hops), 3))
    query = q.SUBGRAPH.replace("$max_hops", str(max_hops))
    rows = _run(query, entity_name=entity_name)
    if not rows:
        return {"nodes": [], "edges": []}
    row = rows[0]
    nodes = [dict(n) for n in (row["graph_nodes"] or [])]
    edges = [dict(e) for e in (row["graph_edges"] or []) if e]
    return {"nodes": nodes, "edges": edges}


def delete_relationship(source: str, target: str, rel_type: str) -> int:
    if rel_type not in _ALLOWED_RELS:
        raise ValueError(f"Недопустимый тип связи: {rel_type}")
    query = q.DELETE_RELATIONSHIP.format(rel_type=rel_type)
    rows = _run(query, source=source, target=target)
    return rows[0]["removed"] if rows else 0


def count_graph() -> dict:
    rows = _run(q.COUNT_GRAPH)
    if not rows:
        return {"entities": 0, "relationships": 0, "documents": 0, "chunks": 0}
    r = rows[0]
    return {
        "entities": r["entities"],
        "relationships": r["relationships"],
        "documents": r["documents"],
        "chunks": r["chunks"],
    }


def reset_storage() -> None:
    """Полная очистка графа (использовать осознанно — только dev/тесты)."""
    _run(q.DELETE_ALL)
    logger.warning("Neo4j: граф полностью очищён (DETACH DELETE)")
