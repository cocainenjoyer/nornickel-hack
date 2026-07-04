class HypothesisFactoryException(Exception):
    """Базовое исключение проекта Hypothesis Factory."""
    
    detail = "internal_server_error"
    
    def __init__(self, detail: str | None = None):
        if detail:
            self.detail = detail
        super().__init__(self.detail)


class DocumentParsingError(HypothesisFactoryException):
    """Ошибка парсинга файла"""
    detail = "document_parsing_error"


class LLMExtractionError(HypothesisFactoryException):
    """Ошибка при обращении к LLM"""
    detail = "llm_extraction_error"


class EntityResolutionError(HypothesisFactoryException):
    """Ошибка при дедупликации"""
    detail = "entity_resolution_error"


class GraphConnectionError(HypothesisFactoryException):
    """Ошибка подключения к Neo4j"""
    detail = "graph_connection_error"


class TaskNotFoundException(HypothesisFactoryException):
    """Фоновая задача не найдена"""
    detail = "task_not_found"
