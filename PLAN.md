# Poster — Project Plan

## Goal

A small, low-maintenance tool that posts content to Reddit (and later other socials) on a daily schedule, running locally first.

**Key requirements:**
- Modular: content source, transform, and destination are independently swappable
- Flexible: content can be pulled from RSS/API, manually fed, or LLM-generated
- Simple to maintain and extend (new platforms, new sources)
- Local-first, portable (Docker), easy to move to a VM later

---

## Architecture: n8n + small custom service

Two local Docker services, wired with `docker-compose`:

```
docker-compose.yml
├── n8n              — scheduling, content sourcing, orchestration
└── poster-service   — Reddit auth, posting, dedupe/state
```

This split keeps orchestration (easy to change in a UI, no code needed) separate from posting logic (testable, portable, not tied to n8n forever).

---

## n8n (orchestration layer)

Runs via the official `n8nio/n8n` Docker image. The workflow is a JSON file committed to the repo and re-imported via the n8n UI.

**Workflow nodes:**
1. **Cron Trigger** — fires on schedule (e.g. daily at 09:00)
2. **Content source** (one of, swapped per use case):
   - `RSS Feed Read` node — pull items from a feed or external API
   - `Set` / `Manual` node — one-off manually provided content
   - Native **Anthropic/OpenAI node** — LLM-generated content
3. **Code node** — normalises whichever source's output into `{ title, body, url }`
4. **HTTP Request node** — `POST http://poster-service:8000/post/reddit` with the payload

---

## poster-service (posting + state layer)

Small FastAPI app in Python. Only custom code in the project.

**Responsibilities:**
- Receive a post payload from n8n
- Dedupe against SQLite history (skip if already posted)
- Call Reddit via PRAW and return the result (permalink or error)
- Support a `?dry_run=true` query param for safe testing

**Key files:**
```
service/
  app.py              # FastAPI app, POST /post/reddit endpoint
  reddit_client.py    # PRAW wrapper: auth + submit
  state.py            # SQLite dedupe + post history (mounted volume)
  Dockerfile
  pyproject.toml
tests/
  test_state.py       # unit tests for dedupe logic (no network)
```

---

## Repo layout

```
poster/
  docker-compose.yml
  .env.example                         # Reddit API creds, n8n basic auth
  n8n/
    workflows/
      daily-reddit-post.json           # exported n8n workflow
  service/
    app.py
    reddit_client.py
    state.py
    Dockerfile
    pyproject.toml
  tests/
    test_state.py
  PLAN.md
  README.md
```

---

## Extending later

| Want to add | Where to change |
|---|---|
| New content source (e.g. scraped API) | Add a node in n8n workflow |
| LLM rewrite/summarise step | Add Anthropic node before Code node in n8n |
| Post to Twitter/Mastodon/Bluesky | Add new endpoint to `poster-service` (`/post/twitter` etc.) |
| Move to a cloud VM | Copy `docker-compose.yml` + `.env` to the VM, run same stack |
| Multiple subreddits / targets | n8n splits into parallel HTTP Request nodes |

---

## Reddit API setup (when ready to code)

1. Create a "script" type app at reddit.com/prefs/apps
2. Note `client_id`, `client_secret`
3. Generate a refresh token (OAuth2 with `praw.Reddit` helper or manual flow)
4. Add all to `.env`

---

## Verification checklist (for when we code)

- [ ] `docker-compose up` → n8n UI at `localhost:5678`, service docs at `localhost:8000/docs`
- [ ] `curl -X POST localhost:8000/post/reddit?dry_run=true` with a sample payload
- [ ] `pytest tests/` passes (dedupe logic, no network needed)
- [ ] Import workflow JSON into n8n, execute manually with `dry_run=true`
- [ ] Live test against a private/throwaway subreddit
- [ ] Enable Cron trigger, confirm post appears next day
