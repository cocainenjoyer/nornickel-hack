"""
Cypher-запросы как строковые константы (Модуль 3).
Динамические метки/типы связей нельзя параметризовать — они подставляются в
f-строку ТОЛЬКО после валидации по белым спискам (см. neo4j_client.py).
"""

# --- Схема: ограничения уникальности ---
CONSTRAINTS = [
    "CREATE CONSTRAINT document_filename IF NOT EXISTS FOR (d:Document) REQUIRE d.filename IS UNIQUE",
    "CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE",
    "CREATE CONSTRAINT entity_name IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
]

# --- Векторный индекс на Entity.embedding (dim=1024, cosine) ---
CREATE_VECTOR_INDEX = """
CREATE VECTOR INDEX entity_embedding_index IF NOT EXISTS
FOR (e:Entity) ON (e.embedding)
OPTIONS {indexConfig: {
    `vector.dimensions`: $dim,
    `vector.similarity_function`: 'cosine'
}}
"""

# --- Full-text индекс на synonyms (лексический BM25-поиск) ---
CREATE_FULLTEXT_INDEX = """
CREATE FULLTEXT INDEX entity_synonyms_index IF NOT EXISTS
FOR (e:Entity) ON EACH [e.synonyms, e.name]
"""

# --- Document / Chunk ---
MERGE_DOCUMENT = """
MERGE (d:Document {filename: $filename})
SET d.filetype = $filetype,
    d.page_count = $page_count,
    d.uploaded_at = $uploaded_at,
    d.authors = $authors,
    d.publication_date = $publication_date
"""

MERGE_CHUNK = """
MERGE (c:Chunk {chunk_id: $chunk_id})
SET c.text = $text,
    c.chunk_index = $chunk_index,
    c.page_number = $page_number,
    c.section = $section
WITH c
MATCH (d:Document {filename: $source_filename})
MERGE (c)-[:FROM_DOCUMENT]->(d)
"""

# --- Entity (label подставляется в f-строку после валидации) ---
MERGE_ENTITY = """
MERGE (e:Entity {{name: $name}})
SET e:{label},
    e.description = $description,
    e.synonyms = $synonyms,
    e.embedding = $embedding
"""

ADD_SYNONYM = """
MATCH (e:Entity {name: $name})
SET e.synonyms = CASE WHEN $synonym IN e.synonyms THEN e.synonyms ELSE e.synonyms + $synonym END
"""

# --- Смысловая связь (rel_type подставляется в f-строку после валидации) ---
MERGE_RELATIONSHIP = """
MATCH (a:Entity {{name: $source}})
MATCH (b:Entity {{name: $target}})
MERGE (a)-[r:{rel_type}]->(b)
SET r.value = $value,
    r.condition = $condition,
    r.concentration = $concentration,
    r.raw_relation = $raw_relation,
    r.confidence = CASE WHEN r.confidence IS NULL THEN $confidence
                        ELSE (CASE WHEN r.confidence > $confidence THEN r.confidence ELSE $confidence END) END
"""

LINK_EXTRACTED_FROM = """
MATCH (e:Entity {name: $entity_name})
MATCH (c:Chunk {chunk_id: $chunk_id})
MERGE (e)-[:EXTRACTED_FROM]->(c)
"""

# --- Поиск ---
VECTOR_SEARCH = """
CALL db.index.vector.queryNodes('entity_embedding_index', $top_k, $embedding)
YIELD node, score
RETURN node.name AS name, labels(node) AS labels, score AS score
"""

# Обход путей до 2 рёбер; рёбра с confidence < floor отсечены
FIND_PATHS = """
MATCH path = (start:Entity)-[rels:INCREASES|DECREASES|CONTAINS|AFFECTS*1..$max_hops]->(end:Entity)
WHERE start.name IN $entry_names
  AND ALL(r IN rels WHERE coalesce(r.confidence, 1.0) >= $confidence_floor)
WITH path, rels, nodes(path) AS ns
RETURN
  [n IN ns | n.name] AS entities,
  [r IN rels | {
      from: startNode(r).name, rel: type(r), to: endNode(r).name,
      value: r.value, confidence: coalesce(r.confidence, 1.0),
      concentration: r.concentration, condition: r.condition
  }] AS edges
LIMIT 200
"""

CHUNKS_FOR_ENTITIES = """
MATCH (e:Entity)-[:EXTRACTED_FROM]->(c:Chunk)-[:FROM_DOCUMENT]->(d:Document)
WHERE e.name IN $entity_names
RETURN DISTINCT c.chunk_id AS chunk_id, c.text AS text,
       d.filename AS filename, c.page_number AS page, c.section AS section
"""

SUBGRAPH = """
MATCH (center:Entity {name: $entity_name})
CALL {
    WITH center
    MATCH pathway = (center)-[:INCREASES|DECREASES|CONTAINS|AFFECTS*1..$max_hops]-(other:Entity)
    RETURN collect(DISTINCT other) AS others
}
WITH [center] + others AS ns
UNWIND ns AS n
WITH collect(DISTINCT n) AS nodes
UNWIND nodes AS a
MATCH (a)-[r:INCREASES|DECREASES|CONTAINS|AFFECTS]->(b:Entity)
WHERE b IN nodes
RETURN
  [n IN nodes | {id: n.name, label: n.name, group: [l IN labels(n) WHERE l <> 'Entity'][0], description: n.description}] AS graph_nodes,
  collect({source: a.name, target: b.name, label: type(r), value: r.value, confidence: coalesce(r.confidence, 1.0)}) AS graph_edges
"""

DELETE_RELATIONSHIP = """
MATCH (a:Entity {{name: $source}})-[r:{rel_type}]->(b:Entity {{name: $target}})
DELETE r
RETURN count(r) AS removed
"""

COUNT_GRAPH = """
MATCH (e:Entity) WITH count(e) AS entities
MATCH (:Entity)-[r:INCREASES|DECREASES|CONTAINS|AFFECTS]->(:Entity) WITH entities, count(r) AS relationships
OPTIONAL MATCH (d:Document) WITH entities, relationships, count(d) AS documents
OPTIONAL MATCH (c:Chunk) RETURN entities, relationships, documents, count(c) AS chunks
"""

DELETE_ALL = "MATCH (n) DETACH DELETE n"
