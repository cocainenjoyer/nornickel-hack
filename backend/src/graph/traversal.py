from neo4j import AsyncDriver

from src.graph import queries
from src.schemas.search import (
    ChunkResponseSchema,
    EntitySearchResponseSchema,
    PathResponseSchema,
    RelationshipPathSchema,
)


class GraphTraverser:
    """Класс для обхода графа знаний и извлечения связей."""

    def __init__(self, driver: AsyncDriver):
        self.driver = driver

    async def find_paths(
        self, entry_nodes: list[str], max_hops: int = 2, min_confidence: float = 0.4
    ) -> list[PathResponseSchema]:
        """Поиск путей заданной длины от переданных точек входа."""
        # TODO: Динамическое использование max_hops в запросе, если потребуется
        async with self.driver.session() as session:
            result = await session.run(
                queries.TRAVERSE_PATHS,
                entry_nodes=entry_nodes,
                min_confidence=min_confidence,
            )
            paths = []
            async for record in result:
                path_obj = record["path"]
                nodes = []
                relationships = []

                for node in path_obj.nodes:
                    label = next((l for l in node.labels if l != "Entity"), "Unknown")
                    nodes.append(
                        EntitySearchResponseSchema(
                            name=node["name"],
                            label=label,  # type: ignore
                            description=node.get("description"),
                            synonyms=node.get("synonyms") or [],
                            embedding=None,
                            score=None,
                        )
                    )

                for rel in path_obj.relationships:
                    relationships.append(
                        RelationshipPathSchema(
                            type=rel.type,
                            source=rel.start_node["name"],
                            target=rel.end_node["name"],
                            value=rel.get("value"),
                            condition=rel.get("condition"),
                            confidence=rel.get("confidence"),
                        )
                    )

                paths.append(PathResponseSchema(nodes=nodes, relationships=relationships))

            return paths

    async def get_chunks_for_entities(self, entity_names: list[str]) -> list[ChunkResponseSchema]:
        """Получение списка чанков, из которых были извлечены данные сущности."""
        async with self.driver.session() as session:
            result = await session.run(
                queries.GET_CHUNKS_FOR_ENTITIES, entity_names=entity_names
            )
            chunks = []
            async for record in result:
                chunks.append(
                    ChunkResponseSchema(
                        text=record["text"],
                        chunk_index=record["chunk_index"],
                        page_number=record["page_number"],
                        section=record["section"],
                        source_filename=record["source_filename"],
                    )
                )
            return chunks
