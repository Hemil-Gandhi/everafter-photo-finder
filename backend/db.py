"""SQLite storage for photos, face embeddings, and settings."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS photos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    drive_id      TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    md5           TEXT,
    mime_type     TEXT,
    folder        TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'pending',
    error         TEXT,
    width         INTEGER,
    height        INTEGER,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS faces (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_id  INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    embedding BLOB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_faces_photo ON faces(photo_id);
CREATE INDEX IF NOT EXISTS idx_photos_status ON photos(status);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    config.ensure_dirs()
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.executescript(SCHEMA)


def get_setting(key: str, default: str | None = None) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def delete_setting(key: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM settings WHERE key = ?", (key,))


def set_settings(values: dict[str, str]) -> None:
    with get_conn() as conn:
        conn.executemany(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            list(values.items()),
        )


def get_settings(*keys: str) -> dict[str, str | None]:
    if not keys:
        return {}
    placeholders = ",".join("?" for _ in keys)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT key, value FROM settings WHERE key IN ({placeholders})", keys
        ).fetchall()
    found = {row["key"]: row["value"] for row in rows}
    return {key: found.get(key) for key in keys}


def session_secret() -> str:
    if config.SESSION_SECRET_ENV:
        return config.SESSION_SECRET_ENV
    secret = get_setting("session_secret")
    if not secret:
        import secrets

        secret = secrets.token_urlsafe(48)
        set_setting("session_secret", secret)
    return secret


def reset_processing() -> None:
    """A crash/restart must not leave photos stuck in 'processing'."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE photos SET status = 'pending', error = NULL, updated_at = ? "
            "WHERE status = 'processing'",
            (utcnow(),),
        )


def photo_stats() -> dict[str, int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM photos GROUP BY status"
        ).fetchall()
        faces = conn.execute("SELECT COUNT(*) AS n FROM faces").fetchone()["n"]
    by_status = {row["status"]: row["n"] for row in rows}
    total = sum(by_status.values())
    return {
        "total": total,
        "ready": by_status.get("ready", 0),
        "pending": by_status.get("pending", 0),
        "processing": by_status.get("processing", 0),
        "failed": by_status.get("failed", 0),
        "faces": faces,
        "cached": by_status.get("ready", 0),
    }


def get_photo(photo_id: int) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM photos WHERE id = ?", (photo_id,)).fetchone()


def get_photos(photo_ids: list[int]) -> list[sqlite3.Row]:
    if not photo_ids:
        return []
    placeholders = ",".join("?" for _ in photo_ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM photos WHERE id IN ({placeholders})", photo_ids
        ).fetchall()
    order = {photo_id: index for index, photo_id in enumerate(photo_ids)}
    return sorted(rows, key=lambda row: order.get(row["id"], len(order)))


def face_rows_for_search() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            """
            SELECT f.photo_id, f.embedding,
                   p.name, p.folder, p.width, p.height
            FROM faces f
            JOIN photos p ON p.id = f.photo_id
            WHERE p.status = 'ready'
            """
        ).fetchall()


def clear_photo_data() -> None:
    """Delete all embeddings/photos, keeping folder and Google credentials."""
    with get_conn() as conn:
        conn.execute("DELETE FROM faces")
        conn.execute("DELETE FROM photos")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('faces', 'photos')")


def clear_cache_files() -> None:
    for directory in (config.THUMBS_DIR, config.PREVIEWS_DIR):
        if not directory.exists():
            continue
        for path in directory.glob("*.jpg"):
            try:
                path.unlink()
            except OSError:
                pass


def remove_photo_cache(photo_id: int) -> None:
    remove_paths(
        config.THUMBS_DIR / f"{photo_id}.jpg",
        config.PREVIEWS_DIR / f"{photo_id}.jpg",
    )


def remove_paths(*paths: Path) -> None:
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
