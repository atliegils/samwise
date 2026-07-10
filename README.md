# 🤖 Sam — Personal AI Agent

Sam is a self-hosted, personal AI agent that runs in a Docker container and communicates via **WhatsApp**. It is powered by **Google Gemini 2.5 Flash** (via LiteLLM) and can access tools for Google Workspace, cloud storage, and local Obsidian notes.

---

## Services

Sam runs as a multi-container Docker application:

*   **`sam`**: The Python FastAPI agent application.
*   **`whatsapp-gateway`**: evolution-api gateway linking WhatsApp to the agent webhook.
*   **`postgres`** & **`redis`**: Database and cache for the WhatsApp gateway.

---

## Tools

Sam can invoke the following tools:

*   `get_upcoming_events`: Google Calendar queries.
*   `get_latest_emails`: Gmail retrieval.
*   `list_recent_files`: Google Drive file listing.
*   `create_obsidian_note`: Obsidian note management.
*   `read_live_location` / `read_daily_logs`: Retrieves location, telemetry, and log data from GCS.
*   `send_whatsapp_message`: Dispatches WhatsApp replies to the user.

---

## Project Structure

```
personal-agent/
├── agent/             # Core agent application and tools
│   ├── main.py        # Webhook server and LLM loop
│   ├── soul.md        # Agent persona/prompt definition
│   └── tools/         # Individual tool integrations
├── vault/             # Obsidian vault used by Sam for memory/logs
├── secrets/           # GCP service account JSON key storage
└── docker-compose.yml # Orchestrates all services
```
