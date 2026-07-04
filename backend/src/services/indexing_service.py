"""Сервис индексации документов.

Оптимизированная версия: батчевая обработка чанков, сущностей, связей
через UNWIND-запросы Neo4j. Entity Resolution с in-memory кэшем.
"""

from typing import Any

from src.exceptions import DocumentParsingError
from src.graph.repository import GraphRepository
from src.ingestion.chunker import TextChunker
from src.ingestion.entity_resolution import EntityResolver
from src.ingestion.extractor import KnowledgeExtractor
from src.ingestion.parser import DocumentParser
from src.logger import setup_logger
from src.schemas.document import TaskStatsSchema
from src.schemas.extraction import EntitySchema, RelationshipSchema

logger = setup_logger(__name__)


class IndexingService:
    """Полный пайплайн обработки документа: парсинг -> чанкинг -> экстракция -> Neo4j."""

    def __init__(
        self,
        parser: DocumentParser,
        chunker: TextChunker,
        extractor: KnowledgeExtractor,
        resolver: EntityResolver,
        graph_repo: GraphRepository,
    ):
        self._parser = parser
        self._chunker = chunker
        self._extractor = extractor
        self._resolver = resolver
        self._repo = graph_repo

    async def process_batch(
        self,
        files: list[tuple[bytes, str, str]],  # (file_bytes, filename, content_type)
        task_id: str,
        task_store: dict[str, Any],
    ) -> None:
        """Обработка нескольких файлов в рамках одной задачи."""
        stats = TaskStatsSchema()
        task_store[task_id]["status"] = "processing"

        try:
            for file_bytes, filename, content_type in files:
                file_stats = await self.process_file(file_bytes, filename, content_type)

                stats.nodes_created += file_stats.nodes_created
                stats.relationships_created += file_stats.relationships_created
                stats.chunks_processed += file_stats.chunks_processed
                stats.errors.extend(file_stats.errors)

            task_store[task_id]["stats"] = stats
            task_store[task_id]["status"] = "completed"
        except Exception as e:
            logger.error("Batch processing failed for task %s: %s", task_id, e)
            task_store[task_id]["status"] = "failed"
            stats.errors.append(f"Global error: {str(e)}")
            task_store[task_id]["stats"] = stats

    async def process_file(
        self, file_bytes: bytes, filename: str, content_type: str
    ) -> TaskStatsSchema:
        """Обработка одного файла (оптимизированный батчевый пайплайн)."""
        stats = TaskStatsSchema()
        logger.info("Starting processing file: %s", filename)

        try:
            # 1. Парсинг
            pages_text, doc_meta = self._parser.parse(
                file_bytes, filename, content_type
            )
            await self._repo.merge_document(doc_meta)

            # 2. Чанкинг
            chunks = self._chunker.chunk_pages(pages_text, filename)
            stats.chunks_processed = len(chunks)

            # 3. Батч-запись чанков в Neo4j (один UNWIND вместо цикла)
            await self._repo.merge_chunks_batch(chunks)

            # 4. LLM-экстракция (уже параллельная через Semaphore)
            extraction_results = await self._extractor.extract_batch(chunks)

            # 5. Проверка результатов экстракции
            empty_count = sum(
                1 for r in extraction_results if not r.nodes and not r.relationships
            )
            if empty_count == len(extraction_results):
                raise RuntimeError(
                    f"LLM-экстракция провалилась для всех {len(chunks)} чанков. "
                    "Проверьте API-ключ и доступ к LLM."
                )
            if empty_count > 0:
                logger.warning(
                    "LLM-экстракция не удалась для %d из %d чанков",
                    empty_count,
                    len(chunks),
                )

            # 6. Сбор всех сущностей и связей из extraction results
            all_entities: list[EntitySchema] = []
            entity_chunk_links: list[dict[str, str]] = []
            all_relationships: list[RelationshipSchema] = []

            for i, result in enumerate(extraction_results):
                chunk = chunks[i]
                chunk_id = f"{chunk.source_filename}_{chunk.chunk_index}"

                for entity in result.nodes:
                    all_entities.append(entity)
                    # Запоминаем связь entity -> chunk (пока по оригинальному имени,
                    # обновим после resolve)
                    entity_chunk_links.append(
                        {"entity_idx": len(all_entities) - 1, "chunk_id": chunk_id}
                    )

                for rel in result.relationships:
                    all_relationships.append(rel)

            # 6. Батч Entity Resolution (кэш + матричный cosine + один embed_batch)
            resolved_entities = await self._resolver.resolve_batch(all_entities)
            stats.nodes_created = len(resolved_entities)

            # 7. Обновляем имена в chunk links после resolve
            final_links: list[dict[str, str]] = []
            for link_info in entity_chunk_links:
                idx = link_info["entity_idx"]
                resolved = resolved_entities[idx]
                final_links.append(
                    {"entity_name": resolved.name, "chunk_id": link_info["chunk_id"]}
                )

            # 8. Лемматизация source/target в связях
            for rel in all_relationships:
                lemmatized_source = self._resolver._lemmatizer.lemmatize(rel.source)
                lemmatized_target = self._resolver._lemmatizer.lemmatize(rel.target)

                if lemmatized_source:
                    rel.source = lemmatized_source.title()
                if lemmatized_target:
                    rel.target = lemmatized_target.title()

            stats.relationships_created = len(all_relationships)

            # 9. Дедупликация сущностей по имени (после resolve могут быть дубликаты)
            unique_entities: dict[str, EntitySchema] = {}
            for entity in resolved_entities:
                # При дубликате оставляем последнюю версию (с более полными synonyms)
                unique_entities[entity.name] = entity

            # 10. Батч-запись в Neo4j (по одному запросу на операцию)
            await self._repo.merge_entities_batch(list(unique_entities.values()))

            # Обновление синонимов для сущностей, которые были смёрджены
            synonym_updates: list[dict] = []
            seen_names: set[str] = set()
            for entity in resolved_entities:
                if entity.name not in seen_names and entity.synonyms:
                    synonym_updates.append(
                        {"name": entity.name, "synonyms": entity.synonyms}
                    )
                    seen_names.add(entity.name)

            await self._repo.update_entity_synonyms_batch(synonym_updates)
            await self._repo.link_entities_to_chunks_batch(final_links)
            await self._repo.merge_relationships_batch(all_relationships)

            logger.info("File %s processed successfully", filename)

        except DocumentParsingError as e:
            msg = f"Parsing error in {filename}: {e}"
            logger.error(msg)
            stats.errors.append(msg)
        except Exception as e:
            msg = f"Unexpected error in {filename}: {e}"
            logger.exception(msg)
            stats.errors.append(msg)

        return stats
