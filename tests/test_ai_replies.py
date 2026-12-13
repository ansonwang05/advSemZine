"""Demo profiles answering with AI (using a fake chatbot)."""

import asyncio

import app as duo
from conftest import match_users, match_with_demo, send


def test_ai_flag_shows_when_ai_is_on(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    assert alex.get(f"/api/messages/{maya['id']}").json()["profile"]["aiReplies"] is True


def test_demo_profile_replies(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"], "Dumplings this weekend?")
    last = alex.get(f"/api/messages/{maya['id']}").json()["messages"][-1]
    assert last["text"] == "Hi Alex, it's Maya!" and last["mine"] is False


def test_chat_history_is_sent_to_the_ai(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"], "Dumplings this weekend?")
    assert ai_on[-1]["partner_name"] == "Alex"
    assert ai_on[-1]["history"][-1] == {"role": "user", "content": "Dumplings this weekend?"}


def test_real_people_never_get_ai_replies(make_user, ai_on):
    alex, bea = make_user("Alex"), make_user("Bea")
    match_users(alex, bea)
    send(bea, alex.user["id"], "hi")
    assert ai_on == []


def test_demo_only_answers_once(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    send(alex, maya["id"])
    count = len(alex.get(f"/api/messages/{maya['id']}").json()["messages"])
    asyncio.run(duo.reply_as_demo(maya["id"], alex.user["id"]))  # its last message is already a reply
    assert len(alex.get(f"/api/messages/{maya['id']}").json()["messages"]) == count
