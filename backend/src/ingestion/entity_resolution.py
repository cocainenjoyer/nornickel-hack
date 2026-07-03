"""Дедупликация и слияние сущностей (Entity Resolution)."""

import numpy as np

from src.exceptions import EntityResolutionError
from src.graph.repository import GraphRepository
from src.logger import setup_logger
from src.nlp.embeddings import EmbeddingService
from src.nlp.lemmatizer import Lemmatizer
from src.schemas.extraction import EntitySchema

logger = setup_logger(__name__)


class EntityResolver:
    """Программное слияние одинаковых по смыслу сущностей."""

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

    async def resolve(self, entity: EntitySchema) -> EntitySchema:
        """Полный цикл entity resolution для одной сущности.

        Возвращает сущность с каноничным именем (в случае merge)
        или саму сущность (если это новый узел).
        """
        try:
            # 1. Лемматизация имени (поиск начальной формы)
            original_name = entity.name
            lemmatized_name = self._lemmatizer.lemmatize(original_name)
            entity.name = lemmatized_name.title() if lemmatized_name else original_name

            if not entity.synonyms:
                entity.synonyms = []
            if original_name.lower() not in [s.lower() for s in entity.synonyms]:
                entity.synonyms.append(original_name)

            # 2. Генерация эмбеддинга
            text_to_embed = f"{entity.name}: {entity.description or ''}"
            embedding = await self._embedder.embed(text_to_embed)
            entity.embedding = embedding

            # 3. Поиск существующих сущностей в графе
            existing_entities = await self._repo.get_entities_by_label(entity.label)

            if not existing_entities:
                return entity

            # 4. Поиск ближайшей сущности по косинусной близости
            best_match: EntitySchema | None = None
            best_similarity = -1.0

            vec_a = np.array(embedding)
            norm_a = np.linalg.norm(vec_a)
            if norm_a == 0:
                return entity

            for existing in existing_entities:
                if not existing.embedding:
                    continue
                
                vec_b = np.array(existing.embedding)
                norm_b = np.linalg.norm(vec_b)
                if norm_b == 0:
                    continue

                similarity = np.dot(vec_a, vec_b) / (norm_a * norm_b)
                if similarity > best_similarity:
                    best_similarity = similarity
                    best_match = existing

            # 5. Принятие решения о слиянии
            if best_match and best_similarity >= self._threshold:
                logger.info(
                    "Entity merged: '%s' -> '%s' (sim=%.3f)",
                    entity.name,
                    best_match.name,
                    best_similarity,
                )
                
                # Добавляем новое имя и синонимы к существующей сущности
                new_synonyms = set(best_match.synonyms)
                new_synonyms.add(entity.name)
                for syn in entity.synonyms:
                    new_synonyms.add(syn)
                
                new_synonyms_list = list(new_synonyms)
                
                # Обновляем синонимы в базе
                await self._repo.update_entity_synonyms(best_match.name, new_synonyms_list)
                
                # Возвращаем старую сущность как каноничную, чтобы связи прикрепились к ней
                best_match.synonyms = new_synonyms_list
                return best_match
            
            return entity

        except Exception as e:
            logger.error("Entity resolution failed for '%s': %s", entity.name, e)
            # В случае ошибки возвращаем как есть, чтобы не потерять данные
            if not entity.embedding:
                try:
                    text_to_embed = f"{entity.name}: {entity.description or ''}"
                    entity.embedding = await self._embedder.embed(text_to_embed)
                except Exception:
                    pass
            return entity
