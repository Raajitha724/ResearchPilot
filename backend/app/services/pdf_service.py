import math
import os
import re
import uuid
from collections import Counter
from typing import Any, Dict, List, Tuple
import fitz  # PyMuPDF
from botocore.config import Config

from app.core.config import get_settings


STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "else", "when", "at", "by",
    "for", "with", "about", "against", "between", "into", "through", "during",
    "before", "after", "above", "below", "to", "from", "up", "down", "in", "out",
    "on", "off", "over", "under", "again", "further", "once", "here", "there",
    "all", "any", "both", "each", "few", "more", "most", "other", "some", "such",
    "no", "nor", "not", "only", "own", "same", "so", "than", "too", "very",
    "can", "will", "just", "should", "now", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "having", "do", "does", "did", "doing",
    "this", "that", "these", "those", "of", "as", "it", "its", "we", "our", "they",
}


def _get_s3_client():
    import boto3
    settings = get_settings()
    kwargs: Dict[str, Any] = {
        "aws_access_key_id": settings.S3_ACCESS_KEY_ID,
        "aws_secret_access_key": settings.S3_SECRET_ACCESS_KEY,
    }
    if (settings.S3_REGION or "").strip():
        kwargs["region_name"] = settings.S3_REGION.strip()
    if (settings.S3_ENDPOINT_URL or "").strip():
        kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL.strip()
    return boto3.client(
        "s3",
        config=Config(s3={"addressing_style": "path"}),
        **kwargs,
    )


def validate_and_save_pdf(
    file_bytes: bytes,
    original_filename: str,
    user_id: int,
) -> Tuple[str, str]:
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if not original_filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files (.pdf) are allowed.")
    if len(file_bytes) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(file_bytes) > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.")
    if not file_bytes[:5] == b"%PDF-":
        raise ValueError("Invalid PDF file signature.")

    safe_name = f"{uuid.uuid4().hex}.pdf"

    if settings.s3_configured:
        object_key = f"user_{user_id}/{safe_name}"
        client = _get_s3_client()
        client.put_object(
            Bucket=settings.S3_BUCKET.strip(),
            Key=object_key,
            Body=file_bytes,
            ContentType="application/pdf",
        )
        return safe_name, f"s3://{settings.S3_BUCKET.strip()}/{object_key}"

    user_dir = os.path.join(settings.effective_upload_dir, f"user_{user_id}")
    os.makedirs(user_dir, exist_ok=True)
    file_path = os.path.join(user_dir, safe_name)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return safe_name, file_path


def delete_pdf_file(file_path: str, filename: str, user_id: int) -> bool:
    """
    Safely delete a physical PDF file belonging to the specified user (local disk or S3/R2).
    Uses configured storage settings rather than hardcoded paths and guards against path traversal.
    Returns True if removed, False if already missing.
    """
    settings = get_settings()

    if file_path and file_path.startswith("s3://") and settings.s3_configured:
        without_scheme = file_path[len("s3://") :]
        bucket, _, key = without_scheme.partition("/")
        expected_prefix = f"user_{user_id}/"
        if bucket == settings.S3_BUCKET.strip() and key.startswith(expected_prefix):
            client = _get_s3_client()
            client.delete_object(Bucket=bucket, Key=key)
            return True
        return False

    user_dir = os.path.realpath(
        os.path.join(settings.effective_upload_dir, f"user_{user_id}")
    )

    candidates = []
    if file_path and not file_path.startswith("s3://"):
        candidates.append(os.path.realpath(file_path))
    if filename:
        candidates.append(
            os.path.realpath(os.path.join(user_dir, os.path.basename(filename)))
        )

    for candidate in candidates:
        try:
            in_user_dir = os.path.commonpath([user_dir, candidate]) == user_dir
        except ValueError:
            in_user_dir = False

        if not in_user_dir:
            continue

        if os.path.isfile(candidate):
            os.remove(candidate)
            return True

    return False


def _extract_from_fitz_doc(doc: fitz.Document, chunk_size: int, overlap: int) -> Dict[str, Any]:
    pages_text: List[str] = []
    chunks: List[Dict[str, Any]] = []

    page_count = len(doc)
    if page_count == 0:
        raise ValueError("PDF document contains zero pages.")

    chunk_idx = 0
    for page_num in range(page_count):
        page = doc[page_num]
        text = page.get_text("text") or ""
        cleaned = re.sub(r"[ \t]+", " ", text)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        pages_text.append(f"[Page {page_num + 1}]\n{cleaned}")

        if not cleaned:
            continue

        start = 0
        while start < len(cleaned):
            end = min(len(cleaned), start + chunk_size)
            if end < len(cleaned):
                split_pos = max(
                    cleaned.rfind(". ", start + chunk_size // 2, end),
                    cleaned.rfind("\n", start + chunk_size // 2, end),
                )
                if split_pos > start:
                    end = split_pos + 1

            chunk_text = cleaned[start:end].strip()
            if len(chunk_text) >= 40:
                tokens = _tokenize(chunk_text)
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "page_number": page_num + 1,
                        "text": chunk_text,
                        "token_counts": dict(Counter(tokens)),
                        "token_len": len(tokens),
                    }
                )
                chunk_idx += 1

            if end >= len(cleaned):
                break
            start = max(end - overlap, start + 1)

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise ValueError(
            "No extractable text found in the PDF (it may be a scanned image without OCR)."
        )

    return {
        "page_count": page_count,
        "extracted_text": full_text,
        "chunks": chunks,
    }


