"""
Registry for agent tools. Houses the JSON schemas required by LiteLLM / Gemini
and maps them to the actual Python function implementations.

Exports:
    tools_schema       — Full tool set for normal conversations and scheduled runs.
    AVAILABLE_TOOLS    — Full string-to-callable map.
    reflection_tools_schema — Restricted schema for post-conversation reflection (no WhatsApp).
    REFLECTION_TOOLS        — Restricted callable map for reflection.
"""

import json

# Import the individual tool implementations
from tools.calendar_api import get_upcoming_events
from tools.vault_api import create_obsidian_note
from tools.gmail_api import get_latest_emails
from tools.drive_api import list_recent_files
from tools.gcs_api import read_live_location, read_daily_logs
from tools.location_utils import reverse_geocode
from tools.summarize_location_day import summarize_location_day
from tools.whatsapp import send_whatsapp_message
from tools.schedule_tool import schedule_run

# LLM function calling schemas
tools_schema = [
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_events",
            "description": "Queries the user's primary Google Calendar and returns the next N upcoming events.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer", "description": "Number of events to fetch. Defaults to 5."}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_latest_emails",
            "description": "Fetches sender and subject lines of the latest N unread emails from Gmail.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer", "description": "Number of emails to fetch. Defaults to 5."}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_recent_files",
            "description": "Lists the file names and modification timestamps of the most recently accessed files in Google Drive.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer", "description": "Number of files to list. Defaults to 5."}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_obsidian_note",
            "description": "Creates or overwrites a markdown note in the Obsidian vault. Use folder='Sam' for automated logging, or leave folder blank/specify another folder for critical user notes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "The name of the note file (e.g., 'daily_log')."},
                    "content": {"type": "string", "description": "The full markdown content to write inside the note."},
                    "folder": {"type": "string", "description": "The directory inside the vault. Defaults to 'Sam'."}
                },
                "required": ["filename", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_live_location",
            "description": "Returns the most recent real-time GPS coordinates and battery level of the user's mobile device.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_daily_logs",
            "description": "Retrieves the full historical dataset for a single complete day from GCS. Use this to track trends, look up past locations, or analyze environmental metrics over a specific 24-hour period.",
            "parameters": {
                "type": "object",
                "properties": {
                    "data_type": {
                        "type": "string", 
                        "enum": ["air_quality", "telemetry"],
                        "description": "The category of metric logs to fetch."
                    },
                    "date_str": {
                        "type": "string", 
                        "description": "The specific date to inspect in 'YYYY-mm-dd' format."
                    }
                },
                "required": ["data_type", "date_str"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "reverse_geocode",
            "description": "Converts GPS coordinates (latitude, longitude) into a human-readable address including street name, city, and country using OpenStreetMap. Use this when you have raw coordinates and need to tell the user where a location is.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lat": {"type": "number", "description": "WGS-84 latitude."},
                    "lon": {"type": "number", "description": "WGS-84 longitude."}
                },
                "required": ["lat", "lon"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "summarize_location_day",
            "description": "Generates a concise location timeline for a full day by clustering ~100+ telemetry pings into named locations with time ranges. Use this instead of read_daily_logs('telemetry', ...) when the user asks about where they were on a particular day. Returns something like: '08:00-17:30 Home (Str. Example, Constanța)' etc.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date_str": {"type": "string", "description": "The date to summarize in YYYY-MM-DD format."}
                },
                "required": ["date_str"]
            }
        }
    },
    { 
        "type": "function",
        "function": {
            "name": "send_whatsapp_message",
            "description": "Dispatches an outgoing WhatsApp text alert directly to the user's primary mobile phone. Use this to provide urgent notifications, summary briefings, or proactive updates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "The text content to text to the user."}
                },
                "required": ["message"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_run",
            "description": "Schedules a future autonomous execution of yourself. Use this to: (1) immediately store memories after a conversation, (2) follow up on something later, (3) proactively reach out before a calendar event, (4) set up periodic check-ins. Accepts 'now' for immediate, '+30m'/'+2h' for relative, or ISO timestamps for absolute scheduling.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_at": {
                        "type": "string", 
                        "description": "When to fire. 'now' = immediate (5s delay), '+30m' or '+2h' = relative offset, or ISO timestamp like '2026-07-11T15:00:00'."
                    },
                    "reason": {
                        "type": "string", 
                        "description": "Why you want to run at this time. This becomes your prompt when the run fires, so be specific about what you want to do."
                    },
                    "priority": {
                        "type": "string", 
                        "enum": ["low", "normal", "urgent"],
                        "description": "Run priority. Defaults to 'normal'."
                    }
                },
                "required": ["run_at", "reason"]
            }
        }
    }
]

# Direct string-to-callable execution map (full tool set)
AVAILABLE_TOOLS = {
    "get_upcoming_events": get_upcoming_events,
    "get_latest_emails": get_latest_emails,
    "list_recent_files": list_recent_files,
    "create_obsidian_note": create_obsidian_note,
    "read_live_location": read_live_location,
    "read_daily_logs": read_daily_logs,
    "reverse_geocode": reverse_geocode,
    "summarize_location_day": summarize_location_day,
    "send_whatsapp_message": send_whatsapp_message,
    "schedule_run": schedule_run,
}

# --- REFLECTION-SAFE TOOL SET ---
# Used during the post-conversation reflection phase.
# Excludes send_whatsapp_message so Sam doesn't message the user during private reflection.
_REFLECTION_EXCLUDED = {"send_whatsapp_message"}

REFLECTION_TOOLS = {
    name: fn for name, fn in AVAILABLE_TOOLS.items() 
    if name not in _REFLECTION_EXCLUDED
}

reflection_tools_schema = [
    schema for schema in tools_schema 
    if schema["function"]["name"] not in _REFLECTION_EXCLUDED
]