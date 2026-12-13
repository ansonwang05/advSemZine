"""Messaging between matches."""

import re

from conftest import demo_profile, match_users, match_with_demo, send


def test_cannot_message_someone_you_have_not_matched(make_user):
    alex = make_user("Alex")
    priya = demo_profile(alex, "Priya")
    assert send(alex, priya["id"]).status_code == 404


def test_send_and_read_a_message(make_user):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    response = send(alex, maya["id"], "<b>hi</b> Maya")
    assert response.status_code == 201
    messages = alex.get(f"/api/messages/{maya['id']}").json()["messages"]
    assert [m["text"] for m in messages] == ["<b>hi</b> Maya"]  # stored as typed; the page escapes it


def test_empty_message_rejected(make_user):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    assert send(alex, maya["id"], "   ").status_code == 400


def test_matches_show_last_message(make_user):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"], "hello")
    last = alex.get("/api/matches").json()[0]
    assert last["profile"]["name"] == "Maya"
    assert last["lastMessage"]["text"] == "hello" and last["lastMessage"]["mine"]


def test_real_people_see_each_others_messages(make_user):
    alex, bea = make_user("Alex"), make_user("Bea")
    match_users(alex, bea)
    send(bea, alex.user["id"], "Hey Alex!")
    last = alex.get(f"/api/messages/{bea.user['id']}").json()["messages"][-1]
    assert last["text"] == "Hey Alex!" and last["mine"] is False


def test_timestamps_are_browser_safe(make_user):
    # Safari can't read Postgres' microsecond timestamps, so the API sends whole seconds in UTC.
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"])
    match = alex.get("/api/matches").json()[0]
    for stamp in [match["matchedAt"], match["lastMessage"]["sentAt"]]:
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp)
