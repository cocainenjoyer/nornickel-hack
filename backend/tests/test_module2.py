"""
Тесты Модуля 2: schemas, lemmatizer, mock_neo4j, extractor (с моком LLM), E2E.
"""

import json
import sys
import os

# Добавляем backend/ в sys.path чтобы импорты src.* работали
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError
from unittest.mock import patch, MagicMock

# ============================================================
# ТЕСТ 1: Схемы
# ============================================================

def test_schemas_valid():
    """Корректные данные → ExtractionResult создаётся без ошибок."""
    from src.schemas.extraction import ExtractionResult, NodeOut, RelOut

    result = ExtractionResult.model_validate({
        "nodes": [
            {"name": "Титан", "label": "Material", "description": "Металл", "synonyms": ["Ti", "Титановая добавка"]},
        ],
        "relationships": [
            {"source": "Титан", "target": "Пластичность", "type": "DECREASES", "confidence": 0.9}
        ]
    })
    assert len(result.nodes) == 1
    assert result.nodes[0].label == "Material"
    assert "ti" in result.nodes[0].synonyms  # нижний регистр
    assert len(result.relationships) == 1


def test_schemas_invalid_label():
    """Невалидная метка → ValidationError."""
    from src.schemas.extraction import NodeOut
    with pytest.raises(ValidationError):
        NodeOut(name="X", label="UnknownLabel", description="desc")


def test_schemas_invalid_relation_type():
    """Невалидный тип связи → ValidationError."""
    from src.schemas.extraction import RelOut
    with pytest.raises(ValidationError):
        RelOut(source="A", target="B", type="EXPLODES", confidence=0.5)


def test_schemas_confidence_range():
    """confidence вне [0,1] → ValidationError."""
    from src.schemas.extraction import RelOut
    with pytest.raises(ValidationError):
        RelOut(source="A", target="B", type="INCREASES", confidence=1.5)


def test_schemas_synonyms_lowercase():
    """Синонимы должны автоматически приводиться к нижнему регистру."""
    from src.schemas.extraction import NodeOut
    node = NodeOut(name="Титан", label="Material", description="Металл", synonyms=["Ti", "TITAN", "Ti-6Al-4V"])
    assert all(s == s.lower() for s in node.synonyms)


# ============================================================
# ТЕСТ 2: Промпт
# ============================================================

def test_prompt_not_empty():
    from src.prompts.extraction import EXTRACTION_SYSTEM_PROMPT, RETRY_SUFFIX
    assert len(EXTRACTION_SYSTEM_PROMPT) > 100
    assert "Element" in EXTRACTION_SYSTEM_PROMPT
    assert "INCREASES" in EXTRACTION_SYSTEM_PROMPT
    assert len(RETRY_SUFFIX) > 10


# ============================================================
# ТЕСТ 3: Лемматизатор (через pymorphy3 fallback — без spaCy модели)
# ============================================================

def test_lemmatize_basic():
    """Базовая лемматизация через pymorphy3 fallback."""
    from src.nlp.lemmatizer import _lemmatize_pymorphy, _load_morph
    morph = _load_morph()
    if morph is None:
        pytest.skip("pymorphy3 недоступен")

    assert _lemmatize_pymorphy("титана", morph) == "титан"
    assert _lemmatize_pymorphy("кислородом", morph) == "кислород"


def test_lemmatize_empty():
    """Пустая строка → пустая строка, не crash."""
    from src.nlp.lemmatizer import lemmatize
    assert lemmatize("") == ""


def test_lemmatize_returns_str():
    """lemmatize всегда возвращает str."""
    from src.nlp.lemmatizer import lemmatize
    result = lemmatize("пластичности")
    assert isinstance(result, str)
    assert len(result) > 0


# ============================================================
# ТЕСТ 4: Mock Neo4j
# ============================================================

def test_mock_upsert_and_search():
    """upsert → vector_search возвращает правильный узел."""
    from src.graph.mock_neo4j import upsert_entity, vector_search, reset_storage

    reset_storage()
    vec = [1.0, 0.0, 0.0]
    upsert_entity("Титан", "Material", "Металл", ["ti"], vec)

    results = vector_search([1.0, 0.0, 0.0], label="Material", top_k=5)
    assert len(results) == 1
    assert results[0]["name"] == "Титан"
    assert abs(results[0]["similarity"] - 1.0) < 1e-6


