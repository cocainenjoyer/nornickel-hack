"""
Единая точка выбора реализации графа: mock (in-memory) или реальный Neo4j.
Переключение — через settings.USE_MOCK_NEO4J. Весь код выше по стеку зовёт
get_backend() и не знает, какая реализация под капотом (интерфейсы совпадают).
"""

from src.settings import get_settings


def get_backend():
    """Возвращает модуль-реализацию графа согласно настройкам."""
    if get_settings().USE_MOCK_NEO4J:
        from src.graph import mock_neo4j as impl
    else:
        from src.graph import neo4j_client as impl
    return impl
