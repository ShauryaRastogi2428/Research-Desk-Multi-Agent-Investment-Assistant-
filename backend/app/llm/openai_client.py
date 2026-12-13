import asyncio
import json
import logging
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMClient

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class NoOpLLMClient(LLMClient):
    """Fallback client used when no LLM API key or provider is configured."""

    @property
    def is_configured(self) -> bool:
        return False

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T | None:
        return None


class OpenAILLMClient(LLMClient):
    """OpenAI Chat Completions structured-output client with retries and validation."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4.1-mini",
        max_retries: int = 2,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key.strip()
        self._model = model
        self._max_retries = max_retries
        self._timeout_seconds = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T | None:
        if not self.is_configured:
            return None

        schema = response_model.model_json_schema()
        payload = {
            "model": self._model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "schema": schema,
                },
            },
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        for attempt in range(self._max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    if (
                        resp.status_code in (429, 500, 502, 503, 504)
                        and attempt < self._max_retries
                    ):
                        await asyncio.sleep(0.5 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    data = resp.json()

                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content) if isinstance(content, str) else content
                return response_model.model_validate(parsed)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < self._max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                logger.warning("OpenAI request timed out / transport error: %s", exc)
                return None
            except (json.JSONDecodeError, ValidationError, KeyError, IndexError, TypeError) as exc:
                logger.warning(
                    "OpenAI returned malformed structured output for %s: %s",
                    response_model.__name__,
                    exc,
                )
                return None
            except Exception as exc:  # noqa: BLE001
                logger.warning("OpenAI structured generation failed: %s", exc)
                return None
        return None
