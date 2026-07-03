"""
Модуль 1 — фрагментация текста на чанки.

Алгоритм: RecursiveCharacterTextSplitter (langchain), chunk_size≈800, overlap=100.
Если langchain недоступен — используется встроенный рекурсивный сплиттер с той же логикой.

Чанкинг идёт посегментно (сегмент = страница/лист/раздел), номер страницы
сохраняется точно. chunk_index — сквозной по всему документу.
"""

import logging
from functools import lru_cache

from src.schemas.document import Chunk
from src.settings import get_settings

logger = logging.getLogger(__name__)

Segment = tuple[int, str | None, str]


@lru_cache(maxsize=1)
def _get_splitter():
    """Ленивый синглтон сплиттера. langchain → fallback."""
    settings = get_settings()
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        return RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", "; ", " ", ""],
            length_function=len,
        )
    except ImportError:
        logger.warning("langchain_text_splitters недоступен — используем встроенный сплиттер")
        return _FallbackSplitter(settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)


class _FallbackSplitter:
    """Минимальный рекурсивный сплиттер по разделителям (без langchain)."""

    def __init__(self, chunk_size: int, chunk_overlap: int):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = ["\n\n", "\n", ". ", "; ", " ", ""]

    def split_text(self, text: str) -> list[str]:
        chunks = self._split(text, self.separators)
        return self._merge(chunks)

    def _split(self, text: str, separators: list[str]) -> list[str]:
        if len(text) <= self.chunk_size:
            return [text] if text else []
        sep = separators[0]
        rest = separators[1:] or [""]
        if sep == "":
            # режем по символам
            return [text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)]
        parts = text.split(sep)
        out: list[str] = []
        for part in parts:
            piece = part + sep
            if len(piece) <= self.chunk_size:
                out.append(piece)
            else:
                out.extend(self._split(piece, rest))
        return out

    def _merge(self, pieces: list[str]) -> list[str]:
        """Склеивает мелкие куски до chunk_size с перекрытием."""
        merged: list[str] = []
        current = ""
        for piece in pieces:
            if len(current) + len(piece) <= self.chunk_size:
                current += piece
            else:
                if current.strip():
                    merged.append(current.strip())
                # перекрытие: хвост предыдущего чанка
                overlap = current[-self.chunk_overlap :] if self.chunk_overlap else ""
                current = overlap + piece
        if current.strip():
            merged.append(current.strip())
        return merged


def chunk_segments(segments: list[Segment], source_filename: str) -> list[Chunk]:
    """
    Режет сегменты на чанки со сквозной нумерацией.

    Args:
        segments: список (page_number, section, text).
        source_filename: имя исходного файла.

    Returns:
        list[Chunk] (chunk_id не проставляется).
    """
    splitter = _get_splitter()
    chunks: list[Chunk] = []
    idx = 0
    for page_number, section, text in segments:
        for piece in splitter.split_text(text):
            piece = piece.strip()
            if not piece:
                continue
            chunks.append(
                Chunk(
                    text=piece,
                    chunk_index=idx,
                    page_number=page_number,
                    section=section,
                    source_filename=source_filename,
                )
            )
            idx += 1
    return chunks


def chunk_text(raw_text: str, source_filename: str, page_number: int = 1) -> list[Chunk]:
    """Удобная обёртка для одного текстового блока (совместимость с контрактом)."""
    return chunk_segments([(page_number, None, raw_text)], source_filename)
