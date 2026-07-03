"""
Лемматизатор имён сущностей.
Основной: spaCy ru_core_news_lg (загружается лениво).
Fallback: pymorphy3 (если spaCy модель не загружена).
"""

import logging
from functools import lru_cache

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load_spacy_nlp():
    """
    Ленивая загрузка spaCy модели.
    Возвращает nlp-объект или None при ошибке загрузки.
    """
    try:
        import spacy
        nlp = spacy.load("ru_core_news_lg")
        logger.info("spaCy модель ru_core_news_lg загружена")
        return nlp
    except OSError:
        logger.warning(
            "spaCy модель ru_core_news_lg не найдена. "
            "Установите: python -m spacy download ru_core_news_lg. "
            "Используем pymorphy3 как fallback."
        )
        return None


@lru_cache(maxsize=1)
def _load_morph():
    """Ленивая загрузка pymorphy3 (fallback)."""
    try:
        import pymorphy3
        morph = pymorphy3.MorphAnalyzer()
        logger.info("pymorphy3 загружен как fallback лемматизатор")
        return morph
    except Exception as e:
        logger.error("pymorphy3 тоже недоступен: %s", e)
        return None


def _lemmatize_spacy(name: str, nlp) -> str | None:
    """Лемматизация через spaCy: берём лемму корневого существительного."""
    doc = nlp(name)
    # Приоритет: корневой токен → первое существительное → первый токен
    root = next((t for t in doc if t.dep_ == "ROOT"), None)
    noun = next((t for t in doc if t.pos_ == "NOUN"), None)
    target = root or noun or (doc[0] if doc else None)
    if target:
        return target.lemma_.lower()
    return None


def _lemmatize_pymorphy(name: str, morph) -> str | None:
    """Лемматизация через pymorphy3: нормальная форма первого слова."""
    first_word = name.strip().split()[0] if name.strip() else ""
    if not first_word:
        return None
    parsed = morph.parse(first_word)
    if parsed:
        return parsed[0].normal_form.lower()
    return None


def lemmatize(name: str) -> str:
    """
    Приводит имя сущности к лемме (именительный падеж, нижний регистр).

    Стратегия:
        1. spaCy ru_core_news_lg (если загружена)
        2. pymorphy3 (fallback)
        3. name.lower() (последний резерв)

    Args:
        name: Имя сущности, например «титана», «кислородом», «пластичности»

    Returns:
        Лемма, например «титан», «кислород», «пластичность»
    """
    if not name.strip():
        return name

    nlp = _load_spacy_nlp()
    if nlp is not None:
        result = _lemmatize_spacy(name, nlp)
        if result:
            return result

    morph = _load_morph()
    if morph is not None:
        result = _lemmatize_pymorphy(name, morph)
        if result:
            return result

    # Последний резерв
    logger.warning("Не удалось лемматизировать '%s', используем lower()", name)
    return name.lower().strip()
