"""
Псевдоним для settings.py (структура репо ссылается на config.py).
Единственный источник правды — src/settings.py.
"""

from src.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
