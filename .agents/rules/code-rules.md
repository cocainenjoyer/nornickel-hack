---
trigger: always_on
---

# FastAPI Backend Code Standards

## 1. FastAPI Эндпоинты (контроллеры)

### Logic Separation
В эндпоинтах (`@router.get`) не пишем бизнес-логику. Эндпоинт должен только
- Принять данные
- Валидировать
- Передать в Service
- Вернуть ответ

### Dependency Injection
Используем `Depends` для всего (сессии БД, сервисы, пагинация, фильтры, сортировки). Не создаём экземпляры классов внутри эндпоинтов вручную.

Правила
- Зависимости пишем в `dependencies.py`
- Функции-провайдеры называем с `get_` (напр. `get_db`)
- Используем `Annotated` для создания алиасов (с суффиксом `Dep`) типов. Это убирает дублирование `Depends(...)` в каждом эндпоинте

#### Пример 1 Базовая зависимость (SessionDep)

В файле `dependencies.py`
```python
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.database import async_session_maker

async def get_db()
    Открывает сессию, отдает её и закрывает после запроса.
    async with async_session_maker() as session
        yield session 

# Глобальный Type Alias. В эндпоинтах импортируем только его.
SessionDep = Annotated[AsyncSession, Depends(get_db)]
```

#### Пример 2 Внедрение сервисов (Service)

Не создавайте экземпляры сервисов внутри роутов вручную. FastAPI должен собирать их сам.
```python
from typing import Annotated
from fastapi import Depends
from src.dependencies import SessionDep
from src.products.service import ProductService

async def get_product_service(session SessionDep) - ProductService
    Фабрика для создания сервиса продуктов.
    return ProductService(session)

# Алиас для использования в контроллерах
ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]
```

#### Пример использования в эндпоинте
```python
from fastapi import APIRouter, status
from src.products.schemas import ProductCreateSchema, ProductResponseSchema
from src.products.dependencies import ProductServiceDep  # --- Наш Type Alias

router = APIRouter()

@router.post(
    products, 
    status_code=status.HTTP_201_CREATED
)
async def create_product(
    product ProductCreateSchema,
    service ProductServiceDep,  # --- Приходит УЖЕ с сессией внутри
) - ProductResponseSchema
    
    Создание продукта. 
    Вся бизнес-логика и работа с БД инкапсулирована внутри 'service'.
    
    return await service.create(product)
```

### Status Codes

Импортируем инструменты из `fastapi`. Запрещено использовать магические числа (200, 404) и возвращать словари с ошибками вручную.

Правила
- Всегда явно указываем `status_code` в декораторе, используя константы `status` из `from fastapi import HTTPException, status`
- `POST` → `status.HTTP_201_CREATED`
- `DELETE` → `status.HTTP_204_NO_CONTENT` (и `return None` в функции)
- `GET``PUT` → `status.HTTP_200_OK` (по умолчанию, поэтому писать не нужно)

---

## 2. Pydantic Схемы и Валидация

### Naming
Четкое разделение моделей на вход и выход + суффикс `Schema`
- `UserCreateSchema`
- `UserUpdateSchema`
- `UserResponseSchema`

### ORM Mode
В выходных схемах всегда используем `model_config = ConfigDict(from_attributes=True)` (бывший `orm_mode`), чтобы Pydantic мог съесть объекты SQLAlchemy.

### Field Meta
Кратко заполняем `Field(..., description=..., example=...)`. Это автоматически генерирует качественную документацию в Swagger (OpenAPI).

### No Business Logic
Валидаторы (`@field_validator`) используем только для проверки формата данных.

---

## 3. SQLAlchemy (2.0 Style) Работа с БД

### Naming
Использовать суффикс `Model`, например `class ProductModel(Base)`. Если нужно писать запрос, то пишем его в переменную с именем `query`.

### Syntax
Используем только стиль 2.0 (`select()`, `insert()`, `update()`, `delete()`). Избегаем устаревших методов.

---

## 4. Репозитории

Если в проекте используется слой репозиториев

### Naming (Classes)
Классы имеют суффикс `Repository`.

Пример `class ProductRepository ...`

### Naming (Methods)
Стандартные имена методов для CRUD операций
- `get_by_id()`
- `get_all()`  `get_list(filters)`
- `create()`
- `update()`
- `delete()`

---

## 5. Сервисы (Business Logic Layer)

Важно Коммиты транзакций нужно делать в Service!

### Naming (Classes)
Классы бизнес-логики имеют суффикс `Service`.

Пример `class ProductService ...`

### Naming (Methods)
Используем глаголы, отражающие бизнес-действие или CRUD (аналогично репозиториям).

---

## 6. Конфигурация приложения (src/main.py)

### Location
Инициализация `FastAPI()` и подключение Middleware происходит только в `src/main.py`.

### CORS
Настраивается через `CORSMiddleware`.

### No Hardcode
Списки разрешенных доменов (`allow_origins`) запрещено прописывать вручную (строками). Они должны импортироваться из `settings`.

Плохо
```python
allow_origins=[httplocalhost3000]
```

Хорошо
```python
allow_origins=settings.CORS_ORIGINS
```

---

## 7. Общие стандарты кода

### Паттерны
Следовать паттернам SOLID, DRY, EAFP, Fail Fast, Guard Clauses, Flat is better than nested

### Type Hinting
Строгая типизация обязательна. Возвращаемые типы функций должны быть прописаны (`- UserResponse`).

### Коллекции
Используем встроенные типы (`list`, `dict`, `set`, `tuple`) вместо устаревших из `typing` (`List`, `Dict`...).

### Асинхронность
Для независимых запросов используй `asyncio.TaskGroup` вместо последовательных `await`. 
Так как `AsyncSession` технически не поддерживает конкурентность (вызовет ошибку), при параллельных БД-запросах каждая задача в `TaskGroup` должна создавать свою сессию и свой инстанс репозитория.

### Приватные функции
Если метод или функция используется только внутри класса, начинаем с нижнего подчеркивания `_check_permissions()`

### Settings
Конфигурация через `pydantic-settings`. Никаких `os.getenv` в глубине кода.

### Docstrings
Публичные модули, классы и сложные методы должны иметь короткие Docstring на русском языке.

### Imports
Импорты для Alembic, которые нужны, но напрямую не используются, нужно писать с `# noqa F401` (например в файле `env.py` для alembic).

### Linter
Единый конфиг `ruff`. Хуки `pre-commit` обязательны.