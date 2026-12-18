"""reports/text.md: what the text layer found on the corpus (DECISIONS D124-D157).

Read from out/texts.parquet, out/units.parquet, out/sites.parquet, out/coverage.parquet and out/morph.parquet, the
gold set (tests/gold/text_gold.yaml), the bench result (bench/result.json) and the meaning labels (labels/). Every
figure about chains is a count of how much text there is under them; nothing here compares wording with chains
(D145)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import duckdb

from itibar import data, paths
from itibar.text import gold as G
from itibar.text import labels as LB
from itibar.text import morph as M
from itibar.text import units as U

OUT = paths.REPORTS_DIR / "text.md"
BENCH = paths.ROOT / "bench" / "result.json"

KIND_MEANING = {
    "full": "the text in full (or what the compiler gives of it)",
    "partial": "the text cut short by the compiler («فذكر الحديث», «الحديث»)",
    "same_as": "no text: «مثله», the same as a text given just before",
    "similar_to": "no text: «نحوه», like a text given just before",
    "same_except": "«مثله» with stated differences («غير أنه قال …»)",
    "similar_except": "«نحوه» with stated differences",
    "no_text": "a chain or a remark with no text of its own",
}
BASIS_MEANING = {
    "single": "one chain carries the text",
    "designated": "several chains; «واللفظ لفلان» names whose wording it is",
    "meeting": "several chains, no designation: the text is the meeting narrator's (the lowest narrator every "
               "chain passes through)",
    "no_common": "several chains with no narrator in common",
    "no_chain": "no chain tied to the text (texts are still clustered and aligned)",
}
COVERAGE_MEANING = {
    "covered": "the member has a reading at the site (possibly empty: an omission)",
    "asserted": "the member has no text of its own: «مثله»/«نحوه» asserts the reading of the text it points to",
    "fragment": "the site is outside the stretch of the cluster's text this member gives",
    "divergent": "inside the member's stretch, but the wording there is rewritten too much for a word-level reading",
    "cut": "past the place where the compiler cut the text",
    "lacuna": "a gap in the edition's text",
}
TEXT_KINDS = ("full", "partial", "same_except", "similar_except")


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.1%}" if 0 <= v <= 1 else f"{v:,.0f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v).replace("|", "\\|")


def table(head: list[str], rows) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join(fmt(c) for c in r) + " |")
    return "\n".join(out)


def pct(a, b) -> str:
    return f"{a / b:.1%}" if b else ""


class Data:
    def __init__(self, out_dir: Path | None = None, parquet_dir: Path | None = None):
        o = out_dir or paths.OUT_DIR
        p = parquet_dir or paths.PARQUET_DIR
        self.con = duckdb.connect()
        self.con.sql(f"CREATE VIEW t AS SELECT * EXCLUDE (raw, tok_start, tok_end, tok_ana, tok_quran, tok_seg) "
                     f"FROM read_parquet('{o / 'texts.parquet'}')")
        self.con.sql(f"CREATE VIEW u AS SELECT * FROM read_parquet('{o / 'units.parquet'}')")
        # the family level (D157); the cluster level, across families, is `xs`
        self.con.sql(f"CREATE VIEW s AS SELECT * FROM read_parquet('{o / 'sites.parquet'}') WHERE level = 'family'")
        self.con.sql(f"CREATE VIEW xs AS SELECT * FROM read_parquet('{o / 'sites.parquet'}') WHERE level = 'cluster'")
        self.con.sql(f"CREATE VIEW cov AS SELECT * FROM read_parquet('{o / 'coverage.parquet'}')")
        self.con.sql(f"CREATE VIEW books AS SELECT * FROM read_parquet('{p / 'books.parquet'}')")
        data.chain_table(self.con, "sr", p)
        self.con.sql(f"CREATE VIEW rawis AS SELECT * FROM read_parquet('{p / 'rawis.parquet'}')")

    def q(self, sql: str) -> list[tuple]:
        return self.con.sql(sql).fetchall()

    def one(self, sql: str):
        return self.q(sql)[0]


# ---------------------------------------------------------------- sections

def s_versions(d: Data) -> str:
    n, recs, nb = d.one("SELECT count(*), count(DISTINCT hadith_id), count(DISTINCT book_id) FROM t")
    kinds = dict(d.q("SELECT kind, count(*) FROM t GROUP BY 1"))
    pos = dict(d.q("SELECT position, count(*) FROM t GROUP BY 1"))
    ntr = dict(d.q("SELECT no_text_reason, count(*) FROM t WHERE kind = 'no_text' GROUP BY 1"))
    rows = [(k, kinds.get(k, 0), pct(kinds.get(k, 0), n), KIND_MEANING[k]) for k in KIND_MEANING]
    return "\n".join([
        "## 1. Versions",
        "",
        f"A record (one numbered hadith of a book) holds one block per chain-and-text unit: the main text, and any "
        f"later chains the compiler adds with «مثله», «نحوه» or a text of their own. Every block is a version "
        f"(`version_id` = hadith id × 100 + block). **{n:,} versions** from {recs:,} records in {nb:,} books; "
        f"{pos.get('main', 0):,} main blocks and {pos.get('post', 0):,} later blocks.",
        "",
        table(["kind", "versions", "share", "what it is"], rows),
        "",
        f"No text: {ntr.get('chain_only', 0):,} chains that only point elsewhere, {ntr.get('remark_only', 0):,} "
        f"compiler remarks with no text, {ntr.get('empty', 0):,} empty blocks.",
    ])


def s_attribution(d: Data) -> str:
    n = d.one("SELECT count(*) FROM t")[0]
    basis = dict(d.q("SELECT attrib_basis, count(*) FROM t GROUP BY 1"))
    des, des_res = d.one("SELECT count(*), count(designated_rawi) FROM t WHERE designation IS NOT NULL")
    multi = d.one("SELECT count(*) FROM t WHERE attrib_basis IN ('meeting', 'no_common')")[0]
    nochain, no_rows = d.one("SELECT count(*), count(*) FILTER (WHERE hadith_id NOT IN (SELECT DISTINCT hadith_id "
                             "FROM read_parquet('" + str(paths.PARQUET_DIR / "sanads.parquet") + "'))) FROM t "
                             "WHERE attrib_basis = 'no_chain'")
    rows = [(b, basis.get(b, 0), pct(basis.get(b, 0), n), BASIS_MEANING[b]) for b in BASIS_MEANING]
    return "\n".join([
        "## 2. Whose text it is",
        "",
        "When one record joins several chains (ح, «وحدثنا …»), the text belongs to one of them or to the narrator "
        "where they meet. The rule (D132): a designation «واللفظ لفلان» picks the chain of the narrator it names; "
        "with none, the text is attributed to the meeting narrator, the lowest narrator that every chain passes "
        "through (the one nearest the compiler).",
        "",
        table(["basis", "versions", "share", "what it means"], rows),
        "",
        f"Designations: {des:,} found, {des_res:,} ({pct(des_res, des)}) resolved to a narrator of the record's "
        f"chains. A name is matched on its first words, and «عبد», «أبو», «ابن» must be followed by the next word "
        f"of the name, so «واللفظ لعبد» is ʿAbd b. Ḥumayd, never «عبد الله».",
        "",
        f"No chain: {no_rows:,} of the {nochain:,} come from records with no chain rows in the source at all (the "
        f"source parses chains mainly for records in its meaning groups); the other {nochain - no_rows:,} have "
        f"chains the layer could not tie to the text's narrator mentions.",
        "",
        f"For the {multi:,} multi-chain versions without a designation, `alt_chains` keeps the alternative rule, "
        f"\"the last chain written owns the text\" (al-Bukhārī's habit), for 3b's sensitivity test; the bench "
        f"(section 10b) shows what each rule recovers.",
    ])


def s_references(d: Data) -> str:
    how = dict(d.q("SELECT coalesce(ref_how, 'unresolved'), count(*) FROM t WHERE kind IN ('same_as', "
                   "'similar_to', 'same_except', 'similar_except') OR (kind IN ('partial', 'no_text') AND "
                   "ref_family IS NOT NULL) GROUP BY 1"))
    tot = sum(how.values())
    same_grp = d.one("SELECT count(*) FILTER (WHERE ref_same_group), count(ref_same_group) FROM t "
                     "WHERE ref_resolved")
    fam = dict(d.q("SELECT ref_family, count(*) FROM t WHERE ref_family IS NOT NULL GROUP BY 1"))
    links, ident = d.one("SELECT count(copy_of), count(*) FILTER (WHERE copy_identical) FROM t")
    pairs = d.q("""SELECT b1.name, b2.name, count(*) n, count(*) FILTER (WHERE copy_identical) i
                   FROM t JOIN books b1 ON b1.id = t.book_id JOIN books b2 ON b2.id = t.copy_book
                   WHERE copy_of IS NOT NULL GROUP BY 1, 2 ORDER BY n DESC LIMIT 10""")
    rows = [(h, how.get(h, 0), pct(how.get(h, 0), tot)) for h in ("in_record", "named", "previous", "unresolved")]
    return "\n".join([
        "## 3. References and book copies",
        "",
        "A version without its own text points to one that has it. Families found: "
        + ", ".join(f"{k} {v:,}" for k, v in sorted(fam.items(), key=lambda x: -x[1])) + ". "
        "The target is resolved in this order (D127): a text in the same record; a recent text of the same book "
        "whose chain has the narrator the reference names («مثل حديث مالك»); the most recent text of the same "
        "book (up to 25 records back).",
        "",
        table(["resolved by", "versions", "share"], rows),
        "",
        f"{same_grp[0]:,} of {same_grp[1]:,} resolved references ({pct(*same_grp)}) point into the same meaning "
        f"group.",
        "",
        f"**Book copies** (D133): a later compiler whose chain runs through an earlier compiler's book gives the "
        f"earlier book's text. {links:,} versions are linked to the version they copy, {ident:,} of them word for "
        f"word in the comparison layer. The largest pairs:",
        "",
        table(["book", "copies from", "versions", "identical"], pairs),
    ])


def s_segments(d: Data) -> str:
    notes = Counter()
    for (js,) in d.q("SELECT notes FROM t WHERE notes IS NOT NULL"):
        for x in json.loads(js):
            notes[x.get("type")] += 1
    cut_end, cut_inner, doubt, lac = d.one(
        "SELECT count(*) FILTER (WHERE cut_end), count(*) FILTER (WHERE cut_inner > 0), "
        "count(*) FILTER (WHERE n_doubt > 0), count(*) FILTER (WHERE lacuna) FROM t")
    return "\n".join([
        "## 4. Inside the text",
        "",
        "Every token of a version is labelled (D126): the frame (the companion's own words), the quoted words of "
        "the Prophet, insertions by a narrator («قال سفيان: …»), doubts («أو قال …»), formulas, apparatus and "
        "remarks. The comparison layer keeps frame, quoted, insertion and doubt tokens.",
        "",
        f"Stated differences (D128) parsed from «غير أنه قال», «زاد», «لم يذكر» and their kin: "
        + ", ".join(f"{k} {v:,}" for k, v in notes.most_common()) + ".",
        "",
        f"Compiler cuts: {cut_end:,} versions cut at the end, {cut_inner:,} with a cut inside. {doubt:,} versions "
        f"carry a narrator's doubt; {lac:,} have a gap in the edition.",
    ])


def s_collections(d: Data) -> str:
    rows = d.q(f"""
        WITH a AS (SELECT version_id FROM cov WHERE n_aligned > 0),
             x AS (SELECT version_id FROM u WHERE how = 'text')
        SELECT b.tasnif_no, b.tasnif, count(DISTINCT t.book_id), count(DISTINCT t.hadith_id), count(*),
               count(*) FILTER (WHERE t.kind IN {TEXT_KINDS} AND len(t.tok_cmp) > 0),
               count(*) FILTER (WHERE t.version_id IN (SELECT version_id FROM x)),
               count(*) FILTER (WHERE t.version_id IN (SELECT version_id FROM a))
        FROM t JOIN books b ON b.id = t.book_id GROUP BY 1, 2 ORDER BY 1""")
    tot = [sum(r[i] for r in rows) for i in range(2, 8)]
    body = [(nm, nb, nr, nv, pct(tx, nv), pct(cl, nv), pct(al, nv)) for _, nm, nb, nr, nv, tx, cl, al in rows]
    body.append(("**all**", tot[0], tot[1], tot[2], pct(tot[3], tot[2]), pct(tot[4], tot[2]), pct(tot[5], tot[2])))
    big = d.q(f"""
        SELECT b.name, count(*) n,
               count(*) FILTER (WHERE t.kind IN {TEXT_KINDS} AND len(t.tok_cmp) > 0),
               count(*) FILTER (WHERE t.version_id IN (SELECT version_id FROM u WHERE how = 'text')),
               count(*) FILTER (WHERE t.version_id IN (SELECT version_id FROM cov WHERE n_aligned > 0)),
               count(*) FILTER (WHERE t.attrib_basis = 'no_chain')
        FROM t JOIN books b ON b.id = t.book_id GROUP BY 1 ORDER BY n DESC LIMIT 15""")
    return "\n".join([
        "## 5. Coverage by collection",
        "",
        "By the source's own classification of books (`tasnif`). *With text*: a version with words of its own. "
        "*In a cluster*: placed in a text cluster by its words (section 7). *Aligned*: in a cluster of two or more "
        "text members and given readings at its sites (section 8).",
        "",
        table(["collection", "books", "records", "versions", "with text", "in a cluster", "aligned"], body),
        "",
        "The fifteen largest books:",
        "",
        table(["book", "versions", "with text", "in a cluster", "aligned", "no chain in the source"],
              [(nm, n, pct(a, n), pct(b, n), pct(c, n), pct(e, n)) for nm, n, a, b, c, e in big]),
    ])


def s_morph() -> str:
    c = M.coverage()
    return "\n".join([
        "## 6. Roots and lemmas",
        "",
        f"Every word type of the comparison layer was analysed with {c.get('analyzer', 'CAMeL Tools')} (D131). "
        f"{c.get('types_covered', 0):,} of {c.get('types', 0):,} types ({c.get('type_coverage', 0):.1%}) get at "
        f"least one analysis; weighted by use that is {c.get('tokens_covered', 0):,} of {c.get('tokens', 0):,} "
        f"tokens ({c.get('token_coverage', 0):.1%}). The words left out are mostly names and rare forms. Roots "
        f"decide the `same_root` class and help the aligner pair words; they never decide a cluster.",
    ])


PUBLISHED = 43_243        # sayings in itibar-sayings-v1: the build of 6 December 2026, kept (docs/METHODS.md)


def s_build(d: Data) -> str:
    n = d.one("SELECT count(DISTINCT cluster_id) FROM u")[0]
    if n == PUBLISHED:
        return (f"**Which build.** The counts here describe the published saying layer, the build of 6 December 2026, "
                f"with {n:,} sayings. See [which build is published](../docs/METHODS.md#rebuilding-the-saying-layer).")
    return (f"**Which build.** The counts here describe the grouping that `make text` gives since D158, with {n:,} "
            f"sayings. The published dataset, `itibar-sayings-v1`, has the build of 6 December 2026, with "
            f"{PUBLISHED:,}, so some counts differ from the site's. See [which build is "
            f"published](../docs/METHODS.md#rebuilding-the-saying-layer).")


def s_units(d: Data) -> str:
    n, grouped, in_u, by_text, by_ref = d.one(
        "SELECT (SELECT count(*) FROM t), (SELECT count(*) FROM t WHERE group_id IS NOT NULL), "
        "count(DISTINCT version_id), count(DISTINCT version_id) FILTER (WHERE how = 'text'), "
        "count(DISTINCT version_id) FILTER (WHERE how = 'ref') FROM u")
    ncl, nrep, nsing = d.one("SELECT count(DISTINCT cluster_id), count(DISTINCT report_id), "
                             "count(DISTINCT cluster_id) FILTER (WHERE cluster_text_size = 1) FROM u")
    sizes = d.q("""SELECT CASE WHEN n = 1 THEN '1' WHEN n < 5 THEN '2-4' WHEN n < 20 THEN '5-19'
                   WHEN n < 100 THEN '20-99' WHEN n < 500 THEN '100-499' ELSE '500+' END b, count(*), sum(n)
                   FROM (SELECT cluster_id, count(DISTINCT version_id) n FROM u GROUP BY 1)
                   GROUP BY 1 ORDER BY min(n)""")
    multi = d.one("SELECT count(DISTINCT version_id) FROM u WHERE n_companions > 1")[0]
    cal = U.calibrate()
    lines = [
        "## 7. Text clusters and reports",
        "",
        "Inside each meaning group of the source, versions are clustered by their words alone (D134): no chain, "
        "no book, no narrator. A *report* is a cluster under one companion (D136): the same saying as one "
        "companion's report. A version without text joins the cluster of the text its reference points to "
        "(`how = ref`).",
        "",
        f"Of {n:,} versions, {grouped:,} are in a meaning group; {in_u:,} are in a cluster, {by_text:,} by their "
        f"own words and {by_ref:,} through their reference. {ncl:,} clusters ({nsing:,} with one text member) "
        f"make {nrep:,} reports; {multi:,} versions have chains reaching more than one companion and sit in "
        f"each of those reports with weight 1/k.",
        "",
        table(["cluster size (versions)", "clusters", "versions"], sizes),
        "",
    ]
    if cal.get("evaluated"):
        lines += [
            f"**Calibration** (D135). {cal['pairs']:,} candidate pairs of versions, stratified by how alike their "
            f"words are, were labelled \"same saying\" or not by Sonnet subagents ({cal['same']:,} same, "
            f"{cal['different']:,} different, {cal['unsure']:,} unsure), {cal['checked']:,} of them checked by the "
            f"session ({cal['changed_by_check']:,} changed). At θ = {cal['theta']}, weighted by each stratum's share "
            f"of all candidate pairs: precision **{cal['precision']:.1%}** "
            f"(95% {cal['precision_ci'][0]:.1%}–{cal['precision_ci'][1]:.1%}), recall **{cal['recall']:.1%}** "
            f"({cal['recall_ci'][0]:.1%}–{cal['recall_ci'][1]:.1%}), on {cal['evaluated']:,} pairs.",
        ]
        if cal.get("sweep"):
            lines += ["", "The threshold sweep it was chosen from:", "",
                      table(["θ", "precision", "recall", "F0.5", "clusters"],
                            [(str(r.get("theta")), r.get("precision"), r.get("recall"), r.get("f05"), r.get("clusters"))
                             for r in cal["sweep"]])]
    return "\n".join(lines)


def s_sites(d: Data) -> str:
    nsite, nrow, ncl = d.one("SELECT count(DISTINCT site_id), count(*), count(DISTINCT cluster_id) FROM s")
    cov = dict(d.q("SELECT coverage, count(*) FROM s GROUP BY 1"))
    cls = d.q("SELECT cls, count(*), count(DISTINCT site_id) FROM s WHERE coverage = 'covered' AND cls IS NOT NULL "
              "GROUP BY 1 ORDER BY 2 DESC")
    nv = d.one("SELECT count(*), count(*) FILTER (WHERE n_aligned > 0) FROM cov")
    fams = d.q("""
        WITH c AS (SELECT cluster_id, max(families) nf, count(*) n FROM cov GROUP BY 1)
        SELECT CASE WHEN n < 10 THEN '2-9' WHEN n < 50 THEN '10-49' WHEN n < 200 THEN '50-199' ELSE '200+' END b,
               count(*), sum(n), count(*) FILTER (WHERE nf = 1), CAST(round(median(nf)) AS INTEGER), max(nf)
        FROM c GROUP BY 1 ORDER BY min(n)""")
    alone, alone_x = d.one("SELECT count(*), count(*) FILTER (WHERE x_aligned > 0) FROM cov WHERE family_size = 1")
    part = d.q("""
        WITH c AS (SELECT cv.*, n_aligned / greatest(n_tok, 1) AS share,
                          count(*) OVER (PARTITION BY cluster_id) AS csize FROM cov cv WHERE n_tok > 0)
        SELECT CASE WHEN csize < 10 THEN '2-9' WHEN csize < 50 THEN '10-49' WHEN csize < 200 THEN '50-199'
               ELSE '200+' END b, count(DISTINCT cluster_id), count(*),
               count(*) FILTER (WHERE family_size > 1), count(*) FILTER (WHERE family_size > 1 AND share < 0.5),
               median(share) FILTER (WHERE family_size > 1), count(*) FILTER (WHERE family_size = 1),
               count(*) FILTER (WHERE family_size = 1 OR share < 0.5), count(*) FILTER (WHERE divergent > 0)
        FROM c GROUP BY 1 ORDER BY min(csize)""")
    in_fam = sum(r[3] for r in part)
    low_fam = sum(r[4] for r in part)
    tot_n = sum(r[2] for r in part)
    low_all = sum(r[7] for r in part)
    xs = d.one("SELECT count(DISTINCT site_id), count(*), count(DISTINCT cluster_id) FROM xs")
    xcl = d.one("SELECT count(DISTINCT cluster_id), count(*) FILTER (WHERE x_aligned > 0 AND family > 0), "
                "count(*) FILTER (WHERE family > 0) FROM cov WHERE families > 1")
    xcls = d.q("SELECT cls, count(*), count(DISTINCT site_id) FROM xs WHERE coverage = 'covered' AND cls IS NOT NULL "
               "AND cls <> 'same' GROUP BY 1 ORDER BY 2 DESC LIMIT 6")
    return "\n".join([
        "## 8. Sites, readings and classes",
        "",
        "Each cluster of two or more text members is split into text families from words alone, and each family is "
        "aligned on its own (D137, D157): the member that holds most of the others' words is the base, a consensus "
        "is built on it, and every member is aligned to the consensus. A *site* is a stretch of the consensus where "
        "at least one member differs; every member of the family gets one row per site: its coverage and, if "
        "covered, its reading. Identical readings share a `reading_id` (0 is the most common). The class of each "
        "reading against reading 0 is deterministic (D139). The tables in this section, and sections 10 and 11, are "
        "the family level; the comparison across families is at the end of the section.",
        "",
        "**Families.** Two members are one family when the words they share carry at least half the idf weight of "
        "the larger one's; a smaller family whose words lie inside a larger family's longer texts joins it; a member "
        "its family's alignment holds on under half its words (the same things in another order, a long added "
        "passage) is taken out and grouped again. Nothing but the words is used: no chain, book or narrator.",
        "",
        table(["cluster size", "clusters", "members", "with one family", "median families", "most families"],
              [(b, c, n, one, med, mx) for b, c, n, one, med, mx in fams]),
        "",
        f"{nsite:,} sites in {ncl:,} clusters, {nrow:,} rows.",
        "",
        table(["coverage", "rows", "share", "what it means"],
              [(k, cov.get(k, 0), pct(cov.get(k, 0), nrow), COVERAGE_MEANING[k]) for k in COVERAGE_MEANING]),
        "",
        "Classes of covered readings (`same` is reading 0's own class or a reading identical in the comparison "
        "layer):",
        "",
        table(["class", "rows", "sites"], cls),
        "",
        f"**Partial alignment.** {nv[1]:,} of {nv[0]:,} text members got readings. Of the {in_fam:,} members in a "
        f"family of two or more, {low_fam:,} ({pct(low_fam, in_fam)}) align under half their words to their family's "
        f"consensus (3a's first alignment, one base per cluster, left 30.3% of all members so). {alone:,} members "
        f"are a family of their own: no other member of their cluster shares enough of their words, so they have no "
        f"family-level sites and meet the others only across families ({alone_x:,} of them share at least one passage "
        f"with their cluster's anchor family there). Counting them as unaligned, "
        f"{low_all:,} of {tot_n:,} ({pct(low_all, tot_n)}).",
        "",
        table(["cluster size", "clusters", "members", "in a family of 2+", "under half aligned",
               "median share aligned", "a family of their own", "either", "with a divergent stretch"],
              [(b, c, n, f, f"{lo:,} ({pct(lo, f)})", med, al, f"{ei:,} ({pct(ei, n)})", dv)
               for b, c, n, f, lo, med, al, ei, dv in part]),
        "",
        f"**Across families** (level `cluster`). In the {xcl[0]:,} clusters with two or more families, the largest "
        f"family's consensus is the anchor; every other family's consensus is compared with it passage by passage "
        f"(repeated local alignments anchored on shared content words, so the same things listed in another order "
        f"are still met), and its members are carried onto the anchor through their own family's alignment. "
        f"{xcl[1]:,} of the {xcl[2]:,} members outside the anchor family share at least one passage with it. "
        f"{xs[0]:,} sites where families read differently, in {xs[2]:,} clusters, {xs[1]:,} rows (a carried member "
        f"has rows only inside the passages its family shares). This is where 3b compares different companions' "
        f"versions of one saying; the gold set's «تربتها» is one such site (section 10a).",
        "",
        table(["class across families", "rows", "sites"], xcls),
    ])


def s_branches(d: Data) -> str:
    rows = d.q(f"""
        WITH v AS (
            SELECT t.version_id, unnest(t.chains) AS sid, unnest(t.companions) AS comp, t.attrib_chains
            FROM t WHERE t.kind = 'full' AND len(t.tok_cmp) > 0),
        own AS (SELECT version_id, sid, comp FROM v WHERE list_contains(attrib_chains, sid)),
        rep AS (SELECT own.sid, u.report_id FROM own JOIN u ON u.version_id = own.version_id
                AND u.companion = own.comp AND u.how = 'text'),
        lnk AS (SELECT rep.report_id, a.rawi_id, b.rawi_id AS student FROM rep
                JOIN sr a ON a.sanad_id = rep.sid AND a.pos >= 1
                JOIN sr b ON b.sanad_id = rep.sid AND b.pos = a.pos - 1
                WHERE a.rawi_id IS NOT NULL AND b.rawi_id IS NOT NULL),
        nb AS (SELECT report_id, rawi_id, count(DISTINCT student) n FROM lnk GROUP BY 1, 2)
        SELECT coalesce(r.tabaka, 0), count(DISTINCT nb.rawi_id),
               count(DISTINCT nb.rawi_id) FILTER (WHERE n >= 2), count(*) FILTER (WHERE n >= 2),
               count(DISTINCT report_id) FILTER (WHERE n >= 2), count(*) FILTER (WHERE n >= 3)
        FROM nb JOIN rawis r ON r.id = nb.rawi_id GROUP BY 1 ORDER BY 1""")
    reps = d.one(f"""
        WITH v AS (SELECT t.version_id, unnest(t.chains) AS sid, unnest(t.companions) AS comp, t.attrib_chains
                   FROM t WHERE t.kind = 'full' AND len(t.tok_cmp) > 0)
        SELECT count(DISTINCT u.report_id) FROM v JOIN u ON u.version_id = v.version_id AND u.companion = v.comp
        WHERE list_contains(v.attrib_chains, v.sid) AND u.how = 'text'""")[0]
    body = [("not given" if tb == 0 else tb, nr, n2, p2, r2, p3) for tb, nr, n2, p2, r2, p3 in rows if tb < 20]
    tail = [r for r in rows if r[0] >= 20]
    if tail:
        body.append(("20 and above", sum(r[1] for r in tail), sum(r[2] for r in tail), sum(r[3] for r in tail),
                     sum(r[4] for r in tail), sum(r[5] for r in tail)))
    return "\n".join([
        "## 9. Material for 3b: texts on separate branches",
        "",
        "3b compares the wording that reaches a narrator's different students. This counts how much of that "
        "there is, and compares nothing: for each report and each narrator in a chain that owns a full text, "
        "the number of distinct students (the next narrator toward the compiler) through whom a full text of that "
        f"report arrives. {reps:,} reports have at least one full text tied to its chain.",
        "",
        table(["ṭabaqa", "narrators", "with 2+ branches in a report", "(report, narrator) with 2+",
               "reports", "(report, narrator) with 3+"], body),
        "",
        "ṭabaqa is the source's generation number (1 the companions); \"not given\" is the source's 0.",
    ])


def s_gold() -> str:
    res = G.run(fixture=False)
    sm = G.summary(res)
    rows = []
    for r in res:
        ok = sum(1 for c in r["checks"] if c[1])
        kn = sum(1 for c in r["checks"] if not c[1] and c[3])
        why = " ".join(r["why"].split())
        if len(why) > 150:
            why = why[:150].rsplit(" ", 1)[0] + " …"
        rows.append((r["id"], r["group"], len(r["checks"]), ok, kn, why))
    known = [(r["id"], c[0], c[3]) for r in res for c in r["checks"] if not c[1] and c[3]]
    bad = [(r["id"], c[0], c[2][:120]) for r in res for c in r["checks"] if not c[1] and not c[3]]
    lines = [
        "## 10a. The gold set",
        "",
        f"{sm['entries']} entries collated by hand from the Arabic (D146), in `tests/gold/text_gold.yaml`: what the "
        f"layer must reproduce for each (kinds, attribution, references, copies, segments, stated differences, "
        f"clusters, reports, and readings at named sites). **{sm['passed']} of {sm['checks']} checks pass**; "
        f"{sm['known_failures']} fail as known limits and {sm['unexpected_failures']} fail unexpectedly. "
        f"`tests/test_text_gold.py` asserts every check but the known ones, and that each known one still fails.",
        "",
        table(["entry", "group", "checks", "pass", "known", "what it tests"], rows),
    ]
    if known:
        lines += ["", "Known failures:", "", table(["entry", "check", "why"], known)]
    if bad:
        lines += ["", "**Unexpected failures:**", "", table(["entry", "check", "got"], bad)]
    return "\n".join(lines)


def s_bench(d: "Data | None" = None) -> str:
    if not BENCH.exists():
        return "## 10b. The test bench\n\nNot run (`make bench`)."
    r = json.loads(BENCH.read_text(encoding="utf-8"))
    kinds = [(k, v["n"], v["correct"]) for k, v in sorted(r.get("kinds", {}).items())]
    att = [(k, v["n"], v["correct"]) for k, v in sorted(r.get("attribution", {}).items())]
    sh = [(k, v["n"], v["recovered"], v["clean"], v["untestable"]) for k, v in sorted(r.get("shared_readings", {}).items())]
    alt = r.get("alternative_last_chain", {})
    cl = r.get("clusters", {})
    fa = r.get("families", {})
    ax = r.get("across_families", {})
    trs = r.get("traditions", {})
    forg = r.get("forgeries", {})
    big = r.get("big_reports_versions", [])
    sz = r.get("shared_readings_by_size", {})
    lines = [
        "## 10b. The test bench",
        "",
        "Synthetic traditions with known answers, written in the source's own parquet schema (`bench/parquet`) so "
        "the text layer runs on them unchanged (D150-D156). Real chain trees and seed texts from the corpus; "
        "changes drift down every edge at the rates measured on the corpus; compilers cut, join chains, designate "
        "or not, refer back with «مثله»/«نحوه», and editions add noise. The truth is shipped in `bench/truth`; "
        "`make bench` regenerates everything from `bench/params.json` and scores it (`bench/result.json`).",
        "",
        f"**What it holds** (D156). {sum(trs.values()):,} traditions: {trs.get('plain', 0)} plain ones (reports with "
        f"8-60 chains in 4+ books), {trs.get('big', 0)} big reports ({', '.join(map(str, big))} versions), "
        f"{trs.get('sibling', 0)} siblings (another real chain tree and companion carrying a plain tradition's "
        f"saying, drifted at the root by 4 to 48 edges' worth of change) and {trs.get('composite', 0)} composites "
        f"(a real text of their own with a plain tradition's saying inside it). Plain traditions come in meaning "
        f"groups of one to four sayings, the sayings of a group taken from one real meaning group's different "
        f"clusters, so their words are related; a sibling or a composite sits in its partner's group. Besides the "
        f"word-level changes (at the rates measured inside the corpus's families), passages are swapped or "
        f"reworded on some edges, and now and then a narrator retells the whole text in his own words (narration "
        f"by meaning: the variation between families, at a rate that brings the bench's share of members that "
        f"are a family of their own close to the corpus's). Planted forgeries, "
        + ", ".join(f"{k} {v}" for k, v in sorted(forg.items()))
        + ": enough for 3b to give each type's detection rate with a 95% interval of at most ±9 points "
        "(3a only carries them through; invented strands are undetectable by design).",
        "",
        table(["kind", "versions", "recovered"], kinds),
        "",
        table(["attribution", "versions", "correct"], att),
        "",
    ]
    if alt:
        tf, tl = alt.get("truth_first", {}), alt.get("truth_last", {})
        lines += [f"Records whose undesignated text is in truth the *last* chain's: the last-chain rule gets "
                  f"{tl.get('correct', 0):.0%} of {tl.get('n', 0)}; where it is the *first* chain's, "
                  f"{tf.get('correct', 0):.0%} of {tf.get('n', 0)}. The meeting rule is right on both by "
                  f"construction, since the meeting narrator is above every chain.", ""]
    lines += [
        f"References resolved correctly: {r.get('references', {}).get('resolved_correctly', 0):.1%} of "
        f"{r.get('references', {}).get('n', 0):,}. Editorial noise: {r.get('noise', {}).get('identical_pairs', 0):,} "
        f"pairs whose texts differ only by noise, {r.get('noise', {}).get('sites_where_they_differ', 0)} sites "
        f"where they differ.",
        "",
        f"**Grouping**, against the sayings: two versions belong together when they carry one saying (a sibling "
        f"carries its partner's). Over the {cl.get('text_members', 0):,} versions grouped by their words, "
        f"{cl.get('pairs_same_saying', 0):,} pairs carry one saying and {cl.get('pairs_together', 0):,} pairs share "
        f"a cluster: pair precision **{cl.get('pairs_precision', 0):.1%}**, recall **{cl.get('pairs_recall', 0):.1%}** "
        f"(the corpus's own calibration, section 7: 97.7% and 85.6%; retold versions are what leave a cluster). "
        f"Of the pairs across a sibling and its partner, {cl.get('sibling_pairs_together', 0):.1%} share a cluster "
        f"(the most drifted siblings leave it). A composite and the saying it contains are their own row, neither "
        f"right nor wrong together: {cl.get('composite_pairs_together', 0):.1%} of those pairs share a cluster. "
        f"{cl.get('not_grouped_by_text', 0):,} versions with words of their own are in no cluster by their words "
        f"(texts too short or too cut to group); they count against nothing above and are listed here instead.",
        "",
        f"**Families**, against the traditions (one chain tree and companion each): {fa.get('families', 0):,} "
        f"families over {fa.get('members', 0):,} members; {fa.get('purity', 0):.1%} of members are in a family "
        f"whose most common tradition is theirs, and {fa.get('tradition_in_its_largest_family', 0):.1%} of a "
        f"tradition's members in a cluster sit in its largest family there. A sibling or a composite in its "
        f"partner's cluster (one row per pair):",
        "",
        table(["", "one family", "met across families", "not met", "neither family the anchor",
               "different clusters"],
              [(k, *(ax.get(k, {}).get(c, 0) for c in ("one family", "met across families", "not met",
                                                         "neither family the anchor", "different clusters")))
               for k in ("sibling", "composite")]),
        "",
        f"Where a composite meets its partner across families, the median share of the partner's saying carried "
        f"onto the anchor is {ax.get('composite_saying_carried_median') or 0:.0%}.",
        "",
    ]
    pa_ = r.get("partial_alignment", {})
    if pa_:
        corp = {}
        if d is not None:
            corp = dict((b_, (e, dv)) for b_, e, dv in d.q("""
                WITH c AS (SELECT cv.*, count(*) OVER (PARTITION BY cluster_id) AS csize FROM cov cv WHERE n_tok > 0)
                SELECT CASE WHEN csize < 10 THEN '2-9' WHEN csize < 50 THEN '10-49' WHEN csize < 200 THEN '50-199'
                       ELSE '200+' END, avg((family_size = 1 OR n_aligned / greatest(n_tok, 1) < 0.5)::INT),
                       avg((divergent > 0)::INT)
                FROM c GROUP BY 1"""))
        lines += [
            "How hard the bench is against the corpus: the share of members a family of their own or aligned on "
            "under half their words (section 8), by cluster size.",
            "",
            table(["cluster size", "bench members", "bench: own family or under half", "corpus: own family or under half"],
                  [(b_, pa_[b_].get("members", 0), pa_[b_].get("either_share", 0), corp.get(b_, (None, None))[0])
                   for b_ in ("2-9", "10-49", "50-199", "200+") if b_ in pa_]),
            "",
        ]
    lines += [
        "Planted readings: a reading planted on one edge must be shared by exactly the versions below that edge. "
        "*Recovered*: those versions hold one reading at the site; *clean*: no version outside them holds it; "
        "*untestable*: the planted change was overwritten below or fell in a stretch no two versions share.",
        "",
        table(["class", "planted", "recovered", "clean", "untestable"], sh),
        "",
        f"All planted readings recovered: {r.get('shared_readings_all', 0):.1%} "
        f"(big reports {sz.get('big reports', {}).get('correct', 0):.1%} of {sz.get('big reports', {}).get('n', 0):,}, "
        f"the others {sz.get('the others', {}).get('correct', 0):.1%} of {sz.get('the others', {}).get('n', 0):,}). "
        f"The class given to a planted change agrees with the planted class {r.get('class_agreement', 0):.1%} of "
        f"the time. These are the changes a family can show: two carriers and a version without the change in one "
        f"family. {r.get('shared_readings_between_families', {}).get('n', 0):,} changes instead set whole families "
        f"apart (a retelling below the change took its carriers, or the others, into another family); on the "
        f"cluster level's sites {r.get('shared_readings_between_families', {}).get('recovered', 0):.1%} of them are "
        f"recovered: a family is compared with the anchor family only, its members only inside the passages it "
        f"shares with it, and by each family's most common reading (D157).",
    ]
    return "\n".join(lines)


def s_labels() -> str:
    try:
        r = LB.report()
    except FileNotFoundError:
        return "## 11. Meaning labels\n\nNo labels yet."
    cls = [(c, v["labelled"], v["same"], v["changed"], v["unsure"], v["p_changed"],
            f"{max(0.0, v['ci95'][0]):.0%}–{v['ci95'][1]:.0%}" if v.get("ci95") else "", v["p_changed_population"])
           for c, v in r["classes"].items() if v["labelled"]]
    agr = [(k, v["items"], v["agree"], "" if v["kappa"] is None else f"{v['kappa']:.2f}")
           for k, v in {**r["agreement"], **r["family_agreement"]}.items()]
    fam = {}
    for p, n in r["producers"].items():
        fam[LB.role(p)] = fam.get(LB.role(p), 0) + n
    rule = r["rule"]
    lines = [
        "## 11. Meaning labels",
        "",
        "Does a reading say something different from reading 0, in context? `changed`, `same` or `unsure` (D141). "
        f"The sample is {r['items']:,} items stratified by class, size and place (D142); {r['labelled']:,} are "
        f"labelled ({', '.join(f'{k} {v:,}' for k, v in sorted(r['final'].items()))}). Labels per pass: "
        + ", ".join(f"{'Sonnet subagents' if k == 'A' else 'the session' if k == 'check' else k} {v:,}"
                    for k, v in sorted(fam.items())) + ". Sonnet subagents labelled every batch "
        "blind to the class; the session checked a sample of each batch, and a check overrides the subagent's "
        "label (D143). The contract is open to another family: `docs/prompts/labels-codex.md` (D144).",
        "",
    ]
    if agr:
        lines += [table(["passes compared", "items", "agree", "κ"], agr), ""]
    lines += [
        "How well each class predicts `changed` (sample, with a Wilson 95% interval, and weighted to the "
        "population of all readings):",
        "",
        table(["class", "labelled", "same", "changed", "unsure", "P(changed)", "95%", "population P(changed)"], cls),
        "",
        f"A two-way rule, \"{', '.join(rule['keeps_sense'])} keep the sense; the rest change it\": precision "
        f"{fmt(rule['precision_changed'])}, recall {fmt(rule['recall_changed'])}, accuracy {fmt(rule['accuracy'])} "
        f"for `changed`, population-weighted. The classes rank well (a title or a word order almost never changes "
        f"the sense; a substitution, addition or omission does about two times in five), but no class is a change "
        f"of sense by itself: 3b should weigh classes by these rates rather than treat any as a change.",
    ]
    return "\n".join(lines)


def s_limits() -> str:
    return "\n".join([
        "## 12. Known limits",
        "",
        "- **Across families, only against the anchor.** Every family is compared with the largest family's "
        "consensus; a passage two smaller families share and the anchor lacks is no cluster-level site (D157). A "
        "member that is a family of its own has no family-level sites at all (section 8).",
        "- **A convention the parser does not read** (D148): «فذكر حديث الخط» names a text in another record by its "
        "subject; it stays an unresolved reference.",
        "- **Labels by a subagent can slip.** One batch of 150 had a stretch where each label sat on the next "
        "item's key; the session's check caught it and the batch was labelled again with the marked words echoed "
        "beside each label (D143).",
        "- **The site does not change in 3a.** Nothing here is shown to readers yet; 3b decides what is.",
    ])


def build(out: Path = OUT) -> str:
    d = Data()
    parts = [
        "# The text layer",
        "",
        "*Generated by `make text` (`itibar.text.report`) from `out/texts.parquet`, `out/units.parquet`, "
        "`out/sites.parquet` and `out/coverage.parquet`; the gold set, the bench and the labels as named in each "
        "section. DECISIONS D124–D157.*",
        "",
        "What 3a builds: every text of the corpus as a version tied to the chain that carries it, with what each "
        "token is; clusters of versions that are one saying, found from their words alone; and, inside each "
        "cluster, the sites where versions differ and how. Nothing on real data compares wording with chains: "
        "every chain figure below is a count (D145). 3b runs those comparisons.",
        "",
        s_build(d), "", s_versions(d), "", s_attribution(d), "", s_references(d), "", s_segments(d), "", s_collections(d), "",
        s_morph(), "", s_units(d), "", s_sites(d), "", s_branches(d), "", s_gold(), "", s_bench(d), "",
        s_labels(), "", s_limits(), "",
    ]
    text = "\n".join(parts)
    out.write_text(text, encoding="utf-8")
    print(f"-> {out}")
    return text


if __name__ == "__main__":
    build()
