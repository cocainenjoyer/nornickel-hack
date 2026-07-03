"""
Клиент LLM — Yandex AI Studio.

Поддерживает два протокола (выбор по LLM_BASE_URL):
  - OpenAI-совместимый  (…/v1/chat/completions) — работает с YandexGPT и Qwen;
  - нативный Foundation Models (…/foundationModels/v1/completion).

llm_complete(system, user) -> str — синхронный вызов, промпты в формате System/User.
Сетевые ошибки/таймауты/429 обрабатываются в транспорте (yandex_client) и
оборачиваются в LLMError. Все сбои логируются (не «немые»).
"""

import logging

from src.clients.yandex_client import YandexAPIError, post_json
from src.settings import get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Ошибка вызова LLM (после исчерпания ретраев)."""


def _complete_openai(system: str, user: str, temperature: float) -> str:
    """OpenAI-совместимый протокол: POST {base}/chat/completions."""
    settings = get_settings()
    url = settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    messages = []
    if system and system.strip():
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user})
    payload = {
        "model": settings.LLM_MODEL_NAME,
        "temperature": temperature,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "messages": messages,
    }
    data = post_json(url, payload, folder_id=settings.llm_folder_id)
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError(f"Неожиданный формат ответа (OpenAI-compat): {str(data)[:300]}") from e


def _complete_native(system: str, user: str, temperature: float) -> str:
    """Нативный протокол Yandex Foundation Models: POST {base}/completion."""
    settings = get_settings()
    url = settings.LLM_BASE_URL.rstrip("/") + "/completion"
    messages = []
    if system and system.strip():
        messages.append({"role": "system", "text": system})
    messages.append({"role": "user", "text": user})
    payload = {
        "modelUri": settings.LLM_MODEL_NAME,
        "completionOptions": {
            "stream": False,
            "temperature": temperature,
            "maxTokens": settings.LLM_MAX_TOKENS,
        },
        "messages": messages,
    }
    data = post_json(url, payload, folder_id=settings.llm_folder_id)
    try:
        return data["result"]["alternatives"][0]["message"]["text"] or ""
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError(f"Неожиданный формат ответа (native): {str(data)[:300]}") from e


def llm_complete(system: str, user: str, temperature: float = 0.0) -> str:
    """
    Синхронный вызов LLM. Возвращает текст ответа модели.

    Args:
        system: системный промпт (роль "system").
        user: пользовательское сообщение (роль "user").
        temperature: температура генерации (0.0 — детерминированно, для JSON).

    Raises:
        LLMError: если вызов не удался (сеть/таймаут/ошибка API/формат).
    """
    settings = get_settings()
    try:
        if settings.llm_is_openai_compat:
            return _complete_openai(system, user, temperature)
        return _complete_native(system, user, temperature)
    except YandexAPIError as e:
        logger.error("llm_complete: вызов LLM не удался: %s", e)
        raise LLMError(str(e)) from e
