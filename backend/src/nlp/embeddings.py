"""Сервис для генерации эмбеддингов через Yandex API."""

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Сервис для генерации эмбеддингов через Yandex Foundation Models API."""

    def __init__(self, model_name: str, api_key: str, concurrency: int = 10):
        self.model_name = model_name
        self.api_key = api_key
        self.url = "https://llm.api.cloud.yandex.net/foundationModels/v1/textEmbedding"
        self._concurrency = concurrency
        self._semaphore = asyncio.Semaphore(concurrency)
        self._client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                "Authorization": f"Api-Key {api_key}",
                "Content-Type": "application/json",
            },
        )

    async def close(self) -> None:
        """Закрытие HTTP-клиента."""
        await self._client.aclose()

    async def embed(self, text: str) -> list[float]:
        """Генерация одного эмбеддинга."""
        return (await self.embed_batch([text]))[0]

    async def _embed_single(self, text: str) -> list[float]:
        """Отправка одного запроса с ограничением конкурентности."""
        async with self._semaphore:
            payload = {
                "modelUri": self.model_name,
                "text": text,
            }
            response = await self._client.post(self.url, json=payload)
            if response.status_code != 200:
                logger.error(
                    "Embedding API error %s: %s", response.status_code, response.text
                )
            response.raise_for_status()
            data = response.json()
            return data.get("embedding", [])

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Батч-генерация эмбеддингов с параллельными запросами."""
        if not texts:
            return []

        results: list[list[float]] = [[] for _ in texts]

        async with asyncio.TaskGroup() as tg:
            tasks = []
            for i, text in enumerate(texts):
                task = tg.create_task(self._embed_single(text))
                tasks.append((i, task))

        for i, task in tasks:
            results[i] = task.result()

        return results
