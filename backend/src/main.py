"""
Точка входа FastAPI: создание app, lifespan (init_schema / close_driver),
CORS, роутеры v1, статика фронтенда.

Запуск:  uvicorn src.main:app --reload
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from src.api.v1.router import api_router
from src.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Приглушаем шумные сторонние логгеры (в т.ч. безобидные Neo4j-нотификации
# вида "relationship type AFFECTS does not exist" при обходе по всем 4 типам).
for _noisy in ("neo4j.notifications", "neo4j.pool", "httpx", "httpcore", "urllib3"):
    logging.getLogger(_noisy).setLevel(logging.ERROR)

# frontend/ лежит рядом с backend/: .../nornickel-hackathon-2026/frontend
_FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(
        "Старт: LLM=%s (%s), embeddings=%s, mock_neo4j=%s",
        settings.LLM_MODEL_NAME,
        "OpenAI-compat" if settings.llm_is_openai_compat else "native",
        settings.EMBEDDING_MODEL_NAME,
        settings.USE_MOCK_NEO4J,
    )
    if settings.USE_MOCK_NEO4J:
        logger.warning(
            "USE_MOCK_NEO4J=true — данные пишутся в IN-MEMORY mock, НЕ в Neo4j! "
            "Для записи в реальный Neo4j установите USE_MOCK_NEO4J=false в .env."
        )
    try:
        from src.graph.backend import get_backend

        get_backend().init_schema()
    except Exception as e:  # noqa: BLE001 — не валим старт, если Neo4j ещё не поднят
        logger.warning("init_schema не выполнен: %s", e)

    if settings.SEED_DEMO_ON_STARTUP:
        try:
            from src.graph.demo_data import seed_demo_graph

            seed_demo_graph()
        except Exception as e:  # noqa: BLE001
            logger.warning("Не удалось загрузить демо-граф: %s", e)
    yield
    # shutdown
    if not settings.USE_MOCK_NEO4J:
        try:
            from src.graph.connection import close_driver

            close_driver()
        except Exception as e:  # noqa: BLE001
            logger.warning("close_driver: %s", e)


app = FastAPI(
    title="Фабрика гипотез — Nornickel Hackathon 2026",
    description="Knowledge Graph + гибридный поиск + LLM-синтез гипотез",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok"}


# --- Статика фронтенда (если каталог существует) ---
if os.path.isdir(_FRONTEND_DIR) and os.path.exists(os.path.join(_FRONTEND_DIR, "index.html")):
    from fastapi.staticfiles import StaticFiles

    app.mount("/app", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")

    @app.get("/", include_in_schema=False)
    async def _root_redirect():
        return RedirectResponse(url="/app/")
else:
    @app.get("/", include_in_schema=False)
    async def _root():
        return {"message": "Фабрика гипотез API. Docs: /docs"}
