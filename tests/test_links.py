"""Free AI messages per day, then paying with links (pretend currency)."""

import app as duo
from conftest import match_users, match_with_demo, send


def use_free_messages(client, demo_id):
    for i in range(duo.FREE_BOT_MESSAGES):
        assert send(client, demo_id, f"free {i}").status_code == 201


def test_new_users_start_with_no_links(make_user):
    assert make_user("Alex").get("/api/me").json()["links"] == 0


def test_chat_shows_allowance(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    allowance = alex.get(f"/api/messages/{maya['id']}").json()["allowance"]
    assert allowance["freeLeft"] == duo.FREE_BOT_MESSAGES and allowance["links"] == 0


def test_blocked_after_free_messages(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    use_free_messages(alex, maya["id"])
    response = send(alex, maya["id"], "one too many")
    assert response.status_code == 402
    assert response.json()["needLinks"] is True
    texts = [m["text"] for m in alex.get(f"/api/messages/{maya['id']}").json()["messages"]]
    assert "one too many" not in texts


def test_messages_cost_links_after_free_ones(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    use_free_messages(alex, maya["id"])
    assert alex.post("/api/links/buy", json={"pack": "small"}).json()["links"] == duo.LINK_PACKS["small"]["links"]
    response = send(alex, maya["id"], "paid")
    assert response.status_code == 201
    assert response.json()["allowance"]["links"] == duo.LINK_PACKS["small"]["links"] - duo.LINKS_PER_MESSAGE


def test_cannot_choose_your_own_amount(make_user):
    alex = make_user("Alex")
    assert alex.post("/api/links/buy", json={"pack": "huge"}).status_code == 400
    result = alex.post("/api/links/buy", json={"pack": "small", "links": 99999, "priceCents": 0}).json()
    assert result["links"] == duo.LINK_PACKS["small"]["links"]
    assert result["spentCents"] == duo.LINK_PACKS["small"]["price_cents"]


def test_buying_needs_sign_in(anon):
    assert anon.post("/api/links/buy", json={"pack": "small"}).status_code == 401


def test_links_info_lists_packs(make_user):
    info = make_user("Alex").get("/api/links").json()
    assert [(p["links"], p["priceCents"]) for p in info["packs"]] == [
        (pack["links"], pack["price_cents"]) for pack in duo.LINK_PACKS.values()]


def test_real_people_chat_for_free(make_user, ai_on):
    alex, bea = make_user("Alex"), make_user("Bea")
    match_users(alex, bea)
    for i in range(duo.FREE_BOT_MESSAGES + 3):
        assert send(alex, bea.user["id"], f"msg {i}").status_code == 201
    assert alex.get(f"/api/messages/{bea.user['id']}").json()["allowance"] is None
    assert alex.get("/api/links").json()["freeLeft"] == duo.FREE_BOT_MESSAGES


def test_free_messages_come_back_after_24_hours(make_user, ai_on, db):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    use_free_messages(alex, maya["id"])
    db.execute("UPDATE messages SET created_at = created_at - interval '25 hours' WHERE sender_id = %s",
               (alex.user["id"],))
    assert alex.get("/api/links").json()["freeLeft"] == duo.FREE_BOT_MESSAGES


def test_no_limit_when_ai_is_off(make_user):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    use_free_messages(alex, maya["id"])
    assert send(alex, maya["id"], "still free").status_code == 201


def test_pretend_spending_adds_up(make_user, ai_on):
    alex = make_user("Alex")
    maya = match_with_demo(alex)
    assert alex.get("/api/links").json()["spentCents"] == 0
    alex.post("/api/links/buy", json={"pack": "small"})
    alex.post("/api/links/buy", json={"pack": "medium"})
    use_free_messages(alex, maya["id"])
    for i in range(3):
        send(alex, maya["id"], f"paid {i}")
    info = alex.get("/api/links").json()
    assert info["spentCents"] == duo.LINK_PACKS["small"]["price_cents"] + duo.LINK_PACKS["medium"]["price_cents"]
    assert info["paidMessages"] == 3  # free messages don't count
    links_bought = duo.LINK_PACKS["small"]["links"] + duo.LINK_PACKS["medium"]["links"]
    assert info["centsPerMessage"] == round(info["spentCents"] / links_bought * duo.LINKS_PER_MESSAGE)
