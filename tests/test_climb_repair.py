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
