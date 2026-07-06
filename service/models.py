"""
Data shapes for the poster-service API.

All models are pure Pydantic v2 definitions — no business logic, no imports
from other project modules. Every layer above this file depends on these types.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field, HttpUrl


class RedditPostRequest(BaseModel):
    """Payload sent by n8n (or any caller) to POST /post/reddit."""

    title: str = Field(..., min_length=1, max_length=300)
    body: Optional[str] = Field(None, description="Self-post body text. Mutually exclusive with url.")
    url: Optional[HttpUrl] = Field(None, description="Link URL for a link post. Mutually exclusive with body.")
    subreddit: Optional[str] = Field(None, description="Target subreddit. Falls back to REDDIT_DEFAULT_SUBREDDIT env var.")


class RedditPostResponse(BaseModel):
    """Result returned by POST /post/reddit."""

    status: Literal["posted", "skipped", "dry_run"]
    permalink: Optional[str] = Field(None, description="Full Reddit URL. Set only when status='posted'.")
    reason: Optional[str] = Field(None, description="Human-readable explanation for 'skipped' or 'dry_run' status.")
