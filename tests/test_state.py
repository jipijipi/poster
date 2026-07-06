"""
Unit tests for state.StateDB.

All tests use a temporary file-based SQLite DB (via pytest's tmp_path fixture)
so they are fully isolated and leave no state on disk.
No network access, no Reddit API calls.
"""

import sys
from pathlib import Path

import pytest

# Make the service package importable without installing it
sys.path.insert(0, str(Path(__file__).parent.parent / "service"))

from state import StateDB


@pytest.fixture()
def db(tmp_path: Path) -> StateDB:
    store = StateDB(tmp_path / "test.db")
    yield store
    store.close()


# ---------------------------------------------------------------------------
# Hash stability
# ---------------------------------------------------------------------------

def test_hash_is_deterministic():
    h1 = StateDB._hash("My Title", "python")
    h2 = StateDB._hash("My Title", "python")
    assert h1 == h2


def test_hash_differs_by_title():
    assert StateDB._hash("Title A", "python") != StateDB._hash("Title B", "python")


def test_hash_differs_by_subreddit():
    assert StateDB._hash("Title", "python") != StateDB._hash("Title", "javascript")


# ---------------------------------------------------------------------------
# already_posted
# ---------------------------------------------------------------------------

def test_fresh_db_not_posted(db: StateDB):
    assert db.already_posted("Some Title", "python") is False


def test_already_posted_after_record(db: StateDB):
    db.record("Some Title", "python", "https://reddit.com/r/python/comments/abc/")
    assert db.already_posted("Some Title", "python") is True


def test_case_insensitive_title_dedup(db: StateDB):
    db.record("My Title", "python", None)
    assert db.already_posted("my title", "python") is True
    assert db.already_posted("MY TITLE", "python") is True


def test_case_insensitive_subreddit_dedup(db: StateDB):
    db.record("My Title", "Python", None)
    assert db.already_posted("My Title", "python") is True


def test_different_subreddit_not_deduped(db: StateDB):
    db.record("My Title", "python", None)
    assert db.already_posted("My Title", "javascript") is False


# ---------------------------------------------------------------------------
# record idempotency
# ---------------------------------------------------------------------------

def test_record_is_idempotent(db: StateDB):
    """Recording the same post twice must not raise."""
    db.record("My Title", "python", None)
    db.record("My Title", "python", None)  # INSERT OR IGNORE — no exception


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------

def test_history_returns_rows(db: StateDB):
    db.record("Title A", "python", "https://reddit.com/a")
    db.record("Title B", "python", "https://reddit.com/b")
    db.record("Title C", "python", "https://reddit.com/c")
    rows = db.history()
    assert len(rows) == 3


def test_history_newest_first(db: StateDB):
    db.record("First", "python", None)
    db.record("Second", "python", None)
    rows = db.history()
    titles = [r["title"] for r in rows]
    assert titles[0] == "Second"
    assert titles[1] == "First"


def test_history_limit(db: StateDB):
    for i in range(5):
        db.record(f"Title {i}", "python", None)
    rows = db.history(limit=2)
    assert len(rows) == 2


def test_history_empty_on_fresh_db(db: StateDB):
    assert db.history() == []
