FROM python:3.12-slim

WORKDIR /app

# Install uv for fast dependency resolution and installation
RUN pip install uv

# Copy dependencies manifest
COPY pyproject.toml uv.lock ./

# Install dependencies using uv
RUN uv sync --frozen --no-dev

# Загрузка языковой модели для лемматизации русского языка
RUN uv run python -m spacy download ru_core_news_sm

# Copy the rest of the application
COPY . .

CMD ["uv", "run", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
