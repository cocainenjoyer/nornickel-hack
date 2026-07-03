# ⚙️ Фабрика гипотез — Nornickel Hackathon 2026

Система превращает корпус научно-технических документов (PDF/DOCX/XLSX) в **граф знаний**
и по запросу с целевым KPI генерирует **ранжированные гипотезы** со ссылками на источники,
оценкой неопределённости и планом верификации.

Ключевая идея: граф связывает факты из **разных** документов и вскрывает конфликты,
которые обычный RAG не видит (например: *молибден повышает прочность, но снижает жаропрочность*).

---

## Архитектура (5 модулей)

| Модуль | Что делает | Код |
|---|---|---|
| **M1 · Ingestion** | Парсинг PDF/DOCX/XLSX → чанки, эмбеддинги Yandex `text-embeddings-v2` | `src/parsing/` |
| **M2 · Extraction** | YandexGPT извлекает узлы/связи, лемматизация, entity resolution | `src/nlp/`, `src/prompts/extraction.py` |
| **M3 · Storage** | Neo4j: онтология, векторный + лексический поиск, обход | `src/graph/` |
| **M4 · Inference** | Запрос → точки входа → пути → скоринг → LLM-синтез | `src/services/inference_service.py`, `scoring_service.py` |
| **M5 · API** | FastAPI: upload, generate, subgraph | `src/api/`, `src/main.py` |

Схема графа: `Document → Chunk → Entity` со смысловыми связями
`INCREASES / DECREASES / CONTAINS / AFFECTS` и служебными `EXTRACTED_FROM`, `FROM_DOCUMENT`.

---

## Быстрый старт (демо за 1 минуту, без Neo4j и без LLM-ключа)

```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# офлайн-демо: mock-граф + детерминированный эмбеддер + предзагруженный демо-граф
USE_MOCK_NEO4J=true EMBEDDING_USE_FALLBACK=true SEED_DEMO_ON_STARTUP=true \
  uvicorn src.main:app --port 8000
```

Откройте **http://localhost:8000/app/** — интерфейс с загрузкой документов,
генерацией гипотез и визуализацией графа. Swagger: **http://localhost:8000/docs**.

> На Windows PowerShell переменные задаются так:
> `$env:SEED_DEMO_ON_STARTUP="true"; $env:USE_MOCK_NEO4J="true"; uvicorn src.main:app`

---

## Полноценный запуск (реальный Neo4j + Yandex AI Studio)

LLM и эмбеддинги работают через **Yandex AI Studio**. Поддерживаются:
`yandexgpt-5-pro` **и Qwen** (`qwen3-235b-a22b-fp8`), как через нативный
Foundation Models API, так и через **OpenAI-совместимый** эндпоинт
(`…/v1/chat/completions`). Эмбеддинги — `text-embeddings-v2` (размерность 256).

1. Поднять Neo4j:
   ```bash
   cd backend && docker compose up -d
   ```
2. Скопировать `.env.example` → `.env`. Пример под Qwen (OpenAI-совместимый эндпоинт):
   ```env
   LLM_API_KEY=AQVN...
   LLM_MODEL_NAME=gpt://<folder>/qwen3-235b-a22b-fp8/latest
   LLM_BASE_URL=https://llm.api.cloud.yandex.net/v1
   EMBEDDING_MODEL_NAME=emb://<folder>/text-embeddings-v2-query/latest
   USE_MOCK_NEO4J=false          # ← писать в реальный Neo4j (иначе данные уходят в mock!)
   EMBEDDING_USE_FALLBACK=false  # ← реальные эмбеддинги Yandex
   ```
3. Установить русскую модель spaCy (для лемматизации):
   ```bash
   python -m spacy download ru_core_news_lg   # опционально; иначе fallback pymorphy3
   ```
4. Запустить: `uvicorn src.main:app --port 8000`.

> **⚠️ Частые причины «документ обработан, но nodes: 0»:**
> 1. **Скан-PDF без текстового слоя.** PyMuPDF не извлекает текст → 0 чанков →
>    0 узлов. Теперь это видно: в статусе загрузки и логах появляется предупреждение
>    «Из файла не извлечён текст (0 чанков)…». Лечение: включить `PDF_OCR_FALLBACK=true`
>    (нужен установленный Tesseract) или загрузить PDF/DOCX с текстовым слоем.
> 2. `USE_MOCK_NEO4J` не выставлен в `false` → данные пишутся в in-memory mock,
>    а не в Neo4j (в Neo4j Browser пусто). При старте это видно в логе (WARNING).
> 3. `FOLDER_ID` в URI модели должен совпадать с фолдером сервисного аккаунта
>    ключа, иначе `HTTP 400 "folder ID does not match"`. Для выданного ключа —
>    `b1ggusvist6c2sia1dno` (в ТЗ был указан неверный `b1glgs43oetkbqr71qud`).
>
> Диагностика по этапам: включите `--log-level debug` — extractor печатает
> RAW-ответ LLM и счётчики «узлы до→после фильтрации», indexing_service —
> причину пустого результата.

---

## API (v1)

| Метод | Эндпоинт | Назначение |
|---|---|---|
| `POST` | `/api/v1/documents/upload` | Загрузка PDF/DOCX/XLSX, индексация в фоне → `task_id` |
| `GET` | `/api/v1/documents/status/{task_id}` | Статус и статистика индексации |
| `POST` | `/api/v1/hypotheses/generate` | `{query, weights, similarity_threshold}` → список гипотез |
| `GET` | `/api/v1/graph/subgraph?entity_name=` | Подграф для визуализации |
| `DELETE` | `/api/v1/graph/relationship?source=&target=&type=` | Удаление связи (экспертная корректировка) |
| `GET` | `/api/v1/graph/stats` | Счётчики графа |

Пример:
```bash
curl -X POST http://localhost:8000/api/v1/hypotheses/generate \
  -H "Content-Type: application/json" \
  -d '{"query":"повысить прочность стали, сохранив жаропрочность"}'
```

---

## Тесты

```bash
cd backend
python -m pytest -q          # 50 тестов, полностью офлайн (mock-граф, fallback-эмбеддер, mock-LLM)
```

---

## Конфигурация (`.env`)

| Переменная | По умолч. | Описание |
|---|---|---|
| `USE_MOCK_NEO4J` | `true` | `true` — in-memory граф; `false` — реальный Neo4j |
| `EMBEDDING_USE_FALLBACK` | `false` | `true` — детерминированный эмбеддер без вызовов API |
| `SEED_DEMO_ON_STARTUP` | `false` | `true` — наполнить демо-графом при старте (mock) |
| `YANDEX_API_KEY / YANDEX_FOLDER_ID` | *(в settings)* | Ключ и фолдер Yandex AI Studio |
| `YANDEX_LLM_MODEL` | `yandexgpt-5-pro/latest` | Модель генерации |
| `YANDEX_EMB_QUERY_MODEL / _DOC_MODEL` | `text-embeddings-v2-*` | Модели эмбеддингов (dim 256) |
| `SCORE_W1/W2/W3` | `.40/.35/.25` | Веса скоринга (confidence / novelty / risk) |

Если Yandex API недоступен, извлечение сущностей запроса и синтез изящно
переключаются на эвристики (для индексации документов LLM обязателен).
