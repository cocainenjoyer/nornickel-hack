from neo4j import AsyncDriver

from src.graph import queries
from src.logger import setup_logger
from src.schemas.extraction import (
    ChunkSchema,
    DocumentMetaSchema,
    EntitySchema,
    RelationshipSchema,
)

logger = setup_logger(__name__)


class GraphRepository:
    """Репозиторий для взаимодействия с Neo4j."""

    def __init__(self, driver: AsyncDriver):
        self.driver = driver

    async def init_schema(self) -> None:
        """Инициализация схемы БД (constraints, индексы)."""
        async with self.driver.session() as session:
            for constraint_query in queries.CREATE_CONSTRAINTS:
                try:
                    await session.run(constraint_query)
                except Exception as e:
                    logger.warning(f"Failed to create constraint: {e}")

            try:
                await session.run(queries.CREATE_VECTOR_INDEX)
            except Exception as e:
                logger.warning(f"Failed to create vector index: {e}")

            try:
                await session.run(queries.CREATE_FULLTEXT_INDEX)
            except Exception as e:
                logger.warning(f"Failed to create fulltext index: {e}")

            logger.info("Neo4j schema initialized")

    async def merge_document(self, doc_meta: DocumentMetaSchema) -> None:
        """Добавление или обновление метаданных документа."""
        async with self.driver.session() as session:
            await session.run(
                queries.MERGE_DOCUMENT,
                filename=doc_meta.filename,
                filetype=doc_meta.filetype,
                page_count=doc_meta.page_count,
                authors=doc_meta.authors,
                publication_date=doc_meta.publication_date,
                experiment_conditions=doc_meta.experiment_conditions,
                uploaded_at=doc_meta.uploaded_at.isoformat(),
            )

    async def merge_chunk(self, chunk: ChunkSchema) -> None:
        """Добавление чанка текста и связи с документом."""
        chunk_id = f"{chunk.source_filename}_{chunk.chunk_index}"
        async with self.driver.session() as session:
            await session.run(
                queries.MERGE_CHUNK,
                chunk_id=chunk_id,
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section=chunk.section,
                source_filename=chunk.source_filename,
            )

    async def merge_entity(self, entity: EntitySchema) -> None:
        """Добавление или обновление сущности."""
        query = queries.get_merge_entity_query(entity.label)
        async with self.driver.session() as session:
            await session.run(
                query,
                name=entity.name,
                description=entity.description,
                synonyms=entity.synonyms,
                embedding=entity.embedding,
            )

    async def merge_relationship(self, rel: RelationshipSchema) -> None:
        """Добавление смысловой связи между сущностями."""
        query = queries.get_merge_relationship_query(rel.type)
        async with self.driver.session() as session:
            await session.run(
                query,
                source=rel.source,
                target=rel.target,
                value=rel.value,
                condition=rel.condition,
                concentration=rel.concentration,
                raw_relation=rel.raw_relation,
                confidence=rel.confidence,
            )

    async def link_entity_to_chunk(self, entity_name: str, chunk_id: str) -> None:
        """Создание связи EXTRACTED_FROM между сущностью и чанком."""
        async with self.driver.session() as session:
            await session.run(
                queries.LINK_ENTITY_TO_CHUNK, entity_name=entity_name, chunk_id=chunk_id
            )

    async def get_entities_by_label(self, label: str) -> list[EntitySchema]:
        """Получение всех сущностей с заданным label для дедупликации."""
        async with self.driver.session() as session:
            result = await session.run(queries.GET_ENTITIES_BY_LABEL, label=label)
            entities = []
            async for record in result:
                entities.append(
                    EntitySchema(
                        name=record["name"],
                        label=label,  # type: ignore
                        description=record["description"],
                        synonyms=record["synonyms"] or [],
                        embedding=record["embedding"],
                    )
                )
            return entities

    async def update_entity_synonyms(self, name: str, synonyms: list[str]) -> None:
        """Обновление массива синонимов узла."""
        async with self.driver.session() as session:
            await session.run(queries.UPDATE_ENTITY_SYNONYMS, name=name, synonyms=synonyms)

    async def delete_relationship(self, source: str, target: str, rel_type: str) -> bool:
        """Удаление связи между сущностями (экспертная корректировка)."""
        async with self.driver.session() as session:
            result = await session.run(
                queries.DELETE_RELATIONSHIP,
                source=source,
                target=target,
                rel_type=rel_type,
            )
            record = await result.single()
            deleted = record["deleted_count"] if record else 0
            if deleted > 0:
                logger.info(f"Deleted relationship {source} -[{rel_type}]-> {target}")
            else:
                logger.warning(f"Relationship not found: {source} -[{rel_type}]-> {target}")
            return deleted > 0

