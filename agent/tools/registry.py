"""
Registry for agent tools. Houses the JSON schemas required by LiteLLM / Gemini
and maps them to the actual Python function implementations.
"""

import json

# Import the individual tool implementations
from tools.calendar_api import get_upcoming_events
from tools.vault_api import create_obsidian_note
from tools.gmail_api import get_latest_emails
from tools.drive_api import list_recent_files
from tools.gcs_api import read_live_location, read_daily_logs
from tools.whatsapp import send_whatsapp_message  # <-- NEW IMPORT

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
            "description": "Creates or overwrites a markdown note in the Obsidian vault. Use folder='Agent_Sandbox' for automated logging, or leave folder blank/specify another folder for critical user notes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "The name of the note file (e.g., 'daily_log')."},
                    "content": {"type": "string", "description": "The full markdown content to write inside the note."},
                    "folder": {"type": "string", "description": "The directory inside the vault. Defaults to 'Agent_Sandbox'."}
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
    }
]

# Direct string-to-callable execution map
AVAILABLE_TOOLS = {
    "get_upcoming_events": get_upcoming_events,
    "get_latest_emails": get_latest_emails,
    "list_recent_files": list_recent_files,
    "create_obsidian_note": create_obsidian_note,
    "read_live_location": read_live_location,
    "read_daily_logs": read_daily_logs,
    "send_whatsapp_message": send_whatsapp_message  
}