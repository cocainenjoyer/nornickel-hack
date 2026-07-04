"""Извлечение структурированных знаний из текста через LLM."""

import asyncio
from src.utils.profiler import profile_async_time

from src.clients.llm_client import LLMClient
from src.exceptions import LLMExtractionError
from src.logger import setup_logger
from src.prompts.extraction import EXTRACTION_SYSTEM_PROMPT
from src.schemas.extraction import (
    ChunkSchema,
    EntitySchema,
    ExtractionResultSchema,
    RelationshipSchema,
)

logger = setup_logger(__name__)


class KnowledgeExtractor:
    """Извлечение сущностей и связей из текстовых чанков через LLM."""

    def __init__(self, llm_client: LLMClient, semaphore_limit: int):
        self._llm = llm_client
        self._semaphore = asyncio.Semaphore(semaphore_limit)

    async def extract_from_chunk(
        self, chunk: ChunkSchema
    ) -> ExtractionResultSchema:
        """Извлечение фактов из одного чанка через вызов LLM."""
        async with self._semaphore:
            try:
                raw = await self._llm.generate_json(
                    system_prompt=EXTRACTION_SYSTEM_PROMPT,
                    user_prompt=chunk.text,
                )
                return self._validate_response(raw, chunk)
            except Exception as e:
                logger.warning(
                    "Extraction failed for chunk %s_p%d_c%d: %s",
                    chunk.source_filename,
                    chunk.page_number,
                    chunk.chunk_index,
                    e,
                )
                return ExtractionResultSchema()

    @profile_async_time
    async def extract_batch(
        self, chunks: list[ChunkSchema]
    ) -> list[ExtractionResultSchema]:
        """Параллельная обработка батча чанков с ограничением конкурентности."""
        if not chunks:
            return []

        logger.info("Starting extraction batch: %d chunks", len(chunks))

        tasks = [self.extract_from_chunk(chunk) for chunk in chunks]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        extraction_results: list[ExtractionResultSchema] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(
                    "Extraction task %d failed: %s", i, result
                )
                extraction_results.append(ExtractionResultSchema())
            else:
                extraction_results.append(result)

        total_nodes = sum(len(r.nodes) for r in extraction_results)
        total_rels = sum(len(r.relationships) for r in extraction_results)
        logger.info(
            "Extraction batch done: nodes=%d, relationships=%d",
            total_nodes,
            total_rels,
        )
        return extraction_results

    @staticmethod
    def _validate_response(
        raw: dict, chunk: ChunkSchema
    ) -> ExtractionResultSchema:
        """Валидация и парсинг JSON-ответа LLM в Pydantic-схему."""
        nodes: list[EntitySchema] = []
        for node_data in raw.get("nodes", []):
            try:
                nodes.append(EntitySchema(**node_data))
            except Exception as e:
                logger.warning("Invalid node data: %s — %s", node_data, e)

        relationships: list[RelationshipSchema] = []
        for rel_data in raw.get("relationships", []):
            try:
                relationships.append(RelationshipSchema(**rel_data))
            except Exception as e:
                logger.warning("Invalid relationship data: %s — %s", rel_data, e)

        return ExtractionResultSchema(
            nodes=nodes, relationships=relationships
        )
