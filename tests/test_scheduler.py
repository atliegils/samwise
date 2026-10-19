"""Tests for autonomous APScheduler tool and startup initialization."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from agent.config import settings
from agent.tools.scheduler import (
    init_scheduler,
    parse_run_at,
    schedule_run,
    shutdown_scheduler,
)


def test_parse_run_at_formats() -> None:
    now = datetime.now()
    assert parse_run_at("now") >= now
    assert parse_run_at("+30m") > now + timedelta(minutes=29)
    assert parse_run_at("+2h") > now + timedelta(hours=1, minutes=59)

    future_iso = (now + timedelta(days=1)).replace(microsecond=0).isoformat()
    assert parse_run_at(future_iso) == datetime.fromisoformat(future_iso)

    parsed_tz = parse_run_at("2030-01-01T12:00:00Z")
    assert parsed_tz.tzinfo is None

    with pytest.raises(ValueError):
        parse_run_at("invalid-time")


def _dummy_cb(reason: str, priority: str = "normal") -> None:
    pass


def test_scheduler_lifecycle_and_schedule_run(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_sched.db"
    monkeypatch.setattr(settings, "scheduler_db_url", f"sqlite:///{db_file.as_posix()}")

    ok, msg = init_scheduler(_dummy_cb)
    try:
        assert ok
        assert "Scheduler started" in msg

        res = schedule_run("+15m", "Check calendar before meeting", priority="urgent")
        assert res.startswith("Success: Run scheduled")

        past_iso = (datetime.now() - timedelta(hours=1)).isoformat()
        assert "Cannot schedule a run in the past" in schedule_run(past_iso, "Too late")
        assert "Invalid priority" in schedule_run("+10m", "Test", priority="invalid")
        assert "reason is required" in schedule_run("+10m", "   ")
    finally:
        shutdown_scheduler()


def test_scheduler_init_failure_does_not_raise(monkeypatch) -> None:
    monkeypatch.setattr(settings, "scheduler_db_url", "invalid_driver://bad_url")
    ok, msg = init_scheduler(lambda r, p="normal": None)
    assert not ok
    assert "Scheduler initialization failed" in msg
    assert schedule_run("+10m", "Should fail gracefully") == "Error: Scheduler is not initialized."
