from datetime import date, timedelta


def parse_preferred_days(days_list):
    # Just store as list; DB stores comma-separated
    return days_list


def compute_target_date_from_duration(duration_days: int, start: date | None = None) -> date:
    if start is None:
        start = date.today()
    return start + timedelta(days=duration_days - 1)