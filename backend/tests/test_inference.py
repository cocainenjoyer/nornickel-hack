"""
Тесты Модуля 4: сквозной инференс на mock-графе, БЕЗ LLM (fallback-синтез).
Проверяем: обход путей, ранжирование, uncertainty, ссылки на источники.
"""

from unittest.mock import patch

import pytest

from src.clients.llm_client import LLMError


@pytest.fixture
def seeded_graph():
    """Строит демо-граф: молибден ↑прочность, молибден ↓жаропрочность (2 документа)."""
    from src.graph import mock_neo4j as g
    from src.parsing.embedder import embed

    g.reset_storage()
    g.merge_document("report_A.pdf", "pdf", 4)
    g.merge_document("report_B.pdf", "pdf", 2)
    g.merge_chunk("report_A.pdf_p4_c0", "Молибден повышает прочность стали на 12%.", 0, 4, None, "report_A.pdf")
    g.merge_chunk("report_B.pdf_p1_c0", "Молибден снижает жаропрочность сплава.", 0, 1, None, "report_B.pdf")

    g.upsert_entity("молибден", "Element", "легирующий элемент", ["mo"], embed("молибден: легирующий элемент"))
    g.upsert_entity("прочность", "Property", "мех. свойство", ["прочность"], embed("прочность"))
    g.upsert_entity("жаропрочность", "Property", "свойство при высокой T", ["жаропрочность"], embed("жаропрочность"))

    g.write_relationship("молибден", "прочность", "INCREASES", value="+12%", confidence=0.9)
    g.write_relationship("молибден", "жаропрочность", "DECREASES", confidence=0.8)
    for e, c in [
        ("молибден", "report_A.pdf_p4_c0"), ("прочность", "report_A.pdf_p4_c0"),
        ("молибден", "report_B.pdf_p1_c0"), ("жаропрочность", "report_B.pdf_p1_c0"),
    ]:
        g.link_entity_to_chunk(e, c)
    return g


def _no_llm(*args, **kwargs):
    raise LLMError("LLM отключён в тесте")


def test_generate_hypotheses_offline(seeded_graph):
    from src.services.inference_service import generate_hypotheses

    with patch("src.services.inference_service.llm_complete", side_effect=_no_llm):
        hyps = generate_hypotheses("повысить прочность сохранив жаропрочность молибден", top_k=5)

    assert len(hyps) >= 1
    # ранги проставлены по порядку
    assert [h.rank for h in hyps] == list(range(1, len(hyps) + 1))
    # положительный путь (INCREASES) ранжируется выше рискованного (DECREASES)
    positive = next(h for h in hyps if any(e["rel"] == "INCREASES" for e in h.path))
    negative = next((h for h in hyps if all(e["rel"] == "DECREASES" for e in h.path)), None)
    if negative:
        assert positive.rank < negative.rank
    # источники подтянуты
    assert positive.sources
    assert any(s["filename"] in {"report_A.pdf", "report_B.pdf"} for s in positive.sources)


def test_uncertainty_low_when_two_docs_high_conf(seeded_graph):
    from src.services.inference_service import compute_uncertainty

    path = {
        "edges": [{"from": "молибден", "rel": "INCREASES", "to": "прочность", "confidence": 0.9}],
        "documents": ["report_A.pdf", "report_B.pdf"],
    }
    assert compute_uncertainty(path).level == "low"


def test_uncertainty_high_single_source_decrease():
    from src.services.inference_service import compute_uncertainty

    path = {
        "edges": [{"from": "молибден", "rel": "DECREASES", "to": "жаропрочность", "confidence": 0.55}],
        "documents": ["report_B.pdf"],
    }
    assert compute_uncertainty(path).level == "high"


def test_generate_hypotheses_no_entry_points(seeded_graph):
    from src.services.inference_service import generate_hypotheses

    with patch("src.services.inference_service.llm_complete", side_effect=_no_llm):
        hyps = generate_hypotheses("абсолютно несвязанный запрос про космос", top_k=5)
    assert hyps == []


def test_extract_query_entities_fallback():
    from src.services.inference_service import extract_query_entities

    with patch("src.services.inference_service.llm_complete", side_effect=_no_llm):
        ents = extract_query_entities("повысить прочность молибден")
    assert "прочность" in ents
    assert "молибден" in ents
