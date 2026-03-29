"""Local text extraction, chunking, and vector similarity retrieval (course-scoped)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import BinaryIO

from core import config

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None  # type: ignore[misc, assignment]

try:
    import docx
except ImportError:
    docx = None  # type: ignore[assignment]


def extract_text_from_file(
    path_or_bytes: str | Path | bytes | BinaryIO,
    mime_type: str,
    filename: str = "",
) -> str:
    """Read plain text from TXT, PDF, or DOCX. Local-only parsing."""
    mime = (mime_type or "").lower().split(";")[0].strip()
    name_l = (filename or "").lower()

    if isinstance(path_or_bytes, (str, Path)):
        path = Path(path_or_bytes)
        data = path.read_bytes()
    elif isinstance(path_or_bytes, bytes):
        data = path_or_bytes
    else:
        data = path_or_bytes.read()
        if hasattr(path_or_bytes, "seek"):
            path_or_bytes.seek(0)

    if mime == "text/plain" or name_l.endswith(".txt") or (not mime and name_l.endswith(".txt")):
        return data.decode("utf-8", errors="replace")

    if mime == "application/pdf" or name_l.endswith(".pdf"):
        if PdfReader is None:
            raise RuntimeError("pypdf is required for PDF support. Install with: pip install pypdf")
        from io import BytesIO

        reader = PdfReader(BytesIO(data))
        parts: list[str] = []
        for page in reader.pages:
            t = page.extract_text()
            if t:
                parts.append(t)
        return "\n\n".join(parts)

    if (
        mime
        in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        )
        or name_l.endswith(".docx")
    ):
        if docx is None:
            raise RuntimeError("python-docx is required for DOCX support. Install with: pip install python-docx")
        from io import BytesIO

        d = docx.Document(BytesIO(data))
        return "\n".join(p.text for p in d.paragraphs if p.text)

    raise ValueError(f"Unsupported document type: mime={mime_type!r} file={filename!r}")


def chunk_text(text: str, chunk_size: int | None = None, overlap: int | None = None) -> list[str]:
    size = chunk_size if chunk_size is not None else config.CHUNK_SIZE
    ov = overlap if overlap is not None else config.CHUNK_OVERLAP
    if size <= 0:
        return []
    if ov >= size:
        ov = max(0, size // 4)
    t = text.strip()
    if not t:
        return []
    chunks: list[str] = []
    start = 0
    n = len(t)
    while start < n:
        end = min(start + size, n)
        chunk = t[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = end - ov
        if start < 0:
            start = 0
        if start >= n:
            break
    return chunks


def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    if len(vec1) != len(vec2) or not vec1:
        return 0.0
    dot = sum(a * b for a, b in zip(vec1, vec2))
    n1 = math.sqrt(sum(a * a for a in vec1))
    n2 = math.sqrt(sum(b * b for b in vec2))
    if n1 == 0 or n2 == 0:
        return 0.0
    return dot / (n1 * n2)


def retrieve_relevant_chunks(
    course_id: str,
    query_embedding: list[float],
    top_k: int | None = None,
) -> list[tuple[str, float, dict]]:
    """
    Return list of (chunk_content, score, metadata_dict) for chunks in course_id only,
    sorted by similarity descending. Loads vectors from SQLite for that course.
    """
    from ai import models as ai_models

    k = top_k if top_k is not None else config.RAG_TOP_K
    rows = ai_models.list_chunk_rows_for_course(course_id)
    scored: list[tuple[str, float, dict]] = []
    for row in rows:
        try:
            emb = json.loads(row["embedding_json"])
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(emb, list):
            continue
        vec = [float(x) for x in emb]
        score = cosine_similarity(query_embedding, vec)
        meta = {
            "chunk_id": row["id"],
            "document_id": row["document_id"],
            "chunk_index": row["chunk_index"],
            "filename": row.get("filename") or "",
        }
        scored.append((row["content"], score, meta))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:k]
