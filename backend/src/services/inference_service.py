"""Сервис генерации гипотез.

Оптимизированная версия: параллельный hybrid search, параллельный
chunks fetch, параллельный LLM-синтез через asyncio.TaskGroup.
"""

import asyncio

from src.utils.profiler import profile_async_time
from src.clients.llm_client import LLMClient
from src.logger import setup_logger
logger = setup_logger(__name__)
from src.graph.repository import GraphRepository
from src.graph.traversal import GraphTraverser
from src.graph.vector_search import HybridSearcher
from src.nlp.embeddings import EmbeddingService
from src.prompts.synthesis import QUERY_ENTITIES_PROMPT, SYNTHESIS_SYSTEM_PROMPT
from src.schemas.hypothesis import (
    HypothesisGenerateRequestSchema,
    HypothesisListResponseSchema,
    HypothesisResponseSchema,
    PathEdgeSchema,
    SourceSchema,
)
from src.schemas.search import ChunkResponseSchema, PathResponseSchema
from src.services.scoring_service import ScoredPath, ScoringService


class InferenceService:
    """Сервис для генерации гипотез."""

    def __init__(
        self,
        llm_client: LLMClient,
        embedding_service: EmbeddingService,
        hybrid_searcher: HybridSearcher,
        graph_traverser: GraphTraverser,
        scoring_service: ScoringService,
        graph_repo: GraphRepository,
    ):
        self.llm_client = llm_client
        self.embedding_service = embedding_service
        self.hybrid_searcher = hybrid_searcher
        self.graph_traverser = graph_traverser
        self.scoring_service = scoring_service
        self.graph_repo = graph_repo

    @profile_async_time
    async def generate_hypotheses(
        self, request: HypothesisGenerateRequestSchema
    ) -> HypothesisListResponseSchema:
        """Полный пайплайн генерации гипотез."""

        # 1. Извлечение сущностей из запроса через LLM
        prompt = QUERY_ENTITIES_PROMPT.format(query=request.query)
        response_json = await self.llm_client.generate_json(
            system_prompt="Ты эксперт в материаловедении.", user_prompt=prompt
        )
        entities = response_json.get("entities", [])
        if not entities:
            return HypothesisListResponseSchema(
                hypotheses=[], query=request.query, total=0
            )

        # 2. Батч-векторизация всех сущностей (параллельно внутри)
        embeddings = await self.embedding_service.embed_batch(entities)

        # 3. Параллельный гибридный поиск для всех сущностей
        entry_nodes: set[str] = set()

        async def safe_hybrid_search(embedding, text_query, top_k):
            try:
                return await self.hybrid_searcher.hybrid_search(embedding=embedding, text_query=text_query, top_k=top_k)
            except Exception as e:
                logger.error("Hybrid search error for %s: %s", text_query, e)
                return []

        async with asyncio.TaskGroup() as tg:
            search_tasks = []
            for i, text_query in enumerate(entities):
                task = tg.create_task(
                    safe_hybrid_search(
                        embedding=embeddings[i], text_query=text_query, top_k=5
                    )
                )
                search_tasks.append(task)

        for task in search_tasks:
            for entity in task.result():
                entry_nodes.add(entity.name)

        if not entry_nodes:
            return HypothesisListResponseSchema(
                hypotheses=[], query=request.query, total=0
            )

        # 4. Обход графа
        paths = await self.graph_traverser.find_paths(
            entry_nodes=list(entry_nodes), max_hops=2, min_confidence=0.4
        )

        if not paths:
            return HypothesisListResponseSchema(
                hypotheses=[], query=request.query, total=0
            )

        # 5. Параллельное получение чанков для всех путей
        paths_with_chunks = await self._fetch_chunks_parallel(paths)

        # 6. Скоринг и ранжирование (топ-5)
        paths_with_source_counts = []
        for path, chunks in paths_with_chunks:
            unique_filenames = {chunk.source_filename for chunk in chunks}
            paths_with_source_counts.append((path, len(unique_filenames)))

        ranked_paths = self.scoring_service.rank_paths(
            paths_with_source_counts, request.weights, top_n=5
        )

        # Собираем чанки по path id для быстрого доступа
        path_to_chunks: dict[int, list[ChunkResponseSchema]] = {}
        for path, chunks in paths_with_chunks:
            path_to_chunks[id(path)] = chunks

        # 7. Параллельный LLM-синтез для всех top-N гипотез
        hypotheses = await self._synthesize_parallel(
            ranked_paths, path_to_chunks, request.query
        )

        return HypothesisListResponseSchema(
            hypotheses=hypotheses, query=request.query, total=len(hypotheses)
        )

    @profile_async_time
    async def _fetch_chunks_parallel(
        self, paths: list[PathResponseSchema]
    ) -> list[tuple[PathResponseSchema, list[ChunkResponseSchema]]]:
        """Параллельное получение чанков для всех путей."""
        results: list[tuple[PathResponseSchema, list[ChunkResponseSchema]]] = []

        async def safe_get_chunks(entity_names):
            try:
                return await self.graph_traverser.get_chunks_for_entities(entity_names)
            except Exception as e:
                logger.error("Get chunks error for %s: %s", entity_names, e)
                return []

        async with asyncio.TaskGroup() as tg:
            tasks = []
            for path in paths:
                entity_names = [node.name for node in path.nodes]
                task = tg.create_task(
                    safe_get_chunks(entity_names)
                )
                tasks.append((path, task))

        for path, task in tasks:
            results.append((path, task.result()))

        return results

    @profile_async_time
    async def _synthesize_parallel(
        self,
        ranked_paths: list[ScoredPath],
        path_to_chunks: dict[int, list[ChunkResponseSchema]],
        query: str,
    ) -> list[HypothesisResponseSchema]:
        """Параллельный LLM-синтез гипотез."""
        hypotheses: list[HypothesisResponseSchema | None] = [None] * len(ranked_paths)

        async with asyncio.TaskGroup() as tg:
            for rank, scored_path in enumerate(ranked_paths, start=1):
                tg.create_task(
                    self._synthesize_single(
                        rank, scored_path, path_to_chunks, query, hypotheses
                    )
                )

        # Фильтруем None (на случай ошибок)
        return [h for h in hypotheses if h is not None]

    async def _synthesize_single(
        self,
        rank: int,
        scored_path: ScoredPath,
        path_to_chunks: dict[int, list[ChunkResponseSchema]],
        query: str,
        results: list[HypothesisResponseSchema | None],
    ) -> None:
        """Синтез одной гипотезы через LLM."""
        try:
            path = scored_path.path
            chunks = path_to_chunks.get(id(path), [])
    
            # Формирование контекста
            context_parts = []
            for chunk in chunks:
                context_parts.append(
                    f"Файл: {chunk.source_filename}, Стр: {chunk.page_number}\nТекст: {chunk.text}"
                )

            graph_context = []
            for rel in path.relationships:
                cond = f" ({rel.condition})" if rel.condition else ""
                val = f" {rel.value}" if rel.value else ""
                graph_context.append(f"{rel.source} {rel.type}{val} {rel.target}{cond}")
    
            context_text = (
                "Связи из графа:\n"
                + "\n".join(graph_context)
                + "\n\nВыдержки из документов:\n"
                + "\n\n".join(context_parts)
            )
    
            sys_prompt = SYNTHESIS_SYSTEM_PROMPT.format(
                uncertainty_level=scored_path.uncertainty.level,
                context=context_text,
                query=query,
            )
    
            synth_response = await self.llm_client.generate_json(
                system_prompt=sys_prompt,
                user_prompt="Сгенерируй гипотезу в формате JSON.",
            )
    
            # Обновляем missing_data в uncertainty из ответа LLM
            missing_data = synth_response.get("missing_data", [])
            scored_path.uncertainty.missing_data = missing_data
    
            # Сборка HypothesisResponseSchema
            path_edges = [
                PathEdgeSchema(
                    from_entity=rel.source,
                    rel=rel.type,
                    to_entity=rel.target,
                    value=rel.value,
                    confidence=rel.confidence if rel.confidence is not None else 0.5,
                )
                for rel in path.relationships
            ]
    
            # Дедупликация sources
            sources = []
            seen_sources: set[str] = set()
            for chunk in chunks:
                source_key = f"{chunk.source_filename}:{chunk.page_number}:{chunk.text[:50]}"
                if source_key not in seen_sources:
                    sources.append(
                        SourceSchema(
                            text=chunk.text,
                            filename=chunk.source_filename,
                            page=chunk.page_number,
                        )
                    )
                    seen_sources.add(source_key)
    
            verification_data = synth_response.get("verification", {})
    
            hypothesis = HypothesisResponseSchema(
                rank=rank,
                score=scored_path.score,
                score_breakdown=scored_path.breakdown,
                title=synth_response.get("title", "Без названия"),
                reasoning=synth_response.get("reasoning", ""),
                risks=synth_response.get("risks", ""),
                uncertainty=scored_path.uncertainty,
                verification=verification_data,
                path=path_edges,
                sources=sources,
            )
    
            results[rank - 1] = hypothesis
        
        except Exception as e:
            logger.error("Synthesis error for rank %d: %s", rank, e)
