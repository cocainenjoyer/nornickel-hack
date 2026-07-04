from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from src.config import settings
from src.graph.connection import Neo4jConnection
from src.graph.repository import GraphRepository
from src.clients.llm_client import LLMClient
from src.nlp.lemmatizer import Lemmatizer
from src.api.v1.router import v1_router
from src.exceptions import HypothesisFactoryException, TaskNotFoundException
from src.logger import setup_logger
from src.nlp.embeddings import get_embedding_service

logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Neo4j init
    logger.info("Initializing Neo4j connection...")
    connection = Neo4jConnection()
    await connection.connect()
    app.state.neo4j_connection = connection

    if connection.driver:
        repo = GraphRepository(connection.driver)
        await repo.init_schema()

    # LLM init
    logger.info("Initializing LLM client...")
    app.state.llm_client = LLMClient(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model_name=settings.LLM_MODEL_NAME,
    )

    # Embeddings init
    logger.info("Initializing embedding service (USE_LOCAL_EMBEDDINGS=%s)...", settings.USE_LOCAL_EMBEDDINGS)
    app.state.embedding_service = get_embedding_service()
    logger.info("Embedding service ready.")

    # Lemmatizer init
    logger.info("Initializing Lemmatizer...")
    try:
        app.state.lemmatizer = Lemmatizer()
        logger.info("Lemmatizer ready.")
    except Exception as e:
        logger.warning("Failed to load Lemmatizer: %s", e)
        app.state.lemmatizer = None

    logger.info("Application startup complete.")
    yield

    await app.state.embedding_service.close()
    await connection.close()


app = FastAPI(title="Hypothesis Factory", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.exception_handler(TaskNotFoundException)
async def task_not_found_handler(request: Request, exc: TaskNotFoundException):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": exc.detail},
    )


@app.exception_handler(HypothesisFactoryException)
async def hypothesis_factory_exception_handler(request: Request, exc: HypothesisFactoryException):
    logger.error("business_error: %s", exc.detail)
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_exception")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "internal_server_error"},
    )
