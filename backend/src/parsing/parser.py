"""
Модуль 1 — парсинг исходных файлов в текстовые сегменты.

Поддержка форматов:
  - PDF  → PyMuPDF (fitz), постранично
  - DOCX → python-docx, абзацы (page_number=1)
  - XLSX → openpyxl, каждый лист сериализуется в строки "Заголовок: значение"

Основной API:
  parse_file(path) -> list[Chunk]              # текст → сегменты → чанки
  extract_metadata(path) -> DocumentMeta       # метаданные документа-источника

Всё работает в памяти, без промежуточных файлов на диске.
"""

import logging
import os

from src.parsing.chunker import chunk_segments
from src.schemas.document import Chunk, DocumentMeta

logger = logging.getLogger(__name__)

# сегмент = (page_number, section, text)
Segment = tuple[int, str | None, str]


def _detect_filetype(path: str) -> str:
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext not in ("pdf", "docx", "xlsx"):
        raise ValueError(f"Неподдерживаемый формат файла: '{ext}' ({path})")
    return ext


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
def _ocr_page(page, page_index: int) -> str:
    """OCR одной страницы через PyMuPDF (нужен Tesseract). Возвращает '' при неудаче."""
    from src.settings import get_settings

    try:
        tp = page.get_textpage_ocr(language=get_settings().OCR_LANGUAGE, dpi=200, full=True)
        return page.get_text("text", textpage=tp).strip()
    except Exception as e:  # noqa: BLE001 — Tesseract не установлен / ошибка OCR
        logger.warning(
            "OCR страницы %d не удался (Tesseract установлен?): %s", page_index, e
        )
        return ""


def _extract_pdf(path: str) -> list[Segment]:
    import fitz  # PyMuPDF

    from src.settings import get_settings

    ocr_enabled = get_settings().PDF_OCR_FALLBACK
    segments: list[Segment] = []
    empty_pages = 0
    with fitz.open(path) as doc:
        for page_index, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if not text and ocr_enabled:
                text = _ocr_page(page, page_index)  # скан-страница → OCR
            if text:
                segments.append((page_index, None, text))
            else:
                empty_pages += 1
    if empty_pages and not segments:
        logger.warning(
            "PDF '%s': все %d страниц без текстового слоя (скан). "
            "Включите PDF_OCR_FALLBACK=true (нужен Tesseract) для распознавания.",
            os.path.basename(path), empty_pages,
        )
    return segments


def _pdf_page_count(path: str) -> int:
    import fitz

    with fitz.open(path) as doc:
        return doc.page_count


def _pdf_metadata(path: str) -> tuple[str | None, str | None]:
    import fitz

    with fitz.open(path) as doc:
        meta = doc.metadata or {}
    return meta.get("author") or None, meta.get("creationDate") or None


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------
def _extract_docx(path: str) -> list[Segment]:
    import docx

    document = docx.Document(path)
    section: str | None = None
    buffer: list[str] = []
    segments: list[Segment] = []

    def _flush() -> None:
        if buffer:
            segments.append((1, section, "\n".join(buffer)))
            buffer.clear()

    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "").lower() if para.style else ""
        if style.startswith("heading") or style.startswith("заголовок"):
            _flush()
            section = text
        buffer.append(text)
    _flush()

    if not segments:
        # документ без параграфов-заголовков — весь текст одним сегментом
        full = "\n".join(p.text for p in document.paragraphs if p.text.strip())
        if full.strip():
            segments.append((1, None, full))
    return segments


def _docx_metadata(path: str) -> tuple[str | None, str | None]:
    import docx

    props = docx.Document(path).core_properties
    author = props.author or None
    created = props.created.isoformat() if props.created else None
    return author, created


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------
def _extract_xlsx(path: str) -> list[Segment]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    segments: list[Segment] = []

    for sheet_index, ws in enumerate(wb.worksheets, start=1):
        rows = [
            [("" if c is None else str(c).strip()) for c in row]
            for row in ws.iter_rows(values_only=True)
        ]
        # первая непустая строка — заголовки столбцов
        header: list[str] | None = None
        lines: list[str] = []
        for row in rows:
            if not any(cell for cell in row):
                continue
            if header is None:
                header = row
                continue
            parts = []
            for col_idx, cell in enumerate(row):
                if not cell:
                    continue
                col_name = header[col_idx] if col_idx < len(header) and header[col_idx] else f"col{col_idx}"
                parts.append(f"{col_name}: {cell}")
            if parts:
                lines.append("; ".join(parts))
        if lines:
            segments.append((sheet_index, ws.title, "\n".join(lines)))
    wb.close()
    return segments


def _xlsx_metadata(path: str) -> tuple[str | None, str | None]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True)
    props = wb.properties
    author = props.creator or None
    created = props.created.isoformat() if props.created else None
    wb.close()
    return author, created


# ---------------------------------------------------------------------------
# Публичный API
# ---------------------------------------------------------------------------
_EXTRACTORS = {
    "pdf": _extract_pdf,
    "docx": _extract_docx,
    "xlsx": _extract_xlsx,
}
_META = {
    "pdf": _pdf_metadata,
    "docx": _docx_metadata,
    "xlsx": _xlsx_metadata,
}


def extract_segments(path: str) -> list[Segment]:
    """Извлекает текстовые сегменты (page_number, section, text) из файла."""
    filetype = _detect_filetype(path)
    segments = _EXTRACTORS[filetype](path)
    logger.info("parser: '%s' → %d сегментов", os.path.basename(path), len(segments))
    return segments


def parse_file(path: str) -> list[Chunk]:
    """
    Главная точка входа Модуля 1: файл → список чанков.

    Args:
        path: путь к PDF/DOCX/XLSX.

    Returns:
        list[Chunk] со сквозной нумерацией chunk_index. chunk_id НЕ проставляется
        (это делает слой записи — indexing_service).
    """
    source_filename = os.path.basename(path)
    segments = extract_segments(path)
    chunks = chunk_segments(segments, source_filename)
    logger.info("parser: '%s' → %d чанков", source_filename, len(chunks))
    return chunks


def extract_metadata(path: str) -> DocumentMeta:
    """Собирает метаданные документа-источника (узел Document)."""
    filetype = _detect_filetype(path)
    filename = os.path.basename(path)

    if filetype == "pdf":
        page_count = _pdf_page_count(path)
    else:
        segments = extract_segments(path)
        # для docx = 1, для xlsx = число листов
        page_count = max((s[0] for s in segments), default=1)

    try:
        authors, pub_date = _META[filetype](path)
    except Exception as e:  # метаданные — best-effort, не критично
        logger.debug("extract_metadata: не удалось прочитать метаданные %s: %s", filename, e)
        authors, pub_date = None, None

    return DocumentMeta(
        filename=filename,
        filetype=filetype,
        page_count=page_count,
        authors=authors,
        publication_date=pub_date,
    )


if __name__ == "__main__":  # быстрая ручная проверка
    import sys

    logging.basicConfig(level=logging.INFO)
    target = sys.argv[1]
    for c in parse_file(target)[:2]:
        print(f"--- chunk {c.chunk_index} (p{c.page_number}, {c.section}) ---")
        print(c.text[:300])
