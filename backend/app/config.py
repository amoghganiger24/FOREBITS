from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "NEXUS — Institutional Scheduling Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    # Default to local SQLite for instant zero-config startup; set DATABASE_URL to Supabase PostgreSQL in .env
    DATABASE_URL: str = "sqlite:///./nexus.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,*"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    SOLVER_MAX_TIME_SECONDS: int = 15

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

