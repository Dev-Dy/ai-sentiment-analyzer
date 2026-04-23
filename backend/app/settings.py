from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    log_level: str = "INFO"

    # OpenAI (non-Azure) fallback
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    # Azure OpenAI (preferred when set)
    azure_openai_endpoint: str | None = Field(default=None, alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str | None = Field(default=None, alias="AZURE_OPENAI_API_KEY")
    azure_openai_deployment: str | None = Field(default=None, alias="AZURE_OPENAI_DEPLOYMENT")
    azure_openai_api_version: str = Field(default="2024-02-15-preview", alias="AZURE_OPENAI_API_VERSION")

    api_cors_origins: str = "http://localhost:5173"
    api_rate_limit_per_minute: int = 30
    api_max_input_chars: int = 12000

    cache_ttl_seconds: int = 86400
    redis_url: str | None = Field(default=None, alias="REDIS_URL")

    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "app"
    postgres_user: str = "app"
    postgres_password: str = "app"

    # Optional override via env: DATABASE_URL
    database_url: str | None = Field(default=None, alias="DATABASE_URL")

    @property
    def sqlalchemy_database_url(self) -> str:
        if isinstance(self.database_url, str) and self.database_url.strip():
            return self.database_url.strip()

        # Default: SQLAlchemy async URL (Postgres)
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


def get_settings() -> Settings:
    return Settings()

