"""Контур индексации: парсинг, чанкинг, эмбеддинги (Модуль 1)."""

from src.parsing.chunker import chunk_segments, chunk_text
from src.parsing.embedder import embed, embed_batch
from src.parsing.parser import extract_metadata, extract_segments, parse_file

__all__ = [
    "parse_file",
    "extract_segments",
    "extract_metadata",
    "chunk_segments",
    "chunk_text",
    "embed",
    "embed_batch",
]
