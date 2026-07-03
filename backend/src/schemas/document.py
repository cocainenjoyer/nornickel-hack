"""
Схемы контура индексации (Модуль 1).
Chunk — единица данных между парсером и экстрактором.
"""


from pydantic import BaseModel


class Chunk(BaseModel):
    """Фрагмент документа, готовый к экстракции знаний."""

    text: str
    chunk_index: int
    page_number: int
    section: str | None = None
    source_filename: str
    # f"{file}_p{page}_c{idx}" — проставляется слоем записи (indexing_service)
    chunk_id: str | None = None


class DocumentMeta(BaseModel):
    """Метаданные документа-источника (узел Document в графе)."""

    filename: str
    filetype: str  # pdf | docx | xlsx
    page_count: int
    authors: str | None = None
    publication_date: str | None = None
