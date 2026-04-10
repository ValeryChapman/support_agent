from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class PostgresConfig(BaseSettings):
    sync_url: Optional[str] = Field(None, alias="POSTGRES_URL_SYNC")
    async_url: Optional[str] = Field(None, alias="POSTGRES_URL_ASYNC")


class TelegramBotAPIConfig(BaseSettings):
    token: str = Field(..., alias="TELEGRAM_BOT_API_TOKEN")


class OllamaConfig(BaseSettings):
    """Конфигурация Ollama клиента."""

    base_url: str = Field("http://localhost:11434/v1", alias="OLLAMA_BASE_URL")
    api_key: str = Field("ollama", alias="OLLAMA_API_KEY")
    timeout: int = Field(120, alias="OLLAMA_TIMEOUT")
    embedding_model: str = Field("...", alias="OLLAMA_EMBEDDING_MODEL_NAME")
    embedding_model_vector_size: int = Field(
        1024, alias="OLLAMA_EMBEDDING_MODEL_VECTOR_SIZE"
    )
    llm_name: str = Field("...", alias="OLLAMA_LARGE_LANGUAGE_MODEL_NAME")


class ServiceConfig(BaseSettings):
    postgres: PostgresConfig = PostgresConfig.model_validate({})
    telegram_bot_api: TelegramBotAPIConfig = TelegramBotAPIConfig.model_validate({})
    ollama: OllamaConfig = OllamaConfig.model_validate({})


settings: ServiceConfig = ServiceConfig.model_validate({})
