"""The home page's featured profiles, and browser caching."""


def test_featured_profiles_are_public(anon):
    profiles = anon.get("/api/featured").json()
    assert [p["name"] for p in profiles] == ["Maya", "Jordan", "Sam", "Chris"]
    assert all(p["isDemo"] for p in profiles)


def test_featured_profiles_all_like_back(make_user):
    # So liking one on Discover after signing up always gives a match.
    alex = make_user("Alex")
    for p in alex.get("/api/featured").json():
        assert alex.post("/api/swipe", json={"targetId": p["id"], "liked": True}).json()["match"] is True


def test_featured_does_not_include_real_people(make_user, anon):
    make_user("Alex")
    assert all(p["isDemo"] for p in anon.get("/api/featured").json())


def test_browsers_check_for_new_files(anon):
    # Without this, browsers can keep running old JavaScript after a change.
    assert anon.get("/js/messages.js").headers["cache-control"] == "no-cache"
