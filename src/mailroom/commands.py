"""The commands: the only module that reads today's date, and the only module that prints."""

import argparse
import sys
from datetime import date

from mailroom.checks import check_issue
from mailroom.issue import read_issue
from mailroom.subscribers import (
    count_by_group,
    count_joined_since,
    count_total,
    import_signups,
    next_send,
    read_subscribers,
)

SUBSCRIBERS_FILE = "data/subscribers.csv"


def run_date_or_today(text: str | None) -> date:
    if text is None:
        return date.today()
    return date.fromisoformat(text)


def show_subscribers(args: argparse.Namespace) -> int:
    subscribers = read_subscribers(SUBSCRIBERS_FILE)
    print(f"Subscribers: {count_total(subscribers)}")
    for group, count in count_by_group(subscribers).items():
        print(f"  {group}: {count}")
    if args.since_days is not None:
        run_date = run_date_or_today(args.run_date)
        joined = count_joined_since(subscribers, run_date, args.since_days)
        print(f"Joined in the last {args.since_days} days, up to {run_date}: {joined}")
    return 0


def show_next_send(args: argparse.Namespace) -> int:
    print(f"Next send: {next_send(run_date_or_today(args.run_date))}")
    return 0


def show_check(args: argparse.Namespace) -> int:
    problems = check_issue(read_issue(args.issue_file))
    if problems:
        for problem in problems:
            print(problem)
        return 1
    print("OK")
    return 0


def show_import(args: argparse.Namespace) -> int:
    for row in import_signups(args.signups_file, run_date_or_today(args.run_date)):
        name = f"{row.first_name} {row.last_name}"
        if row.subscriber is not None:
            print(f"accepted  line {row.line}  {name}")
        else:
            print(f"rejected  line {row.line}  {name}: {row.reason}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="mailroom", description="Mailroom for Kettlebird Tea's Steep Club.")
    commands = parser.add_subparsers(dest="command", required=True)

    subscribers = commands.add_parser("subscribers", help="count the subscribers")
    subscribers.add_argument("--since-days", type=int, help="also count who joined in the last N days")
    subscribers.add_argument("--run-date", help="the run date, YYYY-MM-DD (default: today)")
    subscribers.set_defaults(handler=show_subscribers)

    send = commands.add_parser("next-send", help="the first Monday of the next month")
    send.add_argument("--run-date", help="the run date, YYYY-MM-DD (default: today)")
    send.set_defaults(handler=show_next_send)

    check = commands.add_parser("check", help="check an issue against docs/email-rules.md")
    check.add_argument("issue_file", help="the issue file, for example issues/issue-01.md")
    check.set_defaults(handler=show_check)

    signups = commands.add_parser("import", help="check each row of a sign-up file against the Subscriber model")
    signups.add_argument("signups_file", help="the sign-up file, for example data/new-signups.csv")
    signups.add_argument("--run-date", help="the run date, YYYY-MM-DD (default: today)")
    signups.set_defaults(handler=show_import)

    args = parser.parse_args()
    sys.exit(args.handler(args))
