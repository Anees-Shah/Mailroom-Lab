from datetime import date

from mailroom.subscribers import Subscriber, read_subscribers, count_total, count_by_group, count_joined_since, next_send

SUBSCRIBERS_FILE = "data/subscribers.csv"
RUN_DATE = date(2026, 11, 20)


def test_counts_24_subscribers_in_total():
    subscribers = read_subscribers(SUBSCRIBERS_FILE, RUN_DATE).subscribers
    assert count_total(subscribers) == 24


def test_counts_8_subscribers_in_each_of_the_three_groups():
    subscribers = read_subscribers(SUBSCRIBERS_FILE, RUN_DATE).subscribers
    groups = count_by_group(subscribers)
    assert groups == {"tea-curious": 8, "gift-buyers": 8, "daily-drinkers": 8}


def test_counts_7_who_joined_in_the_last_30_days():
    subscribers = read_subscribers(SUBSCRIBERS_FILE, RUN_DATE).subscribers
    assert count_joined_since(subscribers, date(2026, 11, 20), 30) == 7


def test_someone_who_joined_exactly_30_days_before_the_run_date_counts():
    edge = [Subscriber(first_name="Edge", last_name="Case", email="edge.case@example.com",
                       group="tea-curious", joined_on=date(2026, 10, 21), consent="waitlist form")]
    assert count_joined_since(edge, date(2026, 11, 20), 30) == 1


def test_next_send_is_the_first_monday_of_the_next_month():
    assert next_send(date(2026, 11, 20)) == date(2026, 12, 7)


def test_next_send_in_december_moves_into_the_next_year():
    assert next_send(date(2026, 12, 7)) == date(2027, 1, 4)
