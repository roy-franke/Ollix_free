from uuid import uuid4
from core.database import get_db, dict_from_row


# ---------------------------------------------------------------------------
# Course CRUD
# ---------------------------------------------------------------------------

def create_course(title: str, description: str, created_by: str) -> dict:
    course_id = str(uuid4())
    with get_db() as conn:
        conn.execute(
            "INSERT INTO courses (id, title, description, created_by) VALUES (?, ?, ?, ?)",
            (course_id, title, description, created_by),
        )
    return get_course(course_id)


def get_course(course_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    return dict_from_row(row)


def list_courses() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM courses ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def update_course(course_id: str, **kwargs) -> dict | None:
    allowed = {"title", "description"}
    fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
    if not fields:
        return get_course(course_id)
    sets = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [course_id]
    with get_db() as conn:
        conn.execute(
            f"UPDATE courses SET {sets}, updated_at = datetime('now') WHERE id = ?",
            values,
        )
    return get_course(course_id)


def delete_course(course_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Teacher assignment
# ---------------------------------------------------------------------------

def assign_teacher(course_id: str, user_id: str) -> bool:
    with get_db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO course_teachers (course_id, user_id) VALUES (?, ?)",
            (course_id, user_id),
        )
    return True


def remove_teacher(course_id: str, user_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute(
            "DELETE FROM course_teachers WHERE course_id = ? AND user_id = ?",
            (course_id, user_id),
        )
    return cur.rowcount > 0


def get_course_teachers(course_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT u.* FROM users u
               JOIN course_teachers ct ON u.id = ct.user_id
               WHERE ct.course_id = ?
               ORDER BY u.username""",
            (course_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Student enrollment
# ---------------------------------------------------------------------------

def assign_student(course_id: str, user_id: str) -> bool:
    """Insert enrollment row. Returns True if a new row was created, False if already enrolled."""
    with get_db() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO course_students (course_id, user_id) VALUES (?, ?)",
            (course_id, user_id),
        )
    return cur.rowcount > 0


def list_student_groups() -> list[dict]:
    """Distinct student_group labels across student users, with member count.

    Returns rows shaped like ``{"label": "Biology", "count": 12}`` ordered
    alphabetically by label. The original casing of the *first* user in each
    group is preserved as the canonical label; matching is case-insensitive
    so "Biology" and "biology" collapse into one bucket.
    """
    with get_db() as conn:
        rows = conn.execute(
            """SELECT trim(student_group) AS label, COUNT(*) AS count
               FROM users
               WHERE role = 'student'
                 AND student_group IS NOT NULL
                 AND trim(student_group) != ''
               GROUP BY lower(trim(student_group))
               ORDER BY label COLLATE NOCASE""",
        ).fetchall()
    return [{"label": r["label"], "count": r["count"]} for r in rows]


def list_students_in_group(group_label: str) -> list[dict]:
    """All student-role users whose student_group matches (case-insensitive, trimmed)."""
    raw = (group_label or "").strip()
    if not raw:
        return []
    key = raw.lower()
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM users WHERE role = 'student'
               AND lower(trim(COALESCE(student_group, ''))) = ?
               ORDER BY username""",
            (key,),
        ).fetchall()
    return [dict(r) for r in rows]


def assign_students_by_group(course_id: str, group_label: str) -> tuple[int, int, int]:
    """Bulk-enroll every student in the group. Returns (matched_count, newly_enrolled, already_enrolled)."""
    members = list_students_in_group(group_label)
    if not members:
        return 0, 0, 0
    new_c = 0
    already_c = 0
    for m in members:
        if assign_student(course_id, m["id"]):
            new_c += 1
        else:
            already_c += 1
    return len(members), new_c, already_c


def remove_student(course_id: str, user_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute(
            "DELETE FROM course_students WHERE course_id = ? AND user_id = ?",
            (course_id, user_id),
        )
    return cur.rowcount > 0


def get_course_students(course_id: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT u.* FROM users u
               JOIN course_students cs ON u.id = cs.user_id
               WHERE cs.course_id = ?
               ORDER BY u.username""",
            (course_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# User-centric queries
# ---------------------------------------------------------------------------

def get_courses_for_user(user_id: str) -> list[dict]:
    """Return all courses a user belongs to (as teacher or student)."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT DISTINCT c.* FROM courses c
               LEFT JOIN course_teachers ct ON c.id = ct.course_id
               LEFT JOIN course_students cs ON c.id = cs.course_id
               WHERE ct.user_id = ? OR cs.user_id = ?
               ORDER BY c.created_at DESC""",
            (user_id, user_id),
        ).fetchall()
    return [dict(r) for r in rows]
