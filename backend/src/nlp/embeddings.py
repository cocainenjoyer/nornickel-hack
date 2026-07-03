"""Сервис для генерации эмбеддингов через Yandex API."""

import httpx
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Сервис для генерации эмбеддингов через Yandex Foundation Models API."""

    def __init__(self, model_name: str, api_key: str):
        self.model_name = model_name
        self.api_key = api_key
        self.url = "https://llm.api.cloud.yandex.net/foundationModels/v1/textEmbedding"

    async def embed(self, text: str) -> list[float]:
        """Генерация одного эмбеддинга."""
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Батч-генерация эмбеддингов."""
        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Content-Type": "application/json",
        }

        embeddings: list[list[float]] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for text in texts:
                payload = {
                    "modelUri": self.model_name,
                    "text": text,
                }
                response = await client.post(self.url, headers=headers, json=payload)
                if response.status_code != 200:
                    logger.error(
                        "Embedding API error %s: %s", response.status_code, response.text
                    )
                response.raise_for_status()
                data = response.json()
                embeddings.append(data.get("embedding", []))

        return embeddings
