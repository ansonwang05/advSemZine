# Duo

A dating web app: HTML/CSS/JS frontend in `public/`, Python backend in `app.py` built with FastAPI (ASGI) and served by Uvicorn, and a PostgreSQL database running in Docker.

## Run it locally

You need Python 3 and Docker Desktop.

```bash
# one-time setup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then fill in SECRET_KEY and the PostgreSQL password (the file explains how)

# start the database (keeps running in the background, even after a restart)
docker compose up -d

# start the server
python app.py
```

Then open http://localhost:8000. The tables are created automatically on first start, with 8 demo profiles to try.
Interactive API docs are at http://localhost:8000/docs.

Next time, make sure Docker Desktop is open, then `source .venv/bin/activate` and `python app.py`.
Set `DEV_RELOAD=1` in `.env` to restart automatically when you edit Python files.

To wipe all accounts and messages and start over: `python app.py reset-db`

## The database

PostgreSQL 17 runs in a Docker container defined in `compose.yaml`. Its data is kept in a Docker volume, so it survives restarts.

| Command | Does |
| --- | --- |
| `docker compose up -d` | Start the database |
| `docker compose down` | Stop it (data is kept) |
| `docker compose down -v` | Stop it **and delete all data** |
| `docker compose exec db psql -U duo -d duo` | Open a SQL prompt, e.g. `SELECT first_name, email FROM users;` |

It only accepts connections from this computer. The app connects using `DATABASE_URL` in `.env`.

## How it's organized

| Path | What it is |
| --- | --- |
| `app.py` | The FastAPI server: serves `public/` and the JSON API under `/api` |
| `chatbot.py` | AI replies for demo profiles (OpenRouter / Gemini) |
| `schema.sql` | PostgreSQL tables: `users`, `swipes` (likes/passes), `messages` |
| `compose.yaml` | Runs PostgreSQL in Docker |
| `seed.py` | Sample profiles added to a new database |
| `public/` | Everything the browser loads: pages, `css/`, `js/`, `images/` |
| `public/js/api.js` | Shared frontend helper for calling the API |

## API

All requests and responses are JSON. Everything except sign up / sign in needs you to be signed in.

| Method | Path | Does |
| --- | --- | --- |
| POST | `/api/signup` | Create an account and sign in |
| POST | `/api/signin` | Sign in |
| POST | `/api/signout` | Sign out |
| GET / PUT | `/api/me` | Read / update your profile |
| POST | `/api/me/delete` | Delete your account (`{"password": ..., "confirm": "DELETE"}`); restorable by signing in for 30 days |
| GET | `/api/discover` | People you haven't liked or passed on |
| POST | `/api/swipe` | Like or pass `{targetId, liked}`; says if it's a match |
| GET | `/api/matches` | Your matches with their latest message |
| GET / POST | `/api/messages/<id>` | Read / send messages with a match |
| GET | `/api/links` | Free AI messages left, links balance, and the packs on offer |
| POST | `/api/links/buy` | Add a pack of links (`{"pack": "small"}`); they're pretend, so nothing is charged |

Demo profiles can't sign in and are labeled "Demo" in the app. Some of them like everyone back, so you can try matching and messaging on your own. Two real accounts match when they like each other.

## Links (messaging limit for AI profiles)

Each user gets **5 free messages to AI profiles in any 24 hours**. After that, every message costs **1 link**. Users top up from the "Get links" button in a chat: **1 link for $0.99, 3 for $2.49 or 5 for $3.99**. The prices are pretend and nothing is charged. The app keeps a running total of what each user has "spent" and shows roughly what each message is costing them, to show how quickly in-app purchases add up. Messages between real people are always free and unlimited, and so are demo profiles while AI replies are turned off. Change the numbers at the top of `app.py`: `FREE_BOT_MESSAGES`, `LINKS_PER_MESSAGE` and `LINK_PACKS`.

## Deleting an account

Users can delete their account at the bottom of the Profile page. They see what they'd lose, then confirm with their password and by typing DELETE. The account is hidden and signed out right away, and signing in within 30 days restores everything. After that, the account and its matches and messages are removed for good the next time the app starts or someone deletes an account. Change the grace period with `DELETION_GRACE_DAYS` in `app.py`.

## Running everything in Docker (deployment)

The `Dockerfile` builds one image with the backend and the frontend. FastAPI serves the pages in `public/`, so they don't need a separate server. `compose.yaml` runs it next to the database:

```bash
docker compose --profile app up -d --build    # build and start the database + app
```

Then open http://localhost:8000. Without `--profile app`, `docker compose up -d` still starts only the database, for running `python app.py` yourself while developing.

| Command | What it does |
| --- | --- |
| `docker compose --profile app up -d --build` | Rebuild after code changes and restart |
| `docker compose --profile app logs -f app` | Follow the app's logs |
| `docker compose --profile app down` | Stop everything (data is kept) |
| `docker compose --profile app run --rm app python app.py reset-db` | Wipe and recreate the tables |

Settings come from `.env` when the container starts and are never copied into the image. Inside Docker the app reaches the database at `db:5432`, and compose sets `DATABASE_URL` for that automatically. When deploying for real:

- Serve the site over **https** (most hosts do this for you) and set `SESSION_COOKIE_SECURE=1`.
- The app only listens on this computer (`127.0.0.1`). To let other computers reach it, change the `ports` line in `compose.yaml` to `"${APP_PORT:-8000}:8000"`, or put a reverse proxy in front.
- Hosts that run a single container (Render, Fly.io, Railway) can build the `Dockerfile` directly. Give them a PostgreSQL database and set `DATABASE_URL`, `SECRET_KEY` and the `CHATBOT_*` variables in their dashboard.

## Tests

The tests are in `tests/` and use [pytest](https://docs.pytest.org/). They run against a separate `duo_test` database in the same Docker container. It's created automatically and wiped before every test, so your real data is never touched. The AI chatbot is always faked, so tests never use your API key.

```bash
docker compose up -d                      # the database must be running
pip install -r requirements-dev.txt       # once, installs pytest
python -m pytest                          # run everything
python -m pytest tests/test_links.py      # one file
python -m pytest -k free_messages         # tests whose name contains "free_messages"
```

### Writing a test

Add a function whose name starts with `test_` to a file in `tests/` whose name starts with `test_`. Ask for helpers by naming them as arguments. They're defined in `tests/conftest.py`:

| Fixture | What it gives you |
| --- | --- |
| `make_user` | `alex = make_user("Alex")` signs up a user and returns their client; `alex.user` is their profile |
| `anon` | A signed-out client (doesn't follow redirects) |
| `ai_on` | Turns AI replies on with a fake chatbot; returns the list of calls it got |
| `db` | A direct database connection, e.g. to change timestamps |

`conftest.py` also has small helpers you can import: `match_with_demo(client, "Maya")`, `match_users(a, b)`, `demo_profile(client, "Priya")` and `send(client, other_id, "text")`.

```python
from conftest import match_with_demo, send

def test_long_messages_are_cut_to_500_characters(make_user):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"], "x" * 600)
    assert len(alex.get(f"/api/messages/{maya['id']}").json()["messages"][-1]["text"]) == 500
```
