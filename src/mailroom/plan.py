"""The send plan: exactly what would go out, one entry per subscriber, as JSON."""

import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel, EmailStr, ValidationError

from mailroom.errors import DataFileError
from mailroom.issue import Issue
from mailroom.subscribers import Subscriber

COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"
PLACEHOLDER = re.compile(r"\{\{[^}]*\}\}")


class PlanEntry(BaseModel):
    """One email that would go out."""

    to: EmailStr
    subject: str
    text: str
    idempotency_key: str = ""


def idempotency_key(issue_file: str, to: str) -> str:
    """The same issue to the same recipient always gets the same key, so a retry can never send twice."""
    return f"{Path(issue_file).stem}/{to.lower()}"


class Plan(BaseModel):
    """Everything a send would do. JSON has no dates, so run_date is written as YYYY-MM-DD text."""

    issue: str
    run_date: date
    entries: list[PlanEntry]


def fill(text: str, first_name: str) -> str:
    """Every placeholder filled: the reader's first name, the company address and the unsubscribe link."""
    values = {
        "first_name": first_name,
        "company_address": COMPANY_ADDRESS,
        "unsubscribe_url": UNSUBSCRIBE_URL,
    }
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    return text


def unfilled(text: str) -> list[str]:
    """Any {{...}} placeholder still left in the text."""
    return PLACEHOLDER.findall(text)


def build_plan(issue_file: str, issue: Issue, subscribers: list[Subscriber], run_date: date) -> Plan:
    entries = [
        PlanEntry(to=subscriber.email,
                  subject=fill(issue.subject or "", subscriber.first_name),
                  text=fill(issue.body, subscriber.first_name),
                  idempotency_key=idempotency_key(issue_file, subscriber.email))
        for subscriber in subscribers
    ]
    return Plan(issue=issue_file, run_date=run_date, entries=entries)


def write_plan(plan: Plan, path: str) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")


def read_plan(path: str) -> Plan:
    """A plan read back from a file is outside data: it goes through the Plan model again."""
    file = Path(path)
    if not file.is_file():
        raise DataFileError(f"There is no file at {path}.")
    try:
        return Plan.model_validate_json(file.read_text(encoding="utf-8"))
    except ValidationError as error:
        raise DataFileError(f"{path} is not a valid plan: {error.error_count()} problem(s), "
                            f"the first is {error.errors()[0]['msg']}.") from None
