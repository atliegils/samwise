"""FastAPI server and resilient startup health checks for Samwise."""

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel

from agent.config import settings
from agent.core import check_gemini, execute_scheduled_run, run_agent
from agent.tools.google_workspace import check_google_workspace
from agent.tools.location import check_location
from agent.tools.scheduler import init_scheduler, shutdown_scheduler
from agent.tools.vault import check_vault
from agent.tools.whatsapp import (
    PROCESSED_MESSAGES_CACHE,
    SENT_MESSAGES_CACHE,
    check_whatsapp,
    send_whatsapp_message,
)

logger = logging.getLogger("samwise")

STARTUP_STATUS: dict[str, dict[str, Any]] = {}


def run_startup_checks() -> dict[str, dict[str, Any]]:
    """Tests all feature connections on startup, logging errors without crashing the app."""
    checks = {
        "gemini": check_gemini,
        "vault": check_vault,
        "scheduler": lambda: init_scheduler(execute_scheduled_run),
        "whatsapp": check_whatsapp,
        "google_workspace": check_google_workspace,
        "location": check_location,
    }

    results: dict[str, dict[str, Any]] = {}
    for name, check_fn in checks.items():
        try:
            ok, detail = check_fn()
        except Exception as e:
            ok, detail = False, f"Unexpected check error: {e}"

        results[name] = {"operational": ok, "detail": detail}
        status_tag = "[OK]" if ok else "[ERROR]"
        suffix = detail if ok else f"NOT OPERATIONAL: {detail}"
        print(f"[Startup] {status_tag} {name}: {suffix}")

    STARTUP_STATUS.clear()
    STARTUP_STATUS.update(results)
    return results


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run non-blocking feature connection checks on startup and clean up on exit."""
    run_startup_checks()
    yield
    shutdown_scheduler()


app = FastAPI(title="Samwise Agent", version="0.1.0", lifespan=lifespan)


class ChatRequest(BaseModel):
    prompt: str


class ChatResponse(BaseModel):
    response: str


def clean_phone_number(phone: str) -> str:
    """Removes all non-digit characters from a phone number."""
    return "".join(c for c in phone if c.isdigit())


def process_incoming_prompt(text: str) -> None:
    """Executes the agent loop in the background."""
    try:
        run_agent(text)
    except Exception as e:
        logger.error("Core loop failed: %s", e)
        send_whatsapp_message("System Error: I encountered a fault while processing your message.")


@app.get("/health")
async def health() -> dict[str, Any]:
    """Healthcheck endpoint reporting overall server status and individual feature checks."""
    return {"status": "ok", "features": STARTUP_STATUS}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Direct synchronous chat endpoint for local development and testing."""
    reply = run_agent(request.prompt)
    return ChatResponse(response=reply)


@app.post("/webhook")
async def whatsapp_webhook(payload: dict, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Receives incoming message events from Evolution API."""
    if payload.get("event") != "messages.upsert":
        return {"status": "ignored_event"}

    data = payload.get("data", {})
    msg_info = data.get("key", {})
    msg_body = data.get("message", {})

    msg_id = msg_info.get("id")
    remote_jid = msg_info.get("remoteJid", "")
    remote_jid_alt = msg_info.get("remoteJidAlt", "")
    from_me = bool(msg_info.get("fromMe", False))
    status = data.get("status")
    text = msg_body.get("conversation") or msg_body.get("extendedTextMessage", {}).get("text")

    if msg_id and msg_id in SENT_MESSAGES_CACHE:
        return {"status": "ignored_bot_response"}

    if msg_id and msg_id in PROCESSED_MESSAGES_CACHE:
        return {"status": "ignored_duplicate"}

    if from_me and status in ("READ", "PLAYED"):
        return {"status": "ignored_status_update"}

    if not settings.user_phone_number:
        return {"status": "ignored_missing_config"}

    user_digits = clean_phone_number(settings.user_phone_number)
    remote_digits = clean_phone_number(remote_jid.split("@")[0])
    alt_digits = clean_phone_number(remote_jid_alt.split("@")[0]) if remote_jid_alt else ""
    phone_matches = bool(user_digits) and user_digits in (remote_digits, alt_digits)
    is_lid_self_chat = remote_jid.endswith("@lid") and not remote_jid_alt and from_me

    if not (phone_matches or is_lid_self_chat):
        return {"status": "ignored_non_user_chat"}

    if text:
        if msg_id:
            PROCESSED_MESSAGES_CACHE.append(msg_id)
        background_tasks.add_task(process_incoming_prompt, text)

    return {"status": "received"}
