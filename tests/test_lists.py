from types import SimpleNamespace

import duckdb
import pyarrow as pa

from itibar import lists, paths, pipeline


def test_wording_bins():
    for pooled in (False, True):
        assert lists.entry_bin("wording", None, pooled, 10) == "wording_unresolved"
        assert lists.entry_bin("wording", 10, pooled, 10) == "wording"
    assert lists.entry_bin("wording", 0, True, 10) == "meaning_only"
    assert lists.entry_bin("wording", 9, False, 10) == "below"
    assert lists.entry_bin("topic", None, True, 10) == "meaning_only"


def test_supported_siblings(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "OUT_DIR", tmp_path)
    base = tmp_path / "sayings"
    base.mkdir()
    con = duckdb.connect()
    con.execute(f"""COPY (SELECT * FROM (VALUES
        ('C',1,10,'a',5), ('C',2,10,'b',6), ('C',3,10,'c',12), ('C',4,11,'d',13)
        ) t(unit,cluster_key,group_id,cluster_id,kappa_all)) TO '{base}/records.parquet'""")
    con.execute(f"""COPY (SELECT * FROM (VALUES
        ('C',1,10,1), ('C',2,10,2), ('C',2,10,1), ('C',3,10,3), ('C',4,11,4)
        ) t(unit,cluster_key,group_id,sanad_id)) TO '{base}/chains.parquet'""")
    # Only the out-of-theme match makes the shortlist. Both siblings still qualify.
    phrase = "one two three four"
    texts = [phrase, phrase, "one", phrase, phrase]
    mt = pa.table({"hadith_id": [1, 2, 3, 4, 5], "group_id": [1, 2, 3, 4, 4],
                   "text": texts, "toks": [s.split() for s in texts]})
    monkeypatch.setattr(lists, "matn_table", lambda *args: mt)
    cfg = dict(lists._cfg(), shortlist=1)
    monkeypatch.setattr(lists, "_cfg", lambda: cfg)
    entries = {"kattani": [{"index": 10, "kind": "wording", "wording": phrase}]}
    candidates = lists.match(entries, con, normalizer=lambda s: s, sayings=True)
    assert [r["group_id"] for r in candidates] == [4]

    def build(gid, chains, *args, **kwargs):
        assert gid == 10
        assert [c.sanad_id for c in chains] == [1, 2]
        return {"record": {"kappa_all": 9, "kappa_thiqa_up": 3, "companions": 12}}

    monkeypatch.setattr(pipeline, "analyse_group", build)
    groups = {10: [SimpleNamespace(sanad_id=i) for i in (1, 2, 3)], 11: []}
    key = ("kattani", "10")
    result = dict(lists.wording_bundles(con, None, groups, entries, {key: [10]}))
    assert result[key] == dict(cluster="b", single_all=6, carriers=["a", "b"], wording_all=9,
                               wording_thiqa=3, wording_companions=12)
