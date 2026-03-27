from auth.models import get_user_by_username, create_user as _create_user, list_users as _list_users
from courses.access import require_admin
from core.config import DEMO_ADMIN_PASSWORD, DEMO_TEACHER_PASSWORD, DEMO_STUDENT_PASSWORD

VALID_ROLES = ("admin", "teacher", "student")


def _password_for_role(role: str) -> str:
    if role == "admin":
        return DEMO_ADMIN_PASSWORD
    if role == "teacher":
        return DEMO_TEACHER_PASSWORD
    return DEMO_STUDENT_PASSWORD


def authenticate(username: str, password: str) -> dict | None:
    """Simplified local auth: validates username + role-based demo passwords."""
    user = get_user_by_username(username)
    if user is None:
        return None

    expected = _password_for_role(user["role"])
    if password != expected:
        return None

    return user


def create_user_as_admin(
    admin_id: str,
    username: str,
    role: str,
    display_name: str = "",
    password_hash: str = "",
    student_group: str = "",
) -> dict:
    """Create a user. Admin only. For students, optional student_group (e.g. Biology) for roster cohorts."""
    require_admin(admin_id)
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}")
    if get_user_by_username(username) is not None:
        raise ValueError("Username already exists")
    return _create_user(username, role, display_name or username, password_hash, student_group)


def list_users_as_admin(admin_id: str, role: str | None = None) -> list[dict]:
    """List users, optionally filtered by role. Admin only."""
    require_admin(admin_id)
    return _list_users(role)
