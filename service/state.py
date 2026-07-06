"""
SQLite-backed post history and deduplication.

Responsibilities:
- Create and migrate the posts table on first run.
- Determine whether a (title, subreddit) pair has already been posted.
- Record successful posts so future runs skip them.
- Expose recent post history for the /history endpoint.

No HTTP, no Reddit, no business logic lives here.
"""

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union


_SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash  TEXT    NOT NULL UNIQUE,
    title         TEXT    NOT NULL,
    subreddit     TEXT    NOT NULL,
    posted_at     TEXT    NOT NULL,
    permalink     TEXT
);
CREATE INDEX IF NOT EXISTS idx_content_hash ON posts (content_hash);
"""


class StateDB:
    """Thread-safe SQLite wrapper for post deduplication and history."""

    def __init__(self, db_path: Union[str, Path] = "/data/state.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False is safe: this is a single-process service
        # where FastAPI's thread pool handles sync endpoints.
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _hash(title: str, subreddit: str) -> str:
        """Stable content fingerprint: sha256 of normalised title + subreddit."""
        key = f"{title.lower().strip()}::{subreddit.lower().strip()}"
        return hashlib.sha256(key.encode()).hexdigest()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def already_posted(self, title: str, subreddit: str) -> bool:
        """Return True if this (title, subreddit) pair exists in history."""
        h = self._hash(title, subreddit)
        row = self._conn.execute(
            "SELECT id FROM posts WHERE content_hash = ?", (h,)
        ).fetchone()
        return row is not None

    def record(self, title: str, subreddit: str, permalink: Optional[str]) -> None:
        """Persist a successful post. INSERT OR IGNORE makes this idempotent."""
        h = self._hash(title, subreddit)
        self._conn.execute(
            "INSERT OR IGNORE INTO posts "
            "(content_hash, title, subreddit, posted_at, permalink) "
            "VALUES (?, ?, ?, ?, ?)",
            (h, title, subreddit, datetime.now(timezone.utc).isoformat(), permalink),
        )
        self._conn.commit()

    def history(self, limit: int = 50) -> list[sqlite3.Row]:
        """Return the most recent posts, newest first."""
        return self._conn.execute(
            "SELECT * FROM posts ORDER BY posted_at DESC LIMIT ?", (limit,)
        ).fetchall()

    def close(self) -> None:
        self._conn.close()
