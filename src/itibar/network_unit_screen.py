"""The post hoc chronology and linked-critic screens (DECISIONS D227)."""

from collections import defaultdict

import pandas as pd

from itibar import paths
from itibar.chain_decode import name_key
from itibar.identity_audit import MizziEvidence
from itibar.ilal import mapping
from itibar.words import is_subsequence


# The first pair of a sanad uses the lower (student) position 0.
FLAG_SQL = """
WITH adjacent AS (
    SELECT sanad_id, pos AS student_pos, rawi_id AS student,
           lead(rawi_id) OVER w AS teacher, lead(pos) OVER w AS teacher_pos
    FROM sanad_rawis
    WINDOW w AS (PARTITION BY sanad_id ORDER BY pos)
), checked AS (
    SELECT a.*, s.hadith_id, h.group_id, h.book_id,
           coalesce(t.tabaka > 0 AND st.tabaka - t.tabaka >= 4, false) AS generation,
           coalesce(
               coalesce(t.birth_year <= t.death_year, true)
               AND coalesce(st.birth_year <= st.death_year, true)
               AND greatest(t.birth_year, st.birth_year + 5) > least(t.death_year, st.death_year),
               false) AS years
    FROM adjacent a
    JOIN rawis t ON t.id = a.teacher
    JOIN rawis st ON st.id = a.student
    JOIN sanads s ON s.id = a.sanad_id
    JOIN hadiths h ON h.id = s.hadith_id
    WHERE a.student <> a.teacher AND a.teacher_pos = a.student_pos + 1
      AND a.student NOT IN (SELECT id FROM exclusion)
      AND a.teacher NOT IN (SELECT id FROM exclusion)
)
SELECT * FROM checked WHERE generation OR years ORDER BY sanad_id, student_pos
"""


def written_positions(chain, mentions, text, gaps):
    """Join only stable mention offsets. Position 0 is usually a compiler/editorial insertion."""
    spoken = [(p, rid) for p, rid in chain if p != 0 and rid not in gaps]
    ids = [rid for _, rid in spoken]
    hay = [rid for rid, _, _ in mentions]
    left = is_subsequence(ids, hay)
    right = is_subsequence(ids[::-1], hay[::-1])
    if left is None or right is None:
        return {}
    last = [len(hay) - 1 - i for i in right[::-1]]
    out = {}
    for (pos, _), a, b in zip(spoken, left, last):
        if a == b:
            _, start, end = mentions[a]
            if start is not None and end is not None and 0 <= start < end <= len(text):
                out[pos] = text[start:end]
    return out


class Receipts:
    def __init__(self, directory):
        self.mizzi = MizziEvidence(directory)
        self.entries = defaultdict(set)
        for entry, rid in self.mizzi.links.items():
            if rid is not None:
                self.entries[rid].add(entry)

    def check(self, student, teacher, student_name, teacher_name):
        m = self.mizzi
        se, te = self.entries[student], self.entries[teacher]
        direct = {c for s in se for t in te for c in m.forward[s].get(t, ())}
        alternates = []
        for end, written, old, fixed, by in (
            ("student", student_name, se, te, m.forward),
            ("teacher", teacher_name, te, se, m.backward),
        ):
            if not written or not fixed:
                continue
            for entry in sorted(m.forms.get(name_key(written), set()) - old):
                cites = {c for e in fixed for c in by[entry].get(e, ())}
                if cites:
                    name, _ = m.metadata[entry]
                    alternates.append({"end": end, "entry": entry, "rawi_id": m.links.get(entry),
                                       "name": name, "citations": sorted(cites)})
        return sorted(direct), alternates, bool(se), bool(te)


def chronology(con, corpus, identity):
    placeholders = corpus.narrators.placeholder_role
    con.register("exclusion", pd.DataFrame({"id": pd.Series(list(placeholders), dtype="int64")}))
    flags = con.sql(FLAG_SQL).df()
    con.unregister("exclusion")
    con.register("flagged", flags[["sanad_id", "hadith_id"]])
    sequences = dict(con.sql("""
        SELECT sanad_id, list([pos, rawi_id] ORDER BY pos)
        FROM sanad_rawis WHERE sanad_id IN (SELECT sanad_id FROM flagged) GROUP BY sanad_id
    """).fetchall())
    mentions = dict(con.sql("""
        SELECT hr.hadith_id, list([hr.rawi_id, hr.start, hr."end"] ORDER BY hr.seq)
        FROM hadith_rawis hr JOIN hadiths h ON h.id = hr.hadith_id
        WHERE hr.hadith_id IN (SELECT hadith_id FROM flagged)
          AND (h.matn_start IS NULL OR hr.start < h.matn_start)
        GROUP BY hr.hadith_id
    """).fetchall())
    texts = dict(con.sql("""
        SELECT id, coalesce(nass, '') FROM hadiths WHERE id IN (SELECT hadith_id FROM flagged)
    """).fetchall())
    con.unregister("flagged")
    gaps = {rid for rid, role in placeholders.items() if role == "gap"}
    written = {sid: written_positions(sequences[sid], mentions.get(hid, ()), texts[hid], gaps)
               for sid, hid in flags[["sanad_id", "hadith_id"]].drop_duplicates().itertuples(index=False, name=None)}
    dictionary = Receipts(identity) if identity else None
    results = []
    for row in flags.itertuples(index=False):
        names = written[row.sanad_id]
        sn, tn = names.get(row.student_pos), names.get(row.teacher_pos)
        cites, alt, se, te = dictionary.check(row.student, row.teacher, sn, tn) if dictionary else ([], [], False, False)
        results.append((sn, tn, cites, alt, se, te))
    return flags.join(pd.DataFrame(results, columns=[
        "student_written", "teacher_written", "listed_citations", "alternates",
        "student_in_dictionary", "teacher_in_dictionary",
    ]))


