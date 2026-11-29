import sys
from datetime import date

import pytest

from mailroom.commands import main
from mailroom.subscribers import read_subscribers

SIGNUPS_FILE = "data/new-signups.csv"
RUN_DATE = date(2026, 11, 20)


def run_mailroom(monkeypatch, capsys, *args):
    """Run `mailroom <args>` and give back its exit code, standard output and standard error."""
    monkeypatch.setattr(sys, "argv", ["mailroom", *args])
    with pytest.raises(SystemExit) as stopped:
        main()
    captured = capsys.readouterr()
    return stopped.value.code, captured.out, captured.err


def test_new_signups_gives_2_good_subscribers_and_6_problems():
    result = read_subscribers(SIGNUPS_FILE, RUN_DATE)
    assert len(result.subscribers) == 2
    assert len(result.problems) == 6


def test_every_problem_has_its_row_and_field():
    result = read_subscribers(SIGNUPS_FILE, RUN_DATE)
    for problem in result.problems:
        assert problem.line > 1
        assert problem.field != ""


def test_problems_in_the_data_print_every_problem_and_exit_1(monkeypatch, capsys):
    code, out, err = run_mailroom(monkeypatch, capsys, "import", SIGNUPS_FILE, "--run-date", "2026-11-20")
    assert code == 1
    assert out.count("rejected") == 6


def test_a_missing_file_stops_with_one_plain_sentence_and_exit_2(monkeypatch, capsys):
    code, out, err = run_mailroom(monkeypatch, capsys, "import", "data/no-such-file.csv", "--run-date", "2026-11-20")
    assert code == 2
    assert "Traceback" not in err
    assert len(err.strip().splitlines()) == 1


def test_wrong_columns_stop_with_one_plain_sentence_and_exit_2(monkeypatch, capsys, tmp_path):
    wrong = tmp_path / "wrong-columns.csv"
    wrong.write_text("first_name,last_name,email,group,joined,consent\n"
                     "Maria,Lopez,maria.lopez@example.com,tea-curious,2026-11-02,waitlist form\n",
                     encoding="utf-8")
    code, out, err = run_mailroom(monkeypatch, capsys, "import", str(wrong), "--run-date", "2026-11-20")
    assert code == 2
    assert "Traceback" not in err
    assert len(err.strip().splitlines()) == 1
