"""Subscribers and dates: read the subscriber file, count it, and work out send dates."""

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, StringConstraints, ValidationError

NotEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Subscriber(BaseModel):
    """One subscriber. Every row from a file goes through this model before any code uses it."""

    first_name: NotEmpty
    last_name: NotEmpty
    email: EmailStr
    group: Literal["tea-curious", "gift-buyers", "daily-drinkers"]
    joined_on: date
    consent: NotEmpty


@dataclass
class ImportedRow:
    """One row of a sign-up file: the subscriber if the model accepted it, or the reason it did not."""

    line: int
    first_name: str
    last_name: str
    subscriber: Subscriber | None
    reason: str


def _rows(path: str) -> list[dict[str, str]]:
    text = Path(path).read_text(encoding="utf-8")
    return list(csv.DictReader(text.splitlines()))


def _reason(error: ValidationError) -> str:
    """Pydantic's own message for each field that failed, joined into one line."""
    parts = [f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
             for problem in error.errors()]
    return "; ".join(parts)


def read_subscribers(path: str) -> list[Subscriber]:
    return [Subscriber.model_validate(row) for row in _rows(path)]


def read_signups(path: str) -> list[ImportedRow]:
    """Every row of a sign-up file, each one accepted or rejected by the Subscriber model."""
    results: list[ImportedRow] = []
    for line, row in enumerate(_rows(path), start=2):  # line 1 is the header
        first_name = row.get("first_name", "")
        last_name = row.get("last_name", "")
        try:
            subscriber = Subscriber.model_validate(row)
        except ValidationError as error:
            results.append(ImportedRow(line, first_name, last_name, None, _reason(error)))
        else:
            results.append(ImportedRow(line, first_name, last_name, subscriber, ""))
    return results


# Our own rules check the meaning, after the model has checked the shape.
SUBSCRIBER_DOMAIN = "@example.com"


def our_rules(subscriber: Subscriber, run_date: date) -> list[str]:
    """What is wrong with a well-shaped subscriber for us. Empty when the subscriber is fine."""
    problems: list[str] = []
    if not subscriber.email.lower().endswith(SUBSCRIBER_DOMAIN):
        problems.append(f"email: {subscriber.email} is not at {SUBSCRIBER_DOMAIN}")
    if subscriber.joined_on > run_date:
        problems.append(f"joined_on: {subscriber.joined_on} is after the run date {run_date}")
    return problems


def import_signups(path: str, run_date: date) -> list[ImportedRow]:
    """Every row of a sign-up file, through the model first, then through our own rules."""
    results: list[ImportedRow] = []
    for row in read_signups(path):
        if row.subscriber is not None:
            problems = our_rules(row.subscriber, run_date)
            if problems:
                row = ImportedRow(row.line, row.first_name, row.last_name, None, "; ".join(problems))
        results.append(row)
    return results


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
