"""Tests for Google Workspace tools (Calendar, Gmail, Drive) and startup check."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from agent.config import settings
from agent.tools.google_workspace import (
    check_google_workspace,
    get_latest_emails,
    get_upcoming_events,
    list_recent_files,
)


def test_check_google_workspace_missing_token(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "google_token_file", tmp_path / "missing_token.json")
    ok, msg = check_google_workspace()
    assert not ok
    assert "not found" in msg


@patch("agent.tools.google_workspace._get_credentials")
@patch("agent.tools.google_workspace.build")
def test_get_upcoming_events(mock_build: MagicMock, mock_creds: MagicMock) -> None:
    mock_service = MagicMock()
    mock_service.events().list().execute.return_value = {
        "items": [
            {"start": {"dateTime": "2026-10-18T10:00:00Z"}, "summary": "Team Sync"},
        ]
    }
    mock_build.return_value = mock_service

    output = get_upcoming_events(max_results=3)
    assert "- 2026-10-18T10:00:00Z: Team Sync" in output


@patch("agent.tools.google_workspace._get_credentials")
@patch("agent.tools.google_workspace.build")
def test_get_latest_emails(mock_build: MagicMock, mock_creds: MagicMock) -> None:
    mock_service = MagicMock()
    mock_service.users().messages().list().execute.return_value = {"messages": [{"id": "m1"}]}
    mock_service.users().messages().get().execute.return_value = {
        "payload": {
            "headers": [
                {"name": "From", "value": "alice@example.com"},
                {"name": "Subject", "value": "Project Update"},
            ]
        }
    }
    mock_build.return_value = mock_service

    output = get_latest_emails(max_results=1)
    assert "From: alice@example.com" in output
    assert "Subject: Project Update" in output


@patch("agent.tools.google_workspace._get_credentials")
@patch("agent.tools.google_workspace.build")
def test_list_recent_files(mock_build: MagicMock, mock_creds: MagicMock) -> None:
    mock_service = MagicMock()
    mock_service.files().list().execute.return_value = {
        "files": [{"id": "1", "name": "Architecture.pdf", "modifiedTime": "2026-10-17T12:00:00Z"}]
    }
    mock_build.return_value = mock_service

    output = list_recent_files(max_results=2)
    assert "- Architecture.pdf (Last Modified: 2026-10-17T12:00:00Z)" in output
