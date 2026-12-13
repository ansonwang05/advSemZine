"""Discover, swiping and matching."""

from conftest import demo_profile


def test_new_user_sees_8_demo_profiles(make_user):
    profiles = make_user("Alex").get("/api/discover").json()
    assert len(profiles) == 8
    assert all(p["isDemo"] for p in profiles)
    assert not any(p["aiReplies"] for p in profiles)  # AI is off in tests unless ai_on is used


def test_liking_a_demo_that_likes_back_is_a_match(make_user):
    alex = make_user("Alex")
    maya = demo_profile(alex, "Maya")
    assert alex.post("/api/swipe", json={"targetId": maya["id"], "liked": True}).json()["match"] is True


def test_liking_a_demo_that_does_not_like_back(make_user):
    alex = make_user("Alex")
    priya = demo_profile(alex, "Priya")
    assert alex.post("/api/swipe", json={"targetId": priya["id"], "liked": True}).json()["match"] is False


def test_swiped_profiles_leave_discover(make_user):
    alex = make_user("Alex")
    maya = demo_profile(alex, "Maya")
    alex.post("/api/swipe", json={"targetId": maya["id"], "liked": False})
    assert len(alex.get("/api/discover").json()) == 7


def test_bad_swipes(make_user):
    alex = make_user("Alex")
    assert alex.post("/api/swipe", json={"targetId": 9999, "liked": True}).status_code == 404
    assert alex.post("/api/swipe", json={"targetId": "abc"}).status_code == 400
    assert alex.post("/api/swipe", json={"targetId": alex.user["id"], "liked": True}).status_code == 404


def test_real_people_shown_before_demos(make_user):
    make_user("Alex")
    first = make_user("Bea").get("/api/discover").json()[0]
    assert first["name"] == "Alex" and first["isDemo"] is False


def test_two_people_match_when_both_like(make_user):
    alex, bea = make_user("Alex"), make_user("Bea")
    assert alex.post("/api/swipe", json={"targetId": bea.user["id"], "liked": True}).json()["match"] is False
    assert bea.post("/api/swipe", json={"targetId": alex.user["id"], "liked": True}).json()["match"] is True


def test_profile_update(make_user):
    alex = make_user("Alex")
    response = alex.put("/api/me", json={
        "firstName": "Alexander", "birthdate": "1998-05-04", "city": "Boston, MA", "job": "Nurse",
        "bio": "Hi", "gender": "Man", "seeking": "Women", "interests": ["Running", " ", "Books"],
    })
    assert response.status_code == 200
    assert response.json()["interests"] == ["Running", "Books"]
    assert response.json()["city"] == "Boston, MA"


def test_profile_update_rejects_under_18(make_user):
    assert make_user("Alex").put("/api/me", json={"firstName": "A", "birthdate": "2015-01-01"}).status_code == 400
