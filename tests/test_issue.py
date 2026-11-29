
from mailroom.checks import check_issue
from mailroom.issue import Issue, read_issue

SUBJECT = "Subject: The Steep Club opens Monday\n"
PREVIEW = "Preview: Your monthly tea box, chosen by our blenders.\n\n"
GREETING = "Hi {{first_name}},\n\n"
BODY = "On Monday, The Steep Club opens: three loose-leaf teas each month.\n\n"
LINK = "[Join The Steep Club](https://kettlebird.example/steep-club)\n\n"
SIGN_OFF = "Steep well,\nThe Kettlebird Tea team\n\n"
FOOTER = ("You're getting this because you joined the Kettlebird Tea waitlist.\n"
          "Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}\n")


def test_issue_01_has_no_problems():
    issue = read_issue("issues/issue-01.md")
    assert check_issue(issue) == []


def test_a_preview_of_91_characters_is_one_problem():
    # The text after "Preview: " is 91 characters.
    preview_91 = "Preview: Your monthly tea box, chosen by our blenders. Founding members get the first box for free!!\n\n"
    issue = SUBJECT + preview_91 + GREETING + BODY + LINK + SIGN_OFF + FOOTER
    assert len(check_issue(Issue(issue))) == 1


def test_a_body_without_first_name_is_one_problem():
    greeting_without_name = "Hi there,\n\n"
    issue = SUBJECT + PREVIEW + greeting_without_name + BODY + LINK + SIGN_OFF + FOOTER
    assert len(check_issue(Issue(issue))) == 1


def test_two_links_one_of_them_http_is_two_problems_too_many_links_and_not_https():
    # Was 1 problem until v1.0.1. Decided in step 24: an http:// link is a problem of its own.
    second_link = "[Read our blog](http://kettlebird.example/blog)\n\n"
    issue = SUBJECT + PREVIEW + GREETING + BODY + LINK + second_link + SIGN_OFF + FOOTER
    assert len(check_issue(Issue(issue))) == 2


def test_no_footer_and_no_greeting_is_two_problems():
    issue = SUBJECT + PREVIEW + BODY + LINK + SIGN_OFF
    assert len(check_issue(Issue(issue))) == 2
