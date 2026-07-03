"""
Схемы Модуля 3/5: подграф для визуализации на фронтенде.
Формат совместим с vis-network / cytoscape (nodes + edges).
"""


from pydantic import BaseModel


class GraphNode(BaseModel):
    """Узел подграфа для визуализации."""

    id: str          # = Entity.name (первичный ключ)
    label: str       # отображаемое имя
    group: str       # метка Entity (Element/Material/Property/Process/Equipment)
    description: str | None = None


class GraphEdge(BaseModel):
    """Ребро подграфа для визуализации."""

    source: str
    target: str
    label: str       # тип связи (INCREASES/DECREASES/CONTAINS/AFFECTS)
    value: str | None = None
    confidence: float = 1.0


class Subgraph(BaseModel):
    """Подграф: узлы + рёбра."""

    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
