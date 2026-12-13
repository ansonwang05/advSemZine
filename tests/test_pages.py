"""Static files and which pages need you to be signed in."""


def test_home_page(anon):
    response = anon.get("/")
    assert response.status_code == 200
    assert "<h1>Duo</h1>" in response.text


def test_css_is_served(anon):
    assert anon.get("/css/style.css").status_code == 200


def test_server_files_are_not_served(anon):
    assert anon.get("/app.py").status_code == 404
    assert anon.get("/.env").status_code == 404
    assert anon.get("/../app.py").status_code == 404
    assert anon.get("/%2e%2e/app.py").status_code == 404


def test_app_pages_redirect_when_signed_out(anon):
    for page in ["discover", "messages", "profile"]:
        response = anon.get(f"/{page}.html")
        assert response.status_code == 302
        assert response.headers["location"] == "/signin.html"


def test_signin_page_when_signed_out(anon):
    assert anon.get("/signin.html").status_code == 200


def test_signed_in_users_skip_signin_page(make_user, new_client):
    alex = make_user("Alex")
    pages = new_client(follow_redirects=False)
    pages.cookies.update(alex.cookies)
    assert pages.get("/signin.html").status_code == 302
    assert pages.get("/discover.html").status_code == 200


def test_api_docs(anon):
    assert anon.get("/docs").status_code == 200
