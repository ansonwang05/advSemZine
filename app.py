import hashlib
import hmac
import os
import random
import re
import secrets
import sys
from contextlib import asynccontextmanager
from datetime import date, timedelta, timezone
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv

load_dotenv()  # before importing chatbot, which reads its settings from the environment

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from itsdangerous import BadSignature, URLSafeTimedSerializer
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

import psycopg

import chatbot
from seed import SAMPLE_PROFILES

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    sys.exit("DATABASE_URL isn't set in .env. See README.md for starting PostgreSQL with Docker.")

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

# Messaging AI profiles: a few free messages a day, then each one costs "links",
# a pretend currency. Nothing here involves real money.
FREE_BOT_MESSAGES = 5      # free messages to AI profiles in any 24 hours
LINKS_PER_MESSAGE = 1      # cost of each message after that
# What "Get links" offers. The prices are pretend: nothing is charged, but each user's
# running total is kept to show how quickly in-app purchases add up.
LINK_PACKS = {
    "small": {"links": 1, "price_cents": 99},
    "medium": {"links": 3, "price_cents": 249, "tag": "Popular"},
    "large": {"links": 5, "price_cents": 399, "tag": "Best value"},
}

# Deleted accounts are hidden right away and removed for good after this many days.
# Signing in before then restores the account.
DELETION_GRACE_DAYS = 30


# ---------------------------------------------------------------- database

# A pool keeps a few connections to PostgreSQL open and lends one to each request.
# It's created when the app starts (see lifespan). Rows come back as dicts, e.g. row["first_name"].
pool: ConnectionPool | None = None


def get_db():
    """One database connection per request: committed if the request succeeds, rolled back if it fails."""
    with pool.connection() as db:
        yield db


Db = Annotated[psycopg.Connection, Depends(get_db)]


def init_db(reset=False):
    """Create the tables, and add the sample profiles to a new database."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as db:
        if reset:
            db.execute("DROP TABLE IF EXISTS messages, swipes, users CASCADE")
        db.execute((BASE_DIR / "schema.sql").read_text())
        purge_deleted_accounts(db)

        if not db.execute("SELECT 1 FROM users WHERE is_sample LIMIT 1").fetchone():
            today = date.today()
            for p in SAMPLE_PROFILES:
                db.execute(
                    """INSERT INTO users (email, first_name, birthdate, city, job, bio, interests,
                                          color_a, color_b, is_sample, likes_back)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, %s)""",
                    (f"{p['name'].lower()}@sample.invalid", p["name"], date(today.year - p["age"], 1, 1),
                     p["city"], p["job"], p["bio"], p["interests"], *p["colors"], p["likes_back"]),
                )


def purge_deleted_accounts(db):
    """Remove accounts deleted more than DELETION_GRACE_DAYS ago, with their swipes and messages."""
    db.execute("DELETE FROM users WHERE deleted_at < now() - make_interval(days => %s)", (DELETION_GRACE_DAYS,))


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
    return db.execute("SELECT * FROM users WHERE id = %s AND deleted_at IS NULL", (user_id,)).fetchone()


def require_user(user: Annotated[dict | None, Depends(optional_user)]):
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


User = Annotated[dict, Depends(require_user)]


# ---------------------------------------------------------------- helpers

def age_from(born):
    """Age in years from a date or a "YYYY-MM-DD" string; None if it isn't a valid date."""
    if isinstance(born, str):
        try:
            born = date.fromisoformat(born)
        except ValueError:
            return None
    if not isinstance(born, date):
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
        "interests": list(row["interests"]),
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
        "birthdate": row["birthdate"].isoformat(),
        "links": row["links"],
    }


def iso(timestamp):
    """A timestamp as "2026-12-13T01:33:06Z" (UTC, whole seconds), which every browser can read."""
    return timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def field_errors(errors, status=400):
    return JSONResponse({"errors": errors}, status_code=status)


def is_match(db, a, b):
    count = db.execute(
        """SELECT COUNT(*) AS n FROM swipes
           WHERE liked AND ((user_id = %s AND target_id = %s) OR (user_id = %s AND target_id = %s))""",
        (a, b, b, a),
    ).fetchone()["n"]
    return count == 2


def matched_profile_or_404(db, user, other_id):
    other = db.execute("SELECT * FROM users WHERE id = %s AND deleted_at IS NULL", (other_id,)).fetchone()
    if other is None or not is_match(db, user["id"], other_id):
        raise HTTPException(404, "You can only message your matches.")
    return other


