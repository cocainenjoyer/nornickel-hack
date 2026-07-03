---
description: Комплексная проверка кода на уязвимости и проблемы безопасности
---

# Проверка безопасности кода

## Контекст

Workflow выполняет многоуровневую проверку безопасности Python/FastAPI кода: статический анализ, зависимости, секреты, конфигурация, SQL-инъекции, аутентификация.

## Step 1: Определение области проверки

Если пользователь указал конкретный сервис, папку или файл — проверяй только его.
Если не указано — спроси пользователя или проверяй весь проект.

Примеры:
- `/check-security для auth-service`
- `/check-security только папка api/`

## Step 2: Статический анализ безопасности (Bandit)

Bandit — анализатор Python-кода на типичные уязвимости.

// turbo
```bash
bandit -r src/ -ll -ii -f json -o bandit_report.json
```

**Что проверяет:**
- `B101` — использование assert в продакшене
- `B102` — exec() с пользовательским вводом
- `B103` — небезопасные chmod permissions
- `B104` — binding на 0.0.0.0
- `B105-B107` — hardcoded passwords
- `B108` — небезопасные временные файлы
- `B110` — try-except-pass (игнорирование ошибок)
- `B201` — flask debug=True
- `B301-B303` — pickle, md5, sha1
- `B304-B305` — небезопасные шифры
- `B306` — mktemp race condition
- `B307` — eval()
- `B308` — mark_safe в Django
- `B310-B313` — urllib без валидации
- `B320` — lxml XXE
- `B321` — FTP без TLS
- `B323` — unverified SSL context
- `B324` — hashlib без salt
- `B501` — requests verify=False
- `B502-B506` — SSL/TLS уязвимости
- `B507` — SSH без host key verification
- `B601-B607` — shell injection
- `B608` — SQL injection
- `B609` — wildcard injection
- `B610-B611` — Django SQL injection
- `B701-B703` — Jinja2 autoescape

Проанализируй отчёт и сгруппируй по severity (HIGH, MEDIUM, LOW).

## Step 3: Проверка зависимостей (pip-audit)

Проверка на известные CVE в зависимостях.

// turbo
```bash
pip-audit --format json --output pip_audit_report.json
```

Если найдены уязвимости:
- Покажи CVE ID, severity, affected package
- Предложи обновление до безопасной версии

## Step 4: Поиск секретов в коде

Проверь наличие захардкоженных секретов
```

**Исключения (false positives):**
- `.env.example` с placeholder значениями
- Документация с примерами
- Тестовые fixtures с фейковыми данными

## Step 5: Проверка конфигурации FastAPI

Проверь файлы конфигурации на небезопасные настройки:

### CORS
```python
# ❌ ОПАСНО: разрешает любой origin
allow_origins=["*"]

# ✅ БЕЗОПАСНО: явный список
allow_origins=settings.CORS_ORIGINS
```

### Debug Mode
```python
# ❌ ОПАСНО в продакшене
app = FastAPI(debug=True)

# ✅ БЕЗОПАСНО
app = FastAPI(debug=settings.DEBUG)
```

### Swagger в продакшене
```python
# ❌ Возможно опасно: открытая документация API
app = FastAPI(docs_url="/docs", redoc_url="/redoc")

# ✅ БЕЗОПАСНО: отключено или защищено
app = FastAPI(docs_url=None if settings.PRODUCTION else "/docs")
```

## Step 6: Проверка SQL-инъекций

Ищи небезопасные паттерны работы с БД:

```python
# ❌ ОПАСНО: конкатенация строк
query = f"SELECT * FROM users WHERE id = {user_id}"
session.execute(text(query))

# ❌ ОПАСНО: format string
query = "SELECT * FROM users WHERE name = '%s'" % name

# ✅ БЕЗОПАСНО: параметризованные запросы
query = select(User).where(User.id == user_id)
session.execute(text("SELECT * FROM users WHERE id = :id"), {"id": user_id})
```

**Поиск:**
```bash
grep -rn "execute.*f\"" src/
grep -rn "execute.*%s" src/
grep -rn "text(f\"" src/
```

## Step 7: Проверка аутентификации и авторизации

### JWT конфигурация
- [ ] Используется HS256 или RS256 (не none)
- [ ] SECRET_KEY достаточно длинный (>32 символа)
- [ ] Access token имеет короткий TTL (<30 мин)
- [ ] Refresh token хранится в HttpOnly cookie
- [ ] Проверяется exp, iat, iss claims

### Пароли
- [ ] Используется bcrypt/argon2 (не md5/sha1)
- [ ] Есть rate limiting на login
- [ ] Пароли не логируются

### Сессии
- [ ] Secure и HttpOnly флаги на cookies
- [ ] SameSite=Lax или Strict
- [ ] CSRF protection

## Step 8: Проверка валидации входных данных

### Pydantic модели
- [ ] Все входные данные проходят через Pydantic
- [ ] Используются ограничения: `Field(max_length=..., ge=0)`
- [ ] Email валидируется через `EmailStr`
- [ ] URL валидируется через `HttpUrl`

### Path parameters
```python
# ❌ ОПАСНО: нет валидации
@router.get("/users/{user_id}")
async def get_user(user_id: str):
    ...

# ✅ БЕЗОПАСНО: строгая типизация
@router.get("/users/{user_id}")
async def get_user(user_id: int = Path(..., gt=0)):
    ...
```

## Step 9: Проверка логирования

- [ ] Пароли не логируются
- [ ] Токены не логируются полностью
- [ ] PII данные маскируются
- [ ] Нет stack traces в production responses

```python
# ❌ ОПАСНО
logger.info(f"User login: {username}, password: {password}")

# ✅ БЕЗОПАСНО
logger.info(f"User login attempt: {username}")
```

## Step 10: Формирование отчёта

Сформируй отчёт по категориям:

```markdown
## 🔒 Отчёт о безопасности: [область]

### 🔴 Критические (требуют немедленного исправления)
| Проблема | Файл | Строка | Описание |
|----------|------|--------|----------|

### 🟠 Высокий риск
| Проблема | Файл | Строка | Описание |
|----------|------|--------|----------|

### 🟡 Средний риск
| Проблема | Файл | Строка | Описание |
|----------|------|--------|----------|

### 🟢 Низкий риск / Информационные
| Проблема | Файл | Строка | Описание |
|----------|------|--------|----------|

### ✅ Пройденные проверки
- [что в порядке]

### 📋 Рекомендации
1. [приоритетные действия]
```

## Step 11: Предложение исправлений

Спроси пользователя: «Исправить найденные проблемы?»

Если да — предложи конкретные изменения с diff.

## Результат

- Отчёт о безопасности с категоризацией по severity
- Список уязвимых зависимостей с CVE
- Найденные секреты в коде
- Небезопасные конфигурации
- Рекомендации по исправлению