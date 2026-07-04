from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Dict, List, Optional
from uuid import uuid4

from chainlit.data.base import BaseDataLayer
from chainlit.types import PageInfo, PaginatedResponse, Pagination, ThreadFilter
from chainlit.user import PersistedUser, User

from core.database import get_db

if TYPE_CHECKING:
    from chainlit.element import ElementDict
    from chainlit.step import StepDict
    from chainlit.types import ThreadDict


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_cl_tables() -> None:
    """Create Chainlit-specific tables if they don't exist."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cl_threads (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                name TEXT DEFAULT 'Chat',
                metadata_json TEXT DEFAULT '{}',
                tags_json TEXT DEFAULT '[]',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cl_steps (
                id TEXT PRIMARY KEY,
                thread_id TEXT,
                type TEXT DEFAULT 'undefined',
                name TEXT DEFAULT '',
                input TEXT DEFAULT '',
                output TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (thread_id) REFERENCES cl_threads(id) ON DELETE CASCADE
            )
        """)


class OllixDataLayer(BaseDataLayer):
    """SQLite-backed Chainlit data layer for Ollix."""

    # ── Users ──────────────────────────────────────────────────────────────

    async def get_user(self, identifier: str) -> Optional[PersistedUser]:
        with get_db() as conn:
            row = conn.execute(
                "SELECT id, username, display_name, created_at FROM users WHERE username = ?",
                (identifier,),
            ).fetchone()
        if row is None:
            return None
        return PersistedUser(
            id=row["id"],
            identifier=row["username"],
            display_name=row["display_name"] or row["username"],
            createdAt=row["created_at"] or _now_iso(),
        )

    async def create_user(self, user: User) -> Optional[PersistedUser]:
        return await self.get_user(user.identifier)

    # ── Threads ─────────────────────────────────────────────────────────────

    async def get_thread_author(self, thread_id: str) -> str:
        with get_db() as conn:
            row = conn.execute(
                """SELECT u.username FROM cl_threads t
                   JOIN users u ON u.id = t.user_id
                   WHERE t.id = ?""",
                (thread_id,),
            ).fetchone()
        return row["username"] if row else ""

    async def list_threads(
        self, pagination: Pagination, filters: ThreadFilter
    ) -> PaginatedResponse:
        user_id = filters.userId
        search = filters.search or ""
        limit = pagination.first
        offset = int(pagination.cursor) if pagination.cursor else 0
        with get_db() as conn:
            if search:
                rows = conn.execute(
                    """SELECT t.id, t.name, t.user_id, t.metadata_json, t.tags_json,
                              t.created_at, t.updated_at, u.username
                       FROM cl_threads t LEFT JOIN users u ON u.id = t.user_id
                       WHERE t.user_id = ? AND t.name LIKE ?
                       ORDER BY t.updated_at DESC LIMIT ? OFFSET ?""",
                    (user_id, f"%{search}%", limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT t.id, t.name, t.user_id, t.metadata_json, t.tags_json,
                              t.created_at, t.updated_at, u.username
                       FROM cl_threads t LEFT JOIN users u ON u.id = t.user_id
                       WHERE t.user_id = ?
                       ORDER BY t.updated_at DESC LIMIT ? OFFSET ?""",
                    (user_id, limit, offset),
                ).fetchall()
        threads = []
        for r in rows:
            threads.append({
                "id": r["id"],
                "name": r["name"] or "Chat",
                "createdAt": r["created_at"],
                "userId": r["user_id"],
                "userIdentifier": r["username"],
                "tags": json.loads(r["tags_json"] or "[]"),
                "metadata": json.loads(r["metadata_json"] or "{}"),
                "steps": [],
                "elements": [],
            })
        has_next = len(threads) == limit
        next_cursor = str(offset + limit) if has_next else None
        return PaginatedResponse(
            data=threads,
            pageInfo=PageInfo(hasNextPage=has_next, startCursor=None, endCursor=next_cursor),
        )

    async def get_thread(self, thread_id: str) -> Optional["ThreadDict"]:
        with get_db() as conn:
            t = conn.execute(
                """SELECT t.id, t.name, t.user_id, t.metadata_json, t.tags_json,
                          t.created_at, u.username
                   FROM cl_threads t LEFT JOIN users u ON u.id = t.user_id
                   WHERE t.id = ?""",
                (thread_id,),
            ).fetchone()
            if t is None:
                return None
            steps = conn.execute(
                "SELECT * FROM cl_steps WHERE thread_id = ? ORDER BY created_at ASC",
                (thread_id,),
            ).fetchall()
        step_dicts = [
            {
                "id": s["id"],
                "threadId": thread_id,
                "type": s["type"],
                "name": s["name"],
                "input": s["input"],
                "output": s["output"],
                "createdAt": s["created_at"],
                "metadata": json.loads(s["metadata_json"] or "{}"),
            }
            for s in steps
        ]
        return {
            "id": t["id"],
            "name": t["name"] or "Chat",
            "createdAt": t["created_at"],
            "userId": t["user_id"],
            "userIdentifier": t["username"],
            "tags": json.loads(t["tags_json"] or "[]"),
            "metadata": json.loads(t["metadata_json"] or "{}"),
            "steps": step_dicts,
            "elements": [],
        }

    async def create_thread(self, thread: "ThreadDict"):
        meta = thread.get("metadata") or {}
        with get_db() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO cl_threads
                   (id, user_id, name, metadata_json, tags_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    thread["id"],
                    thread.get("userId"),
                    thread.get("name") or "Chat",
                    json.dumps(meta),
                    json.dumps(thread.get("tags") or []),
                    thread.get("createdAt") or _now_iso(),
                ),
            )

    async def update_thread(
        self,
        thread_id: str,
        name: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
    ):
        sets = ["updated_at = datetime('now')"]
        vals: list = []
        if name is not None:
            sets.append("name = ?")
            vals.append(name)
        if user_id is not None:
            sets.append("user_id = ?")
            vals.append(user_id)
        if metadata is not None:
            sets.append("metadata_json = ?")
            vals.append(json.dumps(metadata))
        if tags is not None:
            sets.append("tags_json = ?")
            vals.append(json.dumps(tags))
        vals.append(thread_id)
        with get_db() as conn:
            conn.execute(f"UPDATE cl_threads SET {', '.join(sets)} WHERE id = ?", vals)

    async def delete_thread(self, thread_id: str):
        with get_db() as conn:
            conn.execute("DELETE FROM cl_threads WHERE id = ?", (thread_id,))

    # ── Steps ───────────────────────────────────────────────────────────────

    async def create_step(self, step_dict: "StepDict"):
        with get_db() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO cl_steps
                   (id, thread_id, type, name, input, output, metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    step_dict.get("id") or str(uuid4()),
                    step_dict.get("threadId"),
                    step_dict.get("type", "undefined"),
                    step_dict.get("name", ""),
                    step_dict.get("input", ""),
                    step_dict.get("output", ""),
                    json.dumps(step_dict.get("metadata") or {}),
                    step_dict.get("createdAt") or _now_iso(),
                ),
            )
            if step_dict.get("threadId"):
                conn.execute(
                    "UPDATE cl_threads SET updated_at = datetime('now') WHERE id = ?",
                    (step_dict["threadId"],),
                )

    async def update_step(self, step_dict: "StepDict"):
        sid = step_dict.get("id")
        if not sid:
            return
        sets = ["output = ?"]
        vals: list = [step_dict.get("output", "")]
        if "input" in step_dict:
            sets.append("input = ?")
            vals.append(step_dict["input"])
        if "metadata" in step_dict:
            sets.append("metadata_json = ?")
            vals.append(json.dumps(step_dict["metadata"]))
        vals.append(sid)
        with get_db() as conn:
            conn.execute(f"UPDATE cl_steps SET {', '.join(sets)} WHERE id = ?", vals)

    async def delete_step(self, step_id: str):
        with get_db() as conn:
            conn.execute("DELETE FROM cl_steps WHERE id = ?", (step_id,))

    # ── Elements (not persisted) ──────────────────────────────────────────────

    async def create_element(self, element):
        pass

    async def get_element(self, thread_id: str, element_id: str) -> Optional["ElementDict"]:
        return None

    async def delete_element(self, element_id: str, thread_id: Optional[str] = None):
        pass

    # ── Feedback (no-op) ─────────────────────────────────────────────────────

    async def upsert_feedback(self, feedback) -> str:
        return str(uuid4())

    async def delete_feedback(self, feedback_id: str) -> bool:
        return True

    # ── Favorites (no-op) ────────────────────────────────────────────────────

    async def get_favorite_steps(self, user_id: str) -> list:
        return []

    # ── Misc ──────────────────────────────────────────────────────────────────

    async def build_debug_url(self) -> str:
        return ""

    async def close(self) -> None:
        pass
