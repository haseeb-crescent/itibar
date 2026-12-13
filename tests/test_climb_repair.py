from collections import Counter

import duckdb

from itibar.climb import repair
from itibar.climb.receipts import agreement


def test_respondent():
    context = {(1, "عطاء"): Counter({2: 5})}
    for line in (
        "قلت لعطاء ما تقول",
        "فقال قلت لعطاء هل يجوز",
        "سألت عطاء عن الحج",
        "سئل عطاء عن الحج",
    ):
        assert repair.answer(line, 1, context) == ("عطاء", 2)
    context[1, "عطاء"][3] = 1
    assert repair.answer("قلت لعطاء ما تقول", 1, context) == ("عطاء", None)
    assert repair.answer("قلت ما تقول", 1, context) is None


def test_overlap_with_ties_and_different_records(tmp_path, monkeypatch):
    monkeypatch.setattr(repair, "ROOT", tmp_path)
    c = duckdb.connect()
    c.execute("""
    create table records as select 1 id,6 code;
    create table texts as select * from (values (1,10,4,12),(1,11,15,19),(1,12,20,22)) t(hadith_id,version_id,seg_start,seg_end);
    create table versions_extra as select *,null copy_of,[] attrib_chains,[9] chains from (values (2,1,4,12),(1,2,3,11),(1,3,14,17),(1,4,17,20)) t(hadith_id,version_id,seg_start,seg_end);
    """)
    repair.align(c)
    assert c.sql("select version_id,extra_id from alignment").fetchall() == [(10, 2)]


def test_blind_agreement():
    assert agreement([(True, False), (False, True)])["kappa"] == -1


def test_posting_union_and_nested_cuts(tmp_path, monkeypatch):
    import struct

    from itibar.climb import retrieval

    monkeypatch.setattr(retrieval, "ROOT", tmp_path)
    # 0 and 2 share a second key. 1 bridges to 3 but 0 and 3 have none.
    docs = [[0, 1], [1, 2], [1, 3], [2, 4]]
    with (tmp_path / "items.bin").open("wb") as f:
        f.write(struct.pack("ii", 4, 9))
        f.write(struct.pack("di", 1.0, 1) * 9)
        for i, row in enumerate(docs):
            f.write(struct.pack("5i", 2, 2, *row, 5 + i))
    retrieval.tree()
    edges = retrieval.packed("edges.bin")
    assert {(a, b) for a, b, s in edges} == {(0, 1), (0, 2), (1, 2), (1, 3)}
    assert (edges["score"] == 0.5).all()
    assert retrieval.cut(4, 0.5).tolist() == [0, 0, 0, 3]
    assert retrieval.cut(4, 0.55).tolist() == [0, 1, 2, 3]
