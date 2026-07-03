"""
Управление драйвером Neo4j (синглтон) и сессиями.
Читает креды из settings. Используется только когда USE_MOCK_NEO4J=false.
"""

import logging
from functools import lru_cache

from src.settings import get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_driver():
    """Синглтон-драйвер Neo4j (bolt)."""
    from neo4j import GraphDatabase

    settings = get_settings()
    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )
    driver.verify_connectivity()
    logger.info("Neo4j driver подключён: %s", settings.NEO4J_URI)
    return driver


def get_session():
    """Возвращает новую сессию Neo4j (использовать как контекст-менеджер)."""
    return get_driver().session()


def close_driver() -> None:
    """Закрывает драйвер (в lifespan приложения). Безопасно, если он не создавался."""
    if get_driver.cache_info().currsize:
        get_driver().close()
        get_driver.cache_clear()
        logger.info("Neo4j driver закрыт")
