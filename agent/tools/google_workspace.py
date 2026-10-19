"""Unified Google Workspace tools (Calendar, Gmail, Drive)."""

from datetime import UTC, datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from agent.config import settings

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/calendar",
]


def _get_credentials() -> Credentials:
    """Loads Google OAuth2 user credentials from the configured token file."""
    token_path = settings.google_token_file
    if not token_path.exists():
        raise FileNotFoundError(f"Google token file not found at {token_path}")
    return Credentials.from_authorized_user_file(str(token_path), SCOPES)


def check_google_workspace() -> tuple[bool, str]:
    """Tests whether Google Workspace credentials are present and valid."""
    try:
        creds = _get_credentials()
        if not creds.valid and not creds.refresh_token:
            return False, "Google token is expired and has no refresh token"
        return True, f"Credentials loaded from {settings.google_token_file}"
    except Exception as e:
        return False, str(e)


def get_upcoming_events(max_results: int = 5) -> str:
    """Queries the user's primary Google Calendar and returns the next N upcoming events.

    Args:
        max_results: Maximum number of upcoming events to fetch. Defaults to 5.

    Returns:
        Formatted list of upcoming calendar events or an error message.
    """
    try:
        creds = _get_credentials()
        service = build("calendar", "v3", credentials=creds)
        now = datetime.now(UTC).isoformat()

        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=now,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        events = events_result.get("items", [])
        if not events:
            return "No upcoming events found."

        lines = []
        for event in events:
            start = event["start"].get("dateTime", event["start"].get("date"))
            summary = event.get("summary", "No Title")
            lines.append(f"- {start}: {summary}")
        return "\n".join(lines)
    except Exception as e:
        return f"An API error occurred: {e}"


def get_latest_emails(max_results: int = 5) -> str:
    """Fetches sender and subject lines of the latest N unread emails from Gmail.

    Args:
        max_results: Number of unread emails to fetch. Defaults to 5.

    Returns:
        Formatted list of unread email senders and subjects, or an error message.
    """
    try:
        creds = _get_credentials()
        service = build("gmail", "v1", credentials=creds)
        results = (
            service.users()
            .messages()
            .list(userId="me", maxResults=max_results, q="is:unread")
            .execute()
        )
        messages = results.get("messages", [])
        if not messages:
            return "No recent unread emails found."

        email_list = []
        for msg in messages:
            msg_data = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg["id"],
                    format="metadata",
                    metadataHeaders=["Subject", "From"],
                )
                .execute()
            )
            headers = msg_data.get("payload", {}).get("headers", [])
            subject = next((h["value"] for h in headers if h["name"] == "Subject"), "No Subject")
            sender = next((h["value"] for h in headers if h["name"] == "From"), "Unknown Sender")
            email_list.append(f"- From: {sender}\n  Subject: {subject}")
        return "\n".join(email_list)
    except Exception as e:
        return f"An API error occurred: {e}"


def list_recent_files(max_results: int = 5) -> str:
    """Lists file names and modification timestamps of recently modified files in Google Drive.

    Args:
        max_results: Number of recent files to list. Defaults to 5.

    Returns:
        Formatted list of recent Google Drive files or an error message.
    """
    try:
        creds = _get_credentials()
        service = build("drive", "v3", credentials=creds)
        results = (
            service.files()
            .list(
                pageSize=max_results,
                orderBy="modifiedTime desc",
                fields="files(id, name, modifiedTime)",
            )
            .execute()
        )
        files = results.get("files", [])
        if not files:
            return "No files found in Google Drive."

        return "\n".join(f"- {f['name']} (Last Modified: {f['modifiedTime']})" for f in files)
    except Exception as e:
        return f"An API error occurred: {e}"
