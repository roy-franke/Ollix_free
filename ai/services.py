from __future__ import annotations

import os

from core import config
from courses.access import AccessDenied, require_course_access, require_admin_or_teacher_in_course
from courses.models import get_course, get_course_students
from ai import models as ai_models
from ai.ollama_client import chat_with_ollama, embed_texts
from ai.prompting import (
    build_system_prompt,
    injection_fallback_message,
    sanitize_user_message,
)
from ai.retrieval import chunk_text, extract_text_from_file, retrieve_relevant_chunks


# ---------------------------------------------------------------------------
# Assistants (course-scoped, teacher-managed, admin override)
# ---------------------------------------------------------------------------


def create_course_assistant(
    course_id: str,
    name: str,
    instructions: str,
    user_id: str,
    model: str = "gpt-3.5-turbo",
) -> dict:
    require_admin_or_teacher_in_course(user_id, course_id)
    return ai_models.create_assistant(course_id, name, instructions, user_id, model)


def get_course_assistants(course_id: str, user_id: str) -> list[dict]:
    require_course_access(user_id, course_id)
    return ai_models.list_assistants_for_course(course_id)


def update_course_assistant(assistant_id: str, user_id: str, **kwargs) -> dict | None:
    assistant = ai_models.get_assistant(assistant_id)
    if assistant is None:
        return None
    require_admin_or_teacher_in_course(user_id, assistant["course_id"])
    return ai_models.update_assistant(assistant_id, **kwargs)


def delete_course_assistant(assistant_id: str, user_id: str) -> bool:
    assistant = ai_models.get_assistant(assistant_id)
    if assistant is None:
        return False
    require_admin_or_teacher_in_course(user_id, assistant["course_id"])
    return ai_models.delete_assistant(assistant_id)


# ---------------------------------------------------------------------------
# Chats (course-scoped, member-accessible)
# ---------------------------------------------------------------------------


def start_course_chat(
    course_id: str,
    user_id: str,
    assistant_id: str | None = None,
    title: str = "New Chat",
) -> dict:
    require_course_access(user_id, course_id)
    if assistant_id:
        assistant = ai_models.get_assistant(assistant_id)
        if assistant is None or assistant["course_id"] != course_id:
            raise ValueError("Assistant does not belong to this course")
    return ai_models.create_chat(course_id, user_id, assistant_id, title)


def get_user_course_chats(course_id: str, user_id: str) -> list[dict]:
    require_course_access(user_id, course_id)
    return ai_models.list_chats_for_course(course_id, user_id)


def get_all_user_chats(user_id: str) -> list[dict]:
    return ai_models.list_chats_for_user(user_id)


def add_message_to_chat(chat_id: str, user_id: str, role: str, content: str) -> dict:
    chat = ai_models.get_chat(chat_id)
    if chat is None:
        raise ValueError("Chat not found")
    require_course_access(user_id, chat["course_id"])
    if role == "user" and chat["user_id"] != user_id:
        raise ValueError("Cannot post user messages to another user's chat")
    return ai_models.create_message(chat_id, role, content)


def _resolve_chat_model(assistant_model: str | None) -> str:
    m = (assistant_model or "").strip()
    if not m or "gpt" in m.lower():
        return config.OLLAMA_CHAT_MODEL
    return m


def _format_retrieved_context(scored: list[tuple[str, float, dict]]) -> str:
    lines: list[str] = []
    for i, (content, score, meta) in enumerate(scored, start=1):
        fname = meta.get("filename") or "document"
        lines.append(f"[{i}] (from {fname}, relevance≈{score:.3f})\n{content}")
    return "\n\n".join(lines)


