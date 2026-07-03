```
nornickel-hackathon-2026/
├── docs/                               # Документация (не код)
│   ├── task.md                         # Условие задачи хакатона
│   └── specification.md                # Спецификация-тз которую надо написать
│
├── data/                               # Входные данные 
│   └── reports/                        # PDF/DOCX отчеты 
│
├── frontend/                           # Веб-интерфейс визуализации графа
│
└── backend/                            # Серверная часть проекта
    ├── .env                            # API ключи, пароли
    ├── .env.example                    # Шаблон переменных окружения
    ├── .gitignore
    ├── .pre-commit-config.yaml         # Хуки для ruff
    ├── pyproject.toml                  # Метаданные и настройки линтеров
    ├── requirements.txt                # Пакеты: fastapi, neo4j, langchain...
    ├── Dockerfile
    ├── .dockerignore
    ├── docker-compose.yml              # Поднятие app + neo4j
    │
    └── src/                            # Бэкенд (FastAPI)
        ├── __init__.py
        ├── main.py                     # Создание app, роутеры, lifespan
        ├── config.py                   # Pydantic Settings (чтение .env, константы)
        ├── exceptions.py               # Кастомные ошибки
        ├── logger.py                   # Настройка structlog / logging
        │
        ├── api/                        # HTTP-слой (роутеры)
        │   ├── __init__.py
        │   ├── dependencies.py         # DI: get_neo4j_session, get_llm, get_embedder
        │   └── v1/
        │       ├── __init__.py
        │       ├── router.py           # Агрегирующий роутер v1
        │       ├── documents.py        # POST /documents/upload (загрузка и индексация)
        │       ├── hypotheses.py       # POST /hypotheses/generate (LLM ранжирование)
        │       └── graph.py            # GET /graph/subgraph (подграф для визуализации)
        │
        ├── schemas/                    # Pydantic модели (контракты API)
        │   ├── __init__.py
        │   ├── document.py
        │   ├── hypothesis.py
        │   ├── graph.py
        │   └── extraction.py
        │
        ├── services/                   # Оркестрация бизнес-логики
        │   ├── __init__.py
        │   ├── indexing_service.py     # Пайплайн: парсинг → чанкинг → экстракция → запись
        │   ├── inference_service.py    # Пайплайн: KPI → поиск точек → обход → LLM синтез
        │   └── scoring_service.py      # Скоринг: confidence * novelty - risk
        │
        ├── graph/                      # Слой работы с БД (Neo4j)
        │   ├── __init__.py
        │   ├── connection.py           # Драйвер Neo4j, управление сессиями
        │   ├── repository.py           # CRUD Cypher: merge_entity, merge_relationship
        │   ├── queries.py              # Cypher-запросы как строковые константы
        │   ├── traversal.py            # Обход путей длиной 2 от точек входа
        │   └── vector_search.py        # Векторный (embedding) и гибридный поиск (BM25)
        │
        ├── ingestion/                  # Контур индексации
        │   ├── __init__.py
        │   ├── parser.py               # Извлечение текста 
        │   ├── chunker.py              # Разбиение на абзацы 
        │   ├── extractor.py            # LLM-извлечение {nodes, relationships} из текста
        │   └── entity_resolution.py    # Дедупликация: cosine similarity + MERGE узлов
        │
        ├── clients/                    # API клиенты
        │   ├── __init__.py
        │   └── llm_client.py           # Интерфейс к LLM (YandexGPT / GigaChat / Qwen)
        │
        ├── nlp/                        # Локальные модели и утилиты
        │   ├── __init__.py
        │   ├── embeddings.py           # Векторизация e5-large через sentence-transformers
        │   └── lemmatizer.py           # Лемматизация spaCy для нормализации сущностей
        │
        └── prompts/                    # Управление промптами
            ├── __init__.py
            ├── extraction.py           # Промпт: «Извлеки сущности и связи в JSON...»
            └── synthesis.py            # Промпт: «На основе фактов из графа составь ответ...»
```
