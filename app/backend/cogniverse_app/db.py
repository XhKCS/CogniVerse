"""SQLite schema and small transaction helpers.

The application database is deliberately separate from experiment JSONL files:
user uploads, notes and edits must never become experimental ground truth.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 4

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    id TEXT PRIMARY KEY,
    storage_key TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    mime TEXT NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    image_id TEXT NOT NULL REFERENCES images(id) ON DELETE RESTRICT,
    status TEXT NOT NULL,
    requested_models_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    error_code TEXT
);
CREATE TABLE IF NOT EXISTS predictions (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    model_id TEXT NOT NULL,
    revision TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    raw_output TEXT NOT NULL DEFAULT '',
    latex_pred TEXT NOT NULL DEFAULT '',
    latency_ms REAL,
    error_code TEXT,
    error_message TEXT,
    finish_reason TEXT,
    renderable INTEGER,
    generated_tokens INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(job_id, model_id)
);
CREATE TABLE IF NOT EXISTS notes (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    content_md TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS note_items (
    id TEXT PRIMARY KEY,
    note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    prediction_id TEXT REFERENCES predictions(id) ON DELETE SET NULL,
    source TEXT NOT NULL,
    edited_latex TEXT NOT NULL,
    sort_order INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_predictions_job ON predictions(job_id);
CREATE INDEX IF NOT EXISTS idx_note_items_note ON note_items(note_id, sort_order);
CREATE TABLE IF NOT EXISTS photo_formulas (
    id TEXT PRIMARY KEY,
    seq INTEGER NOT NULL UNIQUE,
    latex_raw TEXT NOT NULL,
    latex_target TEXT NOT NULL,
    category TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS photo_samples (
    id TEXT PRIMARY KEY,
    formula_id TEXT NOT NULL UNIQUE REFERENCES photo_formulas(id) ON DELETE CASCADE,
    image_id TEXT NOT NULL REFERENCES images(id) ON DELETE RESTRICT,
    writer_id TEXT NOT NULL,
    status TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    capture_meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_photo_samples_status ON photo_samples(status);
CREATE INDEX IF NOT EXISTS idx_photo_formulas_seq ON photo_formulas(seq);
CREATE TABLE IF NOT EXISTS e3_reviews (
    review_id TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    error_types_json TEXT NOT NULL DEFAULT '[]',
    simplification_or_correction TEXT NOT NULL DEFAULT 'not_observed',
    script_attachment TEXT NOT NULL DEFAULT 'not_observed',
    denominator_scope TEXT NOT NULL DEFAULT 'not_observed',
    data_issue TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT 'pending',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(review_id, reviewer)
);
CREATE INDEX IF NOT EXISTS idx_e3_reviews_reviewer ON e3_reviews(reviewer);
"""


def now() -> str:
    return datetime.now(UTC).isoformat()


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _migrate_notes_content(connection: sqlite3.Connection) -> None:
    """Add content_md to a v1 database and backfill legacy formula items."""
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(notes)").fetchall()
    }
    if "content_md" not in columns:
        connection.execute(
            "ALTER TABLE notes ADD COLUMN content_md TEXT NOT NULL DEFAULT ''"
        )
    legacy = connection.execute(
        "SELECT id, name, content_md FROM notes WHERE content_md = ''"
    ).fetchall()
    for row in legacy:
        items = connection.execute(
            "SELECT edited_latex FROM note_items WHERE note_id = ? "
            "ORDER BY sort_order, created_at",
            (row["id"],),
        ).fetchall()
        if not items:
            continue
        body = "\n\n".join(f"$$\n{item['edited_latex']}\n$$" for item in items)
        connection.execute(
            "UPDATE notes SET content_md = ? WHERE id = ?", (body, row["id"])
        )


def init_db(path: Path) -> None:
    with connect(path) as connection:
        connection.executescript(SCHEMA)
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("Database schema is newer than this application")
        if version < SCHEMA_VERSION:
            _migrate_notes_content(connection)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


@contextmanager
def transaction(path: Path):
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


@contextmanager
def reader(path: Path):
    connection = connect(path)
    try:
        yield connection
    finally:
        connection.close()
