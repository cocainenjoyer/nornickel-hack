"""
Общая настройка тестов.
Форсируем офлайн-режим: детерминированный эмбеддер (без загрузки 2 ГБ модели)
и mock-граф. Делать это надо ДО импорта модулей приложения.
"""

import os
import sys

os.environ.setdefault("EMBEDDING_USE_FALLBACK", "true")
os.environ.setdefault("USE_MOCK_NEO4J", "true")
os.environ.setdefault("LLM_API_KEY", "test-no-key")

# backend/ в sys.path, чтобы работали импорты src.*
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
