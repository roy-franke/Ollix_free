from courses.access import require_course_access, require_teacher_access, require_admin_or_teacher_in_course
from ai import models as ai_models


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


def add_message_to_chat(chat_id: str, user_id: str, role: str, content: str) -> dict:
    chat = ai_models.get_chat(chat_id)
    if chat is None:
        raise ValueError("Chat not found")
    require_course_access(user_id, chat["course_id"])
    if role == "user" and chat["user_id"] != user_id:
        raise ValueError("Cannot post user messages to another user's chat")
    return ai_models.create_message(chat_id, role, content)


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
    return ai_models.create_document(course_id, filename, filepath, user_id, mime_type)


def get_course_documents(course_id: str, user_id: str) -> list[dict]:
    require_course_access(user_id, course_id)
    return ai_models.list_documents_for_course(course_id)


def delete_course_document(document_id: str, user_id: str) -> bool:
    doc = ai_models.get_document(document_id)
    if doc is None:
        return False
    require_admin_or_teacher_in_course(user_id, doc["course_id"])
    return ai_models.delete_document(document_id)