def test_mock_no_cross_label():
    """vector_search не находит узлы другой метки."""
    from src.graph.mock_neo4j import upsert_entity, vector_search, reset_storage

    reset_storage()
    upsert_entity("Кислород", "Element", "Газ", [], [1.0, 0.0, 0.0])

    # Ищем среди Material — должны получить пустой список
    results = vector_search([1.0, 0.0, 0.0], label="Material", top_k=5)
    assert results == []


def test_mock_merge_no_duplicate():
    """upsert дважды одно имя → в хранилище один узел, синонимы мержатся."""
    from src.graph.mock_neo4j import upsert_entity, get_all_entities, reset_storage

    reset_storage()
    upsert_entity("Титан", "Material", "Металл", ["ti"], [1.0, 0.0])
    upsert_entity("Титан", "Material", "Металл обновлённый", ["titan"], [1.0, 0.0])

    entities = get_all_entities()
    assert len(entities) == 1
    assert "ti" in entities["Титан"].synonyms
    assert "titan" in entities["Титан"].synonyms


def test_mock_write_relationship():
    """write_relationship → get_all_relationships содержит запись."""
    from src.graph.mock_neo4j import write_relationship, get_all_relationships, reset_storage

    reset_storage()
    write_relationship("Титан", "Пластичность", "DECREASES", confidence=0.9)

    rels = get_all_relationships()
    assert len(rels) == 1
    assert rels[0].source == "Титан"
    assert rels[0].rel_type == "DECREASES"


# ============================================================
# ТЕСТ 5: LLM-экстрактор (с моком OpenAI)
# ============================================================

MOCK_LLM_RESPONSE = json.dumps({
    "nodes": [
        {"name": "Титан", "label": "Material", "description": "Лёгкий металл", "synonyms": ["Ti"]},
        {"name": "Пластичность", "label": "Property", "description": "Механическое свойство", "synonyms": ["ductility"]}
    ],
    "relationships": [
        {"source": "Титан", "target": "Пластичность", "type": "DECREASES",
         "raw_relation": "снижает", "value": "на 8%", "confidence": 0.95}
    ]
})


