"""Application settings loaded strictly from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized configuration for the EventScribe backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "EventScribe API"
    APP_VERSION: str = "1.0.0"

    # Security & JWT (JWT_SECRET has NO default and must be provided via env)
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, gt=0)
    MIN_PASSWORD_LENGTH: int = Field(default=8, ge=8)

    # SQLite database configuration (use SQLITE_DB_PATH for mounted persistent disks or full DATABASE_URL)
    SQLITE_DB_PATH: str = ""
    DATABASE_URL: str = "sqlite:///./eventscribe.db"

    # Optional startup demo seeding (only runs when SEED_DEMO=true)
    SEED_DEMO: bool = False

    # CORS & public URL
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    FRONTEND_BASE_URL: str = "http://localhost:5173"

    # Public feedback anti-spam & duplicate protection
    FEEDBACK_HASH_SALT: str = ""
    PUBLIC_FEEDBACK_MAX_PER_HASH: int = Field(default=3, ge=1)
    PUBLIC_FEEDBACK_TEXT_MAX_CHARS: int = Field(default=1000, ge=50)

    # Groq AI settings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_FALLBACK_MODEL: str = "openai/gpt-oss-20b"
    GROQ_TIMEOUT_SECONDS: float = Field(default=45.0, gt=0)
    GROQ_MAX_RETRIES: int = Field(default=3, ge=1)

    # Uploads
    MAX_UPLOAD_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB

    # Rate limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN_MAX: int = Field(default=10, ge=1)
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = Field(default=60, ge=1)
    RATE_LIMIT_PUBLIC_FEEDBACK_MAX: int = Field(default=10, ge=1)
    RATE_LIMIT_PUBLIC_FEEDBACK_WINDOW_SECONDS: int = Field(default=300, ge=1)
    RATE_LIMIT_REPORT_GEN_MAX: int = Field(default=10, ge=1)
    RATE_LIMIT_REPORT_GEN_WINDOW_SECONDS: int = Field(default=300, ge=1)

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        """Ensure JWT_SECRET is non-empty and not an obvious placeholder."""
        cleaned = value.strip()
        if not cleaned or cleaned.startswith("replace-with-") or cleaned.lower() in {"changeme", "secret"}:
            raise ValueError("JWT_SECRET must be set to a strong non-placeholder secret string.")
        return cleaned

    @field_validator("FEEDBACK_HASH_SALT")
    @classmethod
    def validate_feedback_hash_salt(cls, value: str) -> str:
        """Reject obvious placeholder values if FEEDBACK_HASH_SALT is provided."""
        cleaned = value.strip()
        if cleaned.startswith("replace-with-") or cleaned.lower() in {"changeme", "salt"}:
            raise ValueError("FEEDBACK_HASH_SALT must not be set to a placeholder string.")
        return cleaned

    @property
    def effective_database_url(self) -> str:
        """Return SQLAlchemy database URL, honoring SQLITE_DB_PATH when set."""
        db_path = self.SQLITE_DB_PATH.strip()
        if db_path:
            return f"sqlite:///{Path(db_path).as_posix()}"
        return self.DATABASE_URL

    @property
    def cors_origins_list(self) -> List[str]:
        """Return normalized list of allowed CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def effective_feedback_hash_salt(self) -> str:
        """Return dedicated feedback hash salt, falling back to JWT_SECRET if unset."""
        cleaned = self.FEEDBACK_HASH_SALT.strip()
        return cleaned if cleaned else self.JWT_SECRET


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
