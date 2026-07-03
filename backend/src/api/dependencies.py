"""
DI-зависимости FastAPI: доступ к графу, LLM и эмбеддеру.
Тонкие обёртки — упрощают тестирование (override_dependency) и держат
импорты тяжёлых модулей ленивыми.
"""

from src.graph.backend import get_backend


def get_graph_backend():
    """Реализация графа (mock/Neo4j) согласно настройкам."""
    return get_backend()


def get_llm():
    """Функция вызова LLM."""
    from src.clients.llm_client import llm_complete

    return llm_complete


def get_embedder():
    """Функция эмбеддинга."""
    from src.parsing.embedder import embed

    return embed
