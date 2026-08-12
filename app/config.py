"""
Application configuration.
Loads settings from environment variables / .env file using Pydantic Settings.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- App ----
    APP_NAME: str = "StudyBuddy API"
    ENV: str = "development"  # development | staging | production
    DEBUG: bool = True

    # ---- Database (Neon Postgres) ----
    # These have no default; they MUST be present in .env or environment
    DATABASE_URL: str
    
    # ---- Redis (rate limiting + Celery broker) ----
    REDIS_URL: str = "redis://localhost:6379/0"

    # ---- JWT Auth ----
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day

    # ---- LLM (Groq API) ----
    GROQ_API_KEY: str
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # ---- Rate Limiting ----
    RATE_LIMIT_MESSAGES_PER_HOUR: int = 30

    # ---- Celery ----
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ---- CORS ----
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8501"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — avoids re-reading .env on every import."""
    return Settings()


settings = get_settings()