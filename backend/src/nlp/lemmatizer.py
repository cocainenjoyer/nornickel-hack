import spacy

class Lemmatizer:
    """Сервис для лемматизации текста."""

    def __init__(self):
        try:
            self.nlp = spacy.load("ru_core_news_sm")
        except OSError:
            raise RuntimeError(
                "Модель 'ru_core_news_sm' не найдена. "
                "Выполните: python -m spacy download ru_core_news_sm"
            )

    def lemmatize(self, text: str) -> str:
        """Лемматизация строки (приведение к начальной форме)."""
        doc = self.nlp(text)
        return " ".join([token.lemma_ for token in doc if not token.is_space])
