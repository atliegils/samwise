"""Tests for FastAPI endpoints and non-blocking startup checks in agent.main."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from agent.config import settings
from agent.main import app, run_startup_checks
from agent.tools.scheduler import shutdown_scheduler
from agent.tools.whatsapp import PROCESSED_MESSAGES_CACHE, SENT_MESSAGES_CACHE

client = TestClient(app)


def test_health() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "features" in data


def test_startup_checks_do_not_crash_when_features_fail(monkeypatch, capsys) -> None:
    """Verifies that broken feature connections log errors on startup without crashing the app."""
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "whatsapp_api_key", "")
    monkeypatch.setattr(settings, "gcp_bucket_name", "")

    try:
        results = run_startup_checks()
        captured = capsys.readouterr().out

        assert results["vault"]["operational"] is True
        assert results["gemini"]["operational"] is False
        assert results["whatsapp"]["operational"] is False
        assert results["location"]["operational"] is False
        assert "[Startup] [ERROR] gemini: NOT OPERATIONAL" in captured
        assert "[Startup] [ERROR] whatsapp: NOT OPERATIONAL" in captured

        # App still responds normally even when several features are not operational
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["features"]["gemini"]["operational"] is False
    finally:
        shutdown_scheduler()


@patch("agent.main.run_agent", return_value="Hello from Sam!")
def test_chat_endpoint(mock_run_agent: MagicMock) -> None:
    resp = client.post("/chat", json={"prompt": "Hi Sam"})
    assert resp.status_code == 200
    assert resp.json() == {"response": "Hello from Sam!"}
    mock_run_agent.assert_called_once_with("Hi Sam")


@pytest.mark.parametrize(
    ("phone_cfg", "cached_id", "payload", "expected_status"),
    [
        ("+12345", None, {"event": "connection.update"}, "ignored_event"),
        (
            "+12345",
            "BOT_MSG_1",
            {
                "event": "messages.upsert",
                "data": {
                    "key": {"id": "BOT_MSG_1", "remoteJid": "12345@s.whatsapp.net"},
                    "message": {"conversation": "Echo"},
                },
            },
            "ignored_bot_response",
        ),
        (
            "+12345",
            None,
            {
                "event": "messages.upsert",
                "data": {
                    "key": {
                        "id": "MSG_READ_1",
                        "remoteJid": "12345@s.whatsapp.net",
                        "fromMe": True,
                    },
                    "status": "READ",
                    "message": {"conversation": "Already read sync"},
                },
            },
            "ignored_status_update",
        ),
        (
            "",
            None,
            {
                "event": "messages.upsert",
                "data": {
                    "key": {"remoteJid": "12345@s.whatsapp.net"},
                    "message": {"conversation": "Hi"},
                },
            },
            "ignored_missing_config",
        ),
        (
            "+1234567890",
            None,
            {
                "event": "messages.upsert",
                "data": {
                    "key": {"remoteJid": "999999999@s.whatsapp.net", "fromMe": False},
                    "message": {"conversation": "Hello"},
                },
            },
            "ignored_non_user_chat",
        ),
        (
            "+1234567890",
            None,
            {
                "event": "messages.upsert",
                "data": {
                    "key": {"remoteJid": "999999999@s.whatsapp.net", "fromMe": True},
                    "message": {"conversation": "Texting a friend"},
                },
            },
            "ignored_non_user_chat",
        ),
    ],
)
def test_webhook_ignored_cases(
    monkeypatch,
    phone_cfg: str,
    cached_id: str | None,
    payload: dict,
    expected_status: str,
) -> None:
    SENT_MESSAGES_CACHE.clear()
    PROCESSED_MESSAGES_CACHE.clear()
    monkeypatch.setattr(settings, "user_phone_number", phone_cfg)
    if cached_id:
        SENT_MESSAGES_CACHE.append(cached_id)

    resp = client.post("/webhook", json=payload)
    assert resp.status_code == 200
    assert resp.json() == {"status": expected_status}
    if cached_id:
        assert cached_id in SENT_MESSAGES_CACHE


@patch("agent.main.run_agent", return_value="Logged.")
def test_webhook_deduplicates_repeated_user_message(
    mock_run_agent: MagicMock,
    monkeypatch,
) -> None:
    SENT_MESSAGES_CACHE.clear()
    PROCESSED_MESSAGES_CACHE.clear()
    monkeypatch.setattr(settings, "user_phone_number", "+354-691-0978")

    first_payload = {
        "event": "messages.upsert",
        "data": {
            "key": {
                "id": "ACD7F3DE4498D241761C9E9A22BA6346",
                "remoteJid": "3546910978@s.whatsapp.net",
                "fromMe": True,
            },
            "status": "SERVER_ACK",
            "message": {"conversation": "Update my home address"},
        },
    }
    second_payload = {
        "event": "messages.upsert",
        "data": {
            "key": {
                "id": "ACD7F3DE4498D241761C9E9A22BA6346",
                "remoteJid": "3546910978@s.whatsapp.net",
                "fromMe": True,
            },
            "status": "READ",
            "message": {"conversation": "Update my home address"},
        },
    }

    resp1 = client.post("/webhook", json=first_payload)
    assert resp1.status_code == 200
    assert resp1.json() == {"status": "received"}

    resp2 = client.post("/webhook", json=second_payload)
    assert resp2.status_code == 200
    assert resp2.json() == {"status": "ignored_duplicate"}

    mock_run_agent.assert_called_once_with("Update my home address")
