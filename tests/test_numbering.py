from collections import defaultdict

import pyarrow.parquet as pq
import pytest

from itibar.numbering import BOOKS, PIN, SNAPSHOT, align, standard_ref, validate


@pytest.mark.parametrize("hid,display,route", [
    (1, "al-Bukhārī 1", "bukhari:1"),
    (2921, "al-Bukhārī 3138", "bukhari:3138"),
    (10568, "Muslim 1907a", "muslim:1907a"),
    (18207, "Abū Dāwūd 2201", "abudawud:2201"),
    (13967, "al-Tirmidhī 1647", "tirmidhi:1647"),
    (20988, "al-Nasāʾī 75", "nasai:75"),
    (30830, "Ibn Mājah 4227", "ibnmajah:4227"),
    (34352, "al-Muwaṭṭaʾ 1/1", "malik/1/1"),
    (36174, "al-Muwaṭṭaʾ 61/1", "malik/61/1"),
])
def test_reference(hid, display, route):
    assert standard_ref(hid) == (display, "https://sunnah.com/" + route)


def test_crosswalk():
    books = defaultdict(list)
    for row in pq.read_table(SNAPSHOT).to_pylist():
        assert row["source_commit"] == PIN
        assert (row["number"] is None) == (row["how"] == "unmatched") == bool(row["reason"])
        books[row["book_id"]].append(row)
    assert books.keys() == BOOKS.keys()
    for book, total in zip(BOOKS, [7031, 5367, 3924, 4592, 5691, 4340, 1823], strict=True):
        rows = books[book]
        assert len({r["hadith_id"] for r in rows}) == total
        assert [r["no_inbook"] for r in rows] == sorted(r["no_inbook"] for r in rows)
        validate(book, rows)
    assert standard_ref(216) is None
    assert standard_ref(-1) is None


def test_runs_gaps_and_repeated_text():
    x, y, z = [tuple(range(i, i+15)) for i in (0, 20, 40)]
    edges = list(align([x, y, z, x+y, ()], [(), x+y, z, x, y]))
    assert [(list(a), list(b)) for a, b, _, _ in edges] == [
        ([0, 1], [1]), ([2], [2]), ([3], [3, 4])]
