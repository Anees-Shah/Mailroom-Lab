"""The issue: read an issue file into an Issue that knows its parts."""

import re
from pathlib import Path

from mailroom.errors import DataFileError

# A main link is written as [Button text](http://...) or [Button text](https://...).
LINK = re.compile(r"\[[^\]]+\]\((https?://[^)\s]+)\)")


class Issue:
    """One newsletter issue: its subject, preview and body, read once from the issue text."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.subject = _text_after(text, "Subject:")
        self.preview = _text_after(text, "Preview:")
        self.body = _body(text)

    @property
    def links(self) -> list[str]:
        """The address of every [Button text](http...) link in the body."""
        return LINK.findall(self.body)

    def last_lines(self, how_many: int) -> list[str]:
        """The last non-empty lines of the body."""
        lines = [line for line in self.body.splitlines() if line.strip()]
        return lines[-how_many:]

    def personalize(self, first_name: str) -> str:
        """The issue text with first_name where {{first_name}} was. Other placeholders stay as they are."""
        return self.text.replace("{{first_name}}", first_name)

    def __repr__(self) -> str:
        return f"Issue(subject={self.subject!r}, links={self.links!r})"


def read_issue(path: str) -> Issue:
    file = Path(path)
    if not file.is_file():
        raise DataFileError(f"There is no file at {path}.")
    return Issue(file.read_text(encoding="utf-8"))


def _text_after(text: str, label: str) -> str | None:
    """The stripped text after `label` on the first line that starts with it, or None if no line does."""
    for line in text.splitlines():
        if line.startswith(label):
            return line[len(label):].strip()
    return None


def _body(text: str) -> str:
    """Everything except the Subject and Preview lines."""
    lines = [line for line in text.splitlines()
             if not line.startswith("Subject:") and not line.startswith("Preview:")]
    return "\n".join(lines).strip()
