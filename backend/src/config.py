from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    LLM_API_KEY: str = ""
    LLM_MODEL_NAME: str = "gpt://<folder_id>/yandexgpt/latest"
    LLM_BASE_URL: str = "https://ai.api.cloud.yandex.net/v1"
    LLM_CONCURRENCY: int = 10

    EMBEDDING_MODEL_NAME: str = (
        "emb://b1giupcejj48q76k4kbi/text-embeddings-v2-query/latest"
    )

    USE_LOCAL_EMBEDDINGS: bool = True
    LOCAL_EMBEDDING_MODEL: str = "intfloat/multilingual-e5-base"
    EMBEDDING_DIMENSION: int = 768

    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 100

    SIMILARITY_THRESHOLD: float = 0.85

    CORS_ORIGINS: list[str] = ["*"]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
