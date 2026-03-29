import sqlite3
from contextlib import contextmanager
from core.config import DATABASE_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'teacher', 'student')),
    display_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    student_group TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS courses (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS course_teachers (
    course_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (course_id, user_id),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS course_students (
    course_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    enrolled_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (course_id, user_id),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assistants (
    id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL,
    name TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT 'gpt-3.5-turbo',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS chats (
    id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL,
    assistant_id TEXT,
    user_id TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT 'New Chat',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (assistant_id) REFERENCES assistants(id) ON DELETE SET NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT '',
    uploaded_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_courses_created_by ON courses(created_by);
CREATE INDEX IF NOT EXISTS idx_course_teachers_user ON course_teachers(user_id);
CREATE INDEX IF NOT EXISTS idx_course_students_user ON course_students(user_id);
CREATE INDEX IF NOT EXISTS idx_assistants_course ON assistants(course_id);
CREATE INDEX IF NOT EXISTS idx_chats_course ON chats(course_id);
CREATE INDEX IF NOT EXISTS idx_chats_user ON chats(user_id);
CREATE INDEX IF NOT EXISTS idx_chats_assistant ON chats(assistant_id);
CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id);
CREATE INDEX IF NOT EXISTS idx_documents_course ON documents(course_id);

CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding_json TEXT NOT NULL,
    embedding_model TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_course ON document_chunks(course_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_document ON document_chunks(document_id);
"""


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def dict_from_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return dict(row)


def _migrate_users_role_constraint(conn):
    """Migrate users table to support admin role (SQLite cannot ALTER CHECK)."""
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("""
            CREATE TABLE users_new (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'teacher', 'student')),
                display_name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL DEFAULT '',
                student_group TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.execute(
            "INSERT INTO users_new (id, username, role, display_name, password_hash, student_group, created_at) "
            "SELECT id, username, role, display_name, password_hash, '', created_at FROM users"
        )
        conn.execute("DROP TABLE users")
        conn.execute("ALTER TABLE users_new RENAME TO users")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def _ensure_user_student_group_column(conn) -> None:
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "student_group" in cols:
        return
    conn.execute("ALTER TABLE users ADD COLUMN student_group TEXT NOT NULL DEFAULT ''")


def _needs_role_migration(conn) -> bool:
    """Check if users table has old role constraint (teacher/student only)."""
    cursor = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'")
    row = cursor.fetchone()
    if row is None:
        return False
    sql = row[0] or ""
    return "'admin'" not in sql


def _ensure_document_chunks_table(conn: sqlite3.Connection) -> None:
    """Idempotent: create document_chunks for existing databases that predate RAG."""
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='document_chunks'",
    ).fetchone()
    if row is not None:
        return
    conn.executescript(
        """
        CREATE TABLE document_chunks (
            id TEXT PRIMARY KEY,
            document_id TEXT NOT NULL,
            course_id TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT NOT NULL,
            embedding_model TEXT NOT NULL DEFAULT '',
            metadata_json TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
            FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_document_chunks_course ON document_chunks(course_id);
        CREATE INDEX IF NOT EXISTS idx_document_chunks_document ON document_chunks(document_id);
        """
    )


def init_db():
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)
        if _needs_role_migration(conn):
            _migrate_users_role_constraint(conn)
        _ensure_user_student_group_column(conn)
        _ensure_document_chunks_table(conn)


def seed_demo_data():
    """Seed default users and a demo course if the DB is empty. Ensures admin exists for migrated DBs."""
    from uuid import uuid4

    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        admin_exists = conn.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone() is not None

        if count == 0:
            teacher_id = str(uuid4())
            student_id = str(uuid4())
            admin_id = str(uuid4())
            course_id = str(uuid4())
            assistant_id = str(uuid4())

            conn.execute(
                "INSERT INTO users (id, username, role, display_name, password_hash, student_group) VALUES (?, ?, ?, ?, ?, ?)",
                (admin_id, "admin1", "admin", "Demo Admin", "", ""),
            )
            conn.execute(
                "INSERT INTO users (id, username, role, display_name, password_hash, student_group) VALUES (?, ?, ?, ?, ?, ?)",
                (teacher_id, "teacher1", "teacher", "Demo Teacher", "", ""),
            )
            conn.execute(
                "INSERT INTO users (id, username, role, display_name, password_hash, student_group) VALUES (?, ?, ?, ?, ?, ?)",
                (student_id, "student1", "student", "Demo Student", "", "Biology"),
            )

            conn.execute(
                "INSERT INTO courses (id, title, description, created_by) VALUES (?, ?, ?, ?)",
                (course_id, "Introduction to AI", "A foundational course on artificial intelligence concepts.", teacher_id),
            )
            conn.execute(
                "INSERT INTO course_teachers (course_id, user_id) VALUES (?, ?)",
                (course_id, teacher_id),
            )
            conn.execute(
                "INSERT INTO course_students (course_id, user_id) VALUES (?, ?)",
                (course_id, student_id),
            )

            conn.execute(
                "INSERT INTO assistants (id, course_id, name, instructions, created_by) VALUES (?, ?, ?, ?, ?)",
                (assistant_id, course_id, "AI Tutor", "You are a helpful AI tutor for this course.", teacher_id),
            )
        elif not admin_exists:
            admin_id = str(uuid4())
            conn.execute(
                "INSERT INTO users (id, username, role, display_name, password_hash, student_group) VALUES (?, ?, ?, ?, ?, ?)",
                (admin_id, "admin1", "admin", "Demo Admin", "", ""),
            )
