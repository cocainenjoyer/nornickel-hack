"""
Модуль эмбеддингов — Yandex AI Studio (text-embeddings-v2, dim=256).

API-вызовы к нативному эндпоинту /textEmbedding:
  - kind="query"   → модель из EMBEDDING_MODEL_NAME (…-query)
  - kind="passage" → та же модель с суффиксом …-doc (для документов/сущностей)

Fallback: EMBEDDING_USE_FALLBACK=true → детерминированный хеш-эмбеддинг той же
размерности (офлайн-тесты/демо без сети). Семантики не несёт, но пайплайн проходит.
"""

import hashlib
import logging
import math
import re
import time

from src.clients.yandex_client import YandexAPIError, post_json
from src.settings import get_settings

logger = logging.getLogger(__name__)


def _model_uri(kind: str) -> str:
    settings = get_settings()
    return settings.embed_query_model if kind == "query" else settings.embed_doc_model


# ---------------------------------------------------------------------------
# Fallback: детерминированный хеш-эмбеддинг (bag-of-words hashing + L2-норма)
# ---------------------------------------------------------------------------
def _fallback_embed(text: str) -> list[float]:
    dim = get_settings().EMBEDDING_DIM
    vec = [0.0] * dim
    tokens = re.findall(r"\w+", text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def _yandex_embed(text: str, kind: str) -> list[float]:
    """Один эмбеддинг через Yandex API. Бросает YandexAPIError при неудаче."""
    settings = get_settings()
    data = post_json(
        settings.YANDEX_EMBED_URL,
        {"modelUri": _model_uri(kind), "text": text},
        folder_id=settings.embed_folder_id,
    )
    embedding = data.get("embedding")
    if not embedding:
        raise YandexAPIError(f"Пустой embedding в ответе Yandex: {str(data)[:200]}")
    return [float(x) for x in embedding]


def embed(text: str, kind: str = "passage") -> list[float]:
    """
    Векторизует один текст.

    Args:
        text: входная строка.
        kind: "passage" (документы/сущности → …-doc) или "query" (запрос → …-query).

    Returns:
        list[float] длины EMBEDDING_DIM (256), нормированный.

    Raises:
        YandexAPIError: если API недоступен (и не включён fallback).
    """
    if get_settings().EMBEDDING_USE_FALLBACK:
        return _fallback_embed(text)
    return _yandex_embed(text, kind)


def embed_batch(texts: list[str], kind: str = "passage") -> list[list[float]]:
    """
    Пакетная векторизация (последовательно, с троттлингом под лимит ~10 rps).
    Пустой вход → [].
    """
    if not texts:
        return []
    settings = get_settings()
    if settings.EMBEDDING_USE_FALLBACK:
        return [_fallback_embed(t) for t in texts]

    out: list[list[float]] = []
    for i, t in enumerate(texts):
        out.append(_yandex_embed(t, kind))
        if i + 1 < len(texts) and settings.EMBEDDING_THROTTLE_SEC > 0:
            time.sleep(settings.EMBEDDING_THROTTLE_SEC)
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    v = embed("титан: легирующий элемент", kind="passage")
    print("dim =", len(v))
