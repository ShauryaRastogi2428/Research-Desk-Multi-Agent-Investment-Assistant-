from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_ROOT_DIR = Path(__file__).resolve().parents[3]
_BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_DIR / ".env"), str(_BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "The Research Desk"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    database_url: str = (
        "postgresql+asyncpg://researchdesk:researchdesk@localhost:5432/researchdesk"
    )
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: str = "openai"
    llm_model: str = "gpt-4.1-mini"
    openai_api_key: str = ""

    alpha_vantage_api_key: str = ""
    twelve_data_api_key: str = ""
    news_api_key: str = ""
    sec_edgar_user_agent: str = "TheResearchDesk/0.1 (contact@example.com)"

    cache_ttl_company: int = 3600
    cache_ttl_market: int = 300
    cache_ttl_news: int = 600
    cache_ttl_filings: int = 3600

    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "the-research-desk"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
