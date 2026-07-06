"""
Unit tests for models.RedditPostRequest and RedditPostResponse.

Tests Pydantic v2 validation behaviour — no I/O, no network.
"""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).parent.parent / "service"))

from models import RedditPostRequest, RedditPostResponse


# ---------------------------------------------------------------------------
# RedditPostRequest — valid cases
# ---------------------------------------------------------------------------

def test_valid_link_post():
    req = RedditPostRequest(title="Hello", url="https://example.com")
    assert req.url is not None
    assert req.body is None


def test_valid_self_post():
    req = RedditPostRequest(title="Hello", body="Some content here")
    assert req.body == "Some content here"
    assert req.url is None


def test_subreddit_is_optional():
    req = RedditPostRequest(title="Hello", body="Content")
    assert req.subreddit is None


def test_both_fields_none_is_valid_model():
    """The model itself allows both None — mutual exclusivity is enforced in app.py."""
    req = RedditPostRequest(title="Hello")
    assert req.url is None
    assert req.body is None


# ---------------------------------------------------------------------------
# RedditPostRequest — validation errors
# ---------------------------------------------------------------------------

def test_title_too_long():
    with pytest.raises(ValidationError):
        RedditPostRequest(title="x" * 301, body="Content")


def test_title_empty():
    with pytest.raises(ValidationError):
        RedditPostRequest(title="", body="Content")


def test_invalid_url():
    with pytest.raises(ValidationError):
        RedditPostRequest(title="Hello", url="not-a-url")


def test_missing_title():
    with pytest.raises(ValidationError):
        RedditPostRequest(body="Content")


# ---------------------------------------------------------------------------
# RedditPostResponse
# ---------------------------------------------------------------------------

def test_response_posted():
    r = RedditPostResponse(status="posted", permalink="https://reddit.com/r/test/abc")
    assert r.status == "posted"
    assert r.permalink is not None


def test_response_skipped():
    r = RedditPostResponse(status="skipped", reason="Already posted.")
    assert r.status == "skipped"
    assert r.reason == "Already posted."
    assert r.permalink is None


def test_response_dry_run():
    r = RedditPostResponse(status="dry_run", reason="dry_run=true")
    assert r.status == "dry_run"


def test_response_invalid_status():
    with pytest.raises(ValidationError):
        RedditPostResponse(status="invalid_status")
