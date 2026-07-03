"""
index_chunk: главная точка входа Модуля 2.
Склеивает extract() + resolve_and_write() для одного чанка.
"""

import logging

from src.nlp.extractor import extract
from src.nlp.resolver import resolve_and_write
from src.schemas.extraction import ExtractionResult

logger = logging.getLogger(__name__)


def index_chunk(chunk) -> tuple[int, int]:
    """
    Полный пайплайн обработки одного чанка:
      текст → LLM-экстракция → entity resolution → запись в граф.

    Args:
        chunk: Объект Chunk (из schemas.py контракта).
               Ожидаемые поля: chunk.text, chunk.chunk_id

    Returns:
        (nodes_written, rels_written)
    """
    logger.info("index_chunk: начало обработки chunk_id='%s'", chunk.chunk_id)

    extraction: ExtractionResult = extract(chunk.text)

    if extraction.is_empty:
        logger.warning(
            "index_chunk: LLM вернул пустой результат для chunk_id='%s'",
            chunk.chunk_id,
        )
        return 0, 0

    nodes_written, rels_written = resolve_and_write(extraction, chunk.chunk_id)

    logger.info(
        "index_chunk: chunk_id='%s' → %d узлов, %d связей",
        chunk.chunk_id, nodes_written, rels_written,
    )
    return nodes_written, rels_written
