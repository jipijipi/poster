# poster

A small, modular tool for posting content to Reddit on a schedule.
Built on two local Docker services: **n8n** for scheduling and content orchestration, and a custom **poster-service** FastAPI app for Reddit auth, deduplication, and submission.

---

## Architecture

```
docker-compose.yml
├── n8n              — Cron trigger · RSS ingestion · content normalisation · HTTP dispatch
└── poster-service   — Reddit auth (PRAW) · deduplication (SQLite) · POST /post/reddit
```

Responsibilities are strictly separated:

| Layer | What it owns | What it ignores |
|---|---|---|
| `models.py` | Data shapes (Pydantic) | Everything else |
| `state.py` | SQLite read/write/dedupe | HTTP, Reddit |
| `reddit_client.py` | PRAW auth + submit | State, HTTP |
| `app.py` | Routing + business rules | SQLite details, PRAW details |
| n8n workflow | Scheduling + content sources | How Reddit posting works |

---

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) + Docker Compose
- A Reddit account and a [script-type app](https://www.reddit.com/prefs/apps) (free)

---

## Setup

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your Reddit credentials and n8n password
```

### 2. Get a Reddit refresh token

Register a **script** app at <https://www.reddit.com/prefs/apps>, then run the PRAW OAuth helper:

```python
import praw, webbrowser

reddit = praw.Reddit(
    client_id="YOUR_CLIENT_ID",
    client_secret="YOUR_CLIENT_SECRET",
    redirect_uri="http://localhost:8080",
    user_agent="poster/1.0",
)
url = reddit.auth.url(scopes=["submit"], state="poster", duration="permanent")
webbrowser.open(url)
# Paste the `code` param from the redirect URL:
print(reddit.auth.authorize("PASTE_CODE_HERE"))
```

Copy the printed refresh token into `.env` as `REDDIT_REFRESH_TOKEN`.

### 3. Start the stack

```bash
docker-compose up --build
```

- n8n UI → <http://localhost:5678> (login with `N8N_BASIC_AUTH_USER` / `N8N_BASIC_AUTH_PASSWORD`)
- poster-service API docs → <http://localhost:8000/docs>

### 4. Import the n8n workflow

1. Open n8n → **Workflows → Import from file**
2. Select `n8n/workflows/daily-reddit-post.json`
3. Update the **RSS Feed** node URL to your feed
4. Set `dry_run` to `true` in the **POST to poster-service** query params
5. Click **Execute workflow** to test end-to-end without posting
6. Switch `dry_run` to `false` and **Activate** the workflow

---

## Testing

```bash
# Install dev dependencies (one-time)
pip install -e "service/[dev]"

# Run all tests (no network, no Reddit API needed)
pytest tests/ -v
```

---

## Manual dry-run

```bash
curl -s -X POST "http://localhost:8000/post/reddit?dry_run=true" \
  -H "Content-Type: application/json" \
  -d '{"title": "Test post", "body": "Hello from poster", "subreddit": "test"}' | jq
```

---

## Post history

```bash
curl -s "http://localhost:8000/history?limit=10" | jq
```

---

## Extending

### Add a new content source
Replace (or add alongside) the **RSS Feed** node in n8n with any other node — a manual **Set** node, an **HTTP Request** node pulling from an API, or n8n's native **Anthropic** node for LLM-generated content. Update the **Normalise to PostPayload** Code node to map that source's output to `{title, body?, url?, subreddit?}`.

### Add a new platform (Twitter, Mastodon, Bluesky…)
1. Add a new endpoint to `service/app.py` (e.g. `POST /post/mastodon`)
2. Add a corresponding client module (e.g. `service/mastodon_client.py`) following the same pattern as `reddit_client.py`
3. Add an HTTP Request node in n8n pointing to the new endpoint

### Move to a cloud VM
The stack is fully Docker-based. Copy `docker-compose.yml` and `.env` to any Linux VM and run `docker-compose up -d`. Named volumes (`n8n_data`, `poster_data`) persist automatically.

---

## Project layout

```
poster/
  docker-compose.yml
  .env.example
  README.md
  PLAN.md
  n8n/
    workflows/
      daily-reddit-post.json   # import into n8n UI
  service/
    app.py                     # FastAPI app — routing + business rules
    models.py                  # Pydantic request/response shapes
    reddit_client.py           # PRAW wrapper — auth + submit
    state.py                   # SQLite dedupe + post history
    Dockerfile
    pyproject.toml
  tests/
    test_models.py
    test_state.py
```