def extract_pdf_pages_and_chunks_from_bytes(
    file_bytes: bytes,
    chunk_size: int = 1200,
    overlap: int = 200,
) -> Dict[str, Any]:
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Could not open PDF document safely: {exc}")

    try:
        return _extract_from_fitz_doc(doc, chunk_size=chunk_size, overlap=overlap)
    finally:
        doc.close()


def extract_pdf_pages_and_chunks(
    file_path: str,
    chunk_size: int = 1200,
    overlap: int = 200,
) -> Dict[str, Any]:
    try:
        doc = fitz.open(file_path)
    except Exception as exc:
        raise ValueError(f"Could not open PDF document safely: {exc}")

    try:
        return _extract_from_fitz_doc(doc, chunk_size=chunk_size, overlap=overlap)
    finally:
        doc.close()


def _tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return [w for w in words if w not in STOPWORDS]


def retrieve_relevant_chunks(
    query: str,
    documents: List[Any],
    top_k: int = 6,
) -> List[Dict[str, Any]]:
    """
    Hybrid BM25 + Cosine TF-IDF retrieval over uploaded PDF chunks.
    Returns ranked chunks with document metadata, page number, and score.
    """
    query_tokens = _tokenize(query)
    if not query_tokens:
        query_tokens = re.findall(r"[a-z0-9]+", query.lower())

    all_chunks: List[Dict[str, Any]] = []
    for doc in documents:
        for ch in (doc.chunks_json or []):
            all_chunks.append(
                {
                    "document_id": doc.id,
                    "document_name": doc.original_filename,
                    "page_number": ch.get("page_number", 1),
                    "chunk_index": ch.get("chunk_index", 0),
                    "text": ch.get("text", ""),
                    "token_counts": ch.get("token_counts") or dict(Counter(_tokenize(ch.get("text", "")))),
                    "token_len": ch.get("token_len") or max(1, len(_tokenize(ch.get("text", "")))),
                }
            )

    if not all_chunks:
        return []

    n_docs = len(all_chunks)
    avg_dl = sum(c["token_len"] for c in all_chunks) / max(n_docs, 1)

    # Document frequency for query terms
    df: Dict[str, int] = {}
    for term in set(query_tokens):
        df[term] = sum(1 for c in all_chunks if term in c["token_counts"])

    k1 = 1.5
    b = 0.75
    query_lower = query.lower().strip()

    scored: List[Dict[str, Any]] = []
    for ch in all_chunks:
        tf_map = ch["token_counts"]
        dl = max(1, ch["token_len"])
        bm25 = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            idf = math.log(1 + (n_docs - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            denom = tf + k1 * (1 - b + b * (dl / avg_dl))
            bm25 += idf * ((tf * (k1 + 1)) / max(denom, 1e-6))

        # Exact phrase / multi-word bonus
        text_lower = ch["text"].lower()
        phrase_bonus = 0.0
        if len(query_lower) > 5 and query_lower in text_lower:
            phrase_bonus = 2.0

        # Coverage ratio bonus
        matched_terms = sum(1 for t in set(query_tokens) if tf_map.get(t, 0) > 0)
        coverage = matched_terms / max(len(set(query_tokens)), 1)

        total_score = bm25 + phrase_bonus + (coverage * 1.5)
        scored.append({**ch, "score": round(total_score, 4)})

    scored.sort(key=lambda x: x["score"], reverse=True)
    # If all scores are 0 (e.g., generic overview question like "what is this paper about?"),
    # return the opening chunks from each document so the model has grounded context.
    if scored and scored[0]["score"] == 0.0:
        intro_chunks = sorted(all_chunks, key=lambda c: (c["document_id"], c["page_number"], c["chunk_index"]))
        return [{**c, "score": 0.1} for c in intro_chunks[:top_k]]

    return [
        {
            "document_id": c["document_id"],
            "document_name": c["document_name"],
            "page_number": c["page_number"],
            "chunk_index": c["chunk_index"],
            "text": c["text"],
            "score": c["score"],
        }
        for c in scored[:top_k]
    ]