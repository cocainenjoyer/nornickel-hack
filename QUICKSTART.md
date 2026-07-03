# 🚀 QUICKSTART — запуск «Фабрики гипотез» с нуля

Инструкция для Windows (PowerShell). Команды выполнять по порядку.

---

## 0. Требования

| Что | Версия | Проверка |
|---|---|---|
| Python | 3.12+ | `python --version` |
| Docker Desktop | любой свежий | `docker --version` (Docker Desktop должен быть **запущен**) |
| Git | любой | `git --version` |

> Node.js **НЕ нужен** — фронтенд статический, его отдаёт сам backend.

```powershell
cd C:\Users\Дмитрий\Desktop\nornickel-hackathon-2026
```

---

## 1. База данных (Neo4j)

```powershell
cd backend
docker compose up -d
```

Проверить, что поднялась:
```powershell
docker ps                 # в списке должен быть nornickel_neo4j (Up/healthy)
docker exec nornickel_neo4j cypher-shell -u neo4j -p password "RETURN 1;"
```
Ожидаемо: таблица с `1`. Если ошибка соединения — подождать 20–30 сек (Neo4j стартует) и повторить.

Neo4j Browser: открыть **http://localhost:7474**
- Connect URL: `bolt://localhost:7687`
- Логин: `neo4j` · Пароль: `password`

---

## 2. Backend

```powershell
cd C:\Users\Дмитрий\Desktop\nornickel-hackathon-2026\backend

# venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
# если PowerShell блокирует активацию:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
# или без активации везде вместо "python" писать ".\.venv\Scripts\python.exe"

# зависимости
pip install -r requirements.txt

# (опционально, лучшее качество лемматизации; иначе работает fallback)
python -m spacy download ru_core_news_lg
```

`.env` уже создан в `backend\.env` (Neo4j + Yandex/Qwen, `USE_MOCK_NEO4J=false`). Проверить ключевое:
```powershell
type .env | findstr /R "USE_MOCK_NEO4J LLM_MODEL_NAME"
# USE_MOCK_NEO4J=false   ← пишем в реальный Neo4j
```

Запуск:
```powershell
python -m uvicorn src.main:app --port 8000
```
В логе при старте должно быть: `mock_neo4j=False`.

Проверка API (в другом окне PowerShell или в браузере):
```powershell
curl http://localhost:8000/health                 # {"status":"ok"}
curl http://localhost:8000/api/v1/graph/stats      # {"entities":0,...}
```
Swagger: **http://localhost:8000/docs**

---

## 3. Frontend

Отдельно запускать НЕ нужно. Открыть в браузере:

**http://localhost:8000/app/**

Должна открыться страница «ФАБРИКА ГИПОТЕЗ» с блоками: Загрузка · Гипотезы · Граф.

---

## 4. End-to-end сценарий

1. Открыть **http://localhost:8000/app/**.
2. Блок **«Загрузка документов»** → выбрать **PDF/DOCX с текстовым слоем** (НЕ скан!).
   Проверенный рабочий файл из задачи:
   `Downloads\Задача 1. Фабрика гипотез\...\Дополнительные материалы\geokniga-flotacionnye-metody-obogashcheniya_0.pdf`
3. Нажать **«Загрузить и проиндексировать»**. Внизу пойдёт статус:
   `[processing] обработано 0/1` → `[completed] … узлов: N, связей: M` (N, M > 0).
   Плашка со статистикой сверху обновится (Узлы / Связи / Документы / Чанки).
4. Проверить узлы в **Neo4j Browser** (http://localhost:7474), выполнить:
   ```cypher
   MATCH (e:Entity) RETURN e.name, labels(e) LIMIT 25;
   MATCH (a:Entity)-[r]->(b:Entity) RETURN a.name, type(r), b.name LIMIT 25;
   ```
5. Блок **«Запрос гипотез»** → ввести запрос, напр.:
   `как повысить извлечение золота при флотации`
   → нажать **«Сгенерировать гипотезы»** (Qwen думает 20–60 сек).
6. Результат: справа — карточки гипотез (score, обоснование, риски, источники) + слева/справа граф. Клик по заголовку гипотезы или узлу — перерисовывает подграф.

---

## 5. Проверка проблем

### ❌ nodes = 0 после загрузки
1. Смотреть плашку статуса — если там `⚠️ Из файла не извлечён текст (скан-PDF)` → PDF без текстового слоя. Взять **текстовый** PDF/DOCX. (Скан можно распознать: `PDF_OCR_FALLBACK=true` в `.env` + установить Tesseract.)
2. В логе uvicorn искать `extract: узлы N→M` и `WARNING`. Если `N=0` — LLM ничего не вернул.
3. Проверить LLM вручную:
   ```powershell
   python -c "import os; os.environ['PYTHONPATH']='.'; from src.clients.llm_client import llm_complete; print(llm_complete('ответь одним словом','символ титана?'))"
   ```
   Ошибка `folder ID does not match` → в `LLM_MODEL_NAME`/`EMBEDDING_MODEL_NAME` фолдер должен быть `b1ggusvist6c2sia1dno`.
4. Проверить, что НЕ mock: в логе старта `mock_neo4j=False`.

### ❌ Гипотезы не генерируются / «висит»
1. Сначала загрузить документ — на пустом графе гипотез не будет (вернётся `count: 0`).
2. Qwen медленный: подождать до 60 сек (синтез идёт по каждой гипотезе).
3. В логе — ошибки `LLMError`/`YandexAPIError`. Проверить `LLM_API_KEY`, `LLM_BASE_URL`, доступ в интернет.
4. Быстрый тест без ожидания:
   ```powershell
   curl -X POST http://localhost:8000/api/v1/hypotheses/generate -H "Content-Type: application/json" -d "{\"query\":\"золото флотация\"}"
   ```

### ❌ Фронт не грузится (http://localhost:8000/app/)
1. Backend запущен? `curl http://localhost:8000/health`.
2. Порт занят — сменить: `--port 8001` и открыть `http://localhost:8001/app/`.
3. Открывать именно `/app/` (со слэшем), не `/`.
4. F12 → Console/Network: если запросы к API красные — проверить, что фронт и API на одном порту.

### ❌ Neo4j пустой (в Browser нет узлов)
1. `USE_MOCK_NEO4J=false` в `.env`? При `true` данные пишутся в память, а не в БД. В логе старта: `mock_neo4j=`.
2. Контейнер жив? `docker ps` → `nornickel_neo4j` в статусе Up.
3. Тот ли адрес в Browser: `bolt://localhost:7687`, БД `neo4j`.
4. Данные точно пишутся:
   ```powershell
   docker exec nornickel_neo4j cypher-shell -u neo4j -p password "MATCH (n) RETURN count(n);"
   ```
5. После перезапуска backend mock-граф обнуляется (это норма только для mock-режима).

---

## Остановка

```powershell
# backend: Ctrl+C в окне uvicorn
docker compose down            # остановить Neo4j (данные сохранятся в volume)
docker compose down -v         # + удалить данные графа
```
