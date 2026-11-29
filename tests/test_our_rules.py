from datetime import date

from mailroom.subscribers import import_signups

SIGNUPS_FILE = "data/new-signups.csv"
RUN_DATE = date(2026, 11, 20)


def first_names(rows, accepted):
    return [row.first_name for row in rows if (row.subscriber is not None) == accepted]


def test_with_our_rules_only_maria_and_ines_are_accepted():
    rows = import_signups(SIGNUPS_FILE, RUN_DATE)
    assert first_names(rows, accepted=True) == ["Maria", "Ines"]


def test_with_our_rules_sara_and_tom_are_rejected_too():
    rows = import_signups(SIGNUPS_FILE, RUN_DATE)
    assert first_names(rows, accepted=False) == ["Omar", "Lena", "Kofi", "Hana", "Sara", "Tom"]
