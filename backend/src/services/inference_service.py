import json

from src.clients.llm_client import LLMClient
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
from src.services.scoring_service import ScoringService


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

    async def generate_hypotheses(
        self, request: HypothesisGenerateRequestSchema
    ) -> HypothesisListResponseSchema:
        """Полный пайплайн генерации гипотез."""

        # 1. Извлечение сущностей из запроса через LLM
        prompt = QUERY_ENTITIES_PROMPT.format(query=request.query)
        # system_prompt можно оставить пустым или передать prompt туда
        response_json = await self.llm_client.generate_json(
            system_prompt="Ты эксперт в материаловедении.", user_prompt=prompt
        )
        entities = response_json.get("entities", [])
        if not entities:
            return HypothesisListResponseSchema(
                hypotheses=[], query=request.query, total=0
            )

        # 2. Векторизация каждой сущности
        embeddings = await self.embedding_service.embed_batch(entities)

        # 3. Гибридный поиск точек входа
        entry_nodes = set()
        for i, text_query in enumerate(entities):
            embedding = embeddings[i]
            found_entities = await self.hybrid_searcher.hybrid_search(
                embedding=embedding, text_query=text_query, top_k=5
            )
            for entity in found_entities:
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

        # Подготовка данных для скоринга и получения чанков
        paths_with_source_counts = []
        path_to_chunks = {}
        for path in paths:
            # Собираем имена сущностей из пути для получения их чанков
            entity_names = [node.name for node in path.nodes]
            chunks = await self.graph_traverser.get_chunks_for_entities(entity_names)
            unique_filenames = {chunk.source_filename for chunk in chunks}
            paths_with_source_counts.append((path, len(unique_filenames)))
            path_to_chunks[id(path)] = chunks

        # 5. Расчет скоров и ранжирование (топ-5)
        # 6. Расчет uncertainty выполняется внутри rank_paths
        ranked_paths = self.scoring_service.rank_paths(
            paths_with_source_counts, request.weights, top_n=5
        )

        hypotheses = []
        for rank, scored_path in enumerate(ranked_paths, start=1):
            path = scored_path.path
            chunks = path_to_chunks[id(path)]
            
            # 7. LLM-синтез
            context_parts = []
            for chunk in chunks:
                context_parts.append(
                    f"Файл: {chunk.source_filename}, Стр: {chunk.page_number}\nТекст: {chunk.text}"
                )
            # Добавляем инфо из связей графа в контекст
            graph_context = []
            for rel in path.relationships:
                cond = f" ({rel.condition})" if rel.condition else ""
                val = f" {rel.value}" if rel.value else ""
                graph_context.append(f"{rel.source} {rel.type}{val} {rel.target}{cond}")
            
            context_text = "Связи из графа:\n" + "\n".join(graph_context) + "\n\nВыдержки из документов:\n" + "\n\n".join(context_parts)

            sys_prompt = SYNTHESIS_SYSTEM_PROMPT.format(
                uncertainty_level=scored_path.uncertainty.level,
                context=context_text,
                query=request.query,
            )

            synth_response = await self.llm_client.generate_json(
                system_prompt=sys_prompt, user_prompt="Сгенерируй гипотезу в формате JSON."
            )

            # Обновляем missing_data в uncertainty из ответа LLM
            missing_data = synth_response.get("missing_data", [])
            scored_path.uncertainty.missing_data = missing_data

            # 8. Сборка HypothesisResponseSchema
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
            
            # Дедупликация sources для вывода
            sources = []
            seen_sources = set()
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
            hypotheses.append(hypothesis)

        return HypothesisListResponseSchema(
            hypotheses=hypotheses, query=request.query, total=len(hypotheses)
        )
