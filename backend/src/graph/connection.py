from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession
from src.config import settings
from src.logger import setup_logger

logger = setup_logger(__name__)


class Neo4jConnection:
    """Управление подключением к Neo4j."""

    def __init__(self):
        self.driver: AsyncDriver | None = None

    async def connect(self) -> None:
        """Инициализация драйвера базы данных."""
        try:
            self.driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            await self.driver.verify_connectivity()
            logger.info("Connected to Neo4j successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise

    async def close(self) -> None:
        """Закрытие подключения."""
        if self.driver:
            await self.driver.close()
            logger.info("Neo4j connection closed")

    def get_session(self) -> AsyncSession:
        """Получение новой сессии для выполнения запросов."""
        if not self.driver:
            raise RuntimeError("Neo4j driver is not initialized. Call connect() first.")
        return self.driver.session()
