"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    """Runtime settings for NIGHT WATCH."""

    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    default_gap_timeout_ms: int = int(os.getenv("DEFAULT_GAP_TIMEOUT_MS", "1500"))
    request_timeout_safety_ms: int = int(os.getenv("REQUEST_TIMEOUT_SAFETY_MS", "7500"))


settings = Settings()
