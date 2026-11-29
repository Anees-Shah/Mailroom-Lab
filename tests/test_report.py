import sys
from datetime import date

import httpx
import pytest

from mailroom.commands import main
from mailroom.issue import read_issue
from mailroom.plan import build_plan
from mailroom.report import build_sent_log, make_report, read_sent_log, write_sent_log
from mailroom.sender import Settings, send_all_one_by_one
from mailroom.subscribers import read_subscribers

RUN_DATE = date(2026, 12, 7)
PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")


def send_to_all_24(tmp_path):
    """Send issue-01 to all 24 subscribers through a fake server, and write outbox/sent.json."""
    subscribers = read_subscribers("data/subscribers.csv", RUN_DATE).subscribers
    plan = build_plan("issues/issue-01.md", read_issue("issues/issue-01.md"), subscribers, RUN_DATE)
    server = httpx.MockTransport(lambda request: httpx.Response(200, json={"id": "an-id"}))
    results = send_all_one_by_one(PRACTICE, plan.entries, latency=0, transport=server, sleep=lambda seconds: None)
    sent_file = tmp_path / "sent.json"
    write_sent_log(build_sent_log(plan, results), str(sent_file))
    return sent_file


def test_after_a_send_to_all_24_the_report_says_8_per_group_and_no_failures(tmp_path):
    log = read_sent_log(str(send_to_all_24(tmp_path)))
    report = make_report(log, read_subscribers("data/subscribers.csv", RUN_DATE).subscribers)
    assert report.per_group == {"tea-curious": 8, "gift-buyers": 8, "daily-drinkers": 8}
    assert report.failures == []


def test_the_report_command_prints_8_per_group_and_no_failures(tmp_path, monkeypatch, capsys):
    sent_file = send_to_all_24(tmp_path)
    monkeypatch.setattr(sys, "argv", ["mailroom", "report", "--sent", str(sent_file)])
    with pytest.raises(SystemExit) as stopped:
        main()
    out = capsys.readouterr().out
    assert stopped.value.code == 0
    for group in ("tea-curious", "gift-buyers", "daily-drinkers"):
        assert f"{group}: 8" in out
    assert "No failures." in out
