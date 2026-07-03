"""Pydantic-схемы — контракты между модулями и API."""

from src.schemas.document import Chunk, DocumentMeta
from src.schemas.extraction import ExtractionResult, NodeOut, RelOut
from src.schemas.graph import GraphEdge, GraphNode, Subgraph
from src.schemas.hypothesis import (
    GenerateRequest,
    GenerateResponse,
    Hypothesis,
    ScoreBreakdown,
    Source,
    Uncertainty,
    Verification,
)

__all__ = [
    "Chunk",
    "DocumentMeta",
    "ExtractionResult",
    "NodeOut",
    "RelOut",
    "GraphEdge",
    "GraphNode",
    "Subgraph",
    "GenerateRequest",
    "GenerateResponse",
    "Hypothesis",
    "ScoreBreakdown",
    "Source",
    "Uncertainty",
    "Verification",
]
