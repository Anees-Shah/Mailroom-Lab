from mailroom.issue import read_issue

ISSUE_FILE = "issues/issue-01.md"


def test_issue_01_has_one_link_to_the_steep_club():
    issue = read_issue(ISSUE_FILE)
    assert issue.links == ["https://kettlebird.example/steep-club"]


def test_personalize_puts_the_first_name_where_the_placeholder_was():
    issue = read_issue(ISSUE_FILE)
    text = issue.personalize("Ayesha")
    assert "Hi Ayesha," in text
    assert "{{first_name}}" not in text


def test_personalize_leaves_unsubscribe_url_as_it_is():
    issue = read_issue(ISSUE_FILE)
    text = issue.personalize("Ayesha")
    assert "Unsubscribe: {{unsubscribe_url}}" in text
