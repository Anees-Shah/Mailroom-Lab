"""Subscribers and dates: read a subscriber file, count it, and work out send dates.

Bad data is a report, not a crash: reading returns the good subscribers and every problem,
each with its row and field. Only a missing file or wrong columns stop everything.
"""

import csv
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, StringConstraints, ValidationError

from mailroom.errors import DataFileError

NotEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Subscriber(BaseModel):
    """One subscriber. Every row from a file goes through this model before any code uses it."""

    first_name: NotEmpty
    last_name: NotEmpty
    email: EmailStr
    group: Literal["tea-curious", "gift-buyers", "daily-drinkers"]
    joined_on: date
    consent: NotEmpty


COLUMNS = list(Subscriber.model_fields)


@dataclass
class Problem:
    """One thing wrong in one row: its line in the file, the field, and what is wrong."""

    line: int
    name: str
    field: str
    message: str

    def __str__(self) -> str:
        return f"line {self.line}  {self.name}  {self.field}: {self.message}"


@dataclass
class ImportedRow:
    """One row of a file: the subscriber if it passed, or the problems that stopped it."""

    line: int
    first_name: str
    last_name: str
    subscriber: Subscriber | None
    problems: list[Problem] = field(default_factory=list)

    @property
    def reason(self) -> str:
        return "; ".join(f"{problem.field}: {problem.message}" for problem in self.problems)


@dataclass
class SubscriberFile:
    """What reading a file gives: the good subscribers, and every problem with its row and field."""

    subscribers: list[Subscriber]
    problems: list[Problem]


def _rows(path: str) -> list[dict[str, str]]:
    """The file's rows, after checking that the file exists and has our columns."""
    file = Path(path)
    if not file.is_file():
        raise DataFileError(f"There is no file at {path}.")
    reader = csv.DictReader(file.read_text(encoding="utf-8").splitlines())
    found = reader.fieldnames or []
    missing = [column for column in COLUMNS if column not in found]
    if missing:
        raise DataFileError(f"{path} has the wrong columns: it needs {', '.join(COLUMNS)}, "
                            f"but {', '.join(missing)} is missing.")
    return list(reader)


def _model_problems(line: int, name: str, error: ValidationError) -> list[Problem]:
    """Pydantic's own message for each field that failed."""
    return [Problem(line, name, ".".join(str(part) for part in problem["loc"]), problem["msg"])
            for problem in error.errors()]


def read_signups(path: str) -> list[ImportedRow]:
    """Every row of a file, each one accepted or rejected by the Subscriber model alone."""
    results: list[ImportedRow] = []
    for line, row in enumerate(_rows(path), start=2):  # line 1 is the header
        first_name = row.get("first_name") or ""
        last_name = row.get("last_name") or ""
        name = f"{first_name} {last_name}".strip()
        try:
            subscriber = Subscriber.model_validate(row)
        except ValidationError as error:
            results.append(ImportedRow(line, first_name, last_name, None, _model_problems(line, name, error)))
        else:
            results.append(ImportedRow(line, first_name, last_name, subscriber))
    return results


# Our own rules check the meaning, after the model has checked the shape.
SUBSCRIBER_DOMAIN = "@example.com"


def our_rules(subscriber: Subscriber, run_date: date) -> list[tuple[str, str]]:
    """What is wrong with a well-shaped subscriber for us, as (field, message). Empty when fine."""
    problems: list[tuple[str, str]] = []
    if not subscriber.email.lower().endswith(SUBSCRIBER_DOMAIN):
        problems.append(("email", f"{subscriber.email} is not at {SUBSCRIBER_DOMAIN}"))
    if subscriber.joined_on > run_date:
        problems.append(("joined_on", f"{subscriber.joined_on} is after the run date {run_date}"))
    return problems


def import_signups(path: str, run_date: date) -> list[ImportedRow]:
    """Every row of a file, through the model first, then through our own rules."""
    results: list[ImportedRow] = []
    for row in read_signups(path):
        if row.subscriber is not None:
            name = f"{row.first_name} {row.last_name}".strip()
            problems = [Problem(row.line, name, field_name, message)
                        for field_name, message in our_rules(row.subscriber, run_date)]
            if problems:
                row = ImportedRow(row.line, row.first_name, row.last_name, None, problems)
        results.append(row)
    return results


def read_subscribers(path: str, run_date: date) -> SubscriberFile:
    """The good subscribers in a file, and every problem with its row and field."""
    rows = import_signups(path, run_date)
    return SubscriberFile(
        subscribers=[row.subscriber for row in rows if row.subscriber is not None],
        problems=[problem for row in rows for problem in row.problems],
    )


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
