class DocumentParsingError(Exception):
    """Ошибка парсинга файла"""

    pass


class LLMExtractionError(Exception):
    """Ошибка при обращении к LLM"""

    pass


class EntityResolutionError(Exception):
    """Ошибка при дедупликации"""

    pass


class GraphConnectionError(Exception):
    """Ошибка подключения к Neo4j"""

    pass
