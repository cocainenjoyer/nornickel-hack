from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.config import settings
from src.graph.connection import Neo4jConnection
from src.graph.repository import GraphRepository
from src.clients.llm_client import LLMClient
from src.nlp.embeddings import EmbeddingService
from src.nlp.lemmatizer import Lemmatizer
from src.api.v1.router import v1_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Neo4j init
    connection = Neo4jConnection()
    await connection.connect()
    app.state.neo4j_connection = connection

    if connection.driver:
        repo = GraphRepository(connection.driver)
        await repo.init_schema()

    # LLM init
    app.state.llm_client = LLMClient(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model_name=settings.LLM_MODEL_NAME,
    )
    
    # Embeddings init
    app.state.embedding_service = EmbeddingService(
        model_name=settings.EMBEDDING_MODEL_NAME,
        api_key=settings.LLM_API_KEY,
        concurrency=settings.LLM_CONCURRENCY,
    )
    
    # Lemmatizer init
    try:
        app.state.lemmatizer = Lemmatizer()
    except Exception as e:
        print(f"Warning: Failed to load Lemmatizer: {e}")
        app.state.lemmatizer = None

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
