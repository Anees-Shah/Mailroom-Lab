"""Subscribers and dates: read the subscriber file, count it, and work out send dates."""

import csv
from datetime import date, timedelta
from pathlib import Path


def read_subscribers(path: str) -> list[dict[str, str]]:
    text = Path(path).read_text(encoding="utf-8")
    return list(csv.DictReader(text.splitlines()))


def count_total(subscribers: list[dict[str, str]]) -> int:
    return len(subscribers)


def count_by_group(subscribers: list[dict[str, str]]) -> dict[str, int]:
    groups: dict[str, int] = {}
    for subscriber in subscribers:
        group = subscriber["group"]
        groups[group] = groups.get(group, 0) + 1
    return groups


def count_joined_since(subscribers: list[dict[str, str]], run_date: date, days: int) -> int:
    """Count who joined from `days` days before the run date up to the run date, both ends included."""
    first_day = run_date - timedelta(days=days)
    count = 0
    for subscriber in subscribers:
        joined_on = date.fromisoformat(subscriber["joined_on"])
        if first_day <= joined_on <= run_date:
            count += 1
    return count


def next_send(run_date: date) -> date:
    """The first Monday of the month after the run date's month."""
    if run_date.month == 12:
        day = date(run_date.year + 1, 1, 1)
    else:
        day = date(run_date.year, run_date.month + 1, 1)
    while day.weekday() != 0:  # 0 is Monday
        day += timedelta(days=1)
    return day
