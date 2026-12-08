from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import (
    auth,
    chat,
    citations,
    gaps,
    literature,
    methodology,
    papers_compare,
    projects,
    reports,
    research,
    summarization,
)
from app.core.config import get_settings
from app.database.session import engine, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("researchpilot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.is_production and "dev-insecure-secret-key" in s.SECRET_KEY:
        logger.warning(
            "SECRET_KEY is using the default development value in production! "
            "Set a strong random SECRET_KEY in your hosting environment variables."
        )
    if s.is_production and s.effective_database_url.startswith("sqlite"):
        logger.warning(
            "SQLite is configured in production. Use PostgreSQL (DATABASE_URL) or a "
            "persistent disk for durable production data across deploys."
        )
    init_db()
    yield


settings = get_settings()

app = FastAPI(
    title="ResearchPilot API",
    description="Intelligent Academic Research Assistant powered by a Supervisor Agent and specialized AI agents.",
    version="1.0.0",
    debug=settings.effective_debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(research.router)
app.include_router(literature.router)
app.include_router(summarization.router)
app.include_router(gaps.router)
app.include_router(methodology.router)
app.include_router(chat.router)
app.include_router(papers_compare.router)
app.include_router(citations.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["System"])
def health_check():
    s = get_settings()
    db_url = s.effective_database_url
    db_mode = "postgresql" if db_url.startswith("postgresql") else (
        "sqlite" if db_url.startswith("sqlite") else "external"
    )
    db_connected = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_connected = True
    except Exception as exc:
        logger.error("Health check database ping failed: %s", exc)

    return {
        "status": "ok" if db_connected else "degraded",
        "app": s.APP_NAME,
        "app_env": s.APP_ENV,
        "debug": s.effective_debug,
        "groq_configured": s.groq_configured,
        "groq_model": s.GROQ_MODEL,
        "database_mode": db_mode,
        "database_connected": db_connected,
        "storage_backend": "s3" if s.s3_configured else "local",
        "message": (
            "Ready"
            if (s.groq_configured and db_connected)
            else "Check GROQ_API_KEY and database configuration."
        ),
    }
