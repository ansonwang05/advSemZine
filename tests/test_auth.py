"""Sign up, sign in, sign out and sessions."""

import app as duo

GOOD_SIGNUP = {
    "email": "Alex@Example.com", "password": "password123", "firstName": "Alex",
    "gender": "Man", "seeking": "Women", "birthdate": "1998-05-04",
}


def test_api_needs_sign_in(anon):
    response = anon.get("/api/me")
    assert response.status_code == 401
    assert response.json() == {"error": "Please sign in."}


def test_signup_rejects_bad_fields(anon):
    response = anon.post("/api/signup", json={
        "email": "bad", "password": "short", "firstName": "", "gender": "x",
        "seeking": "Men", "birthdate": "2015-01-01",
    })
    assert response.status_code == 400
    assert set(response.json()["errors"]) == {"email", "password", "firstName", "gender", "birthdate"}


def test_non_json_requests_are_rejected(anon):
    # Blocks forms posted from other websites.
    response = anon.post("/api/signup", content="email=a@b.co",
                         headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert response.status_code == 400
    assert anon.post("/api/signout").status_code == 400


def test_signup_sets_safe_cookie(anon):
    response = anon.post("/api/signup", json=GOOD_SIGNUP)
    assert response.status_code == 201
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_duplicate_email_ignores_case(anon, new_client):
    anon.post("/api/signup", json=GOOD_SIGNUP)
    response = new_client().post("/api/signup", json={**GOOD_SIGNUP, "email": "alex@example.com"})
    assert response.status_code == 409
    assert "email" in response.json()["errors"]


def test_me_hides_password_hash(make_user):
    me = make_user("Alex").get("/api/me").json()
    assert me["firstName"] == "Alex"
    assert "scrypt" not in str(me)


def test_forged_cookie_rejected(anon):
    anon.cookies.set("duo_session", "eyJ1aWQiOjF9.fake.sig")
    assert anon.get("/api/me").status_code == 401


def test_signin(make_user, new_client):
    make_user("Alex")
    client = new_client()
    assert client.post("/api/signin", json={"email": "alex@example.com", "password": "nope12345"}).status_code == 401
    response = client.post("/api/signin", json={"email": "ALEX@example.com", "password": "password123", "remember": False})
    assert response.status_code == 200
    assert "max-age" not in response.headers["set-cookie"].lower()  # ends when the browser closes


def test_demo_profiles_cannot_sign_in(anon):
    assert anon.post("/api/signin", json={"email": "maya@sample.invalid", "password": ""}).status_code == 401


def test_signout(make_user):
    alex = make_user("Alex")
    alex.post("/api/signout", json={})
    assert alex.get("/api/me").status_code == 401


def test_password_hashing():
    stored = duo.hash_password("password123")
    assert duo.verify_password(stored, "password123")
    assert not duo.verify_password(stored, "wrong")
