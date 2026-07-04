import json
import logging
import asyncio
from openai import AsyncOpenAI
from openai import RateLimitError, InternalServerError
from src.utils.profiler import profile_async_time

logger = logging.getLogger(__name__)

class LLMClient:
    """Клиент для взаимодействия с LLM API."""

    def __init__(self, api_key: str, base_url: str, model_name: str):
        self.model_name = model_name
        
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    @profile_async_time
    async def _generate_with_retry(self, messages: list[dict], response_format: dict | None = None) -> str:
        max_retries = 3
        base_delay = 1.0

        for attempt in range(max_retries):
            try:
                kwargs = {
                    "model": self.model_name,
                    "messages": messages,
                }
                if response_format:
                    kwargs["response_format"] = response_format
                
                response = await self.client.chat.completions.create(**kwargs)
                return response.choices[0].message.content or ""
                
            except (RateLimitError, InternalServerError) as e:
                if attempt == max_retries - 1:
                    logger.error(f"Failed after {max_retries} attempts: {e}")
                    raise
                
                delay = base_delay * (2 ** attempt)
                logger.warning(f"Error calling LLM: {e}. Retrying in {delay}s...")
                await asyncio.sleep(delay)

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Обычная генерация текста."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        return await self._generate_with_retry(messages)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Генерация JSON."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        response_text = await self._generate_with_retry(messages, response_format={"type": "json_object"})
        
        response_text = response_text.strip()
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        elif response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        try:
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {response_text}")
            raise ValueError("Invalid JSON response from LLM") from e
