"""The critics' case files (docs/prompts/ilal.md; DECISIONS D185-): sources and the split.

These tests read only the committed ʿilal files (ilal/source, ilal/cases, labels/ilal, config/ilal.yaml), so
`make ci` runs them without the corpus.
"""
from itibar.ilal import sources, split


# ---------------------------------------------------------------- the split (D185)

def test_split_is_fixed_by_seed_and_key():
    a = [split.half_of(split.key_for("x", g)) for g in range(300)]
    assert a == [split.half_of(split.key_for("x", g)) for g in range(300)]
    assert 110 < sum(x == split.DEV for x in a) < 190
    assert a != [split.half_of(split.key_for("x", g), seed=1) for g in range(300)]
    assert split.key_for("dq:0001", None) == "cdq:0001" and split.key_for("dq:0001", 12) == "g12"


# ---------------------------------------------------------------- the sources (D185)

def test_sources_are_complete_page_runs():
    for w, meta in sources.WORKS.items():
        pages = sources.read_pages(w)
        ids = [p["page_id"] for p in pages]
        assert ids == list(range(1, len(ids) + 1)), w
        assert pages[-1]["next_page_id"] is None, w
        assert all(f"shamela.ws/book/{meta['book_id']}/" in (p["citation"] or "") for p in pages), w
