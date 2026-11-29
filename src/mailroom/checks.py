"""The checks: the rules in docs/email-rules.md. Each check returns a list of problems, empty when fine."""

from mailroom.issue import find_line, find_links, last_lines

SUBJECT_LIMIT = 50
PREVIEW_LIMIT = 90
FOOTER_START = "You're getting this because"
FOOTER_UNSUBSCRIBE = "Unsubscribe: {{unsubscribe_url}}"


def check_subject(issue_text: str) -> list[str]:
    subject = find_line(issue_text, "Subject:")
    if subject is None:
        return ["Subject line is missing"]
    subject = subject.strip()
    if subject == "":
        return ["Subject is empty"]
    if len(subject) > SUBJECT_LIMIT:
        return [f"Subject is too long: {len(subject)} characters, the limit is {SUBJECT_LIMIT}"]
    return []


def check_preview(issue_text: str) -> list[str]:
    preview = find_line(issue_text, "Preview:")
    if preview is None:
        return ["Preview line is missing"]
    preview = preview.strip()
    if preview == "":
        return ["Preview is empty"]
    if len(preview) > PREVIEW_LIMIT:
        return [f"Preview is too long: {len(preview)} characters, the limit is {PREVIEW_LIMIT}"]
    return []


def check_greeting(issue_text: str) -> list[str]:
    if "{{first_name}}" not in issue_text:
        return ["Greeting with {{first_name}} is missing"]
    return []


def check_links(issue_text: str) -> list[str]:
    links = find_links(issue_text)
    if len(links) == 0:
        return ["Main link is missing: expected one [Button text](https://...)"]
    if len(links) > 1:
        return [f"Too many links: found {len(links)}, expected exactly one"]
    return []


def check_footer(issue_text: str) -> list[str]:
    ending = last_lines(issue_text, 2)
    if (len(ending) < 2
            or not ending[0].startswith(FOOTER_START)
            or FOOTER_UNSUBSCRIBE not in ending[1]):
        return [f"Footer is missing: the issue must end with a line starting \"{FOOTER_START}\" "
                f"and a line containing \"{FOOTER_UNSUBSCRIBE}\""]
    return []


def check_issue(issue_text: str) -> list[str]:
    return (check_subject(issue_text)
            + check_preview(issue_text)
            + check_greeting(issue_text)
            + check_links(issue_text)
            + check_footer(issue_text))
