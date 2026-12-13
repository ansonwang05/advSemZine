# Duo

A dating web app: HTML/CSS/JS frontend in `public/`, Python backend in `app.py` built with FastAPI (ASGI), served by Uvicorn.

## Run it locally

```bash
# one-time setup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put a SECRET_KEY in .env (the file explains how)

# start the server
python app.py
```

Then open http://localhost:8000. The database is created automatically in `instance/duo.db`, with 8 demo profiles to try.
Interactive API docs are at http://localhost:8000/docs.

Next time, you only need `source .venv/bin/activate` and `python app.py`.
Set `DEV_RELOAD=1` in `.env` to restart automatically when you edit Python files.

To wipe all accounts and messages and start over: `python app.py reset-db`

## AI replies (optional)

Demo profiles can answer messages using an LLM through any OpenAI-compatible API: OpenRouter by default, or Gemini.
Put your key in `.env` as `CHATBOT_API_KEY` (see `.env.example` for the model and Gemini settings) and restart.
Without a key, demo profiles just don't reply. The code is in `chatbot.py`; replies are generated in the
background after a message is sent, and the chat page shows "typing…" until they arrive.

## How it's organized

| Path | What it is |
| --- | --- |
| `app.py` | The FastAPI server: serves `public/` and the JSON API under `/api` |
| `chatbot.py` | AI replies for demo profiles (OpenRouter / Gemini) |
| `schema.sql` | Database tables: `users`, `swipes` (likes/passes), `messages` |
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
| GET | `/api/discover` | People you haven't liked or passed on |
| POST | `/api/swipe` | Like or pass `{targetId, liked}`; says if it's a match |
| GET | `/api/matches` | Your matches with their latest message |
| GET / POST | `/api/messages/<id>` | Read / send messages with a match |

Demo profiles can't sign in and are labeled "Demo" in the app. Some of them like everyone back, so you can try matching and messaging on your own. Two real accounts match when they like each other.
