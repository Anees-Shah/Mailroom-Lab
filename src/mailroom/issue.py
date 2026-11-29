"""The issue: read an issue file and find its parts."""

import re
from pathlib import Path

# A main link is written as [Button text](http://...) or [Button text](https://...).
LINK = re.compile(r"\[[^\]]+\]\((https?://[^)\s]+)\)")


def read_issue(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def find_line(issue_text: str, label: str) -> str | None:
    """The text after `label` on the first line that starts with it, or None if no line does."""
    for line in issue_text.splitlines():
        if line.startswith(label):
            return line[len(label):]
    return None


def find_links(issue_text: str) -> list[str]:
    return LINK.findall(issue_text)


def last_lines(issue_text: str, how_many: int) -> list[str]:
    """The last non-empty lines of the issue."""
    lines = [line for line in issue_text.splitlines() if line.strip()]
    return lines[-how_many:]
