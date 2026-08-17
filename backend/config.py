"""Load env and expose model/API constants."""

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = Field(..., alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    supabase_url: str = Field(..., alias="SUPABASE_URL")
    supabase_key: str = Field(..., alias="SUPABASE_KEY")

    benchmark_api_key: str = Field(..., alias="BENCHMARK_API_KEY")

    allowed_origin: str | None = Field(default=None, alias="ALLOWED_ORIGIN")

    # OpenRouter model ids (see plan / team doc)
    model_sonnet: str = "anthropic/claude-sonnet-4.5"
    model_haiku: str = "anthropic/claude-haiku-4.5"
    model_embedding: str = "openai/text-embedding-3-small"

    embedding_dimensions: int = 1536

    query_top_k: int = 3
    query_max_distance: float = 0.5

    # Short names for usage payloads (benchmark examples use product-style ids)
    usage_label_sonnet: str = "claude-sonnet-4.5"
    usage_label_haiku: str = "claude-haiku-4.5"
    usage_label_embedding: str = "text-embedding-3-small"


def get_settings() -> Settings:
    return Settings()