def tightened_flags(flags):
    """Retain date conflicts unless al-Mizzī lists the assigned pair."""
    return flags.loc[flags.years & flags.listed_citations.map(len).eq(0)].copy()


def rejected_chains(con):
    """Final high/medium case links, with an unambiguous exact/full corpus-version match."""
    directory = paths.OUT_DIR / "ilal"
    link, ver, verdict = (str(directory / f"{f}.parquet") for f in ("links", "version_chains", "verdicts"))
    return con.execute("""
        WITH rejected AS (
            SELECT case_id, dispute, verdict_no, "by", unnest(rejected) AS version
            FROM read_parquet(?) WHERE labelset = 'final'
        )
        SELECT DISTINCT v.group_id, v.sanad_id, v.case_id, v.dispute, v.version, v.relation,
                        r.verdict_no, r."by", l.confidence, l.cluster_id AS linked_cluster
        FROM read_parquet(?) v
        JOIN rejected r USING (case_id, dispute, version)
        JOIN read_parquet(?) l USING (case_id, group_id)
        WHERE v.labelset = 'final' AND l.labelset = 'final' AND v.source = 'corpus'
          AND l.confidence IN (SELECT unnest(?::VARCHAR[]))
          AND v.relation IN ('exact', 'full')
          AND coalesce(len(v.tied), 0) = 0
        ORDER BY v.group_id, v.sanad_id, v.case_id, v.dispute, r.verdict_no
    """, [verdict, ver, link, mapping.mcfg()["link_confidence"]]).df()


def breakdowns(flags, con):
    measures = flags.assign(occurrences=1, date_and_generation=flags.generation & flags.years,
                            listed=flags.listed_citations.map(len).gt(0), alternate=flags.alternates.map(len).gt(0))
    values = ["occurrences", "generation", "years", "date_and_generation", "listed", "alternate"]

    def tally(cols, data=measures):
        return data.groupby(cols, dropna=False)[values].sum().reset_index().sort_values("occurrences", ascending=False)

    names = con.sql("SELECT id, name, nickname FROM rawis").df().set_index("id")
    books = con.sql("SELECT id AS book_id, name AS book FROM books").df()
    sides = pd.concat([measures.rename(columns={side: "rawi_id", side + "_written": "written"}).assign(end=side)
                       for side in ("student", "teacher")], ignore_index=True)
    sides["form"] = sides.written.map(lambda s: " ".join(name_key(s)), na_action="ignore")
    alternates = flags[["teacher", "student", "student_written", "teacher_written", "alternates"]].explode("alternates")
    homonyms = []
    for r in alternates.dropna(subset=["alternates"]).itertuples(index=False):
        candidate = r.alternates
        written = getattr(r, candidate["end"] + "_written")
        homonyms.append({"end": candidate["end"], "form": " ".join(name_key(written)),
                         "assigned_id": getattr(r, candidate["end"]), "alternate_id": candidate["rawi_id"],
                         "alternate_entry": candidate["entry"], "alternate_name": candidate["name"]})
    hcols = ["end", "form", "assigned_id", "alternate_id", "alternate_entry", "alternate_name"]
    pairs = (pd.DataFrame(homonyms, columns=hcols).groupby(hcols, dropna=False).size().rename("occurrences")
             .reset_index().sort_values("occurrences", ascending=False))
    return {
        "flags_by_position": tally(["student_pos"]),
        "flags_by_book": tally(["book_id"]).merge(books, how="left"),
        "flags_by_written_name": tally(["end", "rawi_id", "form"], sides).join(names, on="rawi_id"),
        "flags_by_pair": tally(["student", "teacher"]).join(names.nickname.rename("student_name"), on="student")
        .join(names.nickname.rename("teacher_name"), on="teacher"),
        "homonym_pairs": pairs.join(names.nickname.rename("assigned_name"), on="assigned_id"),
    }
