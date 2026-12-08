"""
Non-destructive migration script: copies existing ResearchPilot records from
a local SQLite3 database into a target PostgreSQL database without modifying
or deleting the source SQLite database.

Usage (from backend/):
  .venv/Scripts/python.exe scripts/migrate_sqlite_to_postgres.py \
      --source sqlite:///./researchpilot.db \
      --target postgresql://user:pass@host:5432/researchpilot
"""

import argparse
import os
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.session import Base
from app.models.models import (
    AgentExecutionLog,
    ChatMessage,
    Citation,
    GeneratedReport,
    MethodologyRecommendation,
    PaperSummary,
    ResearchGap,
    ResearchPaper,
    ResearchProject,
    ResearchSession,
    TopicRecommendation,
    UploadedDocument,
    User,
)

# Ordered by foreign-key dependencies
MODEL_ORDER = [
    User,
    ResearchProject,
    ResearchSession,
    ResearchPaper,
    UploadedDocument,
    PaperSummary,
    ResearchGap,
    MethodologyRecommendation,
    Citation,
    GeneratedReport,
    AgentExecutionLog,
    ChatMessage,
    TopicRecommendation,
]


def _normalize_pg_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def migrate(source_url: str, target_url: str) -> None:
    target_url = _normalize_pg_url(target_url)
    source_engine = create_engine(source_url, connect_args={"check_same_thread": False})
    target_engine = create_engine(target_url, pool_pre_ping=True)

    # Create tables on target if they do not exist yet
    Base.metadata.create_all(bind=target_engine)

    SourceSession = sessionmaker(bind=source_engine)
    TargetSession = sessionmaker(bind=target_engine)

    src = SourceSession()
    dst = TargetSession()

    try:
        for model in MODEL_ORDER:
            rows = src.query(model).order_by(model.id.asc()).all()
            if not rows:
                print(f"[SKIP] {model.__tablename__}: 0 rows")
                continue

            existing_ids = {
                row_id for (row_id,) in dst.query(model.id).all()
            }
            inserted = 0
            for obj in rows:
                if obj.id in existing_ids:
                    continue
                data = {
                    col.name: getattr(obj, col.name)
                    for col in model.__table__.columns
                }
                dst.add(model(**data))
                inserted += 1

            dst.commit()
            print(f"[OK] {model.__tablename__}: {inserted} inserted (total source={len(rows)})")

            # Advance PostgreSQL sequence past max(id) so future inserts do not collide
            if target_engine.dialect.name == "postgresql":
                table_name = model.__tablename__
                dst.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table_name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {table_name}), 1), true)"
                    )
                )
                dst.commit()
    except Exception:
        dst.rollback()
        raise
    finally:
        src.close()
        dst.close()
        source_engine.dispose()
        target_engine.dispose()


def main():
    parser = argparse.ArgumentParser(
        description="Non-destructively migrate ResearchPilot SQLite data to PostgreSQL."
    )
    parser.add_argument(
        "--source",
        default="sqlite:///./researchpilot.db",
        help="Source SQLite URL (default: sqlite:///./researchpilot.db)",
    )
    parser.add_argument(
        "--target",
        required=True,
        help="Target PostgreSQL DATABASE_URL",
    )
    args = parser.parse_args()
    migrate(args.source, args.target)


if __name__ == "__main__":
    main()
