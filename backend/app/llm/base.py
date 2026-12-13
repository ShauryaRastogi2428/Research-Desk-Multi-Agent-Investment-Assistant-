from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMClient(ABC):
    """Replaceable model-layer interface for structured agent outputs."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the provider has valid credentials/configuration."""

    @abstractmethod
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T | None:
        """Generate a Pydantic-validated structured output, or None on unavailability/failure."""
