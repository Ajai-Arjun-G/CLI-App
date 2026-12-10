from __future__ import annotations

import os
import sqlite3
from pathlib import Path

MIGRATIONS = [
    """
    CREATE TABLE goals (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        target_date TEXT,
        status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'done'))
    );
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY,
        goal_id INTEGER REFERENCES goals(id) ON DELETE SET NULL,
        title TEXT NOT NULL,
        points INTEGER NOT NULL CHECK (points >= 0),
        recurrence TEXT NOT NULL DEFAULT 'none' CHECK (recurrence IN ('none', 'daily', 'weekly')),
        due_date TEXT,
        active INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE completions (
        id INTEGER PRIMARY KEY,
        task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        completed_on TEXT NOT NULL,
        completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (task_id, completed_on)
    );
    CREATE TABLE notes (
        id INTEGER PRIMARY KEY,
        goal_id INTEGER REFERENCES goals(id) ON DELETE CASCADE,
        task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE ledger (
        id INTEGER PRIMARY KEY,
        day TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('task', 'purchase', 'bonus')),
        delta INTEGER NOT NULL,
        reason TEXT NOT NULL,
        goal_id INTEGER REFERENCES goals(id) ON DELETE SET NULL
    );
    CREATE TABLE prizes (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        cost INTEGER NOT NULL CHECK (cost > 0),
        stock INTEGER
    );
    CREATE TABLE purchases (
        id INTEGER PRIMARY KEY,
        prize_id INTEGER REFERENCES prizes(id) ON DELETE SET NULL,
        prize_name TEXT NOT NULL,
        cost INTEGER NOT NULL,
        purchased_on TEXT NOT NULL
    );
    CREATE INDEX idx_ledger_day ON ledger(day);
    CREATE INDEX idx_completions_on ON completions(completed_on);
    """,
    """
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    """
    ALTER TABLE goals ADD COLUMN horizon TEXT NOT NULL DEFAULT 'long' CHECK (horizon IN ('long', 'month', 'week'));
    ALTER TABLE goals ADD COLUMN stage TEXT NOT NULL DEFAULT 'todo' CHECK (stage IN ('todo', 'doing', 'done'));
    ALTER TABLE goals ADD COLUMN reward INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE goals ADD COLUMN rewarded INTEGER NOT NULL DEFAULT 0;
    UPDATE goals SET stage = 'done' WHERE status = 'done';
    UPDATE goals SET horizon = 'month', stage = 'doing', reward = 120 WHERE title = 'Get fit';
    UPDATE goals SET reward = 300 WHERE title = 'Learn Python';
    ALTER TABLE tasks ADD COLUMN doing_on TEXT;
    ALTER TABLE prizes ADD COLUMN icon TEXT NOT NULL DEFAULT 'gift';
    ALTER TABLE prizes ADD COLUMN description TEXT NOT NULL DEFAULT '';
    UPDATE prizes SET icon = 'coffee', description = 'A proper cafe coffee. Sit down, no laptop.' WHERE name = 'Coffee break';
    UPDATE prizes SET icon = 'movie', description = 'Pick any film, make snacks, phone on silent.' WHERE name = 'Movie night';
    UPDATE prizes SET icon = 'book', description = 'One new book from the shelf you keep eyeing.' WHERE name = 'New book';
    CREATE TABLE prize_comments (
        id INTEGER PRIMARY KEY,
        prize_id INTEGER NOT NULL REFERENCES prizes(id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    ALTER TABLE prizes ADD COLUMN saving INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE purchases ADD COLUMN used_on TEXT;
    ALTER TABLE ledger ADD COLUMN bonus_key TEXT;
    CREATE UNIQUE INDEX idx_ledger_bonus_key ON ledger(bonus_key) WHERE bonus_key IS NOT NULL;
    """,
]


def default_path() -> Path:
    override = os.environ.get("QUESTLOG_DB")
    if override:
        return Path(override)
    return Path.home() / ".questlog" / "questlog.db"


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open the database (":memory:" allowed) and apply pending migrations."""
    target = str(path) if path is not None else str(default_path())
    if target != ":memory:":
        Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript(script)
        conn.execute(f"PRAGMA user_version = {number}")
    conn.commit()
    return conn
