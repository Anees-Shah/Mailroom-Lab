"""The commands: the only module that reads today's date, and the only module that prints."""

import argparse
import asyncio
import os
import sys
import time
from datetime import date
from pathlib import Path

from mailroom.checks import check_issue
from mailroom.errors import DataFileError
from mailroom.guard import guard_reasons, read_hook_call
from mailroom.issue import read_issue
from mailroom.plan import build_plan, fill, unfilled, write_plan
from mailroom.report import build_sent_log, make_report, read_sent_log, write_sent_log
from mailroom.sender import (
    SendFailed,
    SendRefused,
    Settings,
    get_email,
    idempotency_key,
    send_all_at_once,
    send_all_one_by_one,
    send_email,
)
from mailroom.subscribers import (
    Problem,
    count_by_group,
    count_joined_since,
    count_total,
    import_signups,
    next_send,
    read_subscribers,
)

SUBSCRIBERS_FILE = "data/subscribers.csv"
PLAN_FILE = "outbox/plan.json"
SENT_FILE = "outbox/sent.json"

# Exit codes: 0 all good, 1 problems in the data (all reported), 2 stopped before reading anything.
OK, PROBLEMS, STOPPED = 0, 1, 2


def run_date_or_today(text: str | None) -> date:
    if text is None:
        return date.today()
    return date.fromisoformat(text)


def a_date(text: str) -> str:
    """Let argparse turn a bad --run-date into one plain sentence and exit 2."""
    try:
        date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2026-11-20") from None
    return text


def a_limit(text: str) -> int:
    """--at-once must be a whole number of 1 or more."""
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number of 1 or more")
    return int(text)


def print_problems(problems: list[Problem]) -> None:
    print(f"{len(problems)} problem(s):")
    for problem in problems:
        print(f"  {problem}")


def show_subscribers(args: argparse.Namespace) -> int:
    run_date = run_date_or_today(args.run_date)
    result = read_subscribers(args.subscribers, run_date)
    subscribers = result.subscribers
    print(f"Subscribers: {count_total(subscribers)}")
    for group, count in count_by_group(subscribers).items():
        print(f"  {group}: {count}")
    if args.since_days is not None:
        joined = count_joined_since(subscribers, run_date, args.since_days)
        print(f"Joined in the last {args.since_days} days, up to {run_date}: {joined}")
    if result.problems:
        print_problems(result.problems)
        return PROBLEMS
    return OK


def show_next_send(args: argparse.Namespace) -> int:
    print(f"Next send: {next_send(run_date_or_today(args.run_date))}")
    return 0


def show_check(args: argparse.Namespace) -> int:
    problems = check_issue(read_issue(args.issue_file))
    if problems:
        for problem in problems:
            print(problem)
        return PROBLEMS
    print("OK")
    return OK


def show_import(args: argparse.Namespace) -> int:
    rejected = 0
    for row in import_signups(args.signups_file, run_date_or_today(args.run_date)):
        name = f"{row.first_name} {row.last_name}"
        if row.subscriber is not None:
            print(f"accepted  line {row.line}  {name}")
        else:
            rejected += 1
            print(f"rejected  line {row.line}  {name}: {row.reason}")
    return PROBLEMS if rejected else OK


def show_send(args: argparse.Namespace) -> int:
    run_date = run_date_or_today(args.run_date)

    issue = read_issue(args.issue_file)
    problems = check_issue(issue)
    if problems:
        print(f"{args.issue_file} fails the check, so no plan was written:")
        for problem in problems:
            print(f"  {problem}")
        return PROBLEMS

    result = read_subscribers(args.subscribers, run_date)
    if result.problems:
        print(f"{args.subscribers} has problems, so no plan was written.")
        print_problems(result.problems)
        return PROBLEMS

    plan = build_plan(args.issue_file, issue, result.subscribers, run_date)
    left = sorted({name for entry in plan.entries for name in unfilled(entry.subject + entry.text)})
    if left:
        print(f"Placeholders with no value, so no plan was written: {', '.join(left)}")
        return PROBLEMS

    write_plan(plan, args.out)
    print(f"Wrote {args.out}: {len(plan.entries)} emails for the run date {run_date}.")
    if args.dry_run:
        return OK

    settings = Settings.from_environment(os.environ)
    how = f"{args.at_once} at a time" if args.at_once else "one by one"
    started = time.perf_counter()
    try:
        if args.at_once:
            results = asyncio.run(send_all_at_once(settings, plan.entries, args.at_once, args.latency))
        else:
            results = send_all_one_by_one(settings, plan.entries, args.latency)
    except SendRefused as refused:
        print(refused, file=sys.stderr)
        return STOPPED
    took = time.perf_counter() - started
    sent_file = str(Path(args.out).with_name("sent.json"))
    write_sent_log(build_sent_log(plan, results), sent_file)

    failed = [result for result in results if result.error]
    print(f"Sent {len(results) - len(failed)} of {len(results)} {how} in {took:.1f} seconds.")
    for result in failed:
        print(f"  not sent to {result.to}: {result.error}")
    print(f"Wrote {sent_file}. See it with: uv run mailroom report --sent {sent_file}")
    return PROBLEMS if failed else OK


