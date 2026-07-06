"""
poster-service — FastAPI application.

Responsibilities:
- Route incoming HTTP requests.
- Orchestrate models, state, and reddit_client (all imported here, never cross-importing each other).
- Enforce business rules that span multiple layers (mutual exclusivity of url/body,
  dedup check before posting, dry-run short-circuit).

This module owns no Reddit logic, no SQLite logic, and no data-shape definitions.
"""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, Query

from models import RedditPostRequest, RedditPostResponse
from reddit_client import submit_link, submit_self
from state import StateDB


# ---------------------------------------------------------------------------
# Application lifecycle
# ---------------------------------------------------------------------------

_db: StateDB


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Open the state DB on startup and close it cleanly on shutdown."""
    global _db
    db_path = os.environ.get("STATE_DB_PATH", "/data/state.db")
    _db = StateDB(db_path)
    yield
    _db.close()


app = FastAPI(
    title="poster-service",
    description=(
        "Receives post payloads from n8n (or any caller) and publishes them "
        "to Reddit. Handles deduplication and supports dry-run mode."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.post("/post/reddit", response_model=RedditPostResponse)
def post_to_reddit(
    payload: RedditPostRequest,
    dry_run: bool = Query(False, description="When true, validate and dedupe but skip the actual Reddit submission."),
) -> RedditPostResponse:
    """
    Accept a post payload and publish it to Reddit.

    Business rules (enforced here, not in models or clients):
    - Exactly one of `url` or `body` must be provided.
    - Duplicate posts (same title + subreddit) are silently skipped.
    - `dry_run=true` returns early without touching Reddit or the state DB.
    """
    subreddit = payload.subreddit or os.environ.get("REDDIT_DEFAULT_SUBREDDIT", "test")

    # Rule: exactly one content field
    if payload.url is None and payload.body is None:
        raise HTTPException(status_code=422, detail="Provide either 'url' or 'body'.")
    if payload.url is not None and payload.body is not None:
        raise HTTPException(status_code=422, detail="Provide 'url' or 'body', not both.")

    # Dedupe: check before dry_run so callers see real behaviour
    if _db.already_posted(payload.title, subreddit):
        return RedditPostResponse(status="skipped", reason="Already posted to this subreddit.")

    # Dry-run: stop here, do not write to state DB (so repeated dry-runs work)
    if dry_run:
        return RedditPostResponse(status="dry_run", reason="dry_run=true — no submission made.")

    # Submit to Reddit
    try:
        if payload.url:
            permalink = submit_link(subreddit, payload.title, str(payload.url))
        else:
            permalink = submit_self(subreddit, payload.title, payload.body)  # type: ignore[arg-type]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    _db.record(payload.title, subreddit, permalink)
    return RedditPostResponse(status="posted", permalink=permalink)


@app.get("/history")
def get_history(
    limit: int = Query(50, ge=1, le=500, description="Number of most-recent posts to return."),
) -> list[dict]:
    """Return recent post history from the local state database."""
    return [dict(row) for row in _db.history(limit)]


@app.get("/health")
def health() -> dict:
    """Liveness probe used by docker-compose healthcheck."""
    return {"status": "ok"}