def _make_mock_llm_response(content: str):
    """Создаёт mock-объект ответа OpenAI."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = content
    return mock_response


def test_extract_success():
    """Успешная экстракция с корректным JSON-ответом LLM."""
    from src.nlp.extractor import extract

    with patch("src.nlp.extractor._call_llm", return_value=MOCK_LLM_RESPONSE):
        result = extract("Добавление титана снижает пластичность сплава на 8%.")

    assert len(result.nodes) == 2
    assert len(result.relationships) == 1
    assert result.relationships[0].type == "DECREASES"
    assert result.relationships[0].confidence == 0.95


def test_extract_with_json_fence():
    """Экстрактор снимает ```json ... ``` обёртку."""
    from src.nlp.extractor import extract

    wrapped = f"```json\n{MOCK_LLM_RESPONSE}\n```"
    with patch("src.nlp.extractor._call_llm", return_value=wrapped):
        result = extract("Текст чанка")

    assert len(result.nodes) == 2


def test_extract_retry_on_bad_json():
    """При плохом JSON первый раз — ретрай, на второй раз хороший ответ."""
    from src.nlp.extractor import extract

    call_count = 0

    def mock_llm(text: str) -> str:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return "Это не JSON вовсе!!!"
        return MOCK_LLM_RESPONSE

    with patch("src.nlp.extractor._call_llm", side_effect=mock_llm):
        result = extract("Текст чанка")

    assert call_count == 2  # был ретрай
    assert not result.is_empty


def test_extract_empty_on_double_failure():
    """При двух неудачных попытках — пустой ExtractionResult, не exception."""
    from src.nlp.extractor import extract

    with patch("src.nlp.extractor._call_llm", return_value="НЕ JSON"):
        result = extract("Текст чанка")

    assert result.is_empty


def test_extract_empty_chunk():
    """Пустой чанк → пустой результат без вызова LLM."""
    from src.nlp.extractor import extract

    with patch("src.nlp.extractor._call_llm") as mock_llm:
        result = extract("   ")

    mock_llm.assert_not_called()
    assert result.is_empty


# ============================================================
# ТЕСТ 6: Entity Resolution — ГЛАВНЫЙ ТЕСТ (нет дублей)
# ============================================================

CHUNK_1_EXTRACTION = {
    "nodes": [
        {"name": "Титан", "label": "Material", "description": "Лёгкий металл", "synonyms": ["Ti"]},
    ],
    "relationships": []
}

CHUNK_2_EXTRACTION = {
    "nodes": [
        # "Ti" — тот же материал, другое написание
        {"name": "Ti", "label": "Material", "description": "Titanium — лёгкий металл", "synonyms": ["титан"]},
    ],
    "relationships": []
}


def _fake_embed(text: str, kind: str = "passage") -> list[float]:
    """Детерминированный embedding: всё про 'титан/Ti' → одинаковый вектор."""
    if "Ti" in text or "Титан" in text or "Titanium" in text or "титан" in text.lower():
        return [1.0, 0.0, 0.0]
    return [0.0, 1.0, 0.0]


def test_entity_resolution_no_duplicates():
    """
    ГЛАВНЫЙ ТЕСТ: два чанка с одним материалом → ONE узел в графе.
    """
    from src.graph.mock_neo4j import reset_storage, get_all_entities
    from src.schemas.extraction import ExtractionResult
    from src.nlp.resolver import resolve_and_write

    reset_storage()

    with patch("src.nlp.resolver._get_embed_fn", return_value=_fake_embed):
        # Чанк 1: «Титан»
        result1 = ExtractionResult.model_validate(CHUNK_1_EXTRACTION)
        resolve_and_write(result1, chunk_id="doc_p1_c0", threshold=0.85)

        # Чанк 2: «Ti» (тот же материал, другое написание)
        result2 = ExtractionResult.model_validate(CHUNK_2_EXTRACTION)
        resolve_and_write(result2, chunk_id="doc_p2_c0", threshold=0.85)

    entities = get_all_entities()
    material_entities = {k: v for k, v in entities.items() if v.label == "Material"}

    # КРИТЕРИЙ: один узел, не два
    assert len(material_entities) == 1, (
        f"Ожидался 1 узел Material, найдено {len(material_entities)}: {list(material_entities.keys())}"
    )


# ============================================================
# ТЕСТ 7: E2E index_chunk
# ============================================================

def test_index_chunk_e2e():
    """E2E: index_chunk на 3 чанках → нет дублей, связи записаны."""
    from src.graph.mock_neo4j import reset_storage, get_all_entities, get_all_relationships
    from src.nlp.indexer import index_chunk

    reset_storage()

    # Мок Chunk объекта (Артём ещё не готов)
    class FakeChunk:
        def __init__(self, text: str, chunk_id: str):
            self.text = text
            self.chunk_id = chunk_id

    chunks = [
        FakeChunk("Добавление титана в сплав снижает пластичность на 8%.", "doc_p1_c0"),
        FakeChunk("Ti является легирующим элементом никелевого суперсплава.", "doc_p1_c1"),
        FakeChunk("Никель увеличивает жаропрочность сплава при высоких температурах.", "doc_p2_c0"),
    ]

    llm_responses = [
        json.dumps({
            "nodes": [
                {"name": "Титан", "label": "Material", "description": "Лёгкий металл", "synonyms": ["Ti"]},
                {"name": "Пластичность", "label": "Property", "description": "Мех. свойство", "synonyms": []},
            ],
            "relationships": [
                {"source": "Титан", "target": "Пластичность", "type": "DECREASES", "confidence": 0.9}
            ]
        }),
        json.dumps({
            "nodes": [
                {"name": "Ti", "label": "Material", "description": "Titanium, лёгкий металл", "synonyms": ["титан"]},
            ],
            "relationships": []
        }),
        json.dumps({
            "nodes": [
                {"name": "Никель", "label": "Element", "description": "Тяжёлый металл", "synonyms": ["Ni"]},
                {"name": "Жаропрочность", "label": "Property", "description": "Свойство материала", "synonyms": []},
            ],
            "relationships": [
                {"source": "Никель", "target": "Жаропрочность", "type": "INCREASES", "confidence": 0.85}
            ]
        }),
    ]

    call_idx = 0

    def mock_llm(text: str) -> str:
        nonlocal call_idx
        response = llm_responses[call_idx]
        call_idx += 1
        return response

    with patch("src.nlp.extractor._call_llm", side_effect=mock_llm), \
         patch("src.nlp.resolver._get_embed_fn", return_value=_fake_embed):
        for chunk in chunks:
            index_chunk(chunk)

    entities = get_all_entities()
    relationships = get_all_relationships()

    # Проверяем: Ti/Титан — один узел
    material_names = [name for name, e in entities.items() if e.label == "Material"]
    assert len(material_names) <= 1, f"Дубль Material: {material_names}"

    # Есть хотя бы одна связь
    assert len(relationships) >= 1