def thread_rows(db, a, b, limit=None):
    rows = db.execute(
        """SELECT * FROM messages
           WHERE (sender_id = %s AND recipient_id = %s) OR (sender_id = %s AND recipient_id = %s)
           ORDER BY id""",
        (a, b, b, a),
    ).fetchall()
    return rows[-limit:] if limit else rows


# ---------------------------------------------------------------- app

@asynccontextmanager
async def lifespan(_app):
    global pool
    init_db()
    pool = ConnectionPool(DATABASE_URL, kwargs={"row_factory": dict_row}, min_size=1, max_size=10, open=True)
    pool.wait()
    yield
    pool.close()


app = FastAPI(title="Duo API", lifespan=lifespan)


@app.middleware("http")
async def always_check_for_updates(request: Request, call_next):
    # Browsers otherwise reuse old copies of the HTML, CSS and JS for a while after they change.
    # "no-cache" makes them ask first; unchanged files come back as a tiny "304 Not Modified".
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-cache")
    return response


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


class DeleteAccountIn(BaseModel):
    password: str = ""
    confirm: str = ""


class BuyLinksIn(BaseModel):
    pack: str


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
        user_id = db.execute(
            """INSERT INTO users (email, password_hash, first_name, gender, seeking, birthdate, color_a, color_b)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id""",
            (email, hash_password(body.password), first_name, body.gender, body.seeking, body.birthdate,
             *random.sample(AVATAR_COLORS, 2)),
        ).fetchone()["id"]
        db.commit()
    except UniqueViolation:
        db.rollback()
        existing = db.execute("SELECT deleted_at FROM users WHERE lower(email) = %s", (email,)).fetchone()
        if existing and existing["deleted_at"]:
            return field_errors({"email": "This email's account is scheduled for deletion. Sign in to restore it."}, 409)
        return field_errors({"email": "An account with this email already exists."}, 409)

    start_session(response, user_id, remember=True)
    return {"ok": True}


@app.post("/api/signin")
def signin(body: SigninIn, response: Response, db: Db):
    user = db.execute("SELECT * FROM users WHERE lower(email) = %s", (body.email.strip().lower(),)).fetchone()
    if user is None or not user["password_hash"] or not verify_password(user["password_hash"], body.password):
        # Same message either way, so nobody can find out which emails have accounts.
        raise HTTPException(401, "Wrong email or password.")
    restored = user["deleted_at"] is not None
    if restored:
        # Signing in during the grace period cancels the deletion.
        db.execute("UPDATE users SET deleted_at = NULL WHERE id = %s", (user["id"],))
        db.commit()
    start_session(response, user["id"], body.remember)
    return {"ok": True, "restored": restored}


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
    updated = db.execute(
        """UPDATE users SET first_name = %s, gender = %s, seeking = %s, birthdate = %s,
                            city = %s, job = %s, bio = %s, interests = %s
           WHERE id = %s
           RETURNING *""",
        (first_name, body.gender, body.seeking, body.birthdate, body.city.strip()[:80],
         body.job.strip()[:80], body.bio.strip()[:300], interests, user["id"]),
    ).fetchone()
    db.commit()
    return own_profile(updated)


@app.post("/api/me/delete")
def delete_me(body: DeleteAccountIn, user: User, response: Response, db: Db):
    """Delete your account. It's hidden right away and removed for good after DELETION_GRACE_DAYS."""
    errors = {}
    if not verify_password(user["password_hash"], body.password):
        errors["password"] = "That password isn't right."
    if body.confirm.strip() != "DELETE":
        errors["confirm"] = "Type DELETE to confirm."
    if errors:
        return field_errors(errors)

    deleted_at = db.execute(
        "UPDATE users SET deleted_at = now() WHERE id = %s RETURNING deleted_at", (user["id"],)
    ).fetchone()["deleted_at"]
    purge_deleted_accounts(db)
    db.commit()
    end_session(response)
    return {"ok": True, "removedAfter": iso(deleted_at + timedelta(days=DELETION_GRACE_DAYS))}


# ---------------------------------------------------------------- discover API

@app.get("/api/discover")
def discover(user: User, db: Db):
    """Everyone you haven't liked or passed on yet. Real people first, then sample profiles."""
    rows = db.execute(
        """SELECT * FROM users
           WHERE id != %s AND deleted_at IS NULL
             AND id NOT IN (SELECT target_id FROM swipes WHERE user_id = %s)
           ORDER BY is_sample, created_at DESC
           LIMIT 50""",
        (user["id"], user["id"]),
    ).fetchall()
    return [public_profile(r) for r in rows]


