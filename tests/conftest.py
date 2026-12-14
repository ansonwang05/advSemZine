"""Shared setup for the tests. pytest loads this file automatically.

The tests run against a separate PostgreSQL database called "duo_test" (in the same Docker
container as the real one), which is wiped before every test, so your real data is never touched.
The AI chatbot is always faked: tests never call OpenRouter or Gemini.

Fixtures you can use in a test by naming them as an argument:
  make_user   signs up a new user and returns their signed-in client  (alex = make_user("Alex"))
  anon        a signed-out client
  ai_on       turns AI replies on with a fake chatbot; returns the list of calls it received
  db          a database connection, for checking or changing rows directly
"""

import os
import sys
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Settings must be in place before app.py is imported, because it reads them on import.
_env = dotenv_values(ROOT / ".env")
_main_url = os.environ.get("DATABASE_URL") or _env.get("DATABASE_URL")
if not _main_url:
    sys.exit("DATABASE_URL isn't set in .env. The tests need it to find PostgreSQL.")
TEST_DATABASE_URL = _main_url.rsplit("/", 1)[0] + "/duo_test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["CHATBOT_API_KEY"] = ""  # AI replies off unless a test uses the ai_on fixture
os.environ["CHATBOT_BACKUP_API_KEY"] = ""  # never use a real backup key either
os.environ["CHATBOT_BASE_URL"] = "http://127.0.0.1:9"  # nowhere, just in case
os.environ.setdefault("SECRET_KEY", "test-secret")

from fastapi.testclient import TestClient  # noqa: E402

import app as duo  # noqa: E402
import chatbot  # noqa: E402

REAL_CHATBOT_REPLY = chatbot.reply


def _create_test_database():
    try:
        with psycopg.connect(_main_url, autocommit=True) as conn:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'duo_test'").fetchone():
                conn.execute("CREATE DATABASE duo_test")
    except psycopg.OperationalError as error:
        pytest.exit(f"Can't reach PostgreSQL. Is it running? Try: docker compose up -d\n{error}", returncode=1)


_create_test_database()


@pytest.fixture(autouse=True)
def fresh_database(monkeypatch):
    """Every test starts with empty tables plus the 8 demo profiles."""
    duo.init_db(reset=True)
    monkeypatch.setenv("CHATBOT_API_KEY", "")
    monkeypatch.setenv("CHATBOT_BACKUP_API_KEY", "")


@pytest.fixture
def new_client():
    """Makes extra clients (each one is like a separate browser with its own cookies)."""
    clients = []

    def make(**options):
        client = TestClient(duo.app, **options)
        client.__enter__()  # runs the app's startup (database pool)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def anon(new_client):
    """A signed-out client that doesn't follow redirects, so tests can check them."""
    return new_client(follow_redirects=False)


@pytest.fixture
def make_user(new_client):
    """Sign up a user and return their signed-in client. client.user holds their profile.

    alex = make_user("Alex")
    bea  = make_user("Bea", gender="Woman", seeking="Men")
    """

    def make(first_name, **fields):
        client = new_client()
        body = {
            "email": f"{first_name.lower()}@example.com",
            "password": "password123",
            "firstName": first_name,
            "gender": "Man",
            "seeking": "Everyone",
            "birthdate": "1998-05-04",
            **fields,
        }
        response = client.post("/api/signup", json=body)
        assert response.status_code == 201, response.json()
        client.user = client.get("/api/me").json()
        return client

    return make


@pytest.fixture
def ai_on(monkeypatch):
    """Turn AI replies on with a fake chatbot. Returns a list of the calls it received.

    Each call is a dict: {"persona": ..., "partner_name": ..., "history": [...]}.
    The fake answers "Hi <name>, it's <demo name>!".
    """
    calls = []

    async def fake_reply(persona, partner_name, history):
        calls.append({"persona": persona, "partner_name": partner_name, "history": history})
        return f"Hi {partner_name}, it's {persona['name']}!"

    monkeypatch.setenv("CHATBOT_API_KEY", "test-key")
    monkeypatch.setattr(chatbot, "reply", fake_reply)
    return calls


@pytest.fixture
def db():
    """A direct database connection. Changes are saved when the test ends."""
    with psycopg.connect(TEST_DATABASE_URL, row_factory=psycopg.rows.dict_row, autocommit=True) as conn:
        yield conn


# ---------------------------------------------------------------- helpers for tests

def demo_profile(client, name):
    """Find a demo profile by first name in the client's discover list."""
    return next(p for p in client.get("/api/discover").json() if p["name"] == name)


def match_with_demo(client, name="Maya"):
    """Like a demo profile that likes everyone back (Maya, Jordan, Sam, Chris, Noah). Returns its profile."""
    profile = demo_profile(client, name)
    assert client.post("/api/swipe", json={"targetId": profile["id"], "liked": True}).json()["match"]
    return profile


def match_users(a, b):
    """Make two real users like each other."""
    a.post("/api/swipe", json={"targetId": b.user["id"], "liked": True})
    b.post("/api/swipe", json={"targetId": a.user["id"], "liked": True})


def send(client, other_id, text="hi"):
    return client.post(f"/api/messages/{other_id}", json={"text": text})
