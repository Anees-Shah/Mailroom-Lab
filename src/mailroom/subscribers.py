"""Subscribers and dates: read the subscriber file, count it, and work out send dates."""

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


@dataclass
class Subscriber:
    first_name: str
    last_name: str
    email: str
    group: str
    joined_on: date
    consent: str


def read_subscribers(path: str) -> list[Subscriber]:
    """The only place that knows the CSV's column names."""
    text = Path(path).read_text(encoding="utf-8")
    subscribers: list[Subscriber] = []
    for row in csv.DictReader(text.splitlines()):
        subscribers.append(Subscriber(
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            group=row["group"],
            joined_on=date.fromisoformat(row["joined_on"]),
            consent=row["consent"],
        ))
    return subscribers


def count_total(subscribers: list[Subscriber]) -> int:
    return len(subscribers)


def count_by_group(subscribers: list[Subscriber]) -> dict[str, int]:
    groups: dict[str, int] = {}
    for subscriber in subscribers:
        groups[subscriber.group] = groups.get(subscriber.group, 0) + 1
    return groups


def count_joined_since(subscribers: list[Subscriber], run_date: date, days: int) -> int:
    """Count who joined from `days` days before the run date up to the run date, both ends included."""
    first_day = run_date - timedelta(days=days)
    count = 0
    for subscriber in subscribers:
        if first_day <= subscriber.joined_on <= run_date:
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
