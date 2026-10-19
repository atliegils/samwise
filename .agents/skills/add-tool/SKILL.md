---
name: add-tool
description: >-
  Step-by-step workflow for adding or re-integrating a tool/feature into Samwise
  with minimal code, standard libraries, and full pytest coverage.
---

# Adding a Tool or Feature to Samwise

Follow this workflow whenever adding a new tool or re-integrating an existing capability into Sam:

1. **Configuration (`agent/config.py`)**:
   - Add any required environment variables or paths as typed fields on `Settings` (`pydantic_settings.BaseSettings`) with sensible defaults where appropriate.
   - Update `.env.example` if new environment variables are introduced.

2. **Tool Implementation (`agent/tools/<feature>.py`)**:
   - Write a plain, typed Python function with a clear Google-style docstring (`Args:` and `Returns:`). The `google-genai` SDK generates the tool schema directly from the function signature and docstring—**never write manual JSON schemas**.
   - Use standard/well-known libraries (`httpx`, `google-api-python-client`, `google-cloud-storage`, `geopy`, `apscheduler`, `pathlib`) rather than custom parsers or math helpers.
   - Return a clear string or serializable result and handle expected API errors gracefully.

3. **Startup Connection Check**:
   - Implement a lightweight `check_<feature>() -> tuple[bool, str]` function that verifies required credentials/connectivity on startup.
   - Register the check in `agent/main.py` (`run_startup_checks`) so failures log a clear error on boot without crashing the server.

4. **Register Tool (`agent/tools/__init__.py` / `agent/core.py`)**:
   - Export the tool function in the active tools list passed to the agent.

5. **Write Tests (`tests/test_<feature>.py`)**:
   - Add unit tests covering the happy path, edge cases, error handling, and the startup check (mocking external network/cloud calls via `unittest.mock` or `pytest` fixtures).
   - Run `uv run pytest` and `uv run ruff check .` to verify everything passes cleanly.
