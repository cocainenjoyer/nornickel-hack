"""Парсер документов PDF, DOCX и XLSX."""

import io
from datetime import datetime, timezone

import fitz
import openpyxl
import pdfplumber
from docx import Document as DocxDocument

from src.exceptions import DocumentParsingError
from src.logger import setup_logger
from src.schemas.extraction import ChunkSchema, DocumentMetaSchema

logger = setup_logger(__name__)

ALLOWED_CONTENT_TYPES: dict[str, str] = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
}


class DocumentParser:
    """Извлечение текста и метаданных из PDF, DOCX и XLSX файлов."""

    def parse(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str,
    ) -> tuple[list[str], DocumentMetaSchema]:
        """Маршрутизация парсинга по MIME-type.

        Возвращает список raw-текстов (по страницам/листам)
        и метаданные документа.
        """
        filetype = ALLOWED_CONTENT_TYPES.get(content_type)
        if filetype is None:
            raise DocumentParsingError(
                f"Неподдерживаемый тип файла: {content_type}. "
                f"Допустимые: {list(ALLOWED_CONTENT_TYPES.keys())}"
            )

        dispatch = {
            "pdf": self._parse_pdf,
            "docx": self._parse_docx,
            "xlsx": self._parse_xlsx,
        }
        return dispatch[filetype](file_bytes, filename)

    def _parse_pdf(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> tuple[list[str], DocumentMetaSchema]:
        """Извлечение текста из PDF через PyMuPDF + pdfplumber для таблиц."""
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            raise DocumentParsingError(f"Ошибка открытия PDF '{filename}': {e}") from e

        metadata = doc.metadata or {}
        authors = metadata.get("author") or None
        creation_date = self._parse_pdf_date(metadata.get("creationDate"))

        pages_text: list[str] = []
        for page in doc:
            text = page.get_text("text").strip()
            if len(text) < 20:
                text = self._extract_tables_from_pdf_page(
                    file_bytes, page.number
                )
            if text:
                pages_text.append(text)

        doc.close()

        meta = DocumentMetaSchema(
            filename=filename,
            filetype="pdf",
            page_count=len(pages_text),
            authors=authors,
            publication_date=creation_date,
            experiment_conditions=None,
        )

        logger.info(
            "PDF parsed: %s, pages=%d, text_pages=%d",
            filename,
            meta.page_count,
            len(pages_text),
        )
        return pages_text, meta

    def _extract_tables_from_pdf_page(
        self,
        file_bytes: bytes,
        page_number: int,
    ) -> str:
        """Извлечение табличных данных из PDF-страницы через pdfplumber."""
        try:
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                if page_number >= len(pdf.pages):
                    return ""
                page = pdf.pages[page_number]
                tables = page.extract_tables()
                if not tables:
                    return ""
                parts: list[str] = []
                for table in tables:
                    for row in table:
                        cells = [c.strip() for c in row if c and c.strip()]
                        if cells:
                            parts.append("; ".join(cells))
                return "\n".join(parts)
        except Exception as e:
            logger.warning("pdfplumber failed for page %d: %s", page_number, e)
            return ""

    def _parse_docx(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> tuple[list[str], DocumentMetaSchema]:
        """Извлечение текста из DOCX через python-docx.

        Извлекает и параграфы, и содержимое таблиц
        (критично для датасета, где гипотезы лежат в таблицах).
        """
        try:
            doc = DocxDocument(io.BytesIO(file_bytes))
        except Exception as e:
            raise DocumentParsingError(
                f"Ошибка открытия DOCX '{filename}': {e}"
            ) from e

        props = doc.core_properties
        authors = props.author if props.author else None
        pub_date = None
        if props.created:
            pub_date = props.created.isoformat()

        parts: list[str] = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)

        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append("; ".join(cells))

        full_text = "\n".join(parts)

        meta = DocumentMetaSchema(
            filename=filename,
            filetype="docx",
            page_count=1,
            authors=authors,
            publication_date=pub_date,
            experiment_conditions=None,
        )

        logger.info("DOCX parsed: %s, chars=%d", filename, len(full_text))
        return [full_text] if full_text else [], meta

    def _parse_xlsx(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> tuple[list[str], DocumentMetaSchema]:
        """Конвертация XLSX в текст.

        Каждый лист обрабатывается отдельно. Первая непустая строка —
        заголовки столбцов. Остальные строки сериализуются как
        'Заголовок1: значение1; Заголовок2: значение2'.
        Объединённые ячейки (merged_cells) корректно раскрываются.
        """
        try:
            wb = openpyxl.load_workbook(
                io.BytesIO(file_bytes), data_only=True
            )
        except Exception as e:
            raise DocumentParsingError(
                f"Ошибка открытия XLSX '{filename}': {e}"
            ) from e

        props = wb.properties
        authors = props.creator if props.creator else None
        pub_date = None
        if props.created:
            pub_date = props.created.isoformat()

        sheets_text: list[str] = []
        for ws in wb.worksheets:
            sheet_text = self._parse_xlsx_sheet(ws)
            if sheet_text:
                sheets_text.append(sheet_text)

        wb.close()

        meta = DocumentMetaSchema(
            filename=filename,
            filetype="xlsx",
            page_count=len(sheets_text),
            authors=authors,
            publication_date=pub_date,
            experiment_conditions=None,
        )

        logger.info(
            "XLSX parsed: %s, sheets=%d",
            filename,
            len(sheets_text),
        )
        return sheets_text, meta

    def _parse_xlsx_sheet(self, ws: openpyxl.worksheet.worksheet.Worksheet) -> str:
        """Конвертация одного листа XLSX в текстовое представление."""
        self._unmerge_cells(ws)

        headers: list[str] = []
        header_row_idx: int | None = None
        data_lines: list[str] = []

        for row_idx, row in enumerate(ws.iter_rows(values_only=False), start=1):
            values = [cell.value for cell in row]
            non_empty = [v for v in values if v is not None and str(v).strip()]

            if not non_empty:
                continue

            if header_row_idx is None:
                headers = [
                    str(v).strip() if v is not None else f"Column_{i + 1}"
                    for i, v in enumerate(values)
                ]
                header_row_idx = row_idx
                continue

            pairs: list[str] = []
            for i, value in enumerate(values):
                if value is None or str(value).strip() == "":
                    continue
                header = headers[i] if i < len(headers) else f"Column_{i + 1}"
                pairs.append(f"{header}: {value}")

            if pairs:
                data_lines.append("; ".join(pairs))

        if not data_lines:
            return ""

        title = f"Лист: {ws.title}\n" if ws.title else ""
        return title + "\n".join(data_lines)

    @staticmethod
    def _unmerge_cells(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
        """Раскрытие объединённых ячеек — значение присваивается всем ячейкам диапазона."""
        for merge_range in list(ws.merged_cells.ranges):
            min_row = merge_range.min_row
            min_col = merge_range.min_col
            value = ws.cell(row=min_row, column=min_col).value
            ws.unmerge_cells(str(merge_range))
            for row in range(merge_range.min_row, merge_range.max_row + 1):
                for col in range(merge_range.min_col, merge_range.max_col + 1):
                    ws.cell(row=row, column=col).value = value

    @staticmethod
    def _parse_pdf_date(date_str: str | None) -> str | None:
        """Парсинг даты из метаданных PDF (формат 'D:YYYYMMDDHHmmSS')."""
        if not date_str:
            return None
        try:
            cleaned = date_str.replace("D:", "").split("+")[0].split("-")[0]
            dt = datetime.strptime(cleaned[:14], "%Y%m%d%H%M%S")
            return dt.replace(tzinfo=timezone.utc).isoformat()
        except (ValueError, IndexError):
            return None
