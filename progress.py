# progress.py
from datetime import date
from typing import Iterable, Any


def _get_est_minutes(task: Any) -> int:
    """Return estimated minutes for a task (attr or key). Defaults to 0."""
    if task is None:
        return 0
    if hasattr(task, "est_minutes"):
        return int(getattr(task, "est_minutes") or 0)
    if isinstance(task, dict):
        return int(task.get("est_minutes", 0) or 0)
    return 0


def _get_status(task: Any) -> str:
    """Return normalized status string for a task (attr or key)."""
    s = None
    if task is None:
        return "pending"
    if hasattr(task, "status"):
        s = getattr(task, "status")
    elif isinstance(task, dict):
        s = task.get("status")
    return (str(s).strip().lower() if s is not None else "pending")


def compute_progress(tasks: Iterable[Any]) -> float:
    """
    Compute percent of estimated minutes completed across tasks.
    Returns a float in [0.0, 100.0] rounded to 2 decimals.
    Tasks may be objects with attributes or dicts with keys.
    """
    tasks = list(tasks or [])
    if not tasks:
        return 0.0

    total_minutes = sum(_get_est_minutes(t) for t in tasks)
    if total_minutes <= 0:
        return 0.0

    completed_minutes = sum(
        _get_est_minutes(t) for t in tasks if _get_status(t) == "completed"
    )
    pct = (completed_minutes / total_minutes) * 100.0
    pct = max(0.0, min(pct, 100.0))
    return round(pct, 2)


def compute_expected_progress(start_date: date, target_date: date, today: date) -> float:
    """
    Compute expected percent complete by 'today' given start and target dates.
    Returns a float in [0.0, 100.0] rounded to 2 decimals.
    """
    # Ensure inputs are date objects (not datetimes)
    if not isinstance(start_date, date) or not isinstance(target_date, date) or not isinstance(today, date):
        raise TypeError("start_date, target_date, and today must be datetime.date instances")

    total_days = (target_date - start_date).days + 1
    if total_days <= 0:
        return 100.0

    elapsed_days = (today - start_date).days + 1
    elapsed_days = max(0, min(elapsed_days, total_days))
    pct = (elapsed_days / total_days) * 100.0
    pct = max(0.0, min(pct, 100.0))
    return round(pct, 2)


def classify_status(actual: float, expected: float, tolerance: float = 5.0) -> str:
    """
    Classify progress relative to expected.
    - "ahead" if actual >= expected + tolerance
    - "behind" if actual <= expected - tolerance
    - "on_track" otherwise
    """
    # Defensive numeric handling
    try:
        a = float(actual)
        e = float(expected)
        tol = float(tolerance)
    except Exception:
        raise TypeError("actual, expected, and tolerance must be numeric")

    if a >= e + tol:
        return "ahead"
    if a <= e - tol:
        return "behind"
    return "on_track"


# Quick local test snippet (run `python -m progress` or paste into REPL)
if __name__ == "__main__":
    # simple smoke test
    class T:
        def __init__(self, est_minutes, status):
            self.est_minutes = est_minutes
            self.status = status

    tasks = [T(60, "completed"), T(30, "pending"), {"est_minutes": 30, "status": "completed"}]
    print("Progress:", compute_progress(tasks))  # expected 75.0
    print("Expected:", compute_expected_progress(date.today(), date.today(), date.today()))  # 100.0
    print("Status:", classify_status(75.0, 50.0))