def show_send_one(args: argparse.Namespace) -> int:
    issue = read_issue(args.issue_file)
    problems = check_issue(issue)
    if problems:
        print(f"{args.issue_file} fails the check, so nothing was sent:")
        for problem in problems:
            print(f"  {problem}")
        return PROBLEMS

    settings = Settings.from_environment(os.environ)  # the only place that reads the environment
    subject = fill(issue.subject or "", args.first_name)
    text = fill(issue.body, args.first_name)
    try:
        sent = send_email(settings, args.to, subject, text, key=idempotency_key(args.issue_file, args.to))
        print(f"Status code: {sent.status_code}")
        print(f"Id: {sent.id}")
        print(f"Email status: {get_email(settings, sent.id)}")
    except SendRefused as refused:
        print(refused, file=sys.stderr)
        return STOPPED
    except SendFailed as failed:
        print(failed, file=sys.stderr)
        return STOPPED
    return OK


def show_guard(args: argparse.Namespace) -> int:
    """For a Claude Code hook: exit 2 blocks the tool call, and standard error tells Claude why."""
    try:
        call = read_hook_call(sys.stdin.read())
    except ValueError as broken:
        print(broken, file=sys.stderr)
        return STOPPED  # a guard that cannot read the call blocks it
    reasons = guard_reasons(call)
    if reasons:
        print(f"Mailroom guard blocked {call.tool_name}:", file=sys.stderr)
        for reason in reasons:
            print(f"  {reason}", file=sys.stderr)
        return STOPPED
    return OK


def subscribers_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--subscribers", default=SUBSCRIBERS_FILE,
                        help=f"the subscriber file (default: {SUBSCRIBERS_FILE})")


def show_report(args: argparse.Namespace) -> int:
    log = read_sent_log(args.sent)
    subscribers = read_subscribers(args.subscribers, log.run_date).subscribers
    report = make_report(log, subscribers)
    print(f"Report for {log.issue}, run date {log.run_date}: {len(log.emails)} emails")
    for group, count in report.per_group.items():
        print(f"  {group}: {count}")
    if not report.failures:
        print("No failures.")
        return OK
    print(f"{len(report.failures)} failure(s):")
    for email in report.failures:
        print(f"  {email.to}: {email.error}")
    return PROBLEMS


def show_email_status(args: argparse.Namespace) -> int:
    settings = Settings.from_environment(os.environ)
    try:
        print(f"Email status: {get_email(settings, args.email_id)}")
    except (SendRefused, SendFailed) as failed:
        print(failed, file=sys.stderr)
        return STOPPED
    return OK


def main() -> None:
    parser = argparse.ArgumentParser(prog="mailroom", description="Mailroom for Kettlebird Tea's Steep Club.")
    commands = parser.add_subparsers(dest="command", required=True)

    subscribers = commands.add_parser("subscribers", help="count the subscribers")
    subscribers.add_argument("--since-days", type=int, help="also count who joined in the last N days")
    subscribers.add_argument("--run-date", type=a_date, help="the run date, YYYY-MM-DD (default: today)")
    subscribers_option(subscribers)
    subscribers.set_defaults(handler=show_subscribers)

    send = commands.add_parser("next-send", help="the first Monday of the next month")
    send.add_argument("--run-date", type=a_date, help="the run date, YYYY-MM-DD (default: today)")
    send.set_defaults(handler=show_next_send)

    check = commands.add_parser("check", help="check an issue against docs/email-rules.md")
    check.add_argument("issue_file", help="the issue file, for example issues/issue-01.md")
    check.set_defaults(handler=show_check)

    signups = commands.add_parser("import", help="check each row of a sign-up file against the Subscriber model")
    signups.add_argument("signups_file", help="the sign-up file, for example data/new-signups.csv")
    signups.add_argument("--run-date", type=a_date, help="the run date, YYYY-MM-DD (default: today)")
    signups.set_defaults(handler=show_import)

    sending = commands.add_parser("send", help="send an issue to every subscriber (for now: --dry-run only)")
    sending.add_argument("issue_file", help="the issue file, for example issues/issue-01.md")
    sending.add_argument("--dry-run", action="store_true", help="write the plan as JSON instead of sending")
    sending.add_argument("--run-date", type=a_date, help="the run date, YYYY-MM-DD (default: today)")
    sending.add_argument("--out", default=PLAN_FILE, help=f"where to write the plan (default: {PLAN_FILE})")
    sending.add_argument("--latency", type=float, default=0.0,
                         help="seconds to wait before each request, standing in for the internet (default: 0)")
    subscribers_option(sending)
    sending.add_argument("--at-once", type=a_limit, default=0,
                         help="send with asyncio, at most N at a time (default: one by one)")
    sending.set_defaults(handler=show_send)

    one = commands.add_parser("send-one", help="send one issue to one practice address")
    one.add_argument("issue_file", help="the issue file, for example issues/issue-01.md")
    one.add_argument("--to", required=True, help="the practice address, for example delivered@resend.dev")
    one.add_argument("--first-name", default="Friend", help="the name for {{first_name}} (default: Friend)")
    one.set_defaults(handler=show_send_one)

    status = commands.add_parser("email-status", help="ask the practice server for one email's status")
    status.add_argument("email_id", help="the id that send-one printed")
    status.set_defaults(handler=show_email_status)

    report = commands.add_parser("report", help="how many emails each group got, and any failures")
    report.add_argument("--sent", default=SENT_FILE, help=f"the sent log (default: {SENT_FILE})")
    subscribers_option(report)
    report.set_defaults(handler=show_report)

    guarding = commands.add_parser("guard", help="for a Claude Code hook: check a tool call's recipients")
    guarding.set_defaults(handler=show_guard)

    args = parser.parse_args()
    try:
        code = args.handler(args)
    except DataFileError as error:
        print(error, file=sys.stderr)
        code = STOPPED
    sys.exit(code)
