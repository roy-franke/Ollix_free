import json
from uuid import uuid4

from core.database import get_db, dict_from_row

# ---------------------------------------------------------------------------
# Assistants (always course-scoped)
# ---------------------------------------------------------------------------

def create_assistant(
    course_id: str,
    name: str,
    instructions: str,
    created_by: str,
    model: str = "gpt-3.5-turbo",
) -> dict:
    assistant_id = str(uuid4())
    with get_db() as conn:
        conn.execute(
            """INSERT INTO assistants (id, course_id, name, instructions, model, created_by)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (assistant_id, course_id, name, instructions, model, created_by),
        )
    return get_assistant(assistant_id)


def get_assistant(assistant_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM assistants WHERE id = ?", (assistant_id,)).fetchone()
    return dict_from_row(row)


def list_assistants_for_course(course_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM assistants WHERE course_id = ? ORDER BY created_at DESC",
            (course_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_assistant(assistant_id: str, **kwargs) -> dict | None:
    allowed = {"name", "instructions", "model"}
    fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if not fields:
        return get_assistant(assistant_id)
    sets = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [assistant_id]
    with get_db() as conn:
        conn.execute(
            f"UPDATE assistants SET {sets}, updated_at = datetime('now') WHERE id = ?",
            values,
        )
    return get_assistant(assistant_id)


def delete_assistant(assistant_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM assistants WHERE id = ?", (assistant_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Chats (always course-scoped)
# ---------------------------------------------------------------------------

def create_chat(
    course_id: str,
    user_id: str,
    assistant_id: str | None = None,
    title: str = "New Chat",
) -> dict:
    chat_id = str(uuid4())
    with get_db() as conn:
        conn.execute(
            """INSERT INTO chats (id, course_id, assistant_id, user_id, title)
               VALUES (?, ?, ?, ?, ?)""",
            (chat_id, course_id, assistant_id, user_id, title),
        )
    return get_chat(chat_id)


def get_chat(chat_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    return dict_from_row(row)


def list_chats_for_course(course_id: str, user_id: str | None = None) -> list[dict]:
    with get_db() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM chats WHERE course_id = ? AND user_id = ? ORDER BY updated_at DESC",
                (course_id, user_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM chats WHERE course_id = ? ORDER BY updated_at DESC",
                (course_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def list_chats_for_user(user_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM chats WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_chat(chat_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

def create_message(chat_id: str, role: str, content: str) -> dict:
    message_id = str(uuid4())
    with get_db() as conn:
        conn.execute(
            "INSERT INTO messages (id, chat_id, role, content) VALUES (?, ?, ?, ?)",
            (message_id, chat_id, role, content),
        )
        conn.execute(
            "UPDATE chats SET updated_at = datetime('now') WHERE id = ?",
            (chat_id,),
        )
    return get_message(message_id)


def get_message(message_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    return dict_from_row(row)


def list_messages(chat_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? ORDER BY created_at ASC",
            (chat_id,),
        ).fetchall()
    return [dict(r) for r in rows]

# ---------------------------------------------------------------------------
# Documents (always course-scoped)
# ---------------------------------------------------------------------------

def create_document(
    course_id: str,
    filename: str,
    filepath: str,
    uploaded_by: str,
    mime_type: str = "",
) -> dict:
    doc_id = str(uuid4())
    with get_db() as conn:
        conn.execute(
            """INSERT INTO documents (id, course_id, filename, filepath, mime_type, uploaded_by)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (doc_id, course_id, filename, filepath, mime_type, uploaded_by),
        )
    return get_document(doc_id)


def get_document(document_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    return dict_from_row(row)


def list_documents_for_course(course_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE course_id = ? ORDER BY created_at DESC",
            (course_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_document(document_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Document chunks (RAG, course-scoped)
# ---------------------------------------------------------------------------


def insert_document_chunks(
    document_id: str,
    course_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
    embedding_model: str,
) -> int:
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings length mismatch")
    if not chunks:
        return 0
    with get_db() as conn:
        for idx, (text, emb) in enumerate(zip(chunks, embeddings)):
            cid = str(uuid4())
            conn.execute(
                """INSERT INTO document_chunks
                   (id, document_id, course_id, chunk_index, content, embedding_json, embedding_model, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cid,
                    document_id,
                    course_id,
                    idx,
                    text,
                    json.dumps(emb),
                    embedding_model,
                    "{}",
                ),
            )
    return len(chunks)


def delete_chunks_for_document(document_id: str) -> int:
    """Explicit delete; SQLite CASCADE also removes chunks when the document row is deleted."""
    with get_db() as conn:
        cur = conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
    return cur.rowcount


def list_chunk_rows_for_course(course_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT dc.id, dc.document_id, dc.course_id, dc.chunk_index, dc.content,
                      dc.embedding_json, dc.embedding_model, dc.metadata_json,
                      d.filename AS filename
               FROM document_chunks dc
               INNER JOIN documents d ON d.id = dc.document_id
               WHERE dc.course_id = ?
               ORDER BY dc.document_id, dc.chunk_index""",
            (course_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def count_chunks_for_document(document_id: str) -> int:
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM document_chunks WHERE document_id = ?",
            (document_id,),
        ).fetchone()
    return int(row[0]) if row else 0
