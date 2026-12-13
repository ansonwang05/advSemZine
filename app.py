import hashlib
import hmac
import json
import os
import random
import re
import secrets
import sqlite3
import sys
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv

load_dotenv()  # before importing chatbot, which reads its settings from the environment

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

import chatbot
from seed import SAMPLE_PROFILES

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
DATABASE = Path(os.environ.get("DATABASE_PATH") or BASE_DIR / "instance" / "duo.db")

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    print("Warning: SECRET_KEY isn't set in .env, so everyone is signed out whenever the server restarts.")
    SECRET_KEY = secrets.token_hex(32)

SESSION_COOKIE = "duo_session"
SESSION_MAX_AGE = 30 * 24 * 3600  # 30 days
COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE") == "1"  # set to 1 when hosted on https

AVATAR_COLORS = ["#e8748f", "#f47c6e", "#7db8ec", "#1e7a8c"]
GENDERS = {"Man", "Woman", "Non-binary"}
SEEKING = {"Men", "Women", "Everyone"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_AGE = 18


# ---------------------------------------------------------------- database

def connect():
    db = sqlite3.connect(DATABASE, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def get_db():
    """One database connection per request."""
    db = connect()
    try:
        yield db
    finally:
        db.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]


def init_db(reset=False):
    """Create the tables, and add the sample profiles to a new database."""
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = connect()
    try:
        if reset:
            db.executescript("DROP TABLE IF EXISTS messages; DROP TABLE IF EXISTS swipes; DROP TABLE IF EXISTS users;")
        db.executescript((BASE_DIR / "schema.sql").read_text())

        if not db.execute("SELECT 1 FROM users WHERE is_sample = 1 LIMIT 1").fetchone():
            today = date.today()
            for p in SAMPLE_PROFILES:
                db.execute(
                    """INSERT INTO users (email, first_name, birthdate, city, job, bio, interests,
                                          color_a, color_b, is_sample, likes_back)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                    (f"{p['name'].lower()}@sample.invalid", p["name"], date(today.year - p["age"], 1, 1).isoformat(),
                     p["city"], p["job"], p["bio"], json.dumps(p["interests"]), *p["colors"], int(p["likes_back"])),
                )
        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------- passwords
# scrypt from Python's standard library. The stored format matches Werkzeug's
# ("scrypt:n:r:p$salt$hash"), so accounts made by the earlier Flask version still work.

def hash_password(password):
    n, r, p = 2**15, 8, 1
    salt = secrets.token_urlsafe(12)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=n, r=r, p=p, maxmem=132 * n * r * p, dklen=64)
    return f"scrypt:{n}:{r}:{p}${salt}${digest.hex()}"


def verify_password(stored, password):
    try:
        method, salt, expected = stored.split("$", 2)
        name, n, r, p = method.split(":")
        n, r, p = int(n), int(r), int(p)
        if name != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=n, r=r, p=p, maxmem=132 * n * r * p, dklen=64)
    except (AttributeError, ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), expected)


# ---------------------------------------------------------------- sessions
# A signed cookie holding the user's id. It can't be forged without SECRET_KEY.

signer = URLSafeTimedSerializer(SECRET_KEY, salt="duo-session")


def start_session(response, user_id, remember):
    response.set_cookie(
        SESSION_COOKIE, signer.dumps({"uid": user_id}),
        max_age=SESSION_MAX_AGE if remember else None,  # None = ends when the browser closes
        httponly=True, samesite="lax", secure=COOKIE_SECURE,
    )


def end_session(response):
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", secure=COOKIE_SECURE)


def optional_user(request: Request, db: Db):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        user_id = signer.loads(token, max_age=SESSION_MAX_AGE)["uid"]
    except (BadSignature, KeyError, TypeError):
        return None
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def require_user(user: Annotated[sqlite3.Row | None, Depends(optional_user)]):
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


User = Annotated[sqlite3.Row, Depends(require_user)]


# ---------------------------------------------------------------- helpers

def age_from(birthdate):
    try:
        born = date.fromisoformat(birthdate)
    except (TypeError, ValueError):
        return None
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def birthdate_error(value):
    age = age_from(value)
    if age is None:
        return "Please enter your date of birth."
    if date.fromisoformat(value) > date.today() or age > 120:
        return "Please enter a real date of birth."
    if age < MIN_AGE:
        return f"You must be {MIN_AGE} or older to join."
    return None


def public_profile(row):
    """What other people can see about a user."""
    return {
        "id": row["id"],
        "name": row["first_name"],
        "age": age_from(row["birthdate"]),
        "city": row["city"],
        "job": row["job"],
        "bio": row["bio"],
        "interests": json.loads(row["interests"]),
        "colors": [row["color_a"], row["color_b"]],
        "isDemo": bool(row["is_sample"]),
        "aiReplies": bool(row["is_sample"]) and chatbot.enabled(),
    }


def own_profile(row):
    """What a user sees about themselves (includes private fields)."""
    return {
        **public_profile(row),
        "firstName": row["first_name"],
        "email": row["email"],
        "gender": row["gender"],
        "seeking": row["seeking"],
        "birthdate": row["birthdate"],
    }


def field_errors(errors, status=400):
    return JSONResponse({"errors": errors}, status_code=status)


def is_match(db, a, b):
    count = db.execute(
        """SELECT COUNT(*) FROM swipes
           WHERE liked = 1 AND ((user_id = ? AND target_id = ?) OR (user_id = ? AND target_id = ?))""",
        (a, b, b, a),
    ).fetchone()[0]
    return count == 2


def matched_profile_or_404(db, user, other_id):
    other = db.execute("SELECT * FROM users WHERE id = ?", (other_id,)).fetchone()
    if other is None or not is_match(db, user["id"], other_id):
        raise HTTPException(404, "You can only message your matches.")
    return other


def thread_rows(db, a, b, limit=None):
    rows = db.execute(
        """SELECT * FROM messages
           WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
           ORDER BY id""",
        (a, b, b, a),
    ).fetchall()
    return rows[-limit:] if limit else rows


# ---------------------------------------------------------------- app

@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="Duo API", lifespan=lifespan)


@app.exception_handler(StarletteHTTPException)
async def http_error(_request, exc):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(_request, _exc):
    # Also rejects anything that isn't JSON, which blocks forms posted from other sites.
    return JSONResponse({"error": "Invalid request."}, status_code=400)


# ---------------------------------------------------------------- request bodies

class SignupIn(BaseModel):
    email: str = ""
    password: str = ""
    firstName: str = ""
    gender: str = ""
    seeking: str = ""
    birthdate: str = ""


class SigninIn(BaseModel):
    email: str = ""
    password: str = ""
    remember: bool = False


class ProfileIn(BaseModel):
    firstName: str = ""
    gender: str = ""
    seeking: str = ""
    birthdate: str = ""
    city: str = ""
    job: str = ""
    bio: str = ""
    interests: list[str] = []


class SwipeIn(BaseModel):
    targetId: int
    liked: bool


class MessageIn(BaseModel):
    text: str = ""


# ---------------------------------------------------------------- pages

APP_PAGES = {"discover", "messages", "profile"}
AUTH_PAGES = {"signin", "signup"}


@app.get("/{page}.html", include_in_schema=False)
def page(page: str, request: Request, db: Db):
    """Signed-in pages need an account; sign-in pages are skipped if you have one."""
    signed_in = optional_user(request, db) is not None
    if page in APP_PAGES and not signed_in:
        return RedirectResponse("/signin.html", status_code=302)
    if page in AUTH_PAGES and signed_in:
        return RedirectResponse("/discover.html", status_code=302)
    path = PUBLIC_DIR / f"{page}.html"
    if not re.fullmatch(r"[a-z0-9_-]+", page) or not path.is_file():
        raise HTTPException(404, "Not found.")
    return FileResponse(path)


# ---------------------------------------------------------------- auth API

@app.post("/api/signup", status_code=201)
def signup(body: SignupIn, response: Response, db: Db):
    email = body.email.strip().lower()[:254]
    first_name = body.firstName.strip()[:50]

    errors = {}
    if not first_name:
        errors["firstName"] = "Please enter your first name."
    if not EMAIL_RE.match(email):
        errors["email"] = "That doesn't look like a valid email."
    if body.gender not in GENDERS:
        errors["gender"] = "Please choose one."
    if body.seeking not in SEEKING:
        errors["seeking"] = "Please choose one."
    if error := birthdate_error(body.birthdate):
        errors["birthdate"] = error
    if len(body.password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    if errors:
        return field_errors(errors)

    try:
        cursor = db.execute(
            """INSERT INTO users (email, password_hash, first_name, gender, seeking, birthdate, color_a, color_b)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (email, hash_password(body.password), first_name, body.gender, body.seeking, body.birthdate,
             *random.sample(AVATAR_COLORS, 2)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return field_errors({"email": "An account with this email already exists."}, 409)

    start_session(response, cursor.lastrowid, remember=True)
    return {"ok": True}


@app.post("/api/signin")
def signin(body: SigninIn, response: Response, db: Db):
    user = db.execute("SELECT * FROM users WHERE email = ?", (body.email.strip().lower(),)).fetchone()
    if user is None or not user["password_hash"] or not verify_password(user["password_hash"], body.password):
        # Same message either way, so nobody can find out which emails have accounts.
        raise HTTPException(401, "Wrong email or password.")
    start_session(response, user["id"], body.remember)
    return {"ok": True}


@app.post("/api/signout")
def signout(_body: dict, response: Response):
    end_session(response)
    return {"ok": True}


# ---------------------------------------------------------------- profile API

@app.get("/api/me")
def get_me(user: User):
    return own_profile(user)


@app.put("/api/me")
def update_me(body: ProfileIn, user: User, db: Db):
    first_name = body.firstName.strip()[:50]
    errors = {}
    if not first_name:
        errors["firstName"] = "Please enter your first name."
    if body.gender and body.gender not in GENDERS:
        errors["gender"] = "Please choose one."
    if body.seeking and body.seeking not in SEEKING:
        errors["seeking"] = "Please choose one."
    if error := birthdate_error(body.birthdate):
        errors["birthdate"] = error
    if errors:
        return field_errors(errors)

    interests = [i.strip()[:30] for i in body.interests if i.strip()][:10]
    db.execute(
        """UPDATE users SET first_name = ?, gender = ?, seeking = ?, birthdate = ?,
                            city = ?, job = ?, bio = ?, interests = ?
           WHERE id = ?""",
        (first_name, body.gender, body.seeking, body.birthdate, body.city.strip()[:80],
         body.job.strip()[:80], body.bio.strip()[:300], json.dumps(interests), user["id"]),
    )
    db.commit()
    return own_profile(db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())


# ---------------------------------------------------------------- discover API

@app.get("/api/discover")
def discover(user: User, db: Db):
    """Everyone you haven't liked or passed on yet. Real people first, then sample profiles."""
    rows = db.execute(
        """SELECT * FROM users
           WHERE id != ? AND id NOT IN (SELECT target_id FROM swipes WHERE user_id = ?)
           ORDER BY is_sample, created_at DESC
           LIMIT 50""",
        (user["id"], user["id"]),
    ).fetchall()
    return [public_profile(r) for r in rows]


@app.post("/api/swipe")
def swipe(body: SwipeIn, user: User, db: Db):
    target = db.execute("SELECT * FROM users WHERE id = ?", (body.targetId,)).fetchone()
    if target is None or target["id"] == user["id"]:
        raise HTTPException(404, "That profile doesn't exist.")

    db.execute(
        "INSERT OR REPLACE INTO swipes (user_id, target_id, liked) VALUES (?, ?, ?)",
        (user["id"], target["id"], int(body.liked)),
    )
    if body.liked and target["likes_back"]:
        db.execute(
            "INSERT OR IGNORE INTO swipes (user_id, target_id, liked) VALUES (?, ?, 1)",
            (target["id"], user["id"]),
        )
    db.commit()
    return {"match": body.liked and is_match(db, user["id"], target["id"]), "profile": public_profile(target)}


# ---------------------------------------------------------------- messages API

@app.get("/api/matches")
def matches(user: User, db: Db):
    """Everyone you've matched with, most recent activity first, with their last message."""
    me = user["id"]
    rows = db.execute(
        """SELECT u.*, MAX(a.created_at, b.created_at) AS matched_at,
                  m.body AS last_body, m.sender_id AS last_sender, m.created_at AS last_at
           FROM users u
           JOIN swipes a ON a.user_id = :me AND a.target_id = u.id AND a.liked = 1
           JOIN swipes b ON b.user_id = u.id AND b.target_id = :me AND b.liked = 1
           LEFT JOIN messages m ON m.id = (
               SELECT id FROM messages
               WHERE (sender_id = :me AND recipient_id = u.id) OR (sender_id = u.id AND recipient_id = :me)
               ORDER BY id DESC LIMIT 1)
           ORDER BY COALESCE(m.created_at, matched_at) DESC""",
        {"me": me},
    ).fetchall()
    return [
        {
            "profile": public_profile(r),
            "matchedAt": r["matched_at"],
            "lastMessage": None if r["last_body"] is None else {
                "text": r["last_body"], "mine": r["last_sender"] == me, "sentAt": r["last_at"],
            },
        }
        for r in rows
    ]


def message_json(row, me):
    return {"id": row["id"], "text": row["body"], "mine": row["sender_id"] == me, "sentAt": row["created_at"]}


@app.get("/api/messages/{other_id}")
def get_messages(other_id: int, user: User, db: Db):
    other = matched_profile_or_404(db, user, other_id)
    return {
        "profile": public_profile(other),
        "messages": [message_json(r, user["id"]) for r in thread_rows(db, user["id"], other_id)],
    }


@app.post("/api/messages/{other_id}", status_code=201)
def send_message(other_id: int, body: MessageIn, user: User, db: Db, background: BackgroundTasks):
    other = matched_profile_or_404(db, user, other_id)
    text = body.text.strip()[:500]
    if not text:
        raise HTTPException(400, "Message can't be empty.")

    cursor = db.execute(
        "INSERT INTO messages (sender_id, recipient_id, body) VALUES (?, ?, ?)",
        (user["id"], other_id, text),
    )
    db.commit()

    # Demo profiles answer with AI, after the response is sent so the user isn't kept waiting.
    if other["is_sample"] and chatbot.enabled():
        background.add_task(reply_as_demo, demo_id=other_id, user_id=user["id"])

    row = db.execute("SELECT * FROM messages WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return message_json(row, user["id"])


async def reply_as_demo(demo_id, user_id):
    """Generate and save a demo profile's reply. The page picks it up on its next check."""
    db = connect()
    try:
        demo = db.execute("SELECT * FROM users WHERE id = ?", (demo_id,)).fetchone()
        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        history = [
            {"role": "assistant" if r["sender_id"] == demo_id else "user", "content": r["body"]}
            for r in thread_rows(db, user_id, demo_id, limit=20)
        ]
    finally:
        db.close()

    text = await chatbot.reply(public_profile(demo), user["first_name"], history)
    if not text:
        return

    db = connect()
    try:
        # If several messages were sent quickly, only answer once.
        last = thread_rows(db, user_id, demo_id, limit=1)
        if last and last[-1]["sender_id"] == demo_id:
            return
        db.execute("INSERT INTO messages (sender_id, recipient_id, body) VALUES (?, ?, ?)", (demo_id, user_id, text))
        db.commit()
    finally:
        db.close()


# Everything else (index.html, css/, js/, images/) comes straight from public/.
# Mounted last so the routes above take priority.
app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")


if __name__ == "__main__":
    if sys.argv[1:] == ["reset-db"]:
        init_db(reset=True)
        print("Database reset.")
    else:
        import uvicorn

        uvicorn.run("app:app", port=int(os.environ.get("PORT", 8000)), reload=os.environ.get("DEV_RELOAD") == "1")
