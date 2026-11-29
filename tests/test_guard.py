import io
import json
import sys

import pytest

from mailroom.commands import main


def guard(monkeypatch, capsys, hook_call):
    """Pipe a Claude Code hook's tool call into `mailroom guard`, as the hook would."""
    monkeypatch.setattr(sys, "argv", ["mailroom", "guard"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(hook_call)))
    with pytest.raises(SystemExit) as stopped:
        main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.err


def send_email_to(to):
    return {"hook_event_name": "PreToolUse", "tool_name": "send-email",
            "tool_input": {"from": "onboarding@resend.dev", "to": to, "subject": "Hello", "text": "Hi"}}


def test_sending_to_sara_ali_at_gmail_exits_2_with_a_reason(monkeypatch, capsys):
    code, err = guard(monkeypatch, capsys, send_email_to("sara.ali@gmail.com"))
    assert code == 2
    assert "sara.ali@gmail.com" in err


def test_sending_to_delivered_at_resend_dev_exits_0(monkeypatch, capsys):
    code, err = guard(monkeypatch, capsys, send_email_to("delivered@resend.dev"))
    assert code == 0


def test_another_tool_exits_0(monkeypatch, capsys):
    code, err = guard(monkeypatch, capsys, {"hook_event_name": "PreToolUse", "tool_name": "Read",
                                            "tool_input": {"file_path": "campaigns/notes.md"}})
    assert code == 0
