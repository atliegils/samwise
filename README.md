# 🤖 Samwise — Personal AI Agent

Sam is a self-hosted personal AI agent powered by **Google Gemini** (`google-genai` SDK) and **FastAPI**.

## Features & Tools

- **Obsidian Vault** (`agent/tools/vault.py`): `create_obsidian_note` using `pathlib.Path` with path-traversal protection.
- **WhatsApp Gateway** (`agent/tools/whatsapp.py`): `send_whatsapp_message` via `httpx` and Evolution API with webhook loop prevention.
- **Autonomous Scheduler** (`agent/tools/scheduler.py`): `schedule_run` backed by `APScheduler` + `SQLAlchemy` (SQLite by default, or PostgreSQL via `SCHEDULER_DB_URL`).
- **Google Workspace** (`agent/tools/google_workspace.py`): `get_upcoming_events` (Calendar), `get_latest_emails` (Gmail), and `list_recent_files` (Drive).
- **Location & Telemetry** (`agent/tools/location.py`): `read_live_location`, `read_daily_logs`, `reverse_geocode`, and `summarize_location_day` using `google-cloud-storage` and `geopy`.
- **Resilient Startup Health Checks**: On boot (`lifespan`), every feature tests its configuration and connection, logging `✅ OK` or `❌ NOT OPERATIONAL` without preventing the server from starting if individual integrations are offline. Statuses are exposed at `GET /health`.

## Quick Start (Local Development)

1. **Install dependencies** (requires [`uv`](https://docs.astral.sh/uv/)):
   ```powershell
   uv sync
   ```
2. **Configure environment**:
   ```powershell
   Copy-Item .env.example .env
   ```
3. **Run tests & linter**:
   ```powershell
   uv run pytest -v
   uv run ruff check .
   ```
4. **Start the server locally**:
   ```powershell
   uv run uvicorn agent.main:app --reload --port 8000
   ```

## Running with Docker Compose

```powershell
docker compose up --build -d
```
