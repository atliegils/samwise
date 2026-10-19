"""WhatsApp tool interfacing with the Evolution API gateway via httpx."""

from collections import deque

import httpx

from agent.config import settings

# Bounded caches of message IDs to prevent webhook echo loops and duplicate processing
SENT_MESSAGES_CACHE: deque[str] = deque(maxlen=200)
PROCESSED_MESSAGES_CACHE: deque[str] = deque(maxlen=200)


def check_whatsapp() -> tuple[bool, str]:
    """Tests WhatsApp configuration, gateway reachability, and instance pairing state."""
    if not settings.whatsapp_api_key or settings.whatsapp_api_key == "your-whatsapp-api-key":
        return False, "WHATSAPP_API_KEY is not configured"
    if not settings.user_phone_number or settings.user_phone_number == "+1234567890":
        return False, "USER_PHONE_NUMBER is not configured"

    url = (
        f"{settings.whatsapp_api_url.rstrip('/')}"
        f"/instance/connectionState/{settings.whatsapp_instance}"
    )
    try:
        resp = httpx.get(url, headers={"apikey": settings.whatsapp_api_key}, timeout=3.0)
        if resp.status_code == 200:
            state = resp.json().get("instance", {}).get("state", "unknown")
            if state == "open":
                return True, f"Instance '{settings.whatsapp_instance}' connected (state=open)"
            return (
                False,
                f"Instance '{settings.whatsapp_instance}' not paired yet (state={state})",
            )
        return (
            False,
            f"Gateway returned {resp.status_code} for '{settings.whatsapp_instance}'",
        )
    except Exception as e:
        return False, f"Cannot reach WhatsApp gateway at {settings.whatsapp_api_url}: {e}"


def send_whatsapp_message(message: str) -> str:
    """Dispatches an outgoing WhatsApp text message to the user's phone.

    Args:
        message: The text content to send to the user.

    Returns:
        Confirmation message or error details.
    """
    if not settings.whatsapp_api_key:
        return "Error: WHATSAPP_API_KEY environment variable is not set."
    if not settings.user_phone_number:
        return "Error: USER_PHONE_NUMBER environment variable is not set."

    url = f"{settings.whatsapp_api_url.rstrip('/')}/message/sendText/{settings.whatsapp_instance}"
    headers = {"Content-Type": "application/json", "apikey": settings.whatsapp_api_key}
    payload = {"number": settings.user_phone_number, "text": message}

    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=10.0)
        if resp.status_code in (200, 201):
            try:
                msg_id = resp.json().get("key", {}).get("id")
                if msg_id:
                    SENT_MESSAGES_CACHE.append(msg_id)
                    return f"Success: Message sent (id={msg_id})."
            except Exception:
                pass
            return "Success: Message transmitted to user via WhatsApp."
        return f"Failed to send message. Gateway returned status {resp.status_code}: {resp.text}"
    except Exception as e:
        return f"Network error reaching WhatsApp gateway at {settings.whatsapp_api_url}: {e}"
