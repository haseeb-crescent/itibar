"""Cross-check the shared builder against the independent, frozen PR 27 membership."""
import json

import pytest

from itibar import paths

BASE = paths.OUT_DIR / "sayings"
pytestmark = pytest.mark.skipif(not (BASE / "records.parquet").exists(), reason="run make sayings")


def test_scope_and_receipts(con):
    con.sql(f"CREATE OR REPLACE TEMP VIEW scoped AS SELECT * FROM '{BASE}/records.parquet'")
    con.sql(f"CREATE OR REPLACE TEMP VIEW placed AS SELECT * FROM '{BASE}/chains.parquet'")
    assert con.sql("""SELECT unit_id FROM scoped FULL JOIN
        (SELECT unit_id,count(*) n,min(matn_no) recorded FROM placed GROUP BY 1) USING(unit_id)
        WHERE n_chains IS DISTINCT FROM coalesce(n,0) OR recorded_grade IS DISTINCT FROM recorded
        OR (n>0 AND (receipt IS NULL OR receipt_structure IS NULL OR receipt_v2 IS NULL))""").fetchall() == []
    assert not con.sql("""SELECT a.unit_id FROM placed a LEFT JOIN placed b
        ON a.unit_id=b.unit_id AND a.witness_sanad_v2_ibn_hajar=b.sanad_id
        WHERE a.witness_sanad_v2_ibn_hajar IS NOT NULL AND b.sanad_id IS NULL""").fetchall()
    assert not con.sql("""SELECT a.sanad_id FROM placed a
        JOIN placed b ON b.unit='R' AND b.sanad_id=a.sanad_id
        JOIN placed w ON w.unit='R' AND w.sanad_id=a.witness_sanad_v2_ibn_hajar
        WHERE a.unit='C' AND ((a.divergence_v2_ibn_hajar LIKE 'mutabaa%' AND b.unit_id<>w.unit_id)
            OR (a.divergence_v2_ibn_hajar='shahid' AND b.companion=w.companion)) LIMIT 1""").fetchall()
    if (paths.OUT_DIR / "network_units/chains.parquet").exists():
        assert not con.sql(f"""SELECT * FROM placed FULL JOIN '{paths.OUT_DIR}/network_units/chains.parquet' n
            USING(unit_id,sanad_id) WHERE placed.unit IS NULL OR n.unit IS NULL LIMIT 1""").fetchall()
    assert not con.sql(f"""SELECT group_id FROM '{paths.records_path()}' r
        LEFT JOIN (SELECT group_id,count(DISTINCT sanad_id) n FROM placed WHERE unit='C' GROUP BY 1) USING(group_id)
        LEFT JOIN '{BASE}/unplaced.parquet' USING(group_id)
        WHERE n_chains <> coalesce(n,0) + coalesce(unplaced,0)""").fetchall()


def test_saying_index(con):
    assert not con.sql(f"""SELECT cluster_id FROM '{BASE}/index.parquet'
        FULL JOIN (SELECT cluster_id, nass FROM '{BASE}/records.parquet' WHERE unit='C') USING(cluster_id)
        WHERE opening IS DISTINCT FROM nass OR url IS DISTINCT FROM
        '/reports/' || replace(substr(cluster_id,2),'-','/') || '/'""").fetchall()
    assert con.sql(f"""SELECT count(*)=count(DISTINCT url) FROM '{BASE}/index.parquet'""").fetchall() == [(True,)]


def test_khawarij(con):
    if paths.PARQUET_DIR == paths.FIXTURE_DIR / "parquet":
        pytest.skip("full text frequencies required")
    from itibar import lists
    from itibar.site.sayings import SayingCorpus
    corpus = SayingCorpus(paths.PARQUET_DIR, paths.OUT_DIR, paths.REPORTS_DIR, [29])
    try:
        assert len(corpus.members[29]) == 35
        assert str(corpus.human["29/336500"]["hadeethenc_id"]) == "65868"
        assert "29/292100" not in corpus.human
        row, _, _, _, text, _ = next(x for x in corpus.batch(1, max(corpus.urls)) if x[0]["group_id"] == "29/292100")
        assert row["opening"] == "شقيت إن لم أعدل"
        assert text["book_id"] == 1 and int(text["no_inbook"]) == 2921
        assert "بالجعرانه" in lists.normalize(text["content"]).replace("ة", "ه")
        assert "بينما" in lists.normalize(text["content"])
        assert json.loads(row["receipt_structure"])["all"][0]["result"] == 5
    finally:
        corpus.con.close()
