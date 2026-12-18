"""`make narrators`: the narrator-level census (out/narrators.parquet), the teacher-student pairs
(out/narrator_links.parquet) and the common-link report (reports/common_links.md, figures/fig4_cl_death_years.*).

Per narrator, over every meaning group's bundle: groups on path; groups where he
is a cut vertex at `all` and at `thiqa_up`; groups where he is a common link, by our
rule and by Juynboll's (D266); groups where he lies on a route that bypasses the group's common links; and, for
a mudallis, the share of his incoming links (as the student) that are mu'an'an.
A group where he appears only as a book transmitter (bundle.book_transmitters) is
not counted for him, except in `groups_book_transmitter_role`; compiler roles are
per edge (structure.compiler_terminal), so a compiler's narrator-role branches count
for partial common links and common links.
Collection classes for the distributions: groups with a chain in al-Bukhari or
Muslim (in_sahihayn), with a chain in a tasnif_no = 1 book (in_sahih_class), all.
"""

from __future__ import annotations

import duckdb
import pandas as pd

from itibar import config, data, paths

RULES = {"common_links_juynboll": "Common link", "common_links": "First split"}      # the site's names (D271)
SANITY = {"al-Zuhri": 7272, "Qatada": 6458, "al-A'mash": 3629, "Shu'ba": 3795, "Malik": 6659}


def build(con=None) -> pd.DataFrame:
    con = con or data.views()
    nodes = (paths.bundles_dir() / "nodes").as_posix()
    edges = (paths.bundles_dir() / "edges").as_posix()
    rec = paths.records_path().as_posix()
    d = duckdb.connect()
    d.execute(f"CREATE VIEW n AS SELECT * FROM read_parquet('{nodes}/**/*.parquet', hive_partitioning = true)")
    d.execute(f"CREATE VIEW e AS SELECT * FROM read_parquet('{edges}/**/*.parquet', hive_partitioning = true)")
    d.execute(f"CREATE VIEW r AS SELECT * FROM read_parquet('{rec}')")
    rawis = con.sql("SELECT id, name, nickname, death_year, birth_year, tabaka, rank_no, has_tadlis, is_stub FROM rawis").df()
    d.register("rawis", rawis)
    q = """
    WITH n0 AS (SELECT group_id, node, rawi_id, on_path, cut_vertex, common_link, common_link_juynboll, in_bypass, pcl_k2, compiler_role,
                       coalesce(book_transmitter_role, false) AS bt, coalesce(narrator_role, true) AS nr FROM n
                WHERE kind = 'narrator'),
         btg AS (SELECT rawi_id, count(DISTINCT group_id) AS groups_book_transmitter_role FROM n0
                 WHERE on_path AND bt AND NOT nr GROUP BY 1),
         nn AS (SELECT * FROM n0 WHERE nr OR NOT bt),
         all_roles AS (SELECT rawi_id,
                              count(DISTINCT group_id) FILTER (WHERE on_path) AS groups_on_route,
                              count(DISTINCT group_id) FILTER (WHERE cut_vertex) AS groups_cut_all_roles
                       FROM n0 GROUP BY 1),
         thq AS (SELECT group_id, unnest(cut_vertices_thiqa_up) AS node FROM r WHERE status = 'ok'),
         agg AS (SELECT rawi_id,
                        count(DISTINCT group_id) FILTER (WHERE on_path) AS groups_on_path,
                        count(DISTINCT group_id) FILTER (WHERE cut_vertex) AS groups_cut_all,
                        count(DISTINCT group_id) FILTER (WHERE common_link) AS groups_common_link,
                        count(DISTINCT group_id) FILTER (WHERE common_link_juynboll) AS groups_common_link_juynboll,
                        count(DISTINCT group_id) FILTER (WHERE pcl_k2) AS groups_pcl_k2,
                        count(DISTINCT group_id) FILTER (WHERE on_path AND compiler_role AND NOT bt) AS groups_compiler_role,
                        count(DISTINCT group_id) FILTER (WHERE in_bypass) AS groups_in_bypass,
                        count(DISTINCT group_id) AS groups_in_bundle
                 FROM nn GROUP BY 1),
         cth AS (SELECT CAST(substr(node, 2) AS BIGINT) AS rawi_id, count(DISTINCT group_id) AS groups_cut_thiqa_up
                 FROM thq WHERE node LIKE 'r%' GROUP BY 1),
         inc AS (SELECT CAST(substr(v, 2) AS BIGINT) AS rawi_id,
                        count(*) AS incoming_links,
                        count(*) FILTER (WHERE muanan_mudallis = 'yes') AS incoming_muanan,
                        count(*) FILTER (WHERE muanan_mudallis IN ('yes', 'no')) AS incoming_word_known
                 FROM e WHERE v LIKE 'r%' AND u LIKE 'r%' GROUP BY 1)
    SELECT a.rawi_id, w.name, w.nickname, w.death_year, w.birth_year, w.tabaka, w.rank_no AS taqrib_level,
           w.has_tadlis::BOOLEAN AS mudallis, w.is_stub::BOOLEAN AS stub,
           a.groups_in_bundle, a.groups_on_path, a.groups_cut_all, coalesce(c.groups_cut_thiqa_up, 0) AS groups_cut_thiqa_up,
           a.groups_common_link, a.groups_common_link_juynboll, a.groups_pcl_k2, a.groups_in_bypass, a.groups_compiler_role,
           ar.groups_on_route, ar.groups_cut_all_roles,
           coalesce(b.groups_book_transmitter_role, 0) AS groups_book_transmitter_role,
           coalesce(i.incoming_links, 0) AS incoming_links, coalesce(i.incoming_muanan, 0) AS incoming_muanan,
           coalesce(i.incoming_word_known, 0) AS incoming_word_known,
           CASE WHEN w.has_tadlis = 1 AND coalesce(i.incoming_word_known, 0) > 0
                THEN i.incoming_muanan / i.incoming_word_known END AS muanan_share
    FROM agg a LEFT JOIN rawis w ON w.id = a.rawi_id LEFT JOIN cth c USING (rawi_id) LEFT JOIN inc i USING (rawi_id)
         LEFT JOIN all_roles ar USING (rawi_id)
         LEFT JOIN btg b USING (rawi_id)
    ORDER BY a.groups_common_link DESC, a.groups_on_path DESC, a.rawi_id"""
    df = d.sql(q).df()
    out = paths.OUT_DIR / "narrators.parquet"
    df.to_parquet(out, index=False)
    links(d).to_parquet(paths.OUT_DIR / "narrator_links.parquet", index=False)
    return df


