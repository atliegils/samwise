"""Minimal Gemini agent loop using the official google-genai SDK."""

from collections.abc import Callable
from datetime import datetime

from google import genai
from google.genai import types

from agent.config import settings
from agent.tools import DEFAULT_TOOLS


def get_genai_client() -> genai.Client:
    """Initializes the Google GenAI client with built-in HTTP 429 retry options."""
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(
                attempts=5,
                initial_delay=5.0,
                max_delay=30.0,
            ),
        ),
    )


def check_gemini() -> tuple[bool, str]:
    """Tests whether GEMINI_API_KEY is configured and can reach the Gemini model."""
    if not settings.gemini_api_key or settings.gemini_api_key == "your-gemini-api-key":
        return False, "GEMINI_API_KEY is not configured"

    try:
        client = get_genai_client()
        client.models.get(model=settings.gemini_model)
        return True, f"Connected to {settings.gemini_model}"
    except Exception as e:
        return False, f"Gemini connection failed: {e}"


def load_system_prompt() -> str:
    """Loads the soul.md persona and injects the current timestamp."""
    base_prompt = settings.soul_file.read_text(encoding="utf-8")
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"{base_prompt}\n\nCurrent Absolute Time: {current_time}"


def run_agent(prompt: str, tools: list[Callable] | None = None) -> str:
    """Runs the Gemini chat session with automatic function calling for the provided tools."""
    active_tools = DEFAULT_TOOLS if tools is None else tools
    client = get_genai_client()

    chat = client.chats.create(
        model=settings.gemini_model,
        config=types.GenerateContentConfig(
            system_instruction=load_system_prompt(),
            tools=active_tools,
        ),
    )
    response = chat.send_message(prompt)
    return response.text or ""


def execute_scheduled_run(reason: str, priority: str = "normal") -> str:
    """Callback fired by APScheduler when a self-scheduled run is due."""
    prompt = (
        "[AUTONOMOUS SCHEDULED RUN]\n"
        f"Priority: {priority}\n"
        f"Reason: {reason}\n\n"
        "Act on this reason now using your tools. If you need to reach the user, "
        "use send_whatsapp_message. Log what you did in your vault."
    )
    return run_agent(prompt, tools=DEFAULT_TOOLS)
