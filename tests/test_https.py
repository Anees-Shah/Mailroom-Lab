from mailroom.checks import check_issue
from mailroom.issue import Issue, read_issue

HEAD = "Subject: The Steep Club opens Monday\nPreview: Your monthly tea box, chosen by our blenders.\n\nHi {{first_name}},\n\n"
FOOT = ("Steep well,\nThe Kettlebird Tea team\n\n"
        "You're getting this because you joined the Kettlebird Tea waitlist.\n"
        "Kettlebird Tea, {{company_address}} · Unsubscribe: {{unsubscribe_url}}\n")


def test_an_https_link_has_no_problems():
    assert check_issue(read_issue("issues/issue-01.md")) == []


def test_an_http_link_is_one_problem():
    issue = Issue(HEAD + "[Join The Steep Club](http://kettlebird.example/steep-club)\n\n" + FOOT)
    problems = check_issue(issue)
    assert len(problems) == 1
    assert "https" in problems[0]
