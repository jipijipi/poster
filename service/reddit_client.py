"""
Reddit API client — authentication and post submission only.

Responsibilities:
- Build an authenticated praw.Reddit instance from environment variables.
- Submit link posts and self (text) posts.
- Return the full Reddit permalink on success.

No state, no HTTP server concerns, no deduplication logic lives here.
Exceptions from PRAW propagate to the caller (app.py) for HTTP-layer handling.
"""

import os

import praw
from praw.models import Submission


def _build_reddit() -> praw.Reddit:
    """
    Construct a Reddit instance from environment variables.

    Called on every submission (not cached at module level) so that:
    - OAuth sessions never go stale between infrequent posts.
    - Runtime env-var overrides work without restarting the service.

    Required env vars:
        REDDIT_CLIENT_ID      — from reddit.com/prefs/apps (script app)
        REDDIT_CLIENT_SECRET  — from reddit.com/prefs/apps
        REDDIT_REFRESH_TOKEN  — obtained via OAuth2 authorisation flow
        REDDIT_USER_AGENT     — identifies your app to Reddit's API
    """
    return praw.Reddit(
        client_id=os.environ["REDDIT_CLIENT_ID"],
        client_secret=os.environ["REDDIT_CLIENT_SECRET"],
        refresh_token=os.environ["REDDIT_REFRESH_TOKEN"],
        user_agent=os.environ.get("REDDIT_USER_AGENT", "poster/1.0"),
    )


def submit_link(subreddit: str, title: str, url: str) -> str:
    """Submit a link post and return its full permalink."""
    reddit = _build_reddit()
    submission: Submission = reddit.subreddit(subreddit).submit(title=title, url=str(url))
    return f"https://www.reddit.com{submission.permalink}"


def submit_self(subreddit: str, title: str, body: str) -> str:
    """Submit a self (text) post and return its full permalink."""
    reddit = _build_reddit()
    submission: Submission = reddit.subreddit(subreddit).submit(title=title, selftext=body)
    return f"https://www.reddit.com{submission.permalink}"