def generate_chat_response(chat_id: str, user_id: str, user_message: str) -> str:
    """
    Verify access, append messages, run local RAG + Ollama. Returns assistant reply text.
    Raises AccessDenied from course layer, ValueError for state errors, and propagates Ollama client errors.
    """
    import logging
    log = logging.getLogger("ollix.rag")

    chat = ai_models.get_chat(chat_id)
    if chat is None:
        raise ValueError("Chat not found")
    require_course_access(user_id, chat["course_id"])
    if chat["user_id"] != user_id:
        raise AccessDenied("You can only send messages in your own chat.")
    if not chat.get("assistant_id"):
        raise ValueError("Pick an assistant from the header before sending messages.")

    assistant = ai_models.get_assistant(chat["assistant_id"])
    if assistant is None or assistant["course_id"] != chat["course_id"]:
        raise ValueError("Assistant is not valid for this course.")

    course = get_course(chat["course_id"])
    course_title = (course or {}).get("title") or ""

    _, is_injection = sanitize_user_message(user_message)
    if is_injection:
        ai_models.create_message(chat_id, "user", user_message.strip())
        fallback = injection_fallback_message()
        ai_models.create_message(chat_id, "assistant", fallback)
        return fallback

    ai_models.create_message(chat_id, "user", user_message.strip())

    log.info("[RAG] Query: %r", user_message.strip()[:200])

    q_vecs = embed_texts([user_message.strip()])
    query_embedding = q_vecs[0]
    top_raw = retrieve_relevant_chunks(chat["course_id"], query_embedding)

    log.info("[RAG] Total chunks in course: %d | Top-%d scores: %s",
             len(top_raw),
             len(top_raw),
             [(round(s, 3), meta.get("filename","?")) for _, s, meta in top_raw[:10]])

    # Only include chunks with meaningful similarity to avoid polluting context with irrelevant text
    SCORE_THRESHOLD = 0.30
    top = [item for item in top_raw if item[1] >= SCORE_THRESHOLD]

    log.info("[RAG] Chunks above threshold %.2f: %d / %d",
             SCORE_THRESHOLD, len(top), len(top_raw))
    for i, (content, score, meta) in enumerate(top):
        log.info("[RAG] Chunk %d | score=%.3f | file=%r | text=%r",
                 i + 1, score, meta.get("filename", "?"), content[:200])

    context_block = _format_retrieved_context(top) if top else ""
    if not context_block:
        log.info("[RAG] No chunks passed threshold — model will use general knowledge only.")

    system_prompt = build_system_prompt(
        assistant["name"],
        assistant.get("instructions") or "",
        course_title,
        context_block or None,
    )

    log.info("[RAG] System prompt context section (first 500 chars): %r",
             system_prompt[:500])

    history = ai_models.list_messages(chat_id)
    cap = config.CHAT_HISTORY_MESSAGE_LIMIT
    tail = history[-cap:] if cap > 0 else history

    api_messages: list[dict] = [{"role": "system", "content": system_prompt}]
    for m in tail:
        role = m["role"]
        if role in ("user", "assistant"):
            api_messages.append({"role": role, "content": m["content"]})

    model_name = _resolve_chat_model(assistant.get("model"))
    reply = chat_with_ollama(api_messages, model=model_name)
    ai_models.create_message(chat_id, "assistant", reply)
    return reply


# ---------------------------------------------------------------------------
# Documents (course-scoped, teacher-uploaded, member-readable)
# ---------------------------------------------------------------------------


def upload_course_document(
    course_id: str,
    filename: str,
    filepath: str,
    user_id: str,
    mime_type: str = "",
) -> dict:
    require_admin_or_teacher_in_course(user_id, course_id)

    max_bytes = max(1, config.MAX_DOCUMENT_SIZE_MB) * 1024 * 1024
    size = os.path.getsize(filepath)
    if size > max_bytes:
        raise ValueError(
            f"File is too large ({size / (1024 * 1024):.1f} MB). Maximum allowed is {config.MAX_DOCUMENT_SIZE_MB} MB."
        )

    try:
        text = extract_text_from_file(filepath, mime_type, filename)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Could not read this file: {e}") from e

    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("No text could be extracted for indexing (empty document).")

    embeddings = embed_texts(chunks)
    doc = ai_models.create_document(course_id, filename, filepath, user_id, mime_type)
    try:
        n = ai_models.insert_document_chunks(
            doc["id"],
            course_id,
            chunks,
            embeddings,
            config.OLLAMA_EMBED_MODEL,
        )
    except Exception:
        ai_models.delete_document(doc["id"])
        if os.path.isfile(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass
        raise

    return {
        "document": doc,
        "chunks_indexed": n,
        "embedding_model": config.OLLAMA_EMBED_MODEL,
        "embedding_status": "ok",
    }


def get_course_documents(course_id: str, user_id: str) -> list[dict]:
    require_course_access(user_id, course_id)
    return ai_models.list_documents_for_course(course_id)


def delete_course_document(document_id: str, user_id: str) -> bool:
    doc = ai_models.get_document(document_id)
    if doc is None:
        return False
    require_admin_or_teacher_in_course(user_id, doc["course_id"])
    path = doc.get("filepath") or ""
    ok = ai_models.delete_document(document_id)
    if ok and path and os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass
    return ok
