from mailroom.checks import check_issue
from mailroom.issue import Issue

REST = ("Hi {{first_name}},\n\n"
        "[Join The Steep Club](https://kettlebird.example/steep-club)\n\n"
        "Steep well,\nThe Kettlebird Tea team\n\n"
        "You're getting this because you joined the Kettlebird Tea waitlist.\n"
        "Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}\n")


def issue_with(subject, preview):
    return Issue(f"Subject: {subject}\nPreview: {preview}\n\n{REST}")


def test_a_preview_that_differs_from_the_subject_has_no_problems():
    assert check_issue(issue_with("The Steep Club opens Monday", "Your monthly tea box, chosen by our blenders.")) == []


def test_a_preview_that_repeats_the_subject_is_one_problem():
    problems = check_issue(issue_with("The Steep Club opens Monday", "The Steep Club opens Monday"))
    assert len(problems) == 1
    assert "repeats the subject" in problems[0]


def test_a_preview_that_repeats_the_subject_in_other_capitals_is_one_problem():
    assert len(check_issue(issue_with("The Steep Club opens Monday", "the steep club OPENS monday"))) == 1


def test_a_preview_that_starts_with_the_subject_and_adds_more_is_one_problem():
    assert len(check_issue(issue_with("The Steep Club opens Monday", "The Steep Club opens Monday: come and see"))) == 1
