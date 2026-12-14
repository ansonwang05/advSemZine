"""chatbot.py on its own."""

import asyncio

import httpx

import chatbot
from conftest import REAL_CHATBOT_REPLY

PERSONA = {"name": "Maya", "age": 27, "job": "", "city": "", "bio": "", "interests": []}


def test_off_without_a_key(monkeypatch):
    monkeypatch.setenv("CHATBOT_API_KEY", "")
    assert chatbot.enabled() is False


def test_failed_request_returns_none(monkeypatch):
    # Points at a port where nothing is listening, so it fails without using the internet.
    monkeypatch.setenv("CHATBOT_API_KEY", "x")
    monkeypatch.setenv("CHATBOT_BASE_URL", "http://127.0.0.1:9")
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) is None


def test_prompt_includes_profile_details():
    prompt = chatbot.system_prompt({**PERSONA, "interests": ["Hiking"]}, "Alex")
    assert "Maya" in prompt and "Alex" in prompt and "Hiking" in prompt


def fake_ai(monkeypatch, handler):
    """Answer the chatbot's HTTP requests with handler(request) instead of the internet."""
    real_client = httpx.AsyncClient
    monkeypatch.setattr(chatbot.httpx, "AsyncClient",
                        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))


def ok(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def use_keys(monkeypatch, main="main-key", backup=""):
    monkeypatch.setenv("CHATBOT_API_KEY", main)
    monkeypatch.setenv("CHATBOT_BASE_URL", "https://main.test/v1")
    monkeypatch.setenv("CHATBOT_MODEL", "main-model")
    monkeypatch.setenv("CHATBOT_BACKUP_API_KEY", backup)
    monkeypatch.setenv("CHATBOT_BACKUP_BASE_URL", "")
    monkeypatch.setenv("CHATBOT_BACKUP_MODEL", "")


def test_uses_main_provider(monkeypatch):
    use_keys(monkeypatch, backup="backup-key")
    seen = []
    fake_ai(monkeypatch, lambda request: seen.append(request.headers["authorization"]) or ok("hi from main"))
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) == "hi from main"
    assert seen == ["Bearer main-key"]  # backup not needed


def test_rate_limited_main_falls_back_to_backup(monkeypatch):
    use_keys(monkeypatch, backup="backup-key")
    monkeypatch.setenv("CHATBOT_BACKUP_MODEL", "backup-model")
    seen = []

    def handler(request):
        seen.append((request.headers["authorization"], request.read().decode()))
        if request.headers["authorization"] == "Bearer main-key":
            return httpx.Response(429, json={"error": {"message": "Rate limit exceeded"}})
        return ok("hi from backup")

    fake_ai(monkeypatch, handler)
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) == "hi from backup"
    assert [auth for auth, _ in seen] == ["Bearer main-key", "Bearer backup-key"]
    assert '"backup-model"' in seen[1][1]


def test_backup_uses_main_url_and_model_by_default(monkeypatch):
    use_keys(monkeypatch, backup="backup-key")
    urls = []

    def handler(request):
        urls.append((str(request.url), request.read().decode()))
        return httpx.Response(500) if len(urls) == 1 else ok("hi")

    fake_ai(monkeypatch, handler)
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) == "hi"
    assert urls[1][0] == "https://main.test/v1/chat/completions" and '"main-model"' in urls[1][1]


def test_empty_reply_falls_back(monkeypatch):
    use_keys(monkeypatch, backup="backup-key")
    replies = iter([ok(""), ok("second try")])
    fake_ai(monkeypatch, lambda request: next(replies))
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) == "second try"


def test_all_failing_returns_none(monkeypatch):
    use_keys(monkeypatch, backup="backup-key")
    fake_ai(monkeypatch, lambda request: httpx.Response(429))
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) is None


def test_no_backup_set(monkeypatch):
    use_keys(monkeypatch)
    calls = []
    fake_ai(monkeypatch, lambda request: calls.append(1) or httpx.Response(429))
    assert asyncio.run(REAL_CHATBOT_REPLY(PERSONA, "Alex", [])) is None
    assert len(calls) == 1
