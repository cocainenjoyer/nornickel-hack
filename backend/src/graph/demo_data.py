"""
Демо-данные графа знаний — для показа системы без LLM-ключа и без загрузки документов.

Сценарий (козырь проекта): граф вскрывает конфликт из РАЗНЫХ документов —
молибден одновременно повышает прочность и снижает жаропрочность. Обычный RAG
такое противоречие не свяжет, а граф — да.

Активируется флагом SEED_DEMO_ON_STARTUP=true (только в mock-режиме).
"""

import logging

logger = logging.getLogger(__name__)

# (chunk_id, text, page, filename)
_CHUNKS = [
    ("report_strength.pdf_p4_c0",
     "Добавление молибдена (2–3%) повышает предел текучести конструкционной стали на 12%.",
     4, "report_strength.pdf"),
    ("report_heat.pdf_p2_c0",
     "Молибден снижает жаропрочность сплава при температурах выше 800°C на 8%.",
     2, "report_heat.pdf"),
    ("report_ni.pdf_p1_c0",
     "Никель увеличивает жаропрочность никелевых суперсплавов и стабилизирует γ'-фазу.",
     1, "report_ni.pdf"),
    ("report_nb.pdf_p3_c0",
     "Ниобий повышает предел текучести на 12% при добавлении 1–3%, слабо влияя на пластичность.",
     3, "report_nb.pdf"),
]

# (name, label, description, synonyms)
_ENTITIES = [
    ("молибден", "Element", "тугоплавкий легирующий элемент", ["mo", "молибден"]),
    ("ниобий", "Element", "легирующий элемент, карбидообразователь", ["nb", "ниобий"]),
    ("никель", "Element", "основа суперсплавов", ["ni", "никель"]),
    ("предел текучести", "Property", "механическое свойство — прочность", ["прочность", "предел текучести"]),
    ("жаропрочность", "Property", "сопротивление ползучести при высокой температуре", ["жаропрочность"]),
    ("пластичность", "Property", "способность к пластической деформации", ["пластичность", "ductility"]),
]

# (source, target, type, attrs)
_RELS = [
    ("молибден", "предел текучести", "INCREASES", {"value": "+12%", "concentration": "2-3%", "confidence": 0.9}),
    ("молибден", "жаропрочность", "DECREASES", {"value": "-8%", "condition": "T>800°C", "confidence": 0.8}),
    ("ниобий", "предел текучести", "INCREASES", {"value": "+12%", "concentration": "1-3%", "confidence": 0.95}),
    ("ниобий", "пластичность", "DECREASES", {"value": "-3%", "confidence": 0.7}),
    ("никель", "жаропрочность", "INCREASES", {"value": "стабилизация γ'", "confidence": 0.9}),
]

# какие сущности из каких чанков «извлечены»
_LINKS = [
    ("молибден", "report_strength.pdf_p4_c0"),
    ("предел текучести", "report_strength.pdf_p4_c0"),
    ("молибден", "report_heat.pdf_p2_c0"),
    ("жаропрочность", "report_heat.pdf_p2_c0"),
    ("никель", "report_ni.pdf_p1_c0"),
    ("жаропрочность", "report_ni.pdf_p1_c0"),
    ("ниобий", "report_nb.pdf_p3_c0"),
    ("предел текучести", "report_nb.pdf_p3_c0"),
    ("пластичность", "report_nb.pdf_p3_c0"),
]


def seed_demo_graph() -> dict:
    """Наполняет активный backend демо-графом. Возвращает счётчики."""
    from src.graph.backend import get_backend
    from src.parsing.embedder import embed

    backend = get_backend()
    backend.init_schema()

    docs = {fname for _, _, _, fname in _CHUNKS}
    for fname in docs:
        pages = max(p for cid, _, p, f in _CHUNKS if f == fname)
        backend.merge_document(filename=fname, filetype="pdf", page_count=pages)

    for cid, text, page, fname in _CHUNKS:
        backend.merge_chunk(cid, text, 0, page, None, fname)

    for name, label, desc, syns in _ENTITIES:
        backend.upsert_entity(name, label, desc, syns, embed(f"{name}: {desc}"))

    for src, tgt, rtype, attrs in _RELS:
        backend.write_relationship(src, tgt, rtype, **attrs)

    for name, cid in _LINKS:
        backend.link_entity_to_chunk(name, cid)

    stats = backend.count_graph()
    logger.info("Демо-граф загружен: %s", stats)
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(seed_demo_graph())
