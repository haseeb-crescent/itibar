"""Non-copy search frame and critic case allocation."""

from pathlib import Path

from itibar.climb.bakeoff import OUT
from itibar.climb.blind import DEST, ROOT, read, write
from itibar.climb.packets import connection
from itibar.climb.sources import norm


def build():
    c = connection()
    c.execute("set threads=3")
    c.execute(f"""create temp table corpus as select v,h,lv,development,book_id,raw
    from '{ROOT}/split.parquet' join texts on version_id=v and hadith_id=h
    where copy_of is null order by v""")
    assert c.sql("select count(*) from h").fetchall() == [(715790,)]
    assert c.sql("select count(distinct v) from corpus").fetchall() == [(655652,)]
    with (OUT / "corpus").open("w") as f:
        for (raw,) in c.sql("select raw from corpus order by v").fetchall():
            print(norm(raw) or "ـ", file=f)
    c.sql("select * exclude(raw) from corpus order by v").write_parquet(
        str(OUT / "frame.parquet")
    )


def cases():
    c = connection()
    links = {
        i: (half, g, v if conf == "high" else None)
        for i, half, g, v, conf in c.sql(
            "select case_id,half,group_id,version_id,confidence from links where labelset='final'"
        ).fetchall()
    }
    seen = {r["case"] for r in read(DEST / "source_keys.jsonl")}
    result = []
    for file in sorted(Path("labels/ilal/final").glob("*.jsonl")):
        for row in read(file):
            case = row["case_id"]
            half, g, link = links[case]
            targets = dict.fromkeys(
                v["dispute"] for v in row["verdicts"] if "raf_waqf" in v["defects"]
            )
            for dispute in targets:
                result.append(
                    dict(
                        case=case,
                        dispute=dispute,
                        book=file.stem,
                        half="development" if case in seen else half,
                        group=g,
                        link=link,
                    )
                )
    assert len(result) == len({(r["case"], r["dispute"]) for r in result}) == 1663
    write(DEST.parent / "v2/cases.jsonl", result)


if __name__ == "__main__":
    cases()
    build()
