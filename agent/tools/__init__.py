"""Export active agent tools."""

from collections.abc import Callable

from agent.tools.google_workspace import (
    get_latest_emails,
    get_upcoming_events,
    list_recent_files,
)
from agent.tools.location import (
    read_daily_logs,
    read_live_location,
    reverse_geocode,
    summarize_location_day,
)
from agent.tools.scheduler import schedule_run
from agent.tools.vault import (
    append_obsidian_note,
    create_obsidian_note,
    delete_obsidian_note,
    list_obsidian_notes,
    read_obsidian_note,
)
from agent.tools.whatsapp import send_whatsapp_message

DEFAULT_TOOLS: list[Callable] = [
    create_obsidian_note,
    append_obsidian_note,
    read_obsidian_note,
    list_obsidian_notes,
    delete_obsidian_note,
    send_whatsapp_message,
    schedule_run,
    get_upcoming_events,
    get_latest_emails,
    list_recent_files,
    read_live_location,
    read_daily_logs,
    reverse_geocode,
    summarize_location_day,
]
