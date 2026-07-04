import time
import asyncio
from functools import wraps
from typing import Callable, Any, TypeVar, Coroutine
from src.logger import setup_logger

logger = setup_logger(__name__)

T = TypeVar('T')

def profile_async_time(func: Callable[..., Coroutine[Any, Any, T]]) -> Callable[..., Coroutine[Any, Any, T]]:
    """Асинхронный декоратор для замера времени выполнения функции."""
    @wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> T:
        start_time = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            elapsed_time = time.perf_counter() - start_time
            func_name = f"{func.__module__}.{func.__qualname__}"
            logger.info(f"[PROFILER] {func_name} took {elapsed_time:.4f} seconds")
    return wrapper
