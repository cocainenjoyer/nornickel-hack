"""
Конфигурация приложения через pydantic-settings.
Никаких os.getenv в глубине кода — только импорт get_settings().

Поддерживаются имена переменных из .env пользователя (LLM_MODEL_NAME, LLM_BASE_URL,
EMBEDDING_MODEL_NAME, SIMILARITY_THRESHOLD, CORS_ORIGINS) — под Yandex AI Studio,
включая OpenAI-совместимый эндпоинт и модель Qwen.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Все переменные окружения приложения."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- LLM: Yandex AI Studio ---
    # Работает и с нативным Foundation Models API, и с OpenAI-совместимым эндпоинтом.
    # Модель задаётся полным URI: gpt://<folder>/<model>/latest
    #   (yandexgpt-5-pro, qwen3-235b-a22b-fp8 и т.п.).
    LLM_API_KEY: str = "AQVNzNsAHjK-NGU2TIIlyD1dhqJHoOxxatgCmmXv"
    LLM_MODEL_NAME: str = "gpt://b1ggusvist6c2sia1dno/yandexgpt-5-pro/latest"
    # Если URL содержит "/foundationModels" — используется нативный протокол,
    # иначе — OpenAI-совместимый (/chat/completions).
    LLM_BASE_URL: str = "https://llm.api.cloud.yandex.net/v1"
    LLM_MAX_TOKENS: int = 2000
    LLM_TIMEOUT: float = 60.0
    LLM_MAX_RETRIES: int = 2
    LLM_CONCURRENCY: int = 10  # присутствует в .env пользователя; синхронный клиент не использует

    # --- Embeddings: Yandex text-embeddings-v2 (dim=256) ---
    # Полный URI модели эмбеддингов для запросов: emb://<folder>/<model>/latest
    EMBEDDING_MODEL_NAME: str = "emb://b1ggusvist6c2sia1dno/text-embeddings-v2-query/latest"
    # Нативный эндпоинт эмбеддингов (OpenAI-совместимый не всегда доступен для emb://).
    YANDEX_EMBED_URL: str = "https://llm.api.cloud.yandex.net/foundationModels/v1/textEmbedding"
    EMBEDDING_DIM: int = 256
    # true — детерминированный fallback-эмбеддер без обращения к API (офлайн-тесты/демо).
    EMBEDDING_USE_FALLBACK: bool = False
    # Пауза между запросами эмбеддингов (лимит Yandex ~10 rps).
    EMBEDDING_THROTTLE_SEC: float = 0.12

    # --- Neo4j ---
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    # --- Флаги ---
    # true  — in-memory mock графа (данные НЕ пишутся в Neo4j!) — для демо/тестов
    # false — реальный Neo4j (нужен docker-compose up)
    USE_MOCK_NEO4J: bool = True

    # --- Чанкинг ---
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 100

    # --- OCR для скан-PDF (без текстового слоя) ---
    # true — если страница PDF без текста, пробовать распознать через PyMuPDF OCR.
    # Требует установленный Tesseract в системе (иначе — предупреждение в логе).
    PDF_OCR_FALLBACK: bool = False
    OCR_LANGUAGE: str = "rus+eng"

    # --- Пороги / веса скоринга ---
    SIMILARITY_THRESHOLD: float = 0.85  # порог entity resolution (cosine)
    CONFIDENCE_FLOOR: float = 0.4  # рёбра ниже отсекаются на обходе
    SCORE_W1: float = 0.40  # confidence
    SCORE_W2: float = 0.35  # novelty
    SCORE_W3: float = 0.25  # risk

    # --- CORS ---
    CORS_ORIGINS: list[str] = ["*"]

    # --- Демо ---
    # true — при старте наполнить mock-граф демо-данными (для показа без документов)
    SEED_DEMO_ON_STARTUP: bool = False

    # -----------------------------------------------------------------
    # Производные значения
    # -----------------------------------------------------------------
    @staticmethod
    def _folder_from_uri(uri: str) -> str:
        """Извлекает folder_id из URI вида gpt://<folder>/model/latest."""
        try:
            return uri.split("://", 1)[1].split("/", 1)[0]
        except (IndexError, AttributeError):
            return ""

    @property
    def llm_folder_id(self) -> str:
        return self._folder_from_uri(self.LLM_MODEL_NAME)

    @property
    def embed_folder_id(self) -> str:
        return self._folder_from_uri(self.EMBEDDING_MODEL_NAME)

    @property
    def embed_query_model(self) -> str:
        """URI модели эмбеддингов для запросов (query)."""
        return self.EMBEDDING_MODEL_NAME

    @property
    def embed_doc_model(self) -> str:
        """URI модели эмбеддингов для документов (doc) — выводится из query-модели."""
        return self.EMBEDDING_MODEL_NAME.replace("-query", "-doc")

    @property
    def llm_is_openai_compat(self) -> bool:
        """OpenAI-совместимый эндпоинт (/chat/completions), а не нативный /completion."""
        return "/foundationModels" not in self.LLM_BASE_URL


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Синглтон настроек — читается один раз из .env."""
    return Settings()
