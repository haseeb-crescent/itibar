"""Version-level trace for five development examples, including unresolved positions."""

from collections import defaultdict

import duckdb
import pandas as pd

from itibar import paths
from itibar.climb.ledger import ROOT

EXAMPLES = {
    752600: "Measures of water for washing",
    20102600: "Duties to parents and children",
    3473400: "Remaining in the place of prayer",
    44162500: "A short gloss on cold",
    1285500: "Friday washing, Schacht p. 145",
}


def run():
    base = ROOT / "development/0.75"
    if not base.is_dir():
        return
    con = duckdb.connect()
    for name in ("members", "multi", "routes", "ledger", "critics"):
        con.read_parquet(str(base / f"{name}.parquet")).create_view(name)
    for name in ("books", "texts", "ilal/cases"):
        con.read_parquet(str(paths.OUT_DIR / f"{name}.parquet")).create_view(
            name.split("/")[-1]
        )
    con.read_parquet(str(paths.PARQUET_DIR / "rawis.parquet")).create_view("rawis")
    con.read_csv(str(paths.ROOT / "labels/climb/critic_targets.csv")).create_view(
        "targets"
    )
    # A missing ID on this half is unassessed, never a negative held-out observation.
    hits = con.sql("""SELECT t.case_id,t.dispute,t.version_id,t.rawi_id expected,
          m.family AS dev_family,l.shared AS recovered,l.shared=t.rawi_id AS exact
          FROM targets t LEFT JOIN members m USING(version_id)
          LEFT JOIN ledger l ON l.family=m.family AND l.higher='P' AND l.lower='C'
          ORDER BY t.case_id""").df()
    dest = paths.REPORTS_DIR / "climb"
    dest.mkdir(exist_ok=True)
    hits.to_csv(dest / "targets.csv", index=False)
    con.register("chosen", pd.DataFrame({"family": list(EXAMPLES)}))
    people = dict(
        con.sql("SELECT id,coalesce(nullif(nickname,''),name) FROM rawis").fetchall()
    )

    def person(x):
        return f"{people.get(x, '?')} ({x})" if x else "□"

    traces = defaultdict(list)
    for f, lv, vid, h, book, yr, raw, sid, path in con.sql("""
        SELECT m.family,m.lvl,m.version_id,m.hadith_id,b.name,m.year,t.raw,r.sanad_id,r.path
        FROM multi m JOIN chosen USING(family) JOIN texts t USING(version_id)
        JOIN books b ON b.book_id=m.book_id LEFT JOIN routes r ON r.version_id=m.version_id
        WHERE NOT is_copy ORDER BY m.family,m.year,m.version_id,r.sanad_id
    """).fetchall():
        chain = " ← ".join(map(person, path or [])) or "No aligned route"
        traces[f].append(
            f"**{lv} · {yr} AH** · {book} · record {h}, version {vid}, route {sid or '—'}\n\n"
            f"> {raw.strip()}\n\n{chain}\n"
        )
    notes = defaultdict(list)
    for f, case, cite, critic, words, pivot in con.sql("""
        SELECT DISTINCT family,c.case_id,c.citation,critic,words,critic_pivot
        FROM critics v JOIN chosen USING(family) JOIN cases c USING(case_id)
        WHERE c.labelset='final' AND list_contains(defects,'raf_waqf') ORDER BY ALL
    """).fetchall():
        notes[f].append(
            f"Linked discussion {case}, {critic}, pivot {person(pivot)}. "
            f"{' · '.join(words or [])} {cite}\n"
        )
    text = [
        "# Five development traces",
        (
            "P denotes a Prophetic code, C a companion and S a successor. "
            "Routes run from the compiler toward the speaker. □ marks an unresolved position. "
            "Copies are excluded. A case link anchors a discussion to one version. Its other readings "
            "need not be represented by these witnesses. A shared ID does not assign responsibility."
        ),
    ]
    for f, title in EXAMPLES.items():
        text.append(f"## {title} · {f}")
        for a, b, x in con.execute(
            "SELECT higher,lower,shared FROM ledger WHERE family=? ORDER BY ALL", [f]
        ).fetchall():
            text.append(
                f"{a}/{b} shared position — {person(x) if x else 'none observed'}."
            )
        text.extend(notes[f])
        text.extend(traces[f])
    (dest / "traces.md").write_text("\n\n".join(text).rstrip() + "\n")


if __name__ == "__main__":
    run()
