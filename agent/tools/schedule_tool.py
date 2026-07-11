"""
Schedule Tool — Gives Sam the ability to trigger his own future executions.
The scheduler instance is injected by main.py at startup via `set_scheduler()`.
"""

import re
from datetime import datetime, timedelta

# Module-level reference to the APScheduler instance — set by main.py on boot
_scheduler = None
_run_callback = None  # The function to call when a scheduled run fires


def set_scheduler(scheduler, run_callback):
    """Called once by main.py to wire up the scheduler and execution callback."""
    global _scheduler, _run_callback
    _scheduler = scheduler
    _run_callback = run_callback


def _parse_run_at(run_at: str) -> datetime:
    """
    Parses flexible time specifications into a concrete datetime.
    Supports:
      - "now" → immediate (5 seconds from now to let current run finish)
      - "+5m", "+30m", "+2h", "+1h30m" → relative offsets
      - ISO 8601 string → absolute time
    """
    # Strip whitespace but preserve case for ISO timestamps (fromisoformat is case-sensitive on Python < 3.11)
    raw = run_at.strip()
    normalized = raw.lower()

    if normalized == "now":
        return datetime.now() + timedelta(seconds=5)

    # Relative offset pattern: +1h, +30m, +1h30m, +2h15m, etc.
    relative_match = re.match(r'^\+(?:(\d+)h)?(?:(\d+)m)?$', normalized)
    if relative_match:
        hours = int(relative_match.group(1) or 0)
        minutes = int(relative_match.group(2) or 0)
        if hours == 0 and minutes == 0:
            raise ValueError(f"Invalid relative offset: '{raw}'. Must specify hours and/or minutes.")
        return datetime.now() + timedelta(hours=hours, minutes=minutes)

    # Absolute ISO timestamp — keep original casing for compatibility with Python < 3.11
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        raise ValueError(
            f"Could not parse '{raw}'. Use 'now', a relative offset like '+30m' or '+2h', "
            f"or an ISO timestamp like '2026-07-11T15:00:00'."
        )


def schedule_run(run_at: str, reason: str, priority: str = "normal") -> str:
    """
    Schedules a future autonomous execution of Sam.

    Args:
        run_at: When to run. Accepts 'now', relative offsets ('+5m', '+2h'), or ISO timestamps.
        reason: Why Sam wants to run — this becomes the prompt for the future execution.
        priority: 'low', 'normal', or 'urgent'. Urgent runs may interrupt other scheduled work.

    Returns:
        Confirmation string with the scheduled time and job ID.
    """
    if _scheduler is None:
        return "❌ Error: Scheduler not initialized. This is a system configuration issue."

    if not reason or not reason.strip():
        return "❌ Error: A reason is required. What do you want to do when this run fires?"

    if priority not in ("low", "normal", "urgent"):
        return f"❌ Error: Invalid priority '{priority}'. Use 'low', 'normal', or 'urgent'."

    try:
        fire_time = _parse_run_at(run_at)
    except ValueError as e:
        return f"❌ Error: {str(e)}"

    # Don't allow scheduling in the past
    if fire_time < datetime.now():
        msg = f"❌ Error: Cannot schedule a run in the past ({fire_time.isoformat()})."
        print(f"[schedule_run] {msg}")
        return msg

    job_id = f"sam_run_{fire_time.strftime('%Y%m%d_%H%M%S')}_{hash(reason) % 10000:04d}"
    time_str = fire_time.strftime('%Y-%m-%d %H:%M:%S')
    reason_preview = reason[:80] + ('...' if len(reason) > 80 else '')

    print(f"📅 [schedule_run] Attempting to schedule job '{job_id}' at {time_str} | Priority: {priority} | Reason: {reason_preview}")

    try:
        # replace_existing=True: if an identical job ID already exists (e.g. same second + same
        # reason hash from a reflection re-schedule), overwrite it instead of raising ConflictingIdError.
        job = _scheduler.add_job(
            _run_callback,
            trigger='date',
            run_date=fire_time,
            kwargs={"reason": reason, "priority": priority},
            id=job_id,
            replace_existing=True,
            misfire_grace_time=300,  # Allow 5 min grace period if container was briefly down
        )
        print(f"✅ [schedule_run] Job '{job.id}' persisted to DB. Next run: {job.next_run_time}")
    except Exception as e:
        error_msg = f"❌ [schedule_run] Failed to persist job to DB: {type(e).__name__}: {e}"
        print(error_msg)
        return f"❌ Error scheduling run: {type(e).__name__}: {e}"

    return (
        f"✅ Run scheduled successfully.\n"
        f"⏰ Fire time: {time_str}\n"
        f"🏷️ Priority: {priority}\n"
        f"📝 Reason: {reason}\n"
        f"🔑 Job ID: {job.id}"
    )
