import os
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ResearchPilot"
    APP_ENV: str = "development"
    DEBUG: bool = True

    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./researchpilot.db"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FAST_MODEL: str = "llama-3.1-8b-instant"
    GROQ_TIMEOUT_SECONDS: int = 60
    GROQ_MAX_RETRIES: int = 3
    GROQ_TPM_LIMIT: int = 8000
    GROQ_MIN_REQUEST_INTERVAL_SECONDS: float = 1.0

    SEMANTIC_SCHOLAR_API_KEY: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 20

    # Persistent PDF storage: "local" (local disk / Render Persistent Disk) or "s3" (R2 / S3)
    STORAGE_BACKEND: str = "local"
    S3_BUCKET: str = ""
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_REGION: str = "auto"

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return (self.APP_ENV or "").strip().lower() == "production"

    @property
    def effective_debug(self) -> bool:
        return False if self.is_production else bool(self.DEBUG)

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [
            o.strip().rstrip("/")
            for o in self.CORS_ORIGINS.split(",")
            if o.strip()
        ]
        return origins or ["http://localhost:5173"]

    @property
    def is_vercel(self) -> bool:
        return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

    @property
    def effective_database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        # Render / Heroku style postgres:// URLs must use postgresql:// for SQLAlchemy 2.x
        if url.startswith("postgres://"):
            return "postgresql://" + url[len("postgres://") :]
        if self.is_vercel and url.startswith("sqlite:///./"):
            return "sqlite:////tmp/researchpilot.db"
        return url or "sqlite:///./researchpilot.db"

    @property
    def effective_upload_dir(self) -> str:
        if self.is_vercel and self.UPLOAD_DIR.startswith("./"):
            return "/tmp/researchpilot_uploads"
        return os.path.abspath(self.UPLOAD_DIR)

    @property
    def s3_configured(self) -> bool:
        return (
            (self.STORAGE_BACKEND or "").strip().lower() == "s3"
            and bool((self.S3_BUCKET or "").strip())
            and bool((self.S3_ACCESS_KEY_ID or "").strip())
            and bool((self.S3_SECRET_ACCESS_KEY or "").strip())
        )

    @property
    def groq_configured(self) -> bool:
        key = (self.GROQ_API_KEY or "").strip()
        return bool(key) and key != "your_groq_api_key_here"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
