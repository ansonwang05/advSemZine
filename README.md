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

Each user gets **5 free messages to AI profiles in any 24 hours**. After that, every message costs **1 link**, a pretend currency users top up from the "Get links" button in a chat. Messages between real people are always free and unlimited, and so are demo profiles while AI replies are turned off. Change the numbers at the top of `app.py`: `FREE_BOT_MESSAGES`, `LINKS_PER_MESSAGE` and `LINK_PACKS`.

## Deleting an account

Users can delete their account at the bottom of the Profile page. They see what they'd lose, then confirm with their password and by typing DELETE. The account is hidden and signed out right away, and signing in within 30 days restores everything. After that, the account and its matches and messages are removed for good the next time the app starts or someone deletes an account. Change the grace period with `DELETION_GRACE_DAYS` in `app.py`.
