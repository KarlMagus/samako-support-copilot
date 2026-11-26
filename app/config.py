"""Application configuration loaded from environment and .env files."""

from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for the Samako Support Copilot."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    TRIAGE_MODEL: str | None = None
    DRAFT_MODEL: str | None = None

    EMBEDDING_BACKEND: str = "gemini"  # "gemini" | "bm25"
    EMBEDDING_MODEL: str = "gemini-embedding-001"

    REFUND_THRESHOLD_EUR: float = 50.0
    MIN_TRIAGE_CONF: float = 0.70
    MIN_RETRIEVAL_SCORE: float = 0.012
    MIN_LEXICAL_SCORE: float = 0.15
    TOP_K_CHUNKS: int = 4

    PRICE_INPUT_PER_1M_USD: float = 0.15
    PRICE_OUTPUT_PER_1M_USD: float = 0.60

    DB_PATH: str = str(BASE_DIR / "data" / "copilot.db")
    CACHE_DIR: str = str(BASE_DIR / ".cache" / "llm")
    KB_DIR: str = str(BASE_DIR / "kb")
    DRY_RUN: bool = True

    @model_validator(mode="after")
    def _resolve_defaults(self) -> "Settings":
        if not self.TRIAGE_MODEL:
            self.TRIAGE_MODEL = self.GEMINI_MODEL
        if not self.DRAFT_MODEL:
            self.DRAFT_MODEL = self.GEMINI_MODEL
        return self


def get_settings() -> Settings:
    """Return a fresh Settings instance."""
    return Settings()
