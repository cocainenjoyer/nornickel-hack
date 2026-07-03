from neo4j import AsyncDriver

from src.graph import queries
from src.schemas.search import EntitySearchResponseSchema


class HybridSearcher:
    """Класс для выполнения векторного, лексического и гибридного поиска по графу."""

    def __init__(self, driver: AsyncDriver):
        self.driver = driver

    def _parse_entity_record(self, record) -> EntitySearchResponseSchema:
        """Вспомогательный метод для парсинга записи ответа."""
        return EntitySearchResponseSchema(
            name=record["name"],
            label=record["label"],
            description=record["description"],
            synonyms=record["synonyms"] or [],
            embedding=None,  # Эмбеддинг обычно не нужен в выдаче поиска
            score=record["score"],
        )

    async def vector_search(self, embedding: list[float], top_k: int = 10) -> list[EntitySearchResponseSchema]:
        """Поиск по Vector Index."""
        async with self.driver.session() as session:
            result = await session.run(
                queries.VECTOR_SEARCH,
                embedding=embedding,
                top_k=top_k,
            )
            entities = []
            async for record in result:
                entities.append(self._parse_entity_record(record))
            return entities

    async def fulltext_search(self, query: str, top_k: int = 10) -> list[EntitySearchResponseSchema]:
        """Поиск по Full-Text Index (BM25 на synonyms)."""
        async with self.driver.session() as session:
            result = await session.run(
                queries.FULLTEXT_SEARCH,
                {"query": query, "top_k": top_k},
            )
            entities = []
            async for record in result:
                entities.append(self._parse_entity_record(record))
            return entities

    async def hybrid_search(self, embedding: list[float], text_query: str, top_k: int = 10) -> list[EntitySearchResponseSchema]:
        """Объединение результатов векторного и лексического поиска, дедупликация через RRF."""
        async with self.driver.session() as session:
            result = await session.run(
                queries.HYBRID_SEARCH_BATCH,
                queries=[
                    {
                        "embedding": embedding,
                        "text_query": text_query,
                        "top_k": top_k,
                    }
                ],
                top_k=top_k,
            )
            entities = []
            async for record in result:
                entities.append(self._parse_entity_record(record))
            return entities