@app.get("/api/featured")
def featured(db: Db):
    """A few demo profiles for the home page. Public, so signed-out visitors can see them.

    Only ones that like everyone back, so liking them on Discover after signing up gives a match to chat with.
    """
    rows = db.execute("SELECT * FROM users WHERE is_sample AND likes_back ORDER BY id LIMIT 4").fetchall()
    return [public_profile(r) for r in rows]


@app.post("/api/swipe")
def swipe(body: SwipeIn, user: User, db: Db):
    target = db.execute("SELECT * FROM users WHERE id = %s AND deleted_at IS NULL", (body.targetId,)).fetchone()
    if target is None or target["id"] == user["id"]:
        raise HTTPException(404, "That profile doesn't exist.")

    db.execute(
        """INSERT INTO swipes (user_id, target_id, liked) VALUES (%s, %s, %s)
           ON CONFLICT (user_id, target_id) DO UPDATE SET liked = EXCLUDED.liked, created_at = now()""",
        (user["id"], target["id"], body.liked),
    )
    if body.liked and target["likes_back"]:
        db.execute(
            """INSERT INTO swipes (user_id, target_id, liked) VALUES (%s, %s, TRUE)
               ON CONFLICT (user_id, target_id) DO NOTHING""",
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
        """SELECT u.*, GREATEST(a.created_at, b.created_at) AS matched_at,
                  m.body AS last_body, m.sender_id AS last_sender, m.created_at AS last_at
           FROM users u
           JOIN swipes a ON a.user_id = %(me)s AND a.target_id = u.id AND a.liked
           JOIN swipes b ON b.user_id = u.id AND b.target_id = %(me)s AND b.liked
           LEFT JOIN messages m ON m.id = (
               SELECT id FROM messages
               WHERE (sender_id = %(me)s AND recipient_id = u.id) OR (sender_id = u.id AND recipient_id = %(me)s)
               ORDER BY id DESC LIMIT 1)
           WHERE u.deleted_at IS NULL
           ORDER BY COALESCE(m.created_at, GREATEST(a.created_at, b.created_at)) DESC""",
        {"me": me},
    ).fetchall()
    return [
        {
            "profile": public_profile(r),
            "matchedAt": iso(r["matched_at"]),
            "lastMessage": None if r["last_body"] is None else {
                "text": r["last_body"], "mine": r["last_sender"] == me, "sentAt": iso(r["last_at"]),
            },
        }
        for r in rows
    ]


def charges_links(profile_row):
    """Messages cost links only when they go to an AI profile."""
    return profile_row["is_sample"] and chatbot.enabled()


def bot_allowance(db, user_id):
    """How many free AI messages the user has left, and their links balance.

    Only free messages count toward the limit. Each one frees up again 24 hours after it was sent.
    """
    used = db.execute(
        """SELECT COUNT(*) AS n, MIN(m.created_at) AS oldest
           FROM messages m JOIN users u ON u.id = m.recipient_id
           WHERE m.sender_id = %s AND u.is_sample AND m.cost = 0
             AND m.created_at > now() - interval '24 hours'""",
        (user_id,),
    ).fetchone()
    wallet = db.execute(
        """SELECT links, pretend_spent_cents,
                  (SELECT COUNT(*) FROM messages WHERE sender_id = %s AND cost > 0) AS paid_messages,
                  (SELECT COALESCE(SUM(cost), 0) FROM messages WHERE sender_id = %s) AS links_used
           FROM users WHERE id = %s""",
        (user_id, user_id, user_id),
    ).fetchone()
    links_bought = wallet["links"] + wallet["links_used"]
    free_left = max(0, FREE_BOT_MESSAGES - used["n"])
    return {
        "links": wallet["links"],
        "spentCents": wallet["pretend_spent_cents"],  # pretend money spent on links so far
        "paidMessages": wallet["paid_messages"],      # messages that cost links
        # What one message costs on average: the price paid per link, times links per message.
        "centsPerMessage": round(wallet["pretend_spent_cents"] / links_bought * LINKS_PER_MESSAGE) if links_bought else 0,
        "freeLeft": free_left,
        "freeLimit": FREE_BOT_MESSAGES,
        "cost": LINKS_PER_MESSAGE,
        # When the next free message becomes available (only once they're all used).
        "moreFreeAt": iso(used["oldest"] + timedelta(hours=24)) if free_left == 0 and used["oldest"] else None,
    }


