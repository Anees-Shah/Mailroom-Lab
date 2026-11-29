from mailroom.subscribers import read_signups

SIGNUPS_FILE = "data/new-signups.csv"


def first_names(rows, accepted):
    return [row.first_name for row in rows if (row.subscriber is not None) == accepted]


def test_new_signups_accepts_maria_sara_tom_and_ines():
    rows = read_signups(SIGNUPS_FILE)
    assert first_names(rows, accepted=True) == ["Maria", "Sara", "Tom", "Ines"]


def test_new_signups_rejects_omar_lena_kofi_and_hana():
    rows = read_signups(SIGNUPS_FILE)
    assert first_names(rows, accepted=False) == ["Omar", "Lena", "Kofi", "Hana"]
