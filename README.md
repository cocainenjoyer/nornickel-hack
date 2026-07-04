# Фабрика гипотез (GraphRAG)

> Интеллектуальная система для извлечения знаний из научных документов и автоматической генерации проверяемых гипотез с использованием подходов GraphRAG, Knowledge Graphs и LLM.

## Оглавление

- [Tech Stack](#tech-stack)
- [Описание](#описание)
- [Возможности](#возможности)
- [Архитектура](#архитектура)
- [Структура проекта](#структура-проекта)
- [Конфигурация](#конфигурация)
- [Установка и запуск](#установка-и-запуск)

## Tech Stack

**Backend:**
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.139-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1.3-121212?style=for-the-badge&logo=langchain&logoColor=white)

**Frontend:**
![React](https://img.shields.io/badge/React-19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=for-the-badge&logo=typescript&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)

**Database & DevOps:**
![Neo4j](https://img.shields.io/badge/Neo4j-018BFF?style=for-the-badge&logo=neo4j&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

## Описание

Интеллектуальный инструмент для генерации и приоритизации гипотез на базе неструктурированных исторических и научных данных. 

Проект решает проблему отсутствия системного механизма формирования гипотез в НИИ и промышленных лабораториях. Система загружает документы, извлекает из них факты в виде графа знаний (онтологии), а затем на базе целевого запроса использует гибридный поиск (GraphRAG) для генерации обоснованных гипотез, их скоринга и оценки рисков с помощью LLM (Yandex AI Studio).

### Как это работает: Загрузка документов (Пайплайн индексации)

```mermaid
sequenceDiagram
    participant U as User
    participant A as API (FastAPI)
    participant P as Парсер
    participant L as LLM / Embeddings
    participant N as Neo4j
    
    U->>A: POST /upload (PDF, DOCX, XLSX)
    A->>U: HTTP 202 (task_id)
    A->>P: Асинхронный запуск парсинга
    P->>P: Извлечение текста и чанкинг
    P->>L: Запросы батчами на экстракцию фактов
    L-->>P: JSON узлов и связей (сущности, процессы)
    P->>L: Векторизация новых сущностей
    L-->>P: Эмбеддинги
    P->>N: Entity Resolution (проверка на синонимы)
    P->>N: Запись графа знаний (MERGE)
```

### Как это работает: Генерация гипотез (Пайплайн инференса)

```mermaid
sequenceDiagram
    participant U as User
    participant A as API (FastAPI)
    participant L as LLM / Embeddings
    participant N as Neo4j
    
    U->>A: POST /generate (Запрос KPI)
    A->>U: HTTP 202 (task_id)
    A->>L: Извлечение целевых сущностей
    L-->>A: Список сущностей
    A->>L: Векторизация
    A->>N: Гибридный поиск (Vector + BM25)
    N-->>A: Точки входа (Nodes)
    A->>N: Обход графа (поиск путей)
    N-->>A: Подграфы с весами (Confidence)
    A->>A: Скоринг и ранжирование путей (Risk, Novelty)
    A->>L: LLM-Синтез текстовой гипотезы по топ-5 подграфам
    L-->>A: Развернутые гипотезы (Риски, Верификация)
```

## Возможности

- **Парсинг документов (PDF, DOCX, XLSX)** — поддержка текстовых отчетов и таблиц с параметрами экспериментов.
- **Экстракция знаний в граф с помощью LLM** — автоматическое построение онтологии связей (Материал, Свойство, Процесс и др.).
- **Хранение и гибридный поиск** — совмещение полнотекстового поиска (BM25) и векторного поиска по эмбеддингам в Neo4j.
- **Скоринг, ранжирование и LLM-синтез гипотез** — двухступенчатая фильтрация путей графа и автоматическое составление плана эксперимента.
- **Асинхронное API на FastAPI** — фоновая обработка тяжелых задач загрузки и генерации без блокировки клиента.

## Архитектура

```mermaid
graph TD
    subgraph Frontend
        A[React App / Vite]
        G[Graph Visualization]
    end
    
    subgraph Backend
        B[FastAPI Gateway]
        C[Data Ingestion Worker]
        D[Inference & Scoring Worker]
    end
    
    subgraph AI Models
        E[YandexGPT LLM]
        F[Text Search Embeddings]
    end
    
    subgraph Database
        N[(Neo4j Graph Database)]
    end
    
    A --> B
    G --> B
    B --> C
    B --> D
    
    C <--> E
    C <--> F
    C --> N
    
    D <--> E
    D <--> F
    D <--> N
```

## Структура проекта

```
nornickel-hackathon-2026/
├── backend/
│   ├── src/
│   │   ├── api/         # Эндпоинты (роутеры) FastAPI
│   │   ├── clients/     # HTTP-клиенты для внешних API
│   │   ├── graph/       # Взаимодействие с Neo4j (Cypher запросы)
│   │   ├── ingestion/   # Пайплайн обработки документов
│   │   ├── nlp/         # Обработка текста (эмбеддинги, лемматизация)
│   │   ├── prompts/     # Системные промпты для LLM
│   │   ├── schemas/     # Pydantic-схемы (валидация данных)
│   │   ├── services/    # Бизнес-логика (индексация, инференс)
│   │   └── utils/       # Вспомогательные утилиты
│   ├── tests/           # Тесты
│   ├── scripts/         # Скрипты для разработки
│   ├── docker-compose.yml
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── uv.lock
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── docs/
├── data/
└── README.md
```

## Конфигурация

Для конфигурации проекта используется файл `.env`. Необходимо создать его на основе `.env.example` в директории `backend/` и заполнить требуемые значения:

| Переменная | Описание | Где получить |
|------------|----------|--------------|
| `NEO4J_URI` | Строка подключения к Neo4j | Обычно `bolt://localhost:7687` |
| `NEO4J_USERNAME` | Пользователь БД | `neo4j` |
| `NEO4J_PASSWORD` | Пароль БД | Из `docker-compose.yml` |
| `YANDEX_API_KEY` | Ключ доступа к моделям Яндекса | Yandex Cloud Console |
| `YANDEX_FOLDER_ID` | Каталог в Yandex Cloud | Yandex Cloud Console |

## Установка и запуск

Перед запуском убедитесь, что в системе установлены: **Docker**, **Docker Compose**, **Node.js** и **npm** (для запуска фронтенда).

### Запуск базы данных и бекенда (Docker)

```bash
cd backend
docker-compose up -d --build
```
API будет доступно по адресу: http://localhost:8000/docs

> [!NOTE]
> **Локальные эмбеддинги:** По умолчанию проект настроен на использование внешнего API (Yandex, OpenAI-совместимые API и др.) (`USE_LOCAL_EMBEDDINGS=False`). Если вы измените настройки в `.env` и включите локальную модель (`USE_LOCAL_EMBEDDINGS=True`, модель `intfloat/multilingual-e5-base`), то при первом запуске бекенда потребуется некоторое время на скачивание её весов через библиотеку `sentence-transformers`. После успешной загрузки веса будут закэшированы в volume `hf_cache`.

### Запуск фронтенда (Локально для разработки)

```bash
cd frontend
npm install
npm run dev
```
Фронтенд будет доступен по адресу, указанному в консоли (обычно http://localhost:5173).
