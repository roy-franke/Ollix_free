from core.database import get_db


class AccessDenied(Exception):
    pass


def is_course_teacher(user_id: str, course_id: str) -> bool:
    with get_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM course_teachers WHERE course_id = ? AND user_id = ?",
            (course_id, user_id),
        ).fetchone()
    return row is not None


def is_course_student(user_id: str, course_id: str) -> bool:
    with get_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM course_students WHERE course_id = ? AND user_id = ?",
            (course_id, user_id),
        ).fetchone()
    return row is not None


def is_course_member(user_id: str, course_id: str) -> bool:
    return is_course_teacher(user_id, course_id) or is_course_student(user_id, course_id)


def require_course_access(user_id: str, course_id: str) -> None:
    if not is_course_member(user_id, course_id):
        raise AccessDenied(f"User {user_id} is not a member of course {course_id}")


def require_teacher_access(user_id: str, course_id: str) -> None:
    if not is_course_teacher(user_id, course_id):
        raise AccessDenied(f"User {user_id} is not a teacher of course {course_id}")
