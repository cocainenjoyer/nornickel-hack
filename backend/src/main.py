from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.config import settings
from src.graph.connection import Neo4jConnection
from src.graph.repository import GraphRepository


@asynccontextmanager
async def lifespan(app: FastAPI):
    connection = Neo4jConnection()
    await connection.connect()
    app.state.neo4j_connection = connection

    if connection.driver:
        repo = GraphRepository(connection.driver)
        await repo.init_schema()

    yield

    await connection.close()


app = FastAPI(title="Hypothesis Factory", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "ok"}
