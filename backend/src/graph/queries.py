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

CREATE_VECTOR_INDEX = """
CREATE VECTOR INDEX entity_embedding IF NOT EXISTS
FOR (e:Entity) ON (e.embedding)
OPTIONS {indexConfig: {
 `vector.dimensions`: 256,
 `vector.similarity_function`: 'cosine'
}}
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
