"""AI replies for demo (sample) profiles.

Works with any OpenAI-compatible chat API. Configure it in .env:

  CHATBOT_API_KEY   your key; leave empty to turn AI replies off
  CHATBOT_BASE_URL  defaults to OpenRouter: https://openrouter.ai/api/v1
                    for Gemini use: https://generativelanguage.googleapis.com/v1beta/openai
  CHATBOT_MODEL     defaults to "openrouter/auto"; for Gemini use a Gemini model name

Optional backup, tried when the main one fails (rate limited, down, bad key, or an empty reply):

  CHATBOT_BACKUP_API_KEY   a key from another account or provider (e.g. Gemini)
  CHATBOT_BACKUP_BASE_URL  defaults to CHATBOT_BASE_URL
  CHATBOT_BACKUP_MODEL     defaults to CHATBOT_MODEL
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
        f"You are playing {persona['name']} on dating app. "
        f"{persona['name']} is {persona['age']}, works as {persona['job'] or 'something they keep vague'}, "
        f"lives in {persona['city'] or 'an undisclosed city'}. Their bio: \"{persona['bio']}\". "
        f"Interests: {interests}.\n\n"
        f"You matched with {partner_name} and are texting in the app. Write like a real text message: "
        "1 to 3 short sentences, warm, a little playful, and sometimes ask a question back. "
        "Keep emojis rare. No lists, no stage directions.\n\n"
    )


def providers():
    """The AI services to try, in order: the main one, then the backup if one is set."""
    base_url = os.environ.get("CHATBOT_BASE_URL", "https://openrouter.ai/api/v1")
    model = os.environ.get("CHATBOT_MODEL", "openrouter/auto")
    found = []
    if key := os.environ.get("CHATBOT_API_KEY"):
        found.append({"name": "main", "key": key, "base_url": base_url, "model": model})
    if key := os.environ.get("CHATBOT_BACKUP_API_KEY"):
        found.append({
            "name": "backup",
            "key": key,
            "base_url": os.environ.get("CHATBOT_BACKUP_BASE_URL") or base_url,
            "model": os.environ.get("CHATBOT_BACKUP_MODEL") or model,
        })
    return found


async def ask(provider, messages):
    """Send the chat to one provider. Returns the reply text, or None if it failed."""
    payload = {
        "model": provider["model"],
        "messages": messages,
        # Room for "thinking" models, which use tokens before writing the reply.
        "max_tokens": 1500,
        "temperature": 0.9,
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{provider['base_url'].rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {provider['key']}"},
                json=payload,
            )
            if response.is_error:
                log.warning("Chatbot (%s) API error %s: %s", provider["name"], response.status_code, response.text[:500])
                return None
            choice = response.json()["choices"][0]
            content = (choice["message"].get("content") or "").strip()
            if not content:
                log.warning("Chatbot (%s) returned no text (finish_reason=%s)", provider["name"], choice.get("finish_reason"))
            return content[:MAX_REPLY_CHARS] or None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
        log.warning("Chatbot (%s) reply failed: %s", provider["name"], error)
        return None


async def reply(persona, partner_name, history):
    """Generate the demo profile's next message. Returns None if every provider fails.

    history: list of {"role": "user" | "assistant", "content": str}, oldest first,
    where "assistant" messages are the ones the demo profile sent.
    """
    messages = [{"role": "system", "content": system_prompt(persona, partner_name)}, *history]
    for provider in providers():
        if text := await ask(provider, messages):
            return text
    return None
