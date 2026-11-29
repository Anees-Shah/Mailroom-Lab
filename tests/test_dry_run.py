import json
import sys

import pytest

from mailroom.commands import main

ISSUE_FILE = "issues/issue-01.md"


def dry_run(monkeypatch, capsys, issue_file, plan_file):
    """Run `mailroom send <issue> --dry-run --run-date 2026-12-07`, writing the plan to plan_file."""
    monkeypatch.setattr(sys, "argv", ["mailroom", "send", issue_file, "--dry-run",
                                      "--run-date", "2026-12-07", "--out", str(plan_file)])
    with pytest.raises(SystemExit) as stopped:
        main()
    capsys.readouterr()
    return stopped.value.code


def test_the_dry_run_writes_24_entries(monkeypatch, capsys, tmp_path):
    plan_file = tmp_path / "plan.json"
    dry_run(monkeypatch, capsys, ISSUE_FILE, plan_file)
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    assert len(plan["entries"]) == 24


def test_the_first_entry_goes_to_ayesha_and_says_hi_ayesha(monkeypatch, capsys, tmp_path):
    plan_file = tmp_path / "plan.json"
    dry_run(monkeypatch, capsys, ISSUE_FILE, plan_file)
    first = json.loads(plan_file.read_text(encoding="utf-8"))["entries"][0]
    assert first["to"] == "ayesha.khan@example.com"
    assert "Hi Ayesha" in first["text"]


def test_an_issue_that_fails_the_check_writes_no_plan(monkeypatch, capsys, tmp_path):
    bad_issue = tmp_path / "bad-issue.md"
    good_text = open(ISSUE_FILE, encoding="utf-8").read()
    bad_issue.write_text(good_text.replace("Subject: The Steep Club opens Monday",
                                           "Subject: Your first Steep Club box ships Monday, and it is lovely"),
                         encoding="utf-8")
    plan_file = tmp_path / "plan.json"
    dry_run(monkeypatch, capsys, str(bad_issue), plan_file)
    assert not plan_file.exists()
