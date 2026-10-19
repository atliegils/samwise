# Samwise — Agent Development Guidelines

## Core Principles

1. **Antigravity Environment**: This project is developed inside **Antigravity** on Windows (with Docker Desktop and `uv` in `C:\Users\egils\.local\bin`). Workspace and user terminal settings are configured so `uv` and `.venv` are always on `PATH`.
2. **Start Small & Minimal**: Build only what is explicitly required for the current step. Never over-engineer, add speculative abstractions, or introduce premature complexity.
3. **Use Standard & Well-Known Libraries**: Never hand-roll functionality covered by standard or established libraries:
   - **Package & Environment Management**: `uv` with `pyproject.toml` (PEP 621).
   - **Configuration**: `pydantic-settings` (`BaseSettings`) with `.env` support and `pathlib.Path` (never hardcode `/workspace/...` paths or raw `os.environ` lookups).
   - **Web Framework**: `FastAPI` + `uvicorn` with `httpx` (`httpx2` for `TestClient`) for HTTP requests and endpoint tests.
   - **LLM & Tool Calling**: Official `google-genai` SDK, passing typed Python functions with docstrings directly as tools instead of maintaining manual JSON tool schemas.
   - **Testing & Linting**: `pytest` for unit/integration tests and `ruff` for linting/formatting.
4. **Zero-Warnings Policy**: There must never be any warnings in test or runtime output. `pytest` is configured with `filterwarnings = ["error"]`—address any deprecation or runtime warning immediately as soon as it is encountered.
5. **Host & Container Parity**: Code must run identically on the local machine (`uv run ...`) and inside Docker containers using configurable paths (`pathlib.Path`) and environment variables.
6. **Test-Driven Feature Extension**: Every feature or tool added to Sam must have corresponding `pytest` unit tests mocking external network/API boundaries.
7. **Resilient Startup Checks**: Every external feature/integration must be tested during application startup (`lifespan`). If a feature's configuration or connection is not operational, log a clear error message explaining why, **without preventing the application from starting**.

## Project Structure

```text
samwise/
├── agent/
│   ├── __init__.py
│   ├── config.py        # Pydantic BaseSettings for all env vars & paths
│   ├── core.py          # Minimal Gemini agent loop & tool execution
│   ├── main.py          # FastAPI webhook server & healthcheck
│   ├── soul.md          # Agent system prompt / persona
│   └── tools/           # Modular, typed tool functions
├── tests/               # Pytest suite (one test module per feature/tool)
├── pyproject.toml       # Dependencies, pytest, and ruff configuration
├── Dockerfile           # Lean uv-based Python 3.12 container image
└── docker-compose.yml   # Local multi-container orchestration
```

## Common Commands

- **Install / Sync Dependencies**: `uv sync`
- **Run Tests**: `uv run pytest`
- **Lint & Format Check**: `uv run ruff check .`
- **Run Agent Locally**: `uv run uvicorn agent.main:app --reload --port 8000`
- **Run Full Stack in Docker**: `docker compose up --build -d`
