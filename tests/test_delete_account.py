"""Deleting an account, the 30-day grace period, and restoring by signing in."""

import app as duo
from conftest import match_users, send

CONFIRM = {"password": "password123", "confirm": "DELETE"}


def delete(client, **body):
    return client.post("/api/me/delete", json={**CONFIRM, **body})


def test_needs_password_and_typing_delete(make_user):
    alex = make_user("Alex")
    response = delete(alex, password="wrong", confirm="delete")
    assert response.status_code == 400
    assert set(response.json()["errors"]) == {"password", "confirm"}
    assert alex.get("/api/me").status_code == 200  # still there


def test_needs_sign_in(anon):
    assert anon.post("/api/me/delete", json=CONFIRM).status_code == 401


def test_delete_signs_out_everywhere(make_user, new_client):
    alex = make_user("Alex")
    other_device = new_client()
    other_device.post("/api/signin", json={"email": "alex@example.com", "password": "password123"})
    response = delete(alex)
    assert response.status_code == 200 and response.json()["removedAfter"].endswith("Z")
    assert alex.get("/api/me").status_code == 401
    assert other_device.get("/api/me").status_code == 401


def test_deleted_account_is_hidden(make_user):
    alex, bea, cy = make_user("Alex"), make_user("Bea"), make_user("Cy")
    match_users(alex, bea)
    send(bea, alex.user["id"], "hi")
    delete(alex)
    assert bea.get("/api/matches").json() == []
    assert send(bea, alex.user["id"]).status_code == 404
    assert all(p["id"] != alex.user["id"] for p in cy.get("/api/discover").json())
    assert cy.post("/api/swipe", json={"targetId": alex.user["id"], "liked": True}).status_code == 404


def test_signup_with_deleted_email_explains(make_user, new_client):
    delete(make_user("Alex"))
    response = new_client().post("/api/signup", json={
        "email": "ALEX@example.com", "password": "password123", "firstName": "New",
        "gender": "Man", "seeking": "Everyone", "birthdate": "1998-05-04",
    })
    assert response.status_code == 409
    assert "Sign in to restore" in response.json()["errors"]["email"]


def test_signing_in_restores_everything(make_user):
    alex, bea = make_user("Alex"), make_user("Bea")
    match_users(alex, bea)
    send(bea, alex.user["id"], "hi")
    delete(alex)
    assert alex.post("/api/signin", json={"email": "alex@example.com", "password": "nope12345"}).status_code == 401
    response = alex.post("/api/signin", json={"email": "alex@example.com", "password": "password123"})
    assert response.json()["restored"] is True
    assert bea.get("/api/matches").json()[0]["lastMessage"]["text"] == "hi"
    # A normal sign-in afterwards isn't a restore.
    assert alex.post("/api/signin", json={"email": "alex@example.com", "password": "password123"}).json()["restored"] is False


def test_removed_for_good_after_grace_period(make_user, new_client, db):
    alex, bea = make_user("Alex"), make_user("Bea")
    match_users(alex, bea)
    send(bea, alex.user["id"], "hi")
    delete(alex)
    db.execute("UPDATE users SET deleted_at = now() - make_interval(days => %s + 1) WHERE id = %s",
               (duo.DELETION_GRACE_DAYS, alex.user["id"]))
    duo.init_db()  # removal happens at startup
    me = alex.user["id"]
    left = db.execute(
        """SELECT (SELECT count(*) FROM users WHERE id = %(me)s)
                + (SELECT count(*) FROM messages WHERE sender_id = %(me)s OR recipient_id = %(me)s)
                + (SELECT count(*) FROM swipes WHERE user_id = %(me)s OR target_id = %(me)s) AS n""",
        {"me": me},
    ).fetchone()["n"]
    assert left == 0
    assert alex.post("/api/signin", json={"email": "alex@example.com", "password": "password123"}).status_code == 401
    response = new_client().post("/api/signup", json={
        "email": "alex@example.com", "password": "password123", "firstName": "Alex",
        "gender": "Man", "seeking": "Everyone", "birthdate": "1998-05-04",
    })
    assert response.status_code == 201  # the email is free again
