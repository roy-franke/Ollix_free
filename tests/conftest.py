from __future__ import annotations

import pytest


@pytest.fixture
def isolated_db(monkeypatch, tmp_path):
    """Fresh SQLite DB with demo seed data; does not touch project ollix.db."""
    db_path = tmp_path / "pytest.sqlite"
    monkeypatch.setattr("core.config.DATABASE_PATH", str(db_path))
    monkeypatch.setattr("core.database.DATABASE_PATH", str(db_path))

    from core.database import init_db, seed_demo_data

    init_db()
    seed_demo_data()
    return db_path
