from mailroom.checks import check_subject
from mailroom.issue import Issue


def issue_starting_with(first_line):
    return first_line + "\nPreview: Your monthly tea box.\n\nHi {{first_name}},\n"


def test_a_short_subject_has_no_problems():
    issue = issue_starting_with("Subject: The Steep Club opens Monday")
    assert check_subject(Issue(issue)) == []


def test_a_subject_of_exactly_50_characters_has_no_problems():
    issue = issue_starting_with("Subject: Your Steep Club box ships on Monday with new teas.")
    assert check_subject(Issue(issue)) == []


def test_a_subject_of_51_characters_is_one_problem_too_long():
    issue = issue_starting_with("Subject: Your Steep Club box ships on Monday with fresh teas")
    problems = check_subject(Issue(issue))
    assert len(problems) == 1
    assert "too long" in problems[0]


def test_an_empty_subject_is_one_problem_empty():
    issue = issue_starting_with("Subject: ")
    problems = check_subject(Issue(issue))
    assert len(problems) == 1
    assert "empty" in problems[0]


def test_a_subject_of_only_spaces_is_one_problem_empty():
    issue = issue_starting_with("Subject:      ")
    problems = check_subject(Issue(issue))
    assert len(problems) == 1
    assert "empty" in problems[0]


def test_an_issue_with_no_subject_line_is_one_problem_missing():
    issue = "Preview: Your monthly tea box.\n\nHi {{first_name}},\n"
    problems = check_subject(Issue(issue))
    assert len(problems) == 1
    assert "missing" in problems[0]
