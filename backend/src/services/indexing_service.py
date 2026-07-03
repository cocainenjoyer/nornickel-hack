"""
Модуль 5 — оркестрация индексации одного документа.

index_document(path):
  parse_file → merge_document → для каждого чанка:
    chunk_id = f"{file}_p{page}_c{idx}", merge_chunk, index_chunk (экстракция + запись).
  Возвращает статистику: {filename, filetype, chunks, nodes, relationships}.
"""

import logging

from src.graph.backend import get_backend
from src.nlp.indexer import index_chunk
from src.parsing.parser import extract_metadata, parse_file

logger = logging.getLogger(__name__)


def make_chunk_id(filename: str, page_number: int, chunk_index: int) -> str:
    """Первичный ключ чанка по маске [file]_p[page]_c[idx]."""
    return f"{filename}_p{page_number}_c{chunk_index}"


def index_document(path: str) -> dict:
    """
    Полный пайплайн индексации файла: парсинг → запись документа/чанков →
    экстракция знаний → запись графа.

    Returns:
        {"filename","filetype","chunks","nodes","relationships"}.
    """
    backend = get_backend()

    meta = extract_metadata(path)
    backend.merge_document(
        filename=meta.filename,
        filetype=meta.filetype,
        page_count=meta.page_count,
        authors=meta.authors,
        publication_date=meta.publication_date,
    )
    logger.info("index_document: '%s' (%s, %d стр.)", meta.filename, meta.filetype, meta.page_count)

    chunks = parse_file(path)

    # Диагностика «пустого» документа: без текстового слоя (скан) чанков не будет.
    if not chunks:
        warning = (
            "Из файла не извлечён текст (0 чанков). Вероятно, это скан-PDF без "
            "текстового слоя — нужен OCR. Узлы не будут созданы."
        )
        logger.warning("index_document: '%s' — %s", meta.filename, warning)
        return {
            "filename": meta.filename, "filetype": meta.filetype,
            "chunks": 0, "failed_chunks": 0, "nodes": 0, "relationships": 0,
            "warning": warning,
        }

    total_nodes = 0
    total_rels = 0
    failed_chunks = 0

    for chunk in chunks:
        chunk.chunk_id = make_chunk_id(meta.filename, chunk.page_number, chunk.chunk_index)
        try:
            backend.merge_chunk(
                chunk_id=chunk.chunk_id,
                text=chunk.text,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section=chunk.section,
                source_filename=chunk.source_filename,
            )
            nodes, rels = index_chunk(chunk)
            total_nodes += nodes
            total_rels += rels
        except Exception:  # noqa: BLE001 — один плохой чанк не должен ронять весь документ
            failed_chunks += 1
            logger.exception("index_document: чанк '%s' не обработан", chunk.chunk_id)

    result = {
        "filename": meta.filename,
        "filetype": meta.filetype,
        "chunks": len(chunks),
        "failed_chunks": failed_chunks,
        "nodes": total_nodes,
        "relationships": total_rels,
    }
    if total_nodes == 0:
        result["warning"] = (
            f"Извлечено 0 узлов из {len(chunks)} чанков. Проверьте доступность LLM "
            f"и формат ответа модели (см. WARNING в логах extractor)."
        )
        logger.warning("index_document: '%s' — %s", meta.filename, result["warning"])
    logger.info("index_document: '%s' готов → %s", meta.filename, result)
    return result
