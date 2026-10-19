"""Tests for the core Gemini agent loop and startup check."""

from unittest.mock import MagicMock, patch

from agent.config import settings
from agent.core import (
    check_gemini,
    execute_scheduled_run,
    get_genai_client,
    load_system_prompt,
    run_agent,
)


def test_load_system_prompt_includes_soul_and_timestamp() -> None:
    prompt = load_system_prompt()
    assert "My name is Sam." in prompt
    assert "Current Absolute Time:" in prompt


def test_check_gemini_missing_credentials(monkeypatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "")
    ok, msg = check_gemini()
    assert not ok
    assert "GEMINI_API_KEY is not configured" in msg


@patch("agent.core.get_genai_client")
def test_check_gemini_connected(mock_get_client: MagicMock, monkeypatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-api-key")
    ok, msg = check_gemini()
    assert ok
    assert "Connected to" in msg
    mock_get_client.return_value.models.get.assert_called_once_with(model=settings.gemini_model)


@patch("agent.core.genai.Client")
def test_get_genai_client_api_key_and_retry_options(
    mock_client_cls: MagicMock, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-api-key")
    get_genai_client()
    mock_client_cls.assert_called_once()
    call_kwargs = mock_client_cls.call_args.kwargs
    assert call_kwargs["api_key"] == "test-api-key"
    assert call_kwargs["http_options"].retry_options.attempts == 5


@patch("agent.core.get_genai_client")
def test_run_agent_uses_chat_send_message_with_tools(mock_get_client: MagicMock) -> None:
    mock_client = MagicMock()
    mock_chat = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "Note created and ready!"
    mock_chat.send_message.return_value = mock_response
    mock_client.chats.create.return_value = mock_chat
    mock_get_client.return_value = mock_client

    def dummy_tool(x: int) -> int:
        """Doubles x."""
        return x * 2

    output = run_agent("Double 21", tools=[dummy_tool])

    assert output == "Note created and ready!"
    mock_client.chats.create.assert_called_once()
    create_kwargs = mock_client.chats.create.call_args.kwargs
    assert create_kwargs["model"] == settings.gemini_model
    assert create_kwargs["config"].tools == [dummy_tool]
    mock_chat.send_message.assert_called_once_with("Double 21")


@patch("agent.core.run_agent", return_value="Done.")
def test_execute_scheduled_run(mock_run_agent: MagicMock) -> None:
    res = execute_scheduled_run("Check calendar", priority="urgent")
    assert res == "Done."
    assert "Priority: urgent" in mock_run_agent.call_args.args[0]
