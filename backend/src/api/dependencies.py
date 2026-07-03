from typing import Annotated
from fastapi import Depends, Request

from src.graph.connection import Neo4jConnection
from src.graph.repository import GraphRepository
from src.clients.llm_client import LLMClient
from src.nlp.embeddings import EmbeddingService
from src.nlp.lemmatizer import Lemmatizer

def get_neo4j_connection(request: Request) -> Neo4jConnection:
    """Провайдер подключения к Neo4j."""
    return request.app.state.neo4j_connection

def get_graph_repository(
    conn: Annotated[Neo4jConnection, Depends(get_neo4j_connection)]
) -> GraphRepository:
    """Провайдер репозитория графа."""
    return GraphRepository(conn.driver)

def get_llm_client(request: Request) -> LLMClient:
    """Провайдер клиента LLM."""
    return request.app.state.llm_client

def get_embedding_service(request: Request) -> EmbeddingService:
    """Провайдер сервиса эмбеддингов."""
    return request.app.state.embedding_service

def get_lemmatizer(request: Request) -> Lemmatizer:
    """Провайдер лемматизатора."""
    return request.app.state.lemmatizer

# Type aliases для использования в эндпоинтах
GraphRepoDep = Annotated[GraphRepository, Depends(get_graph_repository)]
LLMClientDep = Annotated[LLMClient, Depends(get_llm_client)]
EmbeddingDep = Annotated[EmbeddingService, Depends(get_embedding_service)]
LemmatizerDep = Annotated[Lemmatizer, Depends(get_lemmatizer)]
