from core.database import get_db
from auth.models import get_user


class AccessDenied(Exception):
    """Raised when a user is not authorized for an action."""

    def __init__(self, message: str = "This action is not permitted."):
        super().__init__(message)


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
    """Allow admin (any course) or teacher/student member. Raises AccessDenied otherwise."""
    user = get_user(user_id)
    if user is not None and user.get("role") == "admin":
        return
    if not is_course_member(user_id, course_id):
        raise AccessDenied(f"User {user_id} is not a member of course {course_id}")


def require_teacher_access(user_id: str, course_id: str) -> None:
    if not is_course_teacher(user_id, course_id):
        raise AccessDenied(f"User {user_id} is not a teacher of course {course_id}")


def require_admin(user_id: str) -> None:
    """Require the user to have the admin role. Raises AccessDenied otherwise."""
    user = get_user(user_id)
    if user is None or user.get("role") != "admin":
        raise AccessDenied("This action requires administrator privileges.")


def require_role(user_id: str, allowed_roles: list[str]) -> None:
    """Require the user to have one of the allowed roles. Raises AccessDenied otherwise."""
    user = get_user(user_id)
    if user is None or user.get("role") not in allowed_roles:
        raise AccessDenied("This action is not permitted for your role.")


def require_admin_or_teacher_in_course(user_id: str, course_id: str) -> None:
    """Allow admin (any course) or teacher assigned to the course. Raises AccessDenied otherwise."""
    user = get_user(user_id)
    if user is None:
        raise AccessDenied("User not found.")
    if user.get("role") == "admin":
        return
    if user.get("role") == "teacher" and is_course_teacher(user_id, course_id):
        return
    raise AccessDenied("This action requires administrator or course teacher privileges.")
