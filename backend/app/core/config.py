"""
Application configuration loaded from environment variables via pydantic-settings.
Never commit .env — use .env.example as the template.
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    environment: str = "development"
    debug: bool = False
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost", "http://localhost:80"]

    # PostgreSQL
    postgres_host: str = "postgresql"
    postgres_port: int = 5432
    postgres_db: str = "wealth_intel"
    postgres_user: str = "postgres"
    postgres_password: str = "changeme"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        """Sync URL for Alembic migrations."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = "changeme"
    redis_db_cache: int = 0
    redis_db_broker: int = 1

    @property
    def redis_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db_cache}"

    @property
    def celery_broker_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db_broker}"

    @property
    def celery_result_backend(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db_broker}"

    # ChromaDB
    chromadb_host: str = "chromadb"
    chromadb_port: int = 8000

    # Ollama
    ollama_base_url: str = "http://ollama:11434"

    # OpenRouter (fallback LLM)
    openrouter_api_key: str = ""

    # External APIs
    newsapi_key: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "WealthIntelSuite/1.0"

    # Cache settings
    report_cache_ttl_seconds: int = 900  # 15 minutes
    max_concurrent_sessions: int = 10

    # RAG settings
    rag_chunk_size_tokens: int = 512
    rag_chunk_overlap_tokens: int = 50
    rag_default_top_k: int = 10
    rag_max_top_k: int = 50
    rag_embedding_model: str = "all-MiniLM-L6-v2"
    rag_max_context_tokens: int = 4096

    # Agent SLA timeouts (seconds)
    agent_a_timeout: int = 600
    agent_b_timeout: int = 300
    agent_c_timeout: int = 300
    agent_d_timeout: int = 300
    summary_timeout: int = 120

    # Retry settings
    retry_max_attempts: int = 3
    retry_base_delay: float = 1.0


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance (singleton)."""
    return Settings()