def message_json(row, me):
    return {"id": row["id"], "text": row["body"], "mine": row["sender_id"] == me, "sentAt": iso(row["created_at"])}


@app.get("/api/messages/{other_id}")
def get_messages(other_id: int, user: User, db: Db):
    other = matched_profile_or_404(db, user, other_id)
    return {
        "profile": public_profile(other),
        "messages": [message_json(r, user["id"]) for r in thread_rows(db, user["id"], other_id)],
        "allowance": bot_allowance(db, user["id"]) if charges_links(other) else None,
    }


@app.post("/api/messages/{other_id}", status_code=201)
def send_message(other_id: int, body: MessageIn, user: User, db: Db, background: BackgroundTasks):
    other = matched_profile_or_404(db, user, other_id)
    text = body.text.strip()[:500]
    if not text:
        raise HTTPException(400, "Message can't be empty.")

    cost = 0
    if charges_links(other):
        # Lock the user's row so two quick messages can't both use the last free message or link.
        db.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user["id"],))
        allowance = bot_allowance(db, user["id"])
        if allowance["freeLeft"] == 0:
            if allowance["links"] < LINKS_PER_MESSAGE:
                db.rollback()
                return JSONResponse(
                    {"error": "You're out of free messages. Get more links to keep chatting.",
                     "needLinks": True, "allowance": allowance},
                    status_code=402,
                )
            cost = LINKS_PER_MESSAGE
            db.execute("UPDATE users SET links = links - %s WHERE id = %s", (cost, user["id"]))

    row = db.execute(
        "INSERT INTO messages (sender_id, recipient_id, body, cost) VALUES (%s, %s, %s, %s) RETURNING *",
        (user["id"], other_id, text, cost),
    ).fetchone()
    db.commit()

    # Demo profiles answer with AI, after the response is sent so the user isn't kept waiting.
    if charges_links(other):
        background.add_task(reply_as_demo, demo_id=other_id, user_id=user["id"])

    return {
        "message": message_json(row, user["id"]),
        "allowance": bot_allowance(db, user["id"]) if charges_links(other) else None,
    }


# ---------------------------------------------------------------- links (pretend currency)

@app.get("/api/links")
def get_links(user: User, db: Db):
    packs = [{"id": k, "links": v["links"], "priceCents": v["price_cents"], "tag": v.get("tag")}
             for k, v in LINK_PACKS.items()]
    return {**bot_allowance(db, user["id"]), "packs": packs}


@app.post("/api/links/buy")
def buy_links(body: BuyLinksIn, user: User, db: Db):
    """Adds a pack of links. The price is pretend: it's only added to the user's running total."""
    pack = LINK_PACKS.get(body.pack)
    if pack is None:
        raise HTTPException(400, "Unknown pack.")
    db.execute(
        "UPDATE users SET links = links + %s, pretend_spent_cents = pretend_spent_cents + %s WHERE id = %s",
        (pack["links"], pack["price_cents"], user["id"]),
    )
    db.commit()
    return bot_allowance(db, user["id"])


def load_demo_chat(demo_id, user_id):
    with pool.connection() as db:
        demo = db.execute("SELECT * FROM users WHERE id = %s", (demo_id,)).fetchone()
        user = db.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
        history = [
            {"role": "assistant" if r["sender_id"] == demo_id else "user", "content": r["body"]}
            for r in thread_rows(db, user_id, demo_id, limit=20)
        ]
    return demo, user, history


def save_demo_reply(demo_id, user_id, text):
    with pool.connection() as db:
        # Lock the user's row so two replies can't be saved at the same time,
        # then only answer if the demo profile hasn't already (several quick messages = one reply).
        db.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))
        last = thread_rows(db, user_id, demo_id, limit=1)
        if last and last[-1]["sender_id"] == demo_id:
            return
        db.execute("INSERT INTO messages (sender_id, recipient_id, body) VALUES (%s, %s, %s)", (demo_id, user_id, text))


async def reply_as_demo(demo_id, user_id):
    """Generate and save a demo profile's reply. The page picks it up on its next check.

    Database work runs in a thread so it never blocks the server while waiting on the AI.
    """
    demo, user, history = await run_in_threadpool(load_demo_chat, demo_id, user_id)
    text = await chatbot.reply(public_profile(demo), user["first_name"], history)
    if text:
        await run_in_threadpool(save_demo_reply, demo_id, user_id, text)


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
