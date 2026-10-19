"""Autonomous scheduling tool using APScheduler."""

import re
from collections.abc import Callable
from datetime import datetime, timedelta

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler

from agent.config import settings

_scheduler: BackgroundScheduler | None = None
_run_callback: Callable[[str, str], None] | None = None


def _get_scheduler_db_url() -> str:
    """Returns configured scheduler DB URL or creates the default SQLite path in the vault."""
    if settings.scheduler_db_url:
        return settings.scheduler_db_url
    db_path = (settings.vault_dir / "Sam" / "scheduler.db").resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path.as_posix()}"


def init_scheduler(run_callback: Callable[[str, str], None]) -> tuple[bool, str]:
    """Initializes and starts the background scheduler, returning (ok, message)."""
    global _scheduler, _run_callback
    _run_callback = run_callback

    try:
        scheduler = BackgroundScheduler(
            jobstores={"default": SQLAlchemyJobStore(url=_get_scheduler_db_url())},
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,
            },
        )
        scheduler.start()
        _scheduler = scheduler
        job_count = len(scheduler.get_jobs())
        return True, f"Scheduler started ({job_count} persisted jobs)"
    except Exception as e:
        _scheduler = None
        return False, f"Scheduler initialization failed: {e}"


def shutdown_scheduler() -> None:
    """Cleanly shuts down the background scheduler if running."""
    global _scheduler
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            pass
        _scheduler = None


def parse_run_at(run_at: str) -> datetime:
    """Parses 'now', relative offsets ('+30m', '+2h'), or ISO timestamps into local naive time."""
    raw = run_at.strip()
    normalized = raw.lower()

    if normalized == "now":
        return datetime.now() + timedelta(seconds=5)

    match = re.match(r"^\+(?:(\d+)h)?(?:(\d+)m)?$", normalized)
    if match:
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        if hours == 0 and minutes == 0:
            raise ValueError(f"Invalid relative offset: '{raw}'. Specify hours and/or minutes.")
        return datetime.now() + timedelta(hours=hours, minutes=minutes)

    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return dt
    except ValueError as e:
        raise ValueError(
            f"Could not parse '{raw}'. Use 'now', '+30m', '+2h', or ISO 'YYYY-MM-DDTHH:MM:SS'."
        ) from e


def schedule_run(run_at: str, reason: str, priority: str = "normal") -> str:
    """Schedules a future autonomous execution of Sam.

    Args:
        run_at: When to fire ('now', relative like '+30m' or '+2h', or ISO timestamp).
        reason: Specific prompt/reason explaining what to do when the run triggers.
        priority: Run priority ('low', 'normal', or 'urgent'). Defaults to 'normal'.

    Returns:
        Confirmation string with the scheduled time and job ID, or an error message.
    """
    if _scheduler is None or _run_callback is None:
        return "Error: Scheduler is not initialized."

    if not reason or not reason.strip():
        return "Error: A reason is required."

    if priority not in ("low", "normal", "urgent"):
        return f"Error: Invalid priority '{priority}'. Use 'low', 'normal', or 'urgent'."

    try:
        fire_time = parse_run_at(run_at)
    except ValueError as e:
        return f"Error: {e}"

    if fire_time < datetime.now():
        return f"Error: Cannot schedule a run in the past ({fire_time.isoformat()})."

    job_id = f"sam_run_{fire_time.strftime('%Y%m%d_%H%M%S')}_{abs(hash(reason)) % 10000:04d}"

    try:
        job = _scheduler.add_job(
            _run_callback,
            trigger="date",
            run_date=fire_time,
            kwargs={"reason": reason, "priority": priority},
            id=job_id,
            replace_existing=True,
        )
        return (
            f"Success: Run scheduled for {fire_time.strftime('%Y-%m-%d %H:%M:%S')} "
            f"(priority={priority}, id={job.id})"
        )
    except Exception as e:
        return f"Error scheduling run: {type(e).__name__}: {e}"
