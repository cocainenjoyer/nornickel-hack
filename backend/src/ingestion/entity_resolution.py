"""Дедупликация и слияние сущностей (Entity Resolution).

Оптимизированная версия: in-memory кэш сущностей, матричный cosine similarity,
batch resolve для обработки всех сущностей документа за минимум запросов к Neo4j.
"""

import numpy as np
from src.utils.profiler import profile_async_time

from src.graph.repository import GraphRepository
from src.logger import setup_logger
from src.nlp.embeddings import EmbeddingService
from src.nlp.lemmatizer import Lemmatizer
from src.schemas.extraction import EntitySchema

logger = setup_logger(__name__)


class EntityResolver:
    """Программное слияние одинаковых по смыслу сущностей.

    Использует in-memory кэш: при первом обращении к label загружает
    все сущности из Neo4j один раз, далее обновляет кэш локально.
    """

    def __init__(
        self,
        graph_repo: GraphRepository,
        embedding_service: EmbeddingService,
        lemmatizer: Lemmatizer,
        similarity_threshold: float,
    ):
        self._repo = graph_repo
        self._embedder = embedding_service
        self._lemmatizer = lemmatizer
        self._threshold = similarity_threshold
        # In-memory кэш: {label: list[EntitySchema]}
        self._cache: dict[str, list[EntitySchema]] = {}
        # Кэш матриц эмбеддингов: {label: np.ndarray shape (N, dim)}
        self._embedding_matrices: dict[str, np.ndarray] = {}

    def clear_cache(self) -> None:
        """Сброс кэша (между обработками документов, если нужно)."""
        self._cache.clear()
        self._embedding_matrices.clear()

    async def _ensure_cache(self, label: str) -> None:
        """Загрузка сущностей по label в кэш (один раз)."""
        if label in self._cache:
            return

        existing = await self._repo.get_entities_by_label(label)
        self._cache[label] = existing

        # Построение матрицы эмбеддингов для быстрого cosine similarity
        embeddings = [e.embedding for e in existing if e.embedding]
        if embeddings:
            self._embedding_matrices[label] = np.array(embeddings, dtype=np.float32)
        else:
            self._embedding_matrices[label] = np.empty((0, 0), dtype=np.float32)

    def _find_best_match(
        self, embedding: list[float], label: str
    ) -> tuple[EntitySchema | None, float]:
        """Поиск ближайшей сущности через матричный cosine similarity."""
        matrix = self._embedding_matrices.get(label)
        if matrix is None or matrix.size == 0:
            return None, -1.0

        vec = np.array(embedding, dtype=np.float32)
        norm_vec = np.linalg.norm(vec)
        if norm_vec == 0:
            return None, -1.0

        # Нормализация матрицы построчно
        norms = np.linalg.norm(matrix, axis=1)
        # Защита от нулевых норм
        valid_mask = norms > 0
        if not np.any(valid_mask):
            return None, -1.0

        # Cosine similarity: (matrix @ vec) / (norms * norm_vec)
        similarities = np.zeros(len(norms), dtype=np.float32)
        similarities[valid_mask] = (matrix[valid_mask] @ vec) / (
            norms[valid_mask] * norm_vec
        )

        best_idx = int(np.argmax(similarities))
        best_sim = float(similarities[best_idx])

        cached_entities = self._cache[label]
        # Индекс в cached_entities с эмбеддингами может не совпадать
        # Матрица содержит только сущности с эмбеддингами — нужен маппинг
        entities_with_emb = [e for e in cached_entities if e.embedding]
        if best_idx < len(entities_with_emb):
            return entities_with_emb[best_idx], best_sim

        return None, -1.0

    def _update_cache(self, entity: EntitySchema) -> None:
        """Добавление новой сущности в кэш и обновление матрицы эмбеддингов."""
        label = entity.label
        if label not in self._cache:
            self._cache[label] = []

        self._cache[label].append(entity)

        if entity.embedding:
            vec = np.array([entity.embedding], dtype=np.float32)
            matrix = self._embedding_matrices.get(label)
            if matrix is None or matrix.size == 0:
                self._embedding_matrices[label] = vec
            else:
                self._embedding_matrices[label] = np.vstack([matrix, vec])

    @profile_async_time
    async def resolve_batch(
        self, entities: list[EntitySchema]
    ) -> list[EntitySchema]:
        """Батч-обработка entity resolution для всех сущностей.

        1. Группировка по label → загрузка кэша один раз на label.
        2. Лемматизация + подготовка текстов для эмбеддингов.
        3. Один вызов embed_batch() для всех сущностей.
        4. Матричный cosine similarity для поиска дубликатов.
        """
        if not entities:
            return []

        # 1. Лемматизация + подготовка синонимов
        texts_to_embed: list[str] = []
        for entity in entities:
            original_name = entity.name
            lemmatized_name = self._lemmatizer.lemmatize(original_name)
            entity.name = lemmatized_name.title() if lemmatized_name else original_name

            if not entity.synonyms:
                entity.synonyms = []
            if original_name.lower() not in [s.lower() for s in entity.synonyms]:
                entity.synonyms.append(original_name)

            text_to_embed = f"{entity.name}: {entity.description or ''}"
            texts_to_embed.append(text_to_embed)

        # 2. Батч-эмбеддинг (параллельный через TaskGroup внутри)
        embeddings = await self._embedder.embed_batch(texts_to_embed)
        for i, entity in enumerate(entities):
            entity.embedding = embeddings[i]

        # 3. Загрузка кэшей по уникальным labels (один раз на label)
        unique_labels = {e.label for e in entities}
        for label in unique_labels:
            await self._ensure_cache(label)

        # 4. Resolve каждой сущности с использованием кэша
        resolved: list[EntitySchema] = []
        for entity in entities:
            try:
                result = self._resolve_single_cached(entity)
                resolved.append(result)
            except Exception as e:
                logger.error(
                    "Entity resolution failed for '%s': %s", entity.name, e
                )
                resolved.append(entity)

        return resolved

    def _resolve_single_cached(self, entity: EntitySchema) -> EntitySchema:
        """Resolve одной сущности используя in-memory кэш (без I/O)."""
        best_match, best_similarity = self._find_best_match(
            entity.embedding, entity.label
        )

        if best_match and best_similarity >= self._threshold:
            logger.info(
                "Entity merged: '%s' -> '%s' (sim=%.3f)",
                entity.name,
                best_match.name,
                best_similarity,
            )

            # Обновляем синонимы в кэше
            new_synonyms = set(best_match.synonyms)
            new_synonyms.add(entity.name)
            for syn in entity.synonyms:
                new_synonyms.add(syn)
            best_match.synonyms = list(new_synonyms)

            return best_match

        # Новая сущность — добавляем в кэш
        self._update_cache(entity)
        return entity

    async def resolve(self, entity: EntitySchema) -> EntitySchema:
        """Совместимый метод для единичного resolve (фоллбэк)."""
        results = await self.resolve_batch([entity])
        return results[0]
