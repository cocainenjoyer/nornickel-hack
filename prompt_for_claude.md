# Роль и контекст
Ты — Senior MLOps Architect и Python-разработчик. Мы разрабатываем систему для преобразования корпуса научно-технических документов в граф знаний (Nornickel Hackathon 2026). 
Текущая архитектура бэкенда написана на FastAPI. Для генерации ответов и извлечения сущностей сейчас используется OpenAI-совместимый клиент (в файле `backend/src/clients/llm_client.py`), а для построения эмбеддингов — `sentence-transformers` (модель `e5-large`, файл `backend/src/parsing/embedder.py`).

# Твоя задача
Заменить текущую интеграцию LLM и Embeddings на API от Yandex AI Studio. Тебе предстоит обновить клиенты и сервисы, чтобы они использовали спецификацию и модели Яндекса.

# Учетные данные и настройки
Используй Yandex AI Studio (через REST API или официальный SDK/yandex-cloud).
Для интеграции захардкодь или добавь в настройки следующие параметры (пока можно использовать их напрямую для хакатона):
- **API_KEY**: AQVNzNsAHjK-NGU2TIIlyD1dhqJHoOxxatgCmmXv
- **FOLDER_ID**: b1glgs43oetkbqr71qud
- **LLM_MODEL**: gpt://b1glgs43oetkbqr71qud/yandexgpt-5-pro/latest
- **EMBEDDING_QUERY_MODEL**: emb://b1glgs43oetkbqr71qud/text-embeddings-v2-query/latest

# Ограничения и требования
1. **Не меняй архитектуру без необходимости**. Сохрани существующие абстракции, роутеры, логику работы с графом (Neo4j) и пайплайн обработки неизменными.
2. В файле `backend/src/clients/llm_client.py` перепиши логику запросов под формат YandexGPT (Foundation Models API). Учитывай, что промпты могут передаваться в формате System/User.
3. В файле `backend/src/parsing/embedder.py` перепиши генерацию эмбеддингов. Теперь вместо локальной модели (`sentence-transformers`) нужно делать API-вызовы к модели `text-embeddings-v2-query`.
4. Обработай возможные сетевые ошибки и таймауты при вызове внешнего API Яндекса.
5. Выведи измененный код с подробными комментариями.