def links(d) -> pd.DataFrame:
    """Teacher -> student pairs over every bundle's on-route links between two narrators (the site's
    "main teachers and students"): the reports and chains each pair carries. Only links in the
    narrator role count; a compiler's link into his own book is not a pair (out/narrator_links.parquet)."""
    return d.sql("""
        SELECT CAST(substr(u, 2) AS BIGINT) AS teacher, CAST(substr(v, 2) AS BIGINT) AS student,
               count(DISTINCT group_id) AS reports, sum(len(sanad_ids)) AS chains
        FROM e WHERE on_path AND u LIKE 'r%' AND v LIKE 'r%' AND u <> v
        GROUP BY ALL ORDER BY teacher, reports DESC, chains DESC, student
    """).df()


def cl_above(rawi_ids: list[int], con=None) -> pd.DataFrame:
    """For each narrator: in groups where he is a partial common link (k = 2) but not
    a common link, which common links sit above him (one row per (narrator, CL))."""
    con = con or data.views()
    nodes = (paths.bundles_dir() / "nodes").as_posix()
    d = duckdb.connect()
    d.execute(f"CREATE VIEW n AS SELECT * FROM read_parquet('{nodes}/**/*.parquet', hive_partitioning = true)")
    d.execute(f"CREATE VIEW r AS SELECT * FROM read_parquet('{paths.records_path().as_posix()}')")
    ids = ",".join(str(int(x)) for x in rawi_ids)
    df = d.sql(f"""WITH p AS (SELECT group_id, rawi_id FROM n WHERE kind = 'narrator' AND pcl_k2 AND NOT common_link
                                AND rawi_id IN ({ids})),
                        c AS (SELECT group_id, unnest(common_links) AS cl FROM r WHERE status = 'ok')
                   SELECT p.rawi_id, c.cl, count(DISTINCT p.group_id) AS groups
                   FROM p JOIN c USING (group_id) GROUP BY 1, 2 ORDER BY 1, 3 DESC""").df()
    names = dict(con.sql("SELECT id, nickname FROM rawis").fetchall())
    df["cl_name"] = [names.get(int(x[1:])) if str(x).startswith("r") else x for x in df["cl"]]
    return df


