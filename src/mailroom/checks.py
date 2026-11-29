"""The checks: the rules in docs/email-rules.md. Each check returns a list of problems, empty when fine."""

from mailroom.issue import Issue

SUBJECT_LIMIT = 50
PREVIEW_LIMIT = 90
FOOTER_START = "You're getting this because"
FOOTER_UNSUBSCRIBE = "Unsubscribe: {{unsubscribe_url}}"


def check_subject(issue: Issue) -> list[str]:
    if issue.subject is None:
        return ["Subject line is missing"]
    if issue.subject == "":
        return ["Subject is empty"]
    if len(issue.subject) > SUBJECT_LIMIT:
        return [f"Subject is too long: {len(issue.subject)} characters, the limit is {SUBJECT_LIMIT}"]
    return []


def check_preview(issue: Issue) -> list[str]:
    if issue.preview is None:
        return ["Preview line is missing"]
    if issue.preview == "":
        return ["Preview is empty"]
    if len(issue.preview) > PREVIEW_LIMIT:
        return [f"Preview is too long: {len(issue.preview)} characters, the limit is {PREVIEW_LIMIT}"]
    return []


def check_preview_differs(issue: Issue) -> list[str]:
    """The preview must not repeat the subject: in any capitals, or with more words after it."""
    if not issue.subject or not issue.preview:
        return []  # a missing or empty subject or preview is already its own problem
    if issue.subject.casefold() in issue.preview.casefold():
        return ["Preview repeats the subject: say something the subject does not"]
    return []


def check_greeting(issue: Issue) -> list[str]:
    if "{{first_name}}" not in issue.body:
        return ["Greeting with {{first_name}} is missing"]
    return []


def check_links(issue: Issue) -> list[str]:
    links = issue.links
    problems: list[str] = []
    if len(links) == 0:
        problems.append("Main link is missing: expected one [Button text](https://...)")
    if len(links) > 1:
        problems.append(f"Too many links: found {len(links)}, expected exactly one")
    insecure = [link for link in links if not link.startswith("https://")]
    if insecure:
        problems.append(f"Links must use https://, not http://: {', '.join(insecure)}")
    return problems


def check_footer(issue: Issue) -> list[str]:
    ending = issue.last_lines(2)
    if (len(ending) < 2
            or not ending[0].startswith(FOOTER_START)
            or FOOTER_UNSUBSCRIBE not in ending[1]):
        return [f"Footer is missing: the issue must end with a line starting \"{FOOTER_START}\" "
                f"and a line containing \"{FOOTER_UNSUBSCRIBE}\""]
    return []


def check_issue(issue: Issue) -> list[str]:
    return (check_subject(issue)
            + check_preview(issue)
            + check_preview_differs(issue)
            + check_greeting(issue)
            + check_links(issue)
            + check_footer(issue))
