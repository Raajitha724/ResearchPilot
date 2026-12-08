import os
import sys
import tempfile
from unittest.mock import MagicMock, patch

TEMP_DB_FD, TEMP_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(TEMP_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP_DB_PATH.replace(os.sep, '/')}"
os.environ["SECRET_KEY"] = "test-prod-config-secret"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import asyncio
import fitz
import httpx

from app.core.config import Settings, get_settings
from app.database.session import engine, init_db
from app.main import app
from app.services.pdf_service import (
    delete_pdf_file,
    extract_pdf_pages_and_chunks_from_bytes,
    validate_and_save_pdf,
)


def test_settings_production_normalization():
    s = Settings(
        APP_ENV="production",
        DEBUG=True,
        DATABASE_URL="postgres://user:pass@host:5432/researchpilot",
        CORS_ORIGINS="https://researchpilot.vercel.app/, http://localhost:5173/",
    )
    assert s.is_production is True
    assert s.effective_debug is False
    assert s.effective_database_url == "postgresql://user:pass@host:5432/researchpilot"
    assert s.cors_origins_list == [
        "https://researchpilot.vercel.app",
        "http://localhost:5173",
    ]
    print("[PASS] Production Settings normalization (postgres://, debug=False, CORS)")


def test_s3_pdf_storage_and_extraction():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Persistent S3 PDF text content for production.")
    pdf_bytes = doc.tobytes()
    doc.close()

    extracted = extract_pdf_pages_and_chunks_from_bytes(pdf_bytes)
    assert extracted["page_count"] == 1
    assert "Persistent S3 PDF text" in extracted["extracted_text"]

    mock_client = MagicMock()
    s3_settings = Settings(
        STORAGE_BACKEND="s3",
        S3_BUCKET="researchpilot-pdfs",
        S3_ACCESS_KEY_ID="test-key",
        S3_SECRET_ACCESS_KEY="test-secret",
        S3_ENDPOINT_URL="https://r2.example.com",
    )

    with (
        patch("app.services.pdf_service.get_settings", return_value=s3_settings),
        patch("app.services.pdf_service._get_s3_client", return_value=mock_client),
    ):
        safe_name, stored_path = validate_and_save_pdf(pdf_bytes, "paper.pdf", user_id=7)
        assert stored_path.startswith("s3://researchpilot-pdfs/user_7/")
        assert mock_client.put_object.called

        deleted = delete_pdf_file(stored_path, safe_name, user_id=7)
        assert deleted is True
        assert mock_client.delete_object.called

        # Cross-user deletion must be rejected
        other_deleted = delete_pdf_file(stored_path, safe_name, user_id=999)
        assert other_deleted is False
    print("[PASS] In-memory PDF extraction and S3/R2 storage save & delete")


async def test_health_endpoint():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        r = await client.get("/api/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["database_connected"] is True
        assert body["database_mode"] == "sqlite"
        assert body["storage_backend"] in ("local", "s3")
    print("[PASS] /api/health reports database_connected & storage_backend")


if __name__ == "__main__":
    test_settings_production_normalization()
    test_s3_pdf_storage_and_extraction()
    asyncio.run(test_health_endpoint())
    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(TEMP_DB_PATH + suffix)
        except OSError:
            pass
    print("\nALL PRODUCTION CONFIG TESTS PASSED!")
