import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR.parent / ".env",
        extra="ignore"
    )

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    
    # Pipedream Connect Credentials (kept server-side only)
    PIPEDREAM_CLIENT_ID: str = ""
    PIPEDREAM_CLIENT_SECRET: str = ""
    PIPEDREAM_PROJECT_ID: str = ""
    PIPEDREAM_ENVIRONMENT: str = "development"
    
    # Server & DB Settings
    PORT: int = 8000
    DEBUG: bool = True
    DB_PATH: Path = BASE_DIR / "agentdesk.db"

settings = Settings()