def cl_pairs(con=None, column: str = "common_links") -> pd.DataFrame:
    """One row per (group, common link) with the group's collection class; `column` is the rule's column of the records
    (RULES)."""
    con = con or data.views()
    r = pd.read_parquet(paths.records_path(), columns=["group_id", "status", column, "in_sahihayn", "in_sahih_class"])
    r = r[r["status"] == "ok"].explode(column).dropna(subset=[column])
    r = r[r[column].str.startswith("r")]
    r["rawi_id"] = r[column].str[1:].astype(int)
    rawis = con.sql("SELECT id AS rawi_id, death_year, tabaka, rank_no FROM rawis").df()
    return r.merge(rawis, on="rawi_id", how="left")


def report(df: pd.DataFrame | None = None, con=None) -> str:
    con = con or data.views()
    df = df if df is not None else pd.read_parquet(paths.OUT_DIR / "narrators.parquet")
    pairs, his = cl_pairs(con), cl_pairs(con, "common_links_juynboll")
    comp = {int(x) for x in config.load("grades")["companion"]["rank_no"]}
    L = ["# The common-link census", "",
         "Generated by `make narrators` from the bundles. A common link is a partial common link (k = 2 qualifying",
         "branches, docs/METHODS.md) with no partial common link above it; a group can have several. `out/narrators.parquet`",
         "holds one row per narrator. Collection classes: **Ṣaḥīḥayn** = groups with a chain in al-Bukhārī or",
         "Muslim; **ṣaḥīḥ class** = groups with a chain in a `books.tasnif_no = 1` book; **all** = every group.", ""]
    n_groups = int(pd.read_parquet(paths.records_path(), columns=["status"]).eq("ok").sum().iloc[0])
    L.append(f"- groups with chains: {n_groups:,}; (group, common link) pairs: {len(pairs):,}; "
             f"narrators who are a common link somewhere: {int((df['groups_common_link'] > 0).sum()):,}")
    cls_comp = pairs["rank_no"].isin(comp).mean() if len(pairs) else 0
    L.append(f"- share of common-link pairs at the companion level (Taqrīb level 1): {cls_comp:.1%}")
    L.append(f"- by Juynboll's rule (a narrator with three students who each have two, and none above him; docs/METHODS.md): "
             f"{len(his):,} pairs in {his['group_id'].nunique():,} groups; "
             f"{int((df['groups_common_link_juynboll'] > 0).sum()):,} narrators; "
             f"{his['rank_no'].isin(comp).mean() if len(his) else 0:.1%} at the companion level. "
             "Every result that depends on the rule is in `reports/common_link_rules.md`")
    L.append("")

    def top(d: pd.DataFrame, n: int = 30) -> list[str]:
        rows = ["| # | narrator | d. | tabaka | level | groups as common link | by Juynboll's rule | on path | cut (all) | cut (thiqa+) | in a bypass |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(d.head(n).itertuples(index=False), 1):
            dy = "" if pd.isna(r.death_year) else int(r.death_year)
            rows.append(f"| {i} | {r.nickname} (r{r.rawi_id}) | {dy} | {r.tabaka} | {r.taqrib_level} | "
                        f"{r.groups_common_link:,} | {r.groups_common_link_juynboll:,} | {r.groups_on_path:,} | "
                        f"{r.groups_cut_all:,} | "
                        f"{r.groups_cut_thiqa_up:,} | {r.groups_in_bypass:,} |")
        return rows

    d_all = df.sort_values(["groups_common_link", "groups_on_path"], ascending=False)
    L += ["## Top 30 common links", ""] + top(d_all) + [""]
    d_nc = d_all[~d_all["taqrib_level"].isin(comp)]
    L += ["## Top 30 common links below the companion layer", "",
          "Companions are common links whenever several students carry a report from them; the Western",
          "common-link debate concerns the generations after them, so this table drops Taqrīb level 1.", ""]
    L += top(d_nc) + [""]
    d_his = df.sort_values(["groups_common_link_juynboll", "groups_on_path"], ascending=False)
    L += ["## Top 30 common links by Juynboll's rule", ""] + top(d_his) + [""]
    # sanity check
    L += ["## Sanity check", "",
          "The brief expects al-Zuhrī, Qatāda, al-Aʿmash, Shuʿba and Mālik near the top.", "",
          "| narrator | rawi id | rank among all common links | rank below the companion layer | rank by Juynboll's rule | groups as common link | groups as partial common link (k=2) | groups on path |",
          "|---|---|---|---|---|---|---|---|"]
    rank_all = {int(r): i for i, r in enumerate(d_all["rawi_id"], 1)}
    rank_nc = {int(r): i for i, r in enumerate(d_nc["rawi_id"], 1)}
    rank_his = {int(r): i for i, r in enumerate(d_his["rawi_id"], 1)}
    for nm, rid in SANITY.items():
        row = df[df["rawi_id"] == rid]
        if row.empty:
            L.append(f"| {nm} | r{rid} | — | — | — | 0 | 0 | 0 |")
            continue
        r = row.iloc[0]
        L.append(f"| {nm} ({r['nickname']}) | r{rid} | {rank_all.get(rid)} | {rank_nc.get(rid)} | {rank_his.get(rid)} | "
                 f"{int(r['groups_common_link']):,} | {int(r['groups_pcl_k2']):,} | {int(r['groups_on_path']):,} |")
    L.append("")
    above = cl_above(list(SANITY.values()), con)
    L += ["Why the ranks fall where they do: a common link is the *uppermost* partial common link on its routes,",
          "so a narrator who branches widely loses the label wherever someone above him also branches. For each",
          "narrator, the groups where he is a partial common link but not a common link, and the common links",
          "above him there (top 4):", ""]
    for nm, rid in SANITY.items():
        a = above[above["rawi_id"] == rid].head(4)
        tot = int(df.loc[df["rawi_id"] == rid, "groups_pcl_k2"].sum() - df.loc[df["rawi_id"] == rid, "groups_common_link"].sum())
        L.append(f"- {nm}: {tot:,} such groups; above him: "
                 + "; ".join(f"{r.cl_name} ({r.cl}) {r.groups:,}" for r in a.itertuples(index=False)))
    L.append("")
    mrow = df[df["rawi_id"] == SANITY["Malik"]]
    if not mrow.empty:
        m = mrow.iloc[0]
        L += [("Compiler roles are per edge (structure version 4, DECISIONS D61): a narrator who compiled a book in the "
               "group is a terminal"),
              "only on his edge into that book, and his edges as a teacher count like anyone's. Mālik is a partial common",
              (f"link in {int(m['groups_pcl_k2']):,} of his {int(m['groups_on_path']):,} on-path groups and the compiler of "
               f"the *Muwaṭṭaʾ* in {int(m['groups_compiler_role']):,} of them;"),
              "his own book is one qualifying branch and each student who carries the report into another book is another.",
              ("Structure version 3 made his whole node terminal whenever the *Muwaṭṭaʾ* was in the group, which put him "
               "131st (D51, superseded)."), ""]
    bt = df[df["groups_book_transmitter_role"] > 0].sort_values("groups_book_transmitter_role", ascending=False)
    if len(bt):
        L += ["**Book transmitters** (`bundle.book_transmitters`, audit §11.5) are left out of these counts in the groups "
              "where they appear only in that role: "
              + "; ".join(f"{r.nickname} (r{r.rawi_id}) {int(r.groups_book_transmitter_role):,} groups"
                          for r in bt.itertuples(index=False)) + ".", ""]
    # distributions
    L += ["## Death years and tabaka of common links, by collection class", "",
          "Counted over (group, common link) pairs; death years AH as recorded in `rawis.death_year`. The last column is "
          "Juynboll's rule over every group.", ""]
    by_class = {rule: {"Ṣaḥīḥayn": p[p["in_sahihayn"]], "ṣaḥīḥ class": p[p["in_sahih_class"]], "all": p}
                for rule, p in zip(RULES.values(), (his, pairs))}
    classes = {**by_class[RULES["common_links"]], "all, Juynboll's rule": his}
    bins = list(range(0, 401, 25))
    L += ["| death year AH | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
    for lo in bins[:-1]:
        hi = lo + 25
        L.append(f"| {lo}–{hi - 1} | " + " | ".join(
            f"{((c['death_year'] >= lo) & (c['death_year'] < hi)).sum():,} ({((c['death_year'] >= lo) & (c['death_year'] < hi)).mean():.1%})"
            for c in classes.values()) + " |")
    L.append("| unknown | " + " | ".join(f"{c['death_year'].isna().sum():,} ({c['death_year'].isna().mean():.1%})"
                                       for c in classes.values()) + " |")
    L.append("")
    L.append("| median death year (known) | " + " | ".join(
        f"{c['death_year'].dropna().median():.0f}" for c in classes.values()) + " |")
    L.append("|---|" + "---|" * len(classes))
    L.append("| share dying 100–199 AH | " + " | ".join(
        f"{((c['death_year'] >= 100) & (c['death_year'] < 200)).sum() / max(1, c['death_year'].notna().sum()):.1%}"
        for c in classes.values()) + " |")
    L.append("")
    L += ["| tabaka | " + " | ".join(classes) + " |", "|---|" + "---|" * len(classes)]
    for t in sorted(int(x) for x in pairs["tabaka"].dropna().unique()):
        L.append(f"| {t} | " + " | ".join(f"{(c['tabaka'] == t).sum():,} ({(c['tabaka'] == t).mean():.1%})"
                                         for c in classes.values()) + " |")
    L.append("")
    mud = df[df["mudallis"] & (df["incoming_word_known"] > 0)].sort_values("groups_on_path", ascending=False)
    L += ["## Mudallisūn: share of incoming links that are muʿanʿan", "",
          "For narrators the source flags with tadlīs (`rawis.has_tadlis`): of his links as the student whose",
          "transmission word was recovered, the share using ʿan / anna / qāla (config `continuity.muanan_words`).", "",
          "| narrator | d. | groups on path | incoming links (word known) | muʿanʿan | share |", "|---|---|---|---|---|---|"]
    for r in mud.head(20).itertuples(index=False):
        dy = "" if pd.isna(r.death_year) else int(r.death_year)
        L.append(f"| {r.nickname} (r{r.rawi_id}) | {dy} | {r.groups_on_path:,} | {r.incoming_word_known:,} | "
                 f"{r.incoming_muanan:,} | {r.muanan_share:.1%} |")
    L.append("")
    text = "\n".join(L)
    (paths.REPORTS_DIR / "common_links.md").write_text(text, encoding="utf-8")
    _fig4(by_class)
    return text


def _fig4(by_class: dict[str, dict[str, pd.DataFrame]]) -> None:
    """One panel per rule, under its name, on the same scales: name -> collection class -> its pairs."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    from itibar import figures as F
    edges = np.arange(0, 401, 10)
    mids = edges[:-1] + 5
    rows = []
    fig, axes = plt.subplots(1, len(by_class), figsize=(9, 4.2), sharex=True, sharey=True)
    colors = [F.BLUE[700], F.BLUE[450], F.BLUE[250]]
    for ax, (rule, classes) in zip(np.atleast_1d(axes), by_class.items()):
        for (name, c), col in zip(classes.items(), colors):
            dy = c["death_year"].dropna().to_numpy()
            h, _ = np.histogram(dy, bins=edges)
            share = h / max(1, h.sum())
            ax.plot(mids, share, color=col, lw=2, drawstyle="steps-mid", label=f"{name} (n = {len(dy):,})")
            rows += [{"rule": rule, "class": name, "death_year_from": int(a), "death_year_to": int(a) + 9, "pairs": int(n),
                      "share": float(s)} for a, n, s in zip(edges[:-1], h, share)]
        ax.axvspan(100, 200, color=F.GRID, alpha=0.5, lw=0, zorder=0)
        ax.set_xlim(0, 400)
        ax.set_title(rule, fontsize=10)
        ax.grid(True, axis="y", color=F.GRID, lw=0.6)
        ax.legend(frameon=False, fontsize=8)
    for ax in np.atleast_1d(axes):
        ax.text(150, ax.get_ylim()[1] * 0.97, "2nd century AH", ha="center", va="top", fontsize=8, color=F.INK2)
    np.atleast_1d(axes)[0].set_ylabel("share of (theme, narrator) pairs")
    fig.supxlabel("death year (AH, 10-year bins)", fontsize=10, y=0.09)
    fig.suptitle("When the common links and the first splits died, by collection class")
    fig.text(0.01, 0.01, "Common link (Juynboll’s rule): three students who each have two, and none above. First split (itibar’s "
             "measure): two branches that reach\nthe books or branch again, and none above. Companions included. Source: hadith-kg (CC-BY-4.0), "
             "itibar bundles.", fontsize=7, color=F.MUTED)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.23, wspace=0.06)
    out = paths.FIGURES_DIR
    for ext in ("png", "svg"):
        fig.savefig(out / f"fig4_cl_death_years.{ext}", dpi=200)
    plt.close(fig)
    pd.DataFrame(rows).to_csv(out / "fig4_cl_death_years.csv", index=False)


def main() -> None:
    df = build()
    report(df)
    print(f"{len(df):,} narrators -> {paths.OUT_DIR / 'narrators.parquet'}; report -> {paths.REPORTS_DIR / 'common_links.md'}")


if __name__ == "__main__":
    main()
