"""Сервис индексации документов."""

import asyncio
from typing import Any

from src.exceptions import DocumentParsingError
from src.graph.repository import GraphRepository
from src.ingestion.chunker import TextChunker
from src.ingestion.entity_resolution import EntityResolver
from src.ingestion.extractor import KnowledgeExtractor
from src.ingestion.parser import DocumentParser
from src.logger import setup_logger
from src.schemas.document import TaskStatsSchema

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
        """Обработка одного файла."""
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

            # Запись чанков в Neo4j
            for chunk in chunks:
                await self._repo.merge_chunk(chunk)

            # 3. Экстракция
            extraction_results = await self._extractor.extract_batch(chunks)

            # 4. Entity Resolution & Запись в Neo4j
            for i, result in enumerate(extraction_results):
                chunk = chunks[i]
                chunk_id = f"{chunk.source_filename}_{chunk.chunk_index}"

                for entity in result.nodes:
                    # Разрешение сущности (Entity Resolution)
                    resolved_entity = await self._resolver.resolve(entity)
                    
                    # Сохранение в Neo4j
                    await self._repo.merge_entity(resolved_entity)
                    stats.nodes_created += 1

                    # Связь чанка и сущности
                    await self._repo.link_entity_to_chunk(resolved_entity.name, chunk_id)

                for rel in result.relationships:
                    # Внимание: здесь мы предполагаем, что имена source и target
                    # тоже прошли лемматизацию во время resolve. Для простоты 
                    # сохраняем как есть, так как LLM должен был отдать имена,
                    # совпадающие с nodes, а resolve мог их поменять.
                    # Для большей точности можно было бы маппить имена, но это
                    # усложнит код. Оставляем как есть (MERGE_RELATIONSHIP 
                    # просто привяжет к узлам с этими именами).
                    
                    # Приводим имена к лемматизированному виду
                    lemmatized_source = self._resolver._lemmatizer.lemmatize(rel.source)
                    lemmatized_target = self._resolver._lemmatizer.lemmatize(rel.target)
                    
                    if lemmatized_source:
                        rel.source = lemmatized_source.title()
                    if lemmatized_target:
                        rel.target = lemmatized_target.title()

                    await self._repo.merge_relationship(rel)
                    stats.relationships_created += 1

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
