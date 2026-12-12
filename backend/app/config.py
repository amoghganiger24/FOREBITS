from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = (BACKEND_DIR / "nexus.db").resolve()
DEFAULT_SQLITE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"


class Settings(BaseSettings):
    APP_NAME: str = "NEXUS — Institutional Scheduling Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    # Default to persistent local SQLite in backend/nexus.db; set DATABASE_URL to PostgreSQL in .env if desired
    DATABASE_URL: str = DEFAULT_SQLITE_URL
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,*"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    SOLVER_MAX_TIME_SECONDS: int = 15

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

