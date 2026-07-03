"""Тесты Модуля 1: чанкинг, эмбеддинги, парсинг DOCX/XLSX."""

from src.parsing.chunker import chunk_segments, chunk_text
from src.parsing.embedder import embed, embed_batch
from src.settings import get_settings


def test_chunker_basic():
    text = "Абзац первый. " * 200  # ~2800 символов → несколько чанков
    chunks = chunk_text(text, "doc.pdf", page_number=3)
    assert len(chunks) >= 2
    assert all(c.source_filename == "doc.pdf" for c in chunks)
    assert all(c.page_number == 3 for c in chunks)
    # сквозная нумерация
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_chunker_multi_segment_indexing():
    segs = [(1, "Введение", "Текст страницы один. " * 100),
            (2, "Методы", "Текст страницы два. " * 100)]
    chunks = chunk_segments(segs, "report.pdf")
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    pages = {c.page_number for c in chunks}
    assert pages == {1, 2}


def test_chunker_empty():
    assert chunk_text("", "doc.pdf") == []


def test_embed_dim():
    """Fallback-эмбеддер выдаёт вектор размерности EMBEDDING_DIM (Yandex → 256)."""
    v = embed("титан: легирующий элемент")
    assert len(v) == get_settings().EMBEDDING_DIM


def test_embed_normalized():
    import math
    v = embed("никель")
    norm = math.sqrt(sum(x * x for x in v))
    assert abs(norm - 1.0) < 1e-3 or norm == 0.0


def test_embed_batch():
    dim = get_settings().EMBEDDING_DIM
    vs = embed_batch(["титан", "никель", "молибден"])
    assert len(vs) == 3
    assert all(len(v) == dim for v in vs)
    assert embed_batch([]) == []


def test_embed_deterministic():
    """Fallback детерминирован — одинаковый текст даёт одинаковый вектор."""
    assert embed("молибден") == embed("молибден")


def test_parse_docx_roundtrip(tmp_path):
    """Создаём .docx, парсим — получаем чанки."""
    import docx

    p = tmp_path / "sample.docx"
    d = docx.Document()
    d.add_heading("Легирование", level=1)
    d.add_paragraph("Добавление молибдена повышает прочность стали на 12%.")
    d.add_paragraph("Однако молибден снижает жаропрочность при высоких температурах.")
    d.save(str(p))

    from src.parsing.parser import extract_metadata, parse_file

    chunks = parse_file(str(p))
    assert len(chunks) >= 1
    assert "молибден" in " ".join(c.text for c in chunks).lower()

    meta = extract_metadata(str(p))
    assert meta.filetype == "docx"
    assert meta.filename == "sample.docx"


def test_parse_xlsx_roundtrip(tmp_path):
    """Создаём .xlsx, парсим — строки сериализуются как 'Заголовок: значение'."""
    from openpyxl import Workbook

    p = tmp_path / "data.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Сплавы"
    ws.append(["Материал", "Прочность"])
    ws.append(["ЖС6У", "900 МПа"])
    wb.save(str(p))

    from src.parsing.parser import parse_file

    chunks = parse_file(str(p))
    joined = " ".join(c.text for c in chunks)
    assert "Материал: ЖС6У" in joined
    assert "Прочность: 900 МПа" in joined
    assert chunks[0].section == "Сплавы"
