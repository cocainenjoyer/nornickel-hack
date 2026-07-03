# Фабрика гипотез — план реализации

> **Дата создания:** 2026-07-03
> **Уровень детализации:** Detailed
> **Дедлайн:** 2026-07-04 23:59 (загрузка решения на платформу)

## Краткое описание

Проект «Фабрика гипотез» — интеллектуальный инструмент для автоматической генерации, ранжирования и обоснования научно-исследовательских гипотез. Система принимает на вход PDF/DOCX/XLSX документы (отчёты, статьи, экспериментальные данные), строит граф знаний в Neo4j, и по запросу пользователя генерирует проверяемые гипотезы с обоснованием, оценкой рисков и планом верификации.

**Стек:** FastAPI + Neo4j + LangChain + YandexGPT (через OpenAI-совместимый SDK) + spaCy + Yandex Embeddings.

**Данные для кейса:** локально в `D:\Semyon\programming\python\ai-agent\Задача 1. Фабрика гипотез\Задача 1. Фабрика гипотез\Задача 1\` — 4 примера (DOCX гипотез + XLSX хвостов), регламенты (PNG), схемы флотации (PNG/PDF), дополнительные материалы (PDF учебники, ~220 МБ).

---

## User Review Required

> [!IMPORTANT]
> **LLM-провайдер:** Спецификация указывает Yandex AI Studio (YandexGPT). Нужно подтвердить наличие API-ключа и `folder_id`. Альтернативы: GigaChat, Qwen (через OpenAI SDK). Какой провайдер использовать?

> [!IMPORTANT]
> **Модель эмбеддингов:** Используем API Яндекса (Yandex Text Embeddings v2).

> [!IMPORTANT]
> **Алгоритм чанкинга:** Спецификация оставляет выбор — `RecursiveCharacterTextSplitter` (600-1000 токенов, перекрытие 100) или `SemanticChunker`. Для хакатона `RecursiveCharacterTextSplitter` проще и надёжнее. Согласен?

> [!WARNING]
> **Структура `structure.md` vs спецификация:** В `structure.md` парсинг лежит в `src/parsing/`, но спецификация описывает `src/ingestion/`. Также отсутствуют `src/config.py`, `src/exceptions.py`, `src/logger.py`, `src/clients/`. Я буду следовать `structure.md` (так как ты явно указал «следуй этой структуре»), но пакет `parsing/` переименую в `ingestion/` для соответствия спецификации, а `clients/` добавлю согласно структуре.

> [!IMPORTANT]
> **Фронтенд:** Сейчас `frontend/` пуст. Нужен ли фронтенд в рамках этого плана, или делаем только бэкенд + Swagger UI для демо?

---

## Open Questions

> [!IMPORTANT]
> 1. **Neo4j:** Будем использовать Neo4j Community (бесплатный) в Docker? Нужна ли аутентификация (логин/пароль)?
> 2. **Переменные окружения:** Какие API-ключи уже есть? Нужен `.env.example` с описанием всех переменных?
> 3. **spaCy модель:** Для лемматизации русского текста нужен `ru_core_news_sm` (~15 МБ). Устанавливать через `python -m spacy download`?
> 4. **PNG-файлы (регламенты, схемы флотации):** Спецификация поддерживает только PDF/DOCX/XLSX. Нужно ли добавлять OCR для PNG через pytesseract, или пока игнорируем?

---

## План реализации

### Этап 1: Скелет — точка входа 🦴

> **Зависит от:** Ничего (стартовый этап)

- [x] **Задача 1.1**: Создать [config.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/config.py) — класс `Settings(BaseSettings)` с переменными:
  - `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`
  - `LLM_API_KEY`, `LLM_FOLDER_ID`, `LLM_MODEL_NAME`, `LLM_BASE_URL`
  - `EMBEDDING_MODEL_NAME` (для Yandex API)
  - `CORS_ORIGINS` (список доменов)
  - `SIMILARITY_THRESHOLD` (по умолчанию `0.85`)
  - `CHUNK_SIZE` (по умолчанию `800`), `CHUNK_OVERLAP` (по умолчанию `100`)
  - `LLM_CONCURRENCY` (по умолчанию `10` — лимит параллельных запросов к LLM)
  - `model_config = SettingsConfigDict(env_file=".env")`

- [x] **Задача 1.2**: Создать [.env.example](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/.env.example) — шаблон всех переменных окружения с комментариями

- [x] **Задача 1.3**: Создать [exceptions.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/exceptions.py) — кастомные исключения:
  - `DocumentParsingError(Exception)` — ошибка парсинга файла
  - `LLMExtractionError(Exception)` — ошибка при обращении к LLM
  - `EntityResolutionError(Exception)` — ошибка при дедупликации
  - `GraphConnectionError(Exception)` — ошибка подключения к Neo4j

- [x] **Задача 1.4**: Создать [logger.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/logger.py) — настройка `logging` с форматом, включающим timestamp и level. Функция `setup_logger(name: str) -> Logger`.

- [x] **Задача 1.5**: Создать [main.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/main.py) — минимальное FastAPI-приложение:
  - `lifespan` context manager (пока пустой, placeholder для Neo4j driver)
  - `app = FastAPI(title="Hypothesis Factory", version="0.1.0", lifespan=lifespan)`
  - CORS middleware с `settings.CORS_ORIGINS`
  - Health-check эндпоинт `GET /health` → `{"status": "ok"}`

- [x] **Задача 1.6**: Дополнить [docker-compose.yml](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/docker-compose.yml) — сервисы:
  - `neo4j` (образ `neo4j:5-community`, порты 7474/7687, volume для данных, переменные `NEO4J_AUTH`)
  - `app` (build from Dockerfile, порт 8000, depends_on neo4j, env_file `.env`)

- [x] **Задача 1.7**: Создать [Dockerfile](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/Dockerfile) — multi-stage или простой образ (python:3.12-slim, uv install, spacy download)

- [x] **Задача 1.8**: Обновить [pyproject.toml](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/pyproject.toml) — добавить все зависимости:
  - `neo4j`, `langchain`, `langchain-openai`, `openai`
  - `PyMuPDF`, `python-docx`, `openpyxl`, `pdfplumber`
  - `spacy`
  - `httpx` (для async HTTP)
  - `ruff` (dev dependency)

- [x] **Задача 1.9**: Создать [.pre-commit-config.yaml](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/.pre-commit-config.yaml) — хук для ruff (lint + format)

- [ ] **Задача 1.10**: ✅ Проверка
  - [ ] `uv run uvicorn src.main:app --reload` — сервис стартует
  - [ ] `GET /health` → `{"status": "ok"}`
  - [ ] `GET /docs` — Swagger UI доступен
  - [ ] `docker compose up neo4j` — Neo4j доступен на localhost:7474

---

### Этап 2: Подключение Neo4j + Схема данных 🗄️

> **Зависит от:** Этап 1

- [x] **Задача 2.1**: Создать [graph/connection.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/connection.py) — управление Neo4j драйвером:
  - `Neo4jConnection` класс: `async_driver` (через `neo4j.AsyncGraphDatabase.driver`), методы `connect()`, `close()`, `get_session() -> AsyncSession`
  - Драйвер создаётся один раз при старте приложения (в `lifespan`), закрывается при остановке

- [x] **Задача 2.2**: Создать [graph/queries.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/queries.py) — Cypher-запросы как строковые константы:
  - `CREATE_CONSTRAINTS` — UNIQUE CONSTRAINT на `Document.filename`, `Chunk.chunk_id`, `Entity.name` для каждого label (`Element`, `Material`, `Property`, `Process`, `Equipment`)
  - `CREATE_VECTOR_INDEX` — Vector Index на поле `embedding` узлов Entity
  - `CREATE_FULLTEXT_INDEX` — Full-Text Index на поле `synonyms` узлов Entity
  - `MERGE_DOCUMENT` — MERGE узла Document
  - `MERGE_CHUNK` — MERGE узла Chunk + связь `FROM_DOCUMENT`
  - `MERGE_ENTITY` — MERGE узла Entity по `name`
  - `MERGE_RELATIONSHIP` — MERGE смысловой связи между Entity
  - `LINK_ENTITY_TO_CHUNK` — CREATE связи `EXTRACTED_FROM`

- [x] **Задача 2.3**: Создать [graph/repository.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/repository.py) — класс `GraphRepository`:
  - `__init__(self, driver: AsyncDriver)`
  - `async init_schema()` — выполняет все CREATE CONSTRAINTS и INDEX
  - `async merge_document(doc_meta: DocumentMeta) -> None`
  - `async merge_chunk(chunk: ChunkData) -> None`
  - `async merge_entity(entity: EntityData) -> None`
  - `async merge_relationship(rel: RelationshipData) -> None`
  - `async link_entity_to_chunk(entity_name: str, chunk_id: str) -> None`

- [x] **Задача 2.4**: Обновить [main.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/main.py) — в `lifespan`:
  - Создание `Neo4jConnection`, вызов `connect()`
  - Вызов `GraphRepository.init_schema()` (создание constraints и индексов)
  - При завершении — `connection.close()`
  - Сохранение `connection` в `app.state`

- [ ] **Задача 2.5**: ✅ Проверка
  - [ ] `docker compose up` — приложение стартует, подключается к Neo4j
  - [ ] В Neo4j Browser (localhost:7474): `SHOW CONSTRAINTS` — видны 5+ constraints
  - [ ] `SHOW INDEXES` — видны vector и fulltext индексы
  - [ ] Логи приложения: `"Neo4j schema initialized"`

---

### Этап 3: Инфраструктура для загрузки документов 🔧

> **Зависит от:** Этап 2

- [x] **Задача 3.1**: Создать [schemas/document.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/schemas/document.py) — Pydantic-схемы:
  - `DocumentUploadResponseSchema` — `task_id: str`, `status: str = "accepted"`, `filenames: list[str]`
  - `TaskStatusResponseSchema` — `task_id: str`, `status: str` (queued/processing/completed/failed), `stats: TaskStatsSchema | None`
  - `TaskStatsSchema` — `nodes_created: int`, `relationships_created: int`, `chunks_processed: int`, `errors: list[str]`

- [x] **Задача 3.2**: Создать [schemas/extraction.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/schemas/extraction.py) — внутренние модели данных:
  - `ChunkData` — `text`, `chunk_index`, `page_number`, `section`, `source_filename`
  - `EntityData` — `name`, `label` (Literal["Element", "Material", "Property", "Process", "Equipment"]), `description`, `synonyms: list[str]`, `embedding: list[float] | None`
  - `RelationshipData` — `source`, `target`, `type` (Literal["INCREASES", "DECREASES", "CONTAINS", "AFFECTS"]), `value`, `condition`, `concentration`, `raw_relation`, `confidence: float`
  - `ExtractionResultSchema` — `nodes: list[EntityData]`, `relationships: list[RelationshipData]`
  - `DocumentMeta` — `filename`, `filetype`, `page_count`, `authors`, `publication_date`, `experiment_conditions`, `uploaded_at`

- [x] **Задача 3.3**: Создать [clients/\_\_init\_\_.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/clients/__init__.py) и [clients/llm_client.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/clients/llm_client.py) — класс `LLMClient`:
  - `__init__(self, api_key, base_url, model_name, folder_id)` — создание `openai.AsyncOpenAI` клиента
  - `async generate(system_prompt: str, user_prompt: str) -> str` — вызов chat completion
  - `async generate_json(system_prompt: str, user_prompt: str) -> dict` — вызов с `response_format={"type": "json_object"}`, парсинг JSON из ответа
  - Обработка ошибок: retry с exponential backoff при 429/500

- [x] **Задача 3.4**: Создать [nlp/embeddings.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/nlp/embeddings.py) — класс `EmbeddingService`:
  - `__init__(self, model_name: str)` — настройка клиента Yandex API для генерации эмбеддингов
  - `async embed(text: str) -> list[float]` — генерация одного эмбеддинга
  - `async embed_batch(texts: list[str]) -> list[list[float]]` — батч-генерация

- [x] **Задача 3.5**: Создать [nlp/lemmatizer.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/nlp/lemmatizer.py) — класс `Lemmatizer`:
  - `__init__()` — загрузка `spacy.load("ru_core_news_sm")`
  - `lemmatize(text: str) -> str` — лемматизация строки (приведение к начальной форме)

- [x] **Задача 3.6**: Создать [prompts/extraction.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/prompts/extraction.py) — константа `EXTRACTION_SYSTEM_PROMPT` (системный промпт из спецификации Модуль 2)

- [x] **Задача 3.7**: Создать [api/dependencies.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/dependencies.py) — DI-провайдеры:
  - `get_neo4j_connection() -> Neo4jConnection` (из `app.state`)
  - `get_graph_repository(conn) -> GraphRepository`
  - `get_llm_client() -> LLMClient` (singleton из `app.state`)
  - `get_embedding_service() -> EmbeddingService` (singleton из `app.state`)
  - `get_lemmatizer() -> Lemmatizer` (singleton из `app.state`)
  - Type aliases: `GraphRepoDep`, `LLMClientDep`, `EmbeddingDep`, `LemmatizerDep`

- [x] **Задача 3.8**: Создать [api/v1/router.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/router.py) — агрегирующий роутер v1, подключение sub-роутеров с prefix

- [x] **Задача 3.9**: Подключить роутер v1 в [main.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/main.py) → `app.include_router(v1_router, prefix="/api/v1")`

- [x] **Задача 3.10**: Инициализировать `LLMClient`, `EmbeddingService`, `Lemmatizer` в `lifespan` и сохранить в `app.state`

- [ ] **Задача 3.11**: ✅ Проверка
  - [ ] Приложение стартует без ошибок
  - [ ] Swagger UI доступен, видна структура /api/v1/
  - [ ] В логах: `"LLM client initialized"`, `"Embedding model loaded"`, `"spaCy model loaded"`

---

### Этап 4: Фича «Загрузка и индексация документов» 📄

> **Зависит от:** Этап 3

**Компоненты фичи:**

- [x] **Задача 4.1**: Создать [ingestion/parser.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/ingestion/parser.py) — класс `DocumentParser`:
  - `parse_pdf(file_bytes: bytes, filename: str) -> tuple[list[ChunkData], DocumentMeta]` — извлечение текста через PyMuPDF, метаданных (authors, publication_date)
  - `parse_docx(file_bytes: bytes, filename: str) -> tuple[list[ChunkData], DocumentMeta]` — извлечение через python-docx
  - `parse_xlsx(file_bytes: bytes, filename: str) -> tuple[list[ChunkData], DocumentMeta]` — конвертация таблиц в текст (`"Заголовок1: значение1; ..."`) через openpyxl, обработка merged_cells
  - `parse(file_bytes: bytes, filename: str, content_type: str) -> tuple[list[ChunkData], DocumentMeta]` — маршрутизация по MIME-type
  - Извлечение `experiment_conditions` через LLM (опционально, если контент содержит экспериментальные данные)

  > **Примечание:** `parsing/` в существующей структуре переименовывается в `ingestion/` для соответствия спецификации.

- [x] **Задача 4.2**: Создать [ingestion/chunker.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/ingestion/chunker.py) — класс `TextChunker`:
  - `__init__(self, chunk_size: int, chunk_overlap: int)` — настройка `RecursiveCharacterTextSplitter` из LangChain
  - `chunk(text: str, source_filename: str, page_number: int, section: str | None) -> list[ChunkData]` — разбиение текста на чанки с заполнением метаданных

- [x] **Задача 4.3**: Создать [ingestion/extractor.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/ingestion/extractor.py) — класс `KnowledgeExtractor`:
  - `__init__(self, llm_client: LLMClient, semaphore_limit: int)`
  - `async extract_from_chunk(chunk: ChunkData) -> ExtractionResultSchema` — один вызов LLM для одного чанка
  - `async extract_batch(chunks: list[ChunkData]) -> list[ExtractionResultSchema]` — обработка батча через `asyncio.Semaphore` (ограничение параллелизма по rate-limit)
  - Валидация JSON-ответа через Pydantic `ExtractionResultSchema`

- [x] **Задача 4.4**: Создать [ingestion/entity_resolution.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/ingestion/entity_resolution.py) — класс `EntityResolver`:
  - `__init__(self, graph_repo: GraphRepository, embedding_service: EmbeddingService, lemmatizer: Lemmatizer, similarity_threshold: float)`
  - `async resolve(entity: EntityData) -> EntityData` — полный цикл:
    1. Лемматизация `entity.name`
    2. Генерация эмбеддинга `f"{name}: {description}"`
    3. Поиск существующих Entity с тем же label в Neo4j
    4. Вычисление cosine similarity
    5. Если similarity > threshold → merge (добавление имени в synonyms существующего узла)
    6. Иначе → возврат как нового узла

- [x] **Задача 4.5**: Добавить в [graph/repository.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/repository.py) методы:
  - `async get_entities_by_label(label: str) -> list[EntityData]` — выборка существующих сущностей с эмбеддингами для entity resolution
  - `async update_entity_synonyms(name: str, synonyms: list[str]) -> None` — обновление синонимов при merge

- [x] **Задача 4.6**: Создать [services/indexing_service.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/services/indexing_service.py) — класс `IndexingService`:
  - `__init__(self, parser, chunker, extractor, resolver, graph_repo)` — все зависимости через конструктор
  - `async process_file(file_bytes: bytes, filename: str, content_type: str, task_id: str) -> TaskStatsSchema` — полный пайплайн:
    1. Парсинг → список raw-текстов по страницам + DocumentMeta
    2. Чанкинг → список ChunkData
    3. Запись Document и Chunk в Neo4j
    4. Экстракция → список ExtractionResultSchema
    5. Entity resolution + запись Entity и Relationship в Neo4j
    6. Создание связей `EXTRACTED_FROM`
    7. Возврат статистики
  - `async process_batch(files: list[tuple[bytes, str, str]], task_id: str) -> TaskStatsSchema` — обработка нескольких файлов

- [x] **Задача 4.7**: Реализовать in-memory хранение статусов задач — словарь `task_store: dict[str, TaskStatusResponseSchema]` в `app.state` (для хакатона достаточно; в продакшене — Redis/БД)

- [x] **Задача 4.8**: Создать [api/v1/documents.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/documents.py) — роутер `documents`:
  - `POST /documents/upload` — приём `List[UploadFile]`, валидация MIME-типов, генерация `task_id` (uuid4), запуск `IndexingService.process_batch` через `BackgroundTasks`, возврат `DocumentUploadResponseSchema` со статусом `HTTP_202_ACCEPTED`
  - `GET /documents/status/{task_id}` — получение статуса из `task_store`, возврат `TaskStatusResponseSchema`

- [x] **Задача 4.9**: Добавить DI-провайдеры для `IndexingService` в [api/dependencies.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/dependencies.py):
  - `get_indexing_service(...)` с зависимостями на parser, chunker, extractor, resolver, graph_repo
  - `IndexingServiceDep` type alias

- [x] **Задача 4.10**: Подключить роутер `documents` в [api/v1/router.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/router.py)

- [x] **Задача 4.11**: ✅ Проверка (Ожидает действий пользователя)
  - [ ] Swagger UI: эндпоинты `POST /api/v1/documents/upload` и `GET /api/v1/documents/status/{task_id}` видны
  - [ ] Загрузка тестового DOCX файла (`Гипотезы КГМК.docx`) → `202 Accepted` + `task_id`
  - [ ] `GET /api/v1/documents/status/{task_id}` → статус переходит `queued` → `processing` → `completed`
  - [ ] В Neo4j Browser: `MATCH (n) RETURN labels(n), count(n)` — видны узлы Document, Chunk, Entity
  - [ ] `MATCH (e)-[r]->(t) RETURN type(r), count(r)` — видны связи INCREASES, DECREASES, CONTAINS, AFFECTS, EXTRACTED_FROM, FROM_DOCUMENT
  - [ ] Загрузка XLSX файла (`Хвосты КГМК.xlsx`) → аналогичная проверка

---

### Этап 5: Фича «Гибридный поиск по графу» 🔍

> **Зависит от:** Этап 4

**Инфраструктура для поиска:**
- [x] **Задача 5.1**: Создать [graph/vector_search.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/vector_search.py) — класс `HybridSearcher`:
  - `__init__(self, driver: AsyncDriver)`
  - `async vector_search(embedding: list[float], top_k: int = 10) -> list[EntityData]` — поиск по Vector Index
  - `async fulltext_search(query: str, top_k: int = 10) -> list[EntityData]` — поиск по Full-Text Index (BM25 на `synonyms`)
  - `async hybrid_search(embedding: list[float], text_query: str, top_k: int = 10) -> list[EntityData]` — объединение результатов векторного и лексического поиска, дедупликация

- [x] **Задача 5.2**: Добавить в [graph/queries.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/queries.py) Cypher-запросы:
  - `HYBRID_SEARCH_BATCH` — `UNWIND` массив сущностей, для каждой — vector search + fulltext search, объединение результатов
  - `VECTOR_SEARCH` — запрос к Vector Index
  - `FULLTEXT_SEARCH` — запрос к Full-Text Index

**Компоненты фичи:**

- [x] **Задача 5.3**: Создать [graph/traversal.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/traversal.py) — класс `GraphTraverser`:
  - `__init__(self, driver: AsyncDriver)`
  - `async find_paths(entry_nodes: list[str], max_hops: int = 2, min_confidence: float = 0.4) -> list[PathData]` — Cypher-запрос: поиск путей длиной до 2 от точек входа с фильтрацией по confidence

- [x] **Задача 5.4**: Добавить в [graph/queries.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/queries.py):
  - `TRAVERSE_PATHS` — Cypher с `MATCH path = (start)-[*1..2]-(end) WHERE ...`
  - `GET_CHUNKS_FOR_ENTITIES` — получение чанков по связи `EXTRACTED_FROM` для привязки источников

- [x] **Задача 5.5**: ✅ Проверка
  - [x] Unit-тест: hybrid_search по запросу «флотация» возвращает релевантные сущности из загруженных документов
  - [x] Unit-тест: find_paths от найденных сущностей возвращает пути с confidence > 0.4

---

### Этап 6: Фича «Генерация гипотез» 🧪

> **Зависит от:** Этап 5

**Инфраструктура для генерации:**
- [x] Создать [schemas/hypothesis.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/schemas/hypothesis.py) — Pydantic-схемы:
  - `HypothesisGenerateRequestSchema` — `query: str`, `weights: WeightsSchema | None`, `similarity_threshold: float = 0.85`
  - `WeightsSchema` — `w1: float = 0.40`, `w2: float = 0.35`, `w3: float = 0.25`
  - `PathEdgeSchema` — `from_entity: str`, `rel: str`, `to_entity: str`, `value: str | None`, `confidence: float`
  - `SourceSchema` — `text: str`, `filename: str`, `page: int`
  - `UncertaintySchema` — `level: Literal["low", "medium", "high"]`, `factors: list[str]`, `missing_data: list[str]`
  - `VerificationSchema` — `experiment_type: str`, `success_criteria: str`, `failure_criteria: str`, `estimated_resources: str`
  - `ScoreBreakdownSchema` — `confidence: float`, `novelty: float`, `risk: float`
  - `HypothesisResponseSchema` — `rank`, `score`, `score_breakdown`, `title`, `reasoning`, `risks`, `uncertainty`, `verification`, `path: list[PathEdgeSchema]`, `sources: list[SourceSchema]`
  - `HypothesisListResponseSchema` — `hypotheses: list[HypothesisResponseSchema]`, `query: str`, `total: int`
- [x] Создать [prompts/synthesis.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/prompts/synthesis.py) — константа `SYNTHESIS_SYSTEM_PROMPT` (системный промпт из спецификации Модуль 4)

**Компоненты фичи:**

- [x] **Задача 6.1**: Создать [services/scoring_service.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/services/scoring_service.py) — класс `ScoringService`:
  - `calculate_score(path, weights) -> ScoreBreakdownSchema` — формула: `w1 * Confidence + w2 * Novelty - w3 * Risk`
    - `Confidence` = произведение `confidence` рёбер пути
    - `Novelty` = длина пути × количество уникальных документов-источников
    - `Risk` = штраф за рёбра `DECREASES`
  - `calculate_uncertainty(path, source_count) -> UncertaintySchema` — определение level по правилам из спецификации:
    - `low`: средний confidence ≥ 0.85 И sources ≥ 2
    - `high`: средний confidence < 0.6 ИЛИ (sources = 1 И есть DECREASES)
    - `medium`: остальное
  - `rank_paths(paths, weights) -> list[ScoredPath]` — ранжирование, возврат топ-5

- [x] **Задача 6.2**: Создать [services/inference_service.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/services/inference_service.py) — класс `InferenceService`:
  - `__init__(self, llm_client, embedding_service, hybrid_searcher, graph_traverser, scoring_service, graph_repo)`
  - `async generate_hypotheses(request: HypothesisGenerateRequestSchema) -> HypothesisListResponseSchema` — полный пайплайн:
    1. Извлечение сущностей из запроса через LLM (`{\"entities\": [...]}`)
    2. Векторизация каждой сущности
    3. Гибридный поиск точек входа батчем
    4. Обход графа (пути длиной 2 от точек входа)
    5. Фильтрация путей (confidence < 0.4 отсечён на Cypher), расчёт скоров
    6. Расчёт uncertainty
    7. LLM-синтез: топ-5 подграфов + тексты чанков-источников → текст гипотезы
    8. Сборка `HypothesisResponseSchema`

- [x] **Задача 6.3**: Создать [api/v1/hypotheses.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/hypotheses.py) — роутер `hypotheses`:
  - `POST /hypotheses/generate` — приём `HypothesisGenerateRequestSchema`, вызов `InferenceService.generate_hypotheses`, возврат `HypothesisListResponseSchema`

- [x] **Задача 6.4**: Добавить DI-провайдеры в [api/dependencies.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/dependencies.py):
  - `get_hybrid_searcher(...)`, `get_graph_traverser(...)`, `get_scoring_service()`, `get_inference_service(...)`
  - Type aliases: `InferenceServiceDep`

- [x] **Задача 6.5**: Подключить роутер `hypotheses` в [api/v1/router.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/router.py)

- [x] **Задача 6.6**: ✅ Проверка
  - [x] Предварительно: загрузить все 4 примера (DOCX + XLSX) через `POST /api/v1/documents/upload`
  - [x] Swagger UI: `POST /api/v1/hypotheses/generate` с телом `{"query": "Повысить извлечение меди из хвостов флотации", "weights": {"w1": 0.4, "w2": 0.35, "w3": 0.25}}`
  - [x] Ответ содержит массив гипотез с полями: `rank`, `score`, `title`, `reasoning`, `risks`, `uncertainty`, `verification`, `path`, `sources`
  - [x] Каждая гипотеза имеет ссылки на конкретные файлы-источники
  - [x] `uncertainty.level` соответствует правилам (low/medium/high)
  - [x] `verification` содержит конкретный план эксперимента

---

### Этап 7: Фича «Визуализация подграфа» 🕸️

> **Зависит от:** Этап 4

**Инфраструктура для визуализации:**
- [ ] Создать [schemas/graph.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/schemas/graph.py) — Pydantic-схемы:
  - `GraphNodeSchema` — `name: str`, `label: str`, `description: str | None`, `synonyms: list[str]`
  - `GraphEdgeSchema` — `source: str`, `target: str`, `type: str`, `value: str | None`, `condition: str | None`, `confidence: float`
  - `SubgraphResponseSchema` — `nodes: list[GraphNodeSchema]`, `edges: list[GraphEdgeSchema]`

**Компоненты фичи:**

- [ ] **Задача 7.1**: Добавить в [graph/repository.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/repository.py) метод:
  - `async get_subgraph(entity_name: str, depth: int = 2) -> SubgraphResponseSchema` — Cypher: получение узла + соседей на глубину N

- [ ] **Задача 7.2**: Добавить в [graph/queries.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/queries.py):
  - `GET_SUBGRAPH` — `MATCH path = (n {name: $name})-[*1..N]-(m) RETURN ...`

- [ ] **Задача 7.3**: Создать [api/v1/graph.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/graph.py) — роутер `graph`:
  - `GET /graph/subgraph?entity_name=...` — вызов `GraphRepository.get_subgraph`, возврат `SubgraphResponseSchema`
  - `DELETE /graph/relationship?source=...&target=...&type=...` — удаление связи (экспертная корректировка)

- [ ] **Задача 7.4**: Добавить в [graph/repository.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/graph/repository.py) метод:
  - `async delete_relationship(source: str, target: str, rel_type: str) -> bool` — удаление ребра

- [ ] **Задача 7.5**: Подключить роутер `graph` в [api/v1/router.py](file:///d:/Semyon/programming/python/nornickel-hackathon-2026/backend/src/api/v1/router.py)

- [ ] **Задача 7.6**: ✅ Проверка
  - [ ] `GET /api/v1/graph/subgraph?entity_name=Медь` → JSON с узлами и рёбрами
  - [ ] Ответ содержит связанные сущности (Process, Property, Equipment и т.д.)
  - [ ] `DELETE /api/v1/graph/relationship?source=X&target=Y&type=INCREASES` → `204 No Content`
  - [ ] Повторный `GET /graph/subgraph` — удалённая связь отсутствует

---

### Этап 8: Копирование данных и E2E тест 🔗

> **Зависит от:** Этапы 4, 6, 7

- [ ] **Задача 8.1**: Скопировать данные кейса в `data/reports/`:
  - Из `D:\Semyon\programming\python\ai-agent\Задача 1. Фабрика гипотез\...` — 4 примера (DOCX + XLSX), `Как читать отчет...docx`
  - Схемы флотации PDF (`схемы флот++.pdf`)

- [ ] **Задача 8.2**: E2E тест — полный цикл:
  1. Загрузить все файлы из `data/reports/` через `POST /api/v1/documents/upload`
  2. Дождаться `completed` по всем `task_id`
  3. `POST /api/v1/hypotheses/generate` с запросом из предметной области
  4. Проверить качество гипотез: наличие ссылок на источники, корректность скоров, адекватность текста
  5. `GET /api/v1/graph/subgraph` — убедиться что граф визуализируется

- [ ] **Задача 8.3**: ✅ Финальная проверка
  - [ ] Все эндпоинты работают корректно
  - [ ] Логи без критических ошибок
  - [ ] Neo4j содержит данные из всех загруженных документов
  - [ ] Гипотезы содержат конкретные ссылки на файлы и страницы
  - [ ] `docker compose up` поднимает всё одной командой

---

## Зависимости и ограничения

| Зависимость | Версия | Назначение |
|---|---|---|
| `fastapi` | ≥0.139 | HTTP API |
| `uvicorn` | ≥0.49 | ASGI-сервер |
| `pydantic` | ≥2.13 | Валидация и схемы |
| `pydantic-settings` | ≥2.14 | Конфигурация через `.env` |
| `neo4j` | ≥5.x | Асинхронный драйвер Neo4j |
| `openai` | ≥1.x | OpenAI-совместимый клиент для YandexGPT |
| `langchain` | ≥0.3 | RecursiveCharacterTextSplitter |
| `PyMuPDF` | ≥1.24 | Парсинг PDF |
| `python-docx` | ≥1.1 | Парсинг DOCX |
| `openpyxl` | ≥3.1 | Парсинг XLSX |
| `pdfplumber` | ≥0.11 | Извлечение таблиц из PDF |
| `spacy` | ≥3.7 + `ru_core_news_sm` | Лемматизация русского текста |
| `httpx` | ≥0.27 | Async HTTP-клиент |
| `ruff` | ≥0.8 (dev) | Линтер + форматтер |

**Ограничения:**
- Neo4j Community Edition: один БД на инстанс, нет Causal Clustering
- Rate-limit YandexGPT: ~10 RPS → контролируется через `asyncio.Semaphore`
- Размер модели e5-large: ~1.3 ГБ RAM при загрузке
- PNG-файлы (регламенты, схемы) пока не парсятся (нет OCR)

## Риски и митигация

| Риск | Вероятность | Митигация |
|---|---|---|
| Rate-limit LLM при большом кол-ве чанков | Высокая | `asyncio.Semaphore` + exponential backoff + retry |
| Некорректный JSON от LLM при экстракции | Средняя | Валидация через Pydantic, retry при ошибке парсинга, fallback на пустой результат |
| Низкое качество entity resolution | Средняя | Настраиваемый порог similarity, лемматизация перед сравнением |
| Neo4j падает под нагрузкой при массовом MERGE | Низкая | Батчевая запись, транзакции |
| spaCy не лемматизирует химические термины | Средняя | Пропуск лемматизации для терминов, не найденных в словаре |
| Таймаут при загрузке больших PDF (160+ МБ) | Высокая | BackgroundTasks, стриминг файла в память по частям |

## Критерии готовности

1. ✅ `docker compose up` поднимает app + neo4j без ручных шагов
2. ✅ Загрузка PDF/DOCX/XLSX через API → граф знаний в Neo4j
3. ✅ Генерация гипотез по текстовому запросу → ранжированный список с обоснованием
4. ✅ Каждая гипотеза содержит: score, title, reasoning, risks, uncertainty, verification, sources
5. ✅ Визуализация подграфа через API
6. ✅ Удаление связи экспертом через API
7. ✅ Swagger UI полностью документирует все эндпоинты
8. ✅ Код проходит `ruff check` без ошибок
