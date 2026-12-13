from app.core.config import get_settings
from app.llm.base import LLMClient
from app.llm.openai_client import NoOpLLMClient, OpenAILLMClient


def get_llm_client() -> LLMClient:
    """Return the configured LLM client behind the replaceable model interface."""
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()
    if provider == "openai" and settings.openai_api_key.strip():
        return OpenAILLMClient(api_key=settings.openai_api_key, model=settings.llm_model)
    return NoOpLLMClient()
