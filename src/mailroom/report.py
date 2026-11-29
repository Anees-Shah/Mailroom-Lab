"""The report: what a send did, written to outbox/sent.json, and counted per group."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, EmailStr, ValidationError

from mailroom.errors import DataFileError
from mailroom.plan import Plan
from mailroom.sender import SendResult
from mailroom.subscribers import Subscriber


class SentEmail(BaseModel):
    """One email of a send: its id if the server took it, the recipient, and what happened."""

    id: str | None
    to: EmailStr
    status: Literal["sent", "failed"]
    error: str | None = None


class SentLog(BaseModel):
    """Everything one send did. Read back through this model: JSON from a file is outside data."""

    issue: str
    run_date: date
    emails: list[SentEmail]


@dataclass
class Report:
    per_group: dict[str, int]
    failures: list[SentEmail]


def build_sent_log(plan: Plan, results: list[SendResult]) -> SentLog:
    emails = [SentEmail(id=result.id, to=result.to,
                        status="failed" if result.error else "sent", error=result.error)
              for result in results]
    return SentLog(issue=plan.issue, run_date=plan.run_date, emails=emails)


def write_sent_log(log: SentLog, path: str) -> None:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(log.model_dump_json(indent=2) + "\n", encoding="utf-8")


def read_sent_log(path: str) -> SentLog:
    file = Path(path)
    if not file.is_file():
        raise DataFileError(f"There is no file at {path}. Run mailroom send first.")
    try:
        return SentLog.model_validate_json(file.read_text(encoding="utf-8"))
    except ValidationError as error:
        raise DataFileError(f"{path} is not a valid sent log: {error.error_count()} problem(s), "
                            f"the first is {error.errors()[0]['msg']}.") from None


def make_report(log: SentLog, subscribers: list[Subscriber]) -> Report:
    """How many emails each group got, and every failure."""
    group_of = {subscriber.email.lower(): subscriber.group for subscriber in subscribers}
    per_group: dict[str, int] = {}
    for email in log.emails:
        if email.status == "sent":
            group = group_of.get(email.to.lower(), "not a subscriber")
            per_group[group] = per_group.get(group, 0) + 1
    return Report(per_group=per_group, failures=[email for email in log.emails if email.status == "failed"])
