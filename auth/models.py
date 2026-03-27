from uuid import uuid4
from core.database import get_db, dict_from_row


def create_user(
    username: str,
    role: str,
    display_name: str = "",
    password_hash: str = "",
    student_group: str = "",
) -> dict:
    user_id = str(uuid4())
    sg = (student_group or "").strip() if role == "student" else ""
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (id, username, role, display_name, password_hash, student_group) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, username, role, display_name or username, password_hash, sg),
        )
    return get_user(user_id)


def get_user(user_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict_from_row(row)


def get_user_by_username(username: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    return dict_from_row(row)


def list_users(role: str | None = None) -> list[dict]:
    with get_db() as conn:
        if role:
            rows = conn.execute("SELECT * FROM users WHERE role = ? ORDER BY username", (role,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM users ORDER BY username").fetchall()
    return [dict(r) for r in rows]
