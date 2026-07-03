"""
Низкоуровневый транспорт к Yandex AI Studio (на стандартном urllib, без SDK).

Общий помощник `post_json()` используется и LLM-клиентом (chat/completions или
нативный /completion), и эмбеддером (/textEmbedding). Реализованы таймауты,
ретраи и корректная обработка rate-limit (HTTP 429) и 5xx.

Аутентификация: заголовок `Authorization: Api-Key <ключ>` (+ опц. `x-folder-id`).
"""

import json
import logging
import time
import urllib.error
import urllib.request

from src.settings import get_settings

logger = logging.getLogger(__name__)


class YandexAPIError(RuntimeError):
    """Ошибка вызова Yandex API (после исчерпания ретраев)."""


def post_json(
    url: str,
    payload: dict,
    folder_id: str = "",
    timeout: float | None = None,
    retries: int | None = None,
) -> dict:
    """
    POST JSON-запрос к Yandex API с ретраями.

    Args:
        url: полный URL эндпоинта.
        payload: тело запроса (сериализуется в JSON).
        folder_id: значение заголовка x-folder-id (если требуется).
        timeout: таймаут одного запроса (сек); по умолчанию из settings.
        retries: число повторов при 429/5xx/сетевой ошибке; по умолчанию из settings.

    Returns:
        Разобранный JSON-ответ (dict).

    Raises:
        YandexAPIError: при неустранимой ошибке (после всех ретраев). Тело ошибки
        логируется и включается в сообщение — чтобы сбои не были «немыми».
    """
    settings = get_settings()
    timeout = settings.LLM_TIMEOUT if timeout is None else timeout
    retries = settings.LLM_MAX_RETRIES if retries is None else retries

    headers = {
        "Authorization": f"Api-Key {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    if folder_id:
        headers["x-folder-id"] = folder_id

    data = json.dumps(payload).encode("utf-8")
    last_err: Exception | None = None

    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 429 and attempt < retries:
                backoff = 1.0 * (2**attempt)
                logger.warning("Yandex 429 (rate limit), повтор через %.1fs", backoff)
                time.sleep(backoff)
                last_err = YandexAPIError(f"HTTP 429: {body[:200]}")
                continue
            if 500 <= e.code < 600 and attempt < retries:
                logger.warning("Yandex HTTP %d, повтор (%d/%d): %s", e.code, attempt + 1, retries, body[:200])
                time.sleep(1.0)
                last_err = YandexAPIError(f"HTTP {e.code}: {body[:200]}")
                continue
            # 400/401/403/404 и т.п. — не самоустранятся, логируем и пробрасываем
            logger.error("Yandex API HTTP %d: %s", e.code, body[:500])
            raise YandexAPIError(f"HTTP {e.code}: {body[:400]}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = e
            logger.warning("Yandex сетевая ошибка (попытка %d/%d): %s", attempt + 1, retries + 1, e)
            if attempt < retries:
                time.sleep(1.0)

    logger.error("Yandex API недоступен после %d попыток: %s", retries + 1, last_err)
    raise YandexAPIError(f"Yandex API недоступен после {retries + 1} попыток: {last_err}")
