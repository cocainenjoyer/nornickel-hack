"""
Тесты Модуля 5: HTTP API через FastAPI TestClient (offline, mock-граф, без LLM).
"""

import io
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.clients.llm_client import LLMError


@pytest.fixture
def client():
    from src.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def clean_graph():
    from src.graph import mock_neo4j as g

    g.reset_storage()
    yield
    g.reset_storage()


def _seed():
    from src.graph import mock_neo4j as g
    from src.parsing.embedder import embed

    g.merge_document("r.pdf", "pdf", 1)
    g.merge_chunk("r.pdf_p1_c0", "Молибден повышает прочность.", 0, 1, None, "r.pdf")
    g.upsert_entity("молибден", "Element", "элемент", ["mo"], embed("молибден"))
    g.upsert_entity("прочность", "Property", "свойство", [], embed("прочность"))
    g.write_relationship("молибден", "прочность", "INCREASES", value="+12%", confidence=0.9)
    g.link_entity_to_chunk("молибден", "r.pdf_p1_c0")
    g.link_entity_to_chunk("прочность", "r.pdf_p1_c0")


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_stats(client):
    _seed()
    r = client.get("/api/v1/graph/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["entities"] == 2
    assert body["relationships"] == 1


def test_generate_hypotheses_endpoint(client):
    _seed()
    with patch("src.services.inference_service.llm_complete", side_effect=LLMError("off")):
        r = client.post("/api/v1/hypotheses/generate", json={"query": "повысить прочность молибден"})
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 1
    h = data["hypotheses"][0]
    assert h["rank"] == 1
    assert "score" in h and "path" in h and "sources" in h


def test_generate_hypotheses_empty(client):
    with patch("src.services.inference_service.llm_complete", side_effect=LLMError("off")):
        r = client.post("/api/v1/hypotheses/generate", json={"query": "непонятный запрос про космос"})
    assert r.status_code == 200
    assert r.json()["count"] == 0


def test_subgraph_endpoint(client):
    _seed()
    r = client.get("/api/v1/graph/subgraph", params={"entity_name": "молибден", "max_hops": 2})
    assert r.status_code == 200
    data = r.json()
    node_ids = {n["id"] for n in data["nodes"]}
    assert "молибден" in node_ids and "прочность" in node_ids
    assert any(e["label"] == "INCREASES" for e in data["edges"])


def test_delete_relationship_endpoint(client):
    _seed()
    r = client.delete(
        "/api/v1/graph/relationship",
        params={"source": "молибден", "target": "прочность", "type": "INCREASES"},
    )
    assert r.status_code == 200 and r.json()["removed"] == 1
    # связь удалена
    assert client.get("/api/v1/graph/stats").json()["relationships"] == 0


def test_delete_relationship_bad_type(client):
    r = client.delete(
        "/api/v1/graph/relationship",
        params={"source": "a", "target": "b", "type": "EXPLODES"},
    )
    assert r.status_code == 400


def test_upload_rejects_bad_type(client):
    files = {"files": ("bad.txt", io.BytesIO(b"hello"), "text/plain")}
    r = client.post("/api/v1/documents/upload", files=files)
    assert r.status_code == 415


def test_upload_and_index_docx(client, tmp_path):
    """Полный цикл: upload .docx → фоновая индексация → статус completed → граф наполнен."""
    import docx

    p = tmp_path / "up.docx"
    d = docx.Document()
    d.add_paragraph("Молибден повышает прочность стали на 12 процентов.")
    d.save(str(p))

    # Мокаем экстракцию (LLM), чтобы не ходить в сеть; фон выполняется синхронно в TestClient
    from src.schemas.extraction import ExtractionResult

    fake = ExtractionResult.model_validate({
        "nodes": [
            {"name": "молибден", "label": "Element", "description": "элемент", "synonyms": ["mo"]},
            {"name": "прочность", "label": "Property", "description": "свойство", "synonyms": []},
        ],
        "relationships": [
            {"source": "молибден", "target": "прочность", "type": "INCREASES", "confidence": 0.9}
        ],
    })

    with patch("src.nlp.indexer.extract", return_value=fake):
        with open(p, "rb") as fh:
            files = {"files": (
                "up.docx", fh,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )}
            r = client.post("/api/v1/documents/upload", files=files)
        assert r.status_code == 200
        task_id = r.json()["task_id"]
        status = client.get(f"/api/v1/documents/status/{task_id}").json()

    assert status["status"] == "completed"
    assert status["nodes"] >= 1
    from src.graph import mock_neo4j as g
    assert g.count_graph()["entities"] >= 1
