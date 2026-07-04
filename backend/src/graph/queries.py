from src.config import settings

CREATE_CONSTRAINTS = [
    "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Document) REQUIRE d.filename IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Element) REQUIRE e.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (m:Material) REQUIRE m.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Property) REQUIRE p.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (pr:Process) REQUIRE pr.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (eq:Equipment) REQUIRE eq.name IS UNIQUE",
]

CREATE_VECTOR_INDEX = f"""
CREATE VECTOR INDEX entity_embedding IF NOT EXISTS
FOR (e:Entity) ON (e.embedding)
OPTIONS {{indexConfig: {{
 `vector.dimensions`: {settings.EMBEDDING_DIMENSION},
 `vector.similarity_function`: 'cosine'
}}}}
"""

CREATE_FULLTEXT_INDEX = """
CREATE FULLTEXT INDEX entity_synonyms IF NOT EXISTS
FOR (e:Entity) ON EACH [e.synonyms]
"""

MERGE_DOCUMENT = """
MERGE (d:Document {filename: $filename})
SET d.filetype = $filetype,
    d.page_count = $page_count,
    d.authors = $authors,
    d.publication_date = $publication_date,
    d.experiment_conditions = $experiment_conditions,
    d.uploaded_at = $uploaded_at
"""

MERGE_CHUNK = """
MERGE (c:Chunk {chunk_id: $chunk_id})
SET c.text = $text,
    c.chunk_index = $chunk_index,
    c.page_number = $page_number,
    c.section = $section,
    c.source_filename = $source_filename
WITH c
MATCH (d:Document {filename: $source_filename})
MERGE (c)-[:FROM_DOCUMENT]->(d)
"""


def get_merge_entity_query(label: str) -> str:
    """Генерация Cypher-запроса для создания или обновления сущности."""
    return f"""
    MERGE (e:Entity:{label} {{name: $name}})
    SET e.description = $description,
        e.synonyms = $synonyms,
        e.embedding = $embedding
    """


def get_merge_relationship_query(rel_type: str) -> str:
    """Генерация Cypher-запроса для создания связи между сущностями."""
    return f"""
    MATCH (s:Entity {{name: $source}})
    MATCH (t:Entity {{name: $target}})
    MERGE (s)-[r:{rel_type}]->(t)
    SET r.value = $value,
        r.condition = $condition,
        r.concentration = $concentration,
        r.raw_relation = $raw_relation,
        r.confidence = $confidence
    """


LINK_ENTITY_TO_CHUNK = """
MATCH (e:Entity {name: $entity_name})
MATCH (c:Chunk {chunk_id: $chunk_id})
MERGE (e)-[:EXTRACTED_FROM]->(c)
"""

GET_ENTITIES_BY_LABEL = """
MATCH (e:Entity)
WHERE $label IN labels(e)
RETURN e.name AS name, e.description AS description, 
       e.synonyms AS synonyms, e.embedding AS embedding
"""

UPDATE_ENTITY_SYNONYMS = """
MATCH (e:Entity {name: $name})
SET e.synonyms = $synonyms
"""

# ==========================================
# БАТЧ-ОПЕРАЦИИ (Bulk UNWIND)
# ==========================================

MERGE_CHUNKS_BATCH = """
UNWIND $chunks AS chunk
MERGE (c:Chunk {chunk_id: chunk.chunk_id})
SET c.text = chunk.text,
    c.chunk_index = chunk.chunk_index,
    c.page_number = chunk.page_number,
    c.section = chunk.section,
    c.source_filename = chunk.source_filename
WITH c, chunk
MATCH (d:Document {filename: chunk.source_filename})
MERGE (c)-[:FROM_DOCUMENT]->(d)
"""


def get_merge_entities_batch_query(label: str) -> str:
    """Генерация батч-запроса для создания/обновления сущностей."""
    return f"""
    UNWIND $entities AS entity
    MERGE (e:Entity:{label} {{name: entity.name}})
    SET e.description = entity.description,
        e.synonyms = entity.synonyms,
        e.embedding = entity.embedding
    """


def get_merge_relationships_batch_query(rel_type: str) -> str:
    """Генерация батч-запроса для создания связей."""
    return f"""
    UNWIND $relationships AS rel
    MATCH (s:Entity {{name: rel.source}})
    MATCH (t:Entity {{name: rel.target}})
    MERGE (s)-[r:{rel_type}]->(t)
    SET r.value = rel.value,
        r.condition = rel.condition,
        r.concentration = rel.concentration,
        r.raw_relation = rel.raw_relation,
        r.confidence = rel.confidence
    """


LINK_ENTITIES_TO_CHUNKS_BATCH = """
UNWIND $links AS link
MATCH (e:Entity {name: link.entity_name})
MATCH (c:Chunk {chunk_id: link.chunk_id})
MERGE (e)-[:EXTRACTED_FROM]->(c)
"""

UPDATE_ENTITY_SYNONYMS_BATCH = """
UNWIND $updates AS upd
MATCH (e:Entity {name: upd.name})
SET e.synonyms = upd.synonyms
"""

# ==========================================
# ПОИСК (Search)
# ==========================================

VECTOR_SEARCH = """
CALL db.index.vector.queryNodes('entity_embedding', $top_k, $embedding)
YIELD node, score
RETURN node.name AS name, [l IN labels(node) WHERE l <> 'Entity'][0] AS label, node.description AS description, 
       node.synonyms AS synonyms, score
"""

FULLTEXT_SEARCH = """
CALL db.index.fulltext.queryNodes('entity_synonyms', $query, {limit: $top_k})
YIELD node, score
RETURN node.name AS name, [l IN labels(node) WHERE l <> 'Entity'][0] AS label, node.description AS description, 
       node.synonyms AS synonyms, score
"""

HYBRID_SEARCH_BATCH = """
UNWIND $queries AS q
CALL (q) {
    CALL db.index.vector.queryNodes('entity_embedding', q.top_k, q.embedding)
    YIELD node, score
    RETURN node, score AS vector_score, 0.0 AS text_score
    UNION ALL
    CALL db.index.fulltext.queryNodes('entity_synonyms', q.text_query, {limit: q.top_k})
    YIELD node, score
    RETURN node, 0.0 AS vector_score, score AS text_score
}
WITH node, max(vector_score) AS max_vec, max(text_score) AS max_text
RETURN node.name AS name, [l IN labels(node) WHERE l <> 'Entity'][0] AS label, node.description AS description,
       node.synonyms AS synonyms, (max_vec + max_text) AS score
ORDER BY score DESC
LIMIT $top_k
"""

# ==========================================
# ОБХОД ГРАФА (Traversal)
# ==========================================

TRAVERSE_PATHS = """
MATCH path = (start:Entity)-[r*1..2]-(end:Entity)
WHERE start.name IN $entry_nodes
  AND all(rel IN relationships(path) WHERE rel.confidence >= $min_confidence)
RETURN path
"""

GET_CHUNKS_FOR_ENTITIES = """
MATCH (e:Entity)-[:EXTRACTED_FROM]->(c:Chunk)
WHERE e.name IN $entity_names
RETURN c.chunk_id AS chunk_id, c.text AS text, c.chunk_index AS chunk_index,
       c.page_number AS page_number, c.section AS section, c.source_filename AS source_filename
"""

# ==========================================
# ЭКСПЕРТНАЯ КОРРЕКТИРОВКА (Feedback)
# ==========================================

DELETE_RELATIONSHIP = """
MATCH (s:Entity {name: $source})-[r]->(t:Entity {name: $target})
WHERE type(r) = $rel_type
DELETE r
RETURN count(r) AS deleted_count
"""

