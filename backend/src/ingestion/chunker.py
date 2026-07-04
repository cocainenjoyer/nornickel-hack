"""Разбиение текста на чанки."""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.logger import setup_logger
from src.schemas.extraction import ChunkSchema

logger = setup_logger(__name__)


class TextChunker:
    """Разбиение текста на фрагменты фиксированного размера с перекрытием."""

    def __init__(self, chunk_size: int, chunk_overlap: int):
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", "; ", " ", ""],
            length_function=len,
        )

    def chunk(
        self,
        text: str,
        source_filename: str,
        page_number: int,
        section: str | None = None,
    ) -> list[ChunkSchema]:
        """Разбиение текста на чанки с заполнением метаданных."""
        if not text or not text.strip():
            return []

        splits = self._splitter.split_text(text)

        chunks: list[ChunkSchema] = []
        for i, split_text in enumerate(splits):
            chunks.append(
                ChunkSchema(
                    text=split_text,
                    chunk_index=i,
                    page_number=page_number,
                    section=section,
                    source_filename=source_filename,
                )
            )

        logger.info(
            "Text chunked: file=%s, page=%d, chunks=%d",
            source_filename,
            page_number,
            len(chunks),
        )
        return chunks

    def chunk_pages(
        self,
        pages_text: list[str],
        source_filename: str,
        sheet_names: list[str] | None = None,
    ) -> list[ChunkSchema]:
        """Разбиение списка текстов (по страницам/листам) на чанки.

        Нумерация chunk_index сквозная по всему документу.
        """
        all_chunks: list[ChunkSchema] = []
        global_index = 0

        for page_idx, page_text in enumerate(pages_text):
            section = None
            if sheet_names and page_idx < len(sheet_names):
                section = sheet_names[page_idx]

            page_chunks = self.chunk(
                text=page_text,
                source_filename=source_filename,
                page_number=page_idx + 1,
                section=section,
            )

            for chunk in page_chunks:
                chunk.chunk_index = global_index
                global_index += 1

            all_chunks.extend(page_chunks)

        logger.info(
            "Document chunked: file=%s, total_chunks=%d",
            source_filename,
            len(all_chunks),
        )
        return all_chunks
