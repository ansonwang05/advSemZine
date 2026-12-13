"""AI replies for demo (sample) profiles.

Works with any OpenAI-compatible chat API. Configure it in .env:

  CHATBOT_API_KEY   your key; leave empty to turn AI replies off
  CHATBOT_BASE_URL  defaults to OpenRouter: https://openrouter.ai/api/v1
                    for Gemini use: https://generativelanguage.googleapis.com/v1beta/openai
  CHATBOT_MODEL     defaults to "openrouter/auto"; for Gemini use a Gemini model name
"""

import logging
import os

import httpx

log = logging.getLogger("duo.chatbot")

MAX_REPLY_CHARS = 500


def enabled():
    return bool(os.environ.get("CHATBOT_API_KEY"))


def system_prompt(persona, partner_name):
    interests = ", ".join(persona["interests"]) or "not listed"
    return (
        f"You are playing {persona['name']}, a demo profile on Duo, a dating app. "
        f"{persona['name']} is {persona['age']}, works as {persona['job'] or 'something they keep vague'}, "
        f"lives in {persona['city'] or 'an undisclosed city'}. Their bio: \"{persona['bio']}\". "
        f"Interests: {interests}.\n\n"
        f"You matched with {partner_name} and are texting in the app. Write like a real text message: "
        "1 to 3 short sentences, warm, a little playful, and sometimes ask a question back. "
        "Keep emojis rare. No lists, no stage directions.\n\n"
        "This profile is labeled as a demo in the app. If someone sincerely asks whether you are a "
        "real person, a bot or an AI, say honestly that you are an AI demo profile. Never ask for or "
        "share personal contact details, money, or anything off-platform, and keep things friendly "
        "and appropriate."
    )


async def reply(persona, partner_name, history):
    """Generate the demo profile's next message. Returns None if anything goes wrong.

    history: list of {"role": "user" | "assistant", "content": str}, oldest first,
    where "assistant" messages are the ones the demo profile sent.
    """
    api_key = os.environ.get("CHATBOT_API_KEY")
    if not api_key:
        return None
    base_url = os.environ.get("CHATBOT_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    model = os.environ.get("CHATBOT_MODEL", "openrouter/auto")

    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt(persona, partner_name)}, *history],
        "max_tokens": 200,
        "temperature": 0.9,
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"].get("content") or ""
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
        log.warning("Chatbot reply failed: %s", error)
        return None

    content = content.strip()[:MAX_REPLY_CHARS]
    return content or None
