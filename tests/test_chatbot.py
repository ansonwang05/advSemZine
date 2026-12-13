"""chatbot.py on its own."""

import asyncio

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
