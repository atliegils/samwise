"""Tests for WhatsApp tool and startup check."""

from unittest.mock import MagicMock, patch

from agent.config import settings
from agent.tools.whatsapp import SENT_MESSAGES_CACHE, check_whatsapp, send_whatsapp_message


def test_check_whatsapp_missing_config(monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_api_key", "")
    ok, msg = check_whatsapp()
    assert not ok
    assert "WHATSAPP_API_KEY" in msg


@patch("agent.tools.whatsapp.httpx.get")
def test_check_whatsapp_reachable_and_paired(mock_get: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_api_key", "real-key")
    monkeypatch.setattr(settings, "user_phone_number", "+40712345678")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"instance": {"state": "open"}}
    mock_get.return_value = mock_resp

    ok, msg = check_whatsapp()
    assert ok
    assert "state=open" in msg

    mock_resp.json.return_value = {"instance": {"state": "connecting"}}
    ok2, msg2 = check_whatsapp()
    assert not ok2
    assert "not paired yet (state=connecting)" in msg2


@patch("agent.tools.whatsapp.httpx.post")
def test_send_whatsapp_message_caches_msg_id(mock_post: MagicMock, monkeypatch) -> None:
    SENT_MESSAGES_CACHE.clear()
    monkeypatch.setattr(settings, "whatsapp_api_key", "real-key")
    monkeypatch.setattr(settings, "user_phone_number", "+40712345678")

    mock_resp = MagicMock()
    mock_resp.status_code = 201
    mock_resp.json.return_value = {"key": {"id": "MSG_999"}}
    mock_post.return_value = mock_resp

    result = send_whatsapp_message("Hello Atli!")
    assert "MSG_999" in result
    assert "MSG_999" in SENT_MESSAGES_CACHE


@patch("agent.tools.whatsapp.httpx.post")
def test_send_whatsapp_message_handles_gateway_failure(mock_post: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_api_key", "real-key")
    monkeypatch.setattr(settings, "user_phone_number", "+40712345678")

    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Error"
    mock_post.return_value = mock_resp

    result = send_whatsapp_message("Hello")
    assert result.startswith("Failed to send message")
