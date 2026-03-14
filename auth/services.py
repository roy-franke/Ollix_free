from auth.models import get_user_by_username
from core.config import DEMO_TEACHER_PASSWORD, DEMO_STUDENT_PASSWORD


def authenticate(username: str, password: str) -> dict | None:
    """Simplified local auth: validates username + role-based demo passwords."""
    user = get_user_by_username(username)
    if user is None:
        return None

    expected = DEMO_TEACHER_PASSWORD if user["role"] == "teacher" else DEMO_STUDENT_PASSWORD
    if password != expected:
        return None

    return user
