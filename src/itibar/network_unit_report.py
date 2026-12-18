"""Render the network-unit variant from its tables. Writes inside out/network_units."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from itibar import network as N, network_stats as S, paths


def count(x):
    return f"{int(x):,}"


def pct(x):
    return f"{100 * x:.1f}%" if pd.notna(x) else "—"


def table(head, rows):
    def line(row):
        return "| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in row) + " |"
    return "\n".join([line(head), line(["---"] * len(head)), *(line(row) for row in rows)])


def mixing_tables(read):
    groups = read("mixing_groups")
    passes = read("mixing_passages")
    clusters = read("mixing_clusters")
    focal = groups[groups.group_id.eq(167)].iloc[0]
    g167 = clusters[clusters.group_id.eq(167)].sort_values("versions", ascending=False)
    u = read("units")
    u = u[(u.unit == "C") & (u.group_id == 167)].set_index("cluster_id") if u["group_id"].eq(167).any() else u.iloc[:0]
    names = g167.join(u[["k_all_all", "companions_all"]], on="cluster_id")
    names = names.merge(passes[passes.group_id.eq(167)][["cluster_id", "shared_passage"]], how="left")

    def lines(f, label=None):
        base = f[f.cutoff.eq(0.8)].sort_values(["groups_all", label], ascending=[False, True]) if label else f[f.cutoff.eq(0.8)]
        fields = ["groups_share", "chains_share", "lines_share"]
        rows = []
        for r in base.itertuples(index=False):
            b = f[f.cutoff.eq(0.5)]
            if label:
                key = getattr(r, label)
                b = b[b[label].eq(key)]
            else:
                key = "Corpus"
            lo = b.iloc[0]
            rows.append([key, count(r.groups_all), " / ".join(pct(getattr(r, x)) for x in fields),
                         " / ".join(pct(lo[x]) for x in fields)])
        return rows

    baseline = pd.read_parquet(N.out_dir() / "units.parquet")
    g0 = baseline[(baseline.unit == "G") & (baseline.group_id == 167)].iloc[0]
    phrase = pd.read_parquet(paths.OUT_DIR / "texts.parquet", columns=["version_id", "cmp_text"],
                             filters=[("group_id", "=", 167)])
    holding = pd.read_parquet(paths.OUT_DIR / "units.parquet", columns=["version_id"],
                              filters=[("cluster_id", "=", focal.largest_cluster)]).drop_duplicates()
    phrase_versions = phrase.merge(holding).cmp_text.str.contains(r"(?:^| )ف?من كذب علي(?: |$)", na=False).sum()
    case = read("tightened_link_moves").query(
        "scope == 'man_kadhaba' and group_id == 167 and unit == 'C' and k == 2 and removal == 'combined'"
    )
    case_chains = case.loc[case.cluster_id.eq(focal.largest_cluster), "n_chains"].sum()
    opening = (
        "Group 167 puts the Farewell Sermon beside «من كذب علي متعمدا» (“Whoever lies about me deliberately”). "
        f"When the network reads the whole group, it sees {count(g0.chains_all)} dated chains, "
        f"{count(g0.companions_all)} companions on connected dated chains and κ = {count(g0.k_all_all)}. "
        f"The text layer places {count(focal.assigned_versions)} versions in {count(focal.n_clusters)} clusters. "
        f"The largest holds {pct(focal.largest_share)}. Below are the largest clusters and their own routes. "
        f"{count(phrase_versions)} versions in the largest cluster contain the phrase «من كذب علي» itself. "
        "When the worked case's wording and reference rules select its own versions within group 167, "
        f"{count(case_chains)} parsed chains remain in "
        "that cluster. A long sermon can incorporate another saying, so even the cluster can mix their chains."
    )
    example = table(["Cluster", "Versions", "Parsed chains", "Dated companions", "Dated κ", "Passage with largest"],
                    ([r.cluster_id, count(r.versions), count(r.chains), count(r.companions_all), count(r.k_all_all),
                      "largest" if r.largest else ("—" if pd.isna(r.shared_passage)
                                                   else "yes" if r.shared_passage else "no")]
                     for r in names.head(12).itertuples(index=False)))
    intro = (
        f"Of {count(len(groups))} meaning groups, {count(groups.n_clusters.gt(0).sum())} have assigned text "
        f"versions and {count(groups.n_non_singleton.ge(2).sum())} have at least two clusters of two or more versions. "
        f"The alignment compared {count(passes.shared_passage.notna().sum())} smaller clusters with their group's "
        f"largest. {count(groups.shared_clusters.sum())} share at least one passage "
        f"({pct(passes.shared_passage.mean())}); {count(groups.shared_clusters.gt(0).sum())} groups have such a pair. "
        f"There are {count(groups.source_versions.sum() - groups.assigned_versions.sum())} unassigned source versions."
    )
    header = ["Stratum", "Groups", "Under 80%, groups / chains / κ", "Under 50%, groups / chains / κ"]
    core = table(header, lines(read("mixing_corpus")))
    collections = table(header, lines(read("mixing_collection"), "collection"))
    chapters = table(header, lines(read("mixing_chapter"), "chapter"))
    return "\n\n".join([opening, example, "## 2. How much the source groups mix", intro,
        "The largest-cluster share uses distinct assigned versions, including resolved references within the group. Groups without "
        "an assigned version stay in the denominator and have unknown mixing. We use the local passage threshold "
        "from [the text layer](text.md#8-aligning-versions), comparing each smaller cluster's family consensuses "
        "with the largest cluster's anchor-family consensus. Passage overlap can mark a retelling, a quotation or "
        "words shared by different sayings.",
        "The corpus and chapter figures sum each group's committed dated κ with all narrators. For a book, the "
        "network counts dated κ using only that book's chains. For a collection class it uses only books of that class. "
        "A group can appear in several chapters and books. The thresholds always refer to its corpus-wide largest "
        "cluster share.", core, "### Collection classes", collections, "### Source chapters", chapters,
        "The per-group, per-cluster, book, chapter and joint collection-class-by-chapter tables are "
        "`mixing_*.parquet` in `out/network_units/`."])


def network_tables(read):
    committed = pd.read_parquet(N.out_dir() / "units.parquet")
    units = read("units")
    both = pd.concat([committed, units.loc[units.unit.ne("R") | units.companion.ge(0)]])
    ths = N.load_thresholds()
    rows, kr = [], []
    for u in ("G", "K", "C", "R"):
        sub = both[both.unit.eq(u)]
        rows.append([u, count(len(sub)), count(sub.n_chains.sum()), count(sub.n_dated.sum()),
                     count(sub.earliest.median()), count(sub.n_connected.sum())])
        for threshold in ths:
            kr.append([u, threshold, *(count(sub[f"k_{threshold}_{year}"].sum()) for year in (200, 261, 360, "all")),
                       count(sub[f"o_{threshold}_all"].sum())])
    branches = read("branching")
    br = []
    branches = pd.concat([read("baseline_branching"), branches])
    for (u, k), subset in branches[branches.unit.ne("R") | branches.companion.ge(0)].groupby(["unit", "k"]):
        br.append([u, k, count(subset.common.map(len).gt(0).sum()), count(subset.common.map(len).sum()),
                   count(subset.partial.map(len).sum())])
    br.sort(key=lambda row: (("G", "K", "C", "R").index(row[0]), row[1]))
    old_routes = pd.read_parquet(N.out_dir() / "routes.parquet").assign(k=2)
    routes = read("routes").query("unit == 'C' or companion >= 0")
    kinds = ["through", "dive", "independent"]
    rt = pd.concat([old_routes, routes]).groupby(["unit", "k", "kind"]).size().unstack(fill_value=0)
    route_rows = [[u, k, *(count(rt.loc[(u, k), kind]) for kind in kinds)]
                  for u in ("G", "K", "C", "R") for k in (2, 3) if (u, k) in rt.index]
    joins = []
    for u in ("G", "K", "C", "R"):
        j = pd.read_parquet(N.out_dir() / "joins.parquet") if u in ("G", "K") else read("joins")
        d = j[j.unit.eq(u) & ((j.companion.ge(0)) if u == "R" else True)]
        joins.append([u, *[count(d.cls.eq(cls).sum()) for cls in N.CLASSES]])
    nc, nr = (count(x) for x in (units.unit.eq("C").sum(), units.unit.eq("R").sum()))
    unique = read("chains").query("unit == 'C'")["sanad_id"]
    gchains = int(committed[committed.unit.eq("G")].n_chains.sum())
    return "\n\n".join(["## 3. The network on one saying",
        f"**C** uses all parsed chains attached to a text cluster and **R** uses its versions under one endpoint. "
        f"There are {nc} C units and {nr} R units with any endpoint label, including `unnamed` and `none`. "
        "The comparisons below use named companions for R to match K. A chain can support more than one text "
        f"cluster. C covers {count(unique.nunique())} distinct chains of G's {count(gchains)}, with "
        f"{count(len(unique) - unique.nunique())} additional cluster–chain memberships. "
        "The join uses text-layer attribution when it names chains and the parsed version's chain list otherwise. "
        "The oral/book split is evaluated with evidence inside each unit. The comparison uses the same source "
        "grouped-chain scope as G/K, so references assigned to a cluster in a different source group do not "
        "transfer chains into the graph or across a split.",
        table(["Unit", "Units", "Chain memberships", "Dated", "Median first writing (AH)", "Dated connected"], rows),
        "These are sums across units. Splitting a group can increase a sum by counting shared narrators in "
        "different sayings, even when each saying has fewer independent lines.",
        table(["Unit", "Trust threshold", "κ by 200", "κ by 261", "κ by 360", "Dated κ", "Dated open κ"], kr),
        table(["Unit", "k", "Units with common link", "Common links", "Other partial common links"], br),
        "The new branching tables record common and partial links for both k values. `steps.parquet` gives common links by date and threshold. "
        "`routes.parquet` gives dated distinct oral routes in units with a common link. The old routes table uses k = 2.",
        table(["Unit", "k", "Through", "Dive", "Independent"], route_rows),
        table(["Unit", *N.CLASSES], joins),
        "Join classes follow [the original definitions](network_predictions.md#2-definitions-fixed-here)."])


SCORE = {"met": "✓", "not met": "×", "mixed": "±", "unclear": "?", "too few": "few", "none": "—"}


def scorecard(read):
    old = pd.read_parquet(N.out_dir() / "scores.parquet").query("run == 'default'")
    new = read("scores")
    rows = []
    for (test, part), d in old.groupby(["test", "part"], sort=False):
        match = new[new.test.eq(test) & new.part.eq(part)]
        full = match[match.half.eq("full")]
        short = lambda a, col: " / ".join(SCORE.get(a.set_index("account")[col].get(acc), "—")
                                          for acc in ("S", "R", "C"))
        rows.append([test + " " + part.replace("_", " "), short(d, "G"), short(d, "K"), short(full, "C"),
                     short(full, "R"), short(full, "score"), short(match[match.half.eq("development")], "score"),
                     short(match[match.half.eq("held_out")], "score")])
    return "\n\n".join(["## 4. The scored tests",
        "The committed network was scored on the full corpus. The primary comparison keeps the G and K scores "
        "as published and applies the same estimands, 95% intervals, floors and margins to C and R. The "
        "development and held-out columns use the wording round 2 assignment, inherited from the meaning group. "
        "They are post hoc checks. The 5-point, 10% ratio, 25-year and 0.10 ρ margins come from "
        "[the original scoring rules](network_predictions.md#3-scoring). The bootstrap resamples clusters "
        "for C and keeps the R reports of one cluster together, as the published K bootstrap kept the reports "
        "of one meaning group together.",
        "Each cell shows **S / R / C** as the three accounts in the paper. The column headings name network "
        "units. ✓ met · × not met · ± units disagree · ? unclear · few below floor · — no scored prediction. "
        "P9, P11, P12 and P13 are aggregate-unit tests in the original design. P9 can only classify listed breakers "
        "assigned to a single cluster. P12's confirmed list matches identify whole meaning groups, so its C "
        "diagnostic pools those groups' clusters and keeps the floor in distinct matched groups. P11's global "
        "tadlīs benchmark is inherited at all three scopes. P13 requires a unit that can acquire companions.",
        table(["Test", "G", "K", "C", "R", "C + R", "Development", "Held out"], rows),
        "All component estimates, intervals and counts are in `stats.parquet`. All per-account scores "
        "are in `scores.parquet`."])


# Each row is a component of an original headline. Use the original margin
# where one exists, and the original majority criterion for share-only rows.
HEADLINES = (
    ("P1", "law − rest, share dying ≥ 100", "all", 0, "Late common links in law, pp", "pp", S.SHARE),
    ("P2", "law − rest, share in Iraq (standardised)", "all", 0, "Iraqi common links in law, pp", "pp", S.SHARE),
    ("P3", "moved, early − draws", "all", 261, "Common-link movement by 261, pp", "pp", S.SHARE),
    ("P3", "moved, early − draws", "thiqa_up", 261, "Trusted common-link movement by 261, pp", "pp", S.SHARE),
    ("P4", "κ, early ÷ draws", "all", 261, "Independent lines by 261, everyone", "ratio", S.RATIO),
    ("P4", "same-horizon κ, early ÷ draws (added after the results)", "all", 261, "Lines by 261, same generations", "ratio", S.RATIO),
    ("P4", "κ, early ÷ draws", "thiqa_up", 261, "Trusted independent lines by 261", "ratio", S.RATIO),
    ("P4", "same-horizon κ, early ÷ draws (added after the results)", "thiqa_up", 261, "Trusted lines by 261, same generations", "ratio", S.RATIO),
    ("P4", "κ, early ÷ draws", "all", 360, "Independent lines by 360, everyone", "ratio", S.RATIO),
    ("P4", "κ, early ÷ draws", "thiqa_up", 360, "Trusted independent lines by 360", "ratio", S.RATIO),
    ("P5", "a+b of a–e", "", 0, "Copies and joins at or below the hub", "%", 0),
    ("P5", "c+d+e share, >458 − ≤303", "", 0, "Change over time in high joins, pp", "pp", S.SHARE),
    ("P6", "gain from c+d+e", "all", 0, "High routes' share of the gain", "%", 0),
    ("P6", "gain from c+d+e", "thiqa_up", 0, "High routes' share of the trusted gain", "%", 0),
    ("P6", "G thiqa_up ÷ G all", "", 0, "Trusted growth relative to all growth", "growth", 0),
    ("P7", "distrusted, new − early, same generations", "", 0, "Distrust of high routes, pp", "pp", S.SHARE),
    ("P8", "late-appearing, c+d+e − b", "", 0, "Late-appearing narrators in high routes, pp", "pp", S.SHARE),
    ("P8", "distrusted share of the late-appearing", "", 0, "Distrusted among late-appearing men", "%", 0),
    ("P9", "a+b of a–e", "", 0, "Copies and low joins among listed breakers", "%", 0),
    ("P9", "distrusted new narrator", "", 0, "Listed breakers with a distrusted new narrator", "%", 0),
    ("P10", "distrusted, dives − through, by period", "", 0, "Excess distrust of dives, pp", "pp", S.SHARE),
    ("P10", "distrusted share of dives", "", 0, "Dive routes with a distrusted narrator", "%", 0),
    ("P10", "dives that are single strands", "", 0, "Dives on single strands", "%", 0),
    ("P10", "median year, dives − through", "", 0, "Dives' extra years to first writing", "year", S.YEARS),
    ("P10", "dive rate, named books ÷ others", "", 0, "Ratio of named books' dive rate", "ratio", S.RATIO),
    ("P11", "ρ(level, students_partial)", "", 0, "Rating and number of students, partial ρ", "rho", S.RHO),
    ("P11", "ρ(level, solitude_partial)", "", 0, "Rating and solitude, partial ρ", "rho", S.RHO),
    ("P12", "multiplicity lost at saduq_up", "saduq_up", 0, "Listed groups' lines lost at ṣadūq", "%", 0),
    ("P13", "companions, early ÷ draws", "", 261, "Companions by 261 relative to draws", "ratio", S.RATIO),
    ("P13", "companions, early ÷ draws", "", 360, "Companions by 360 relative to draws", "ratio", S.RATIO),
)


def headline_table(read):
    old = pd.read_parquet(N.out_dir() / "stats.parquet").query("run == 'default'")
    new = read("stats").query("half == 'full'")
    df = pd.concat([old, new]).fillna({"threshold": ""})
    rows = []

    def value(est, scale):
        if not est.ok:
            return "—"
        f = {"pp": lambda x: f"{100*x:+.1f}", "%": pct, "year": lambda x: f"{x:+.0f}"}.get(scale, lambda x: f"{x:.2f}")
        return f"{f(est.point)} [{f(est.lo)}, {f(est.hi)}]"

    def moved(a, b, scale, margin):
        if not a.ok or not b.ok:
            return "—"
        if scale == "%":
            x, y = a.above(0.5), b.above(0.5)
            return "holds" if x is y else "changes"
        if scale == "growth":
            def calls(e):
                return e.at_least(0.8), e.at_most(0.5)
            return "holds" if calls(a) == calls(b) else "changes"
        if abs(a.point - b.point) < 1e-9:
            return "holds"
        return "within margin" if abs(a.point - b.point) <= margin else "changes"

    for test, stat, threshold, cutoff, label, scale, margin in HEADLINES:
        sub = df[df.test.eq(test) & df.stat.eq(stat) & df.threshold.eq(threshold) & df.cutoff.eq(cutoff)]
        estimates = {(row.unit if row.unit != "narrators" else ("G" if row.run == "default" else "C")):
                     S.Est(row.point, row.lo, row.hi, row.n) for row in sub.itertuples(index=False)}
        g, k, c, r = (estimates.get(u, S.NAN) for u in ("G", "K", "C", "R"))
        rows.append([test + " " + label, value(g, scale), value(k, scale), value(c, scale), value(r, scale),
                     moved(g, c, scale, margin) + " / " + moved(k, r, scale, margin)])
    return "\n\n".join(["### The estimates behind the headlines",
        "Estimates appear with their 95% intervals. The last column compares the change in point estimate with the "
        "original margin or compares the calls at the test's fixed thresholds. The scorecard above applies the "
        "original multi-part predictions and sample floors. The single-strand result is nearly built into the "
        "common-link definition, as the original report explains.",
        table(["Component", "G", "K", "C", "R", "G→C / K→R"], rows)])


def audit_tables(read, prefix):
    flags = read(prefix + "flagged_links")
    rule = "Dates screen" if prefix else "Rule fixed before the run"
    rows = []
    for gen, years, label in ((True, False, "Class gap alone"), (False, True, "Dates only"),
                              (True, True, "Both")):
        subset = flags[flags.generation.eq(gen) & flags.years.eq(years)]
        rows.append([label, count(len(subset)), count(subset.sanad_id.nunique()),
                     count(subset.listed_citations.map(len).gt(0).sum()),
                     count(subset.alternates.map(len).gt(0).sum())])
    position = read(prefix + "flags_by_position").sort_values("student_pos")
    book = read(prefix + "flags_by_book").head(12)
    hom = read(prefix + "homonym_pairs").head(12)
    names = read(prefix + "flags_by_written_name").dropna(subset=["form"]).head(12)
    both_mapped = (flags.student_in_dictionary & flags.teacher_in_dictionary).sum()
    return "\n\n".join([f"### {rule}",
        f"This rule flags {count(len(flags))} adjacent link occurrences "
        f"in {count(flags.sanad_id.nunique())} parsed chains, including parsed records outside meaning groups. "
        "Position 0 is the book end. The written forms come from stable source offsets. A missing form is "
        "kept as missing, including the usual compiler position.",
        table(["Rule", "Occurrences", "Distinct chains", "Assigned pair listed", "Listed alternative"],
              rows),
        f"Both assigned IDs have a uniquely high-confidence al-Mizzī entry for {count(both_mapped)} occurrences. "
        "A homonym candidate below shares the normalized written form, keeps the "
        "other endpoint fixed and has a positive list citation. The candidate can remain unresolved on the "
        "corpus side. Missing evidence can reflect coverage or an unresolved dictionary mention.",
        "#### Most flagged books",
        table(["Book", "Occurrences", "Date flags", "Listed assigned pair"],
              ([r.book, count(r.occurrences), count(r.years), count(r.listed)] for r in book.itertuples(index=False))),
        "#### Position in the chain",
        table(["Student position", "Occurrences", "Date flags"],
              ([r.student_pos, count(r.occurrences), count(r.years)] for r in position.itertuples(index=False))),
        "#### Most frequent identified written forms",
        table(["Endpoint", "Written form", "Assigned narrator", "Occurrences"],
              ([r.end, r.form, f"{r.nickname} (r{r.rawi_id})", count(r.occurrences)]
               for r in names.itertuples(index=False))),
        "#### Most frequent homonym alternatives with a positive receipt",
        table(["Endpoint", "Written form", "Assigned narrator", "Listed alternative", "Occurrences"],
              ([r.end, r.form, f"{r.assigned_name} (r{r.assigned_id})", r.alternate_name, count(r.occurrences)]
               for r in hom.itertuples(index=False))),
        f"All positions, books, names and ordered pairs are counted in `{prefix}flags_by_*.parquet`. "
        f"`{prefix}flagged_links.parquet` records the evidence for each occurrence and `{prefix}homonym_pairs.parquet` "
        "gives the full table of alternatives. One occurrence may have more than one alternative."])


def chronology_overview(read):
    original = read("flagged_links")
    cleared = original[original.listed_citations.map(len).gt(0)]
    gaps = original[original.generation]
    names = read("flags_by_written_name").dropna(subset=["form"]).nlargest(8, "generation")
    return "\n\n".join([
        "The dates screen asks whether the teacher could have been alive in any year from the student's "
        "fifth birthday through death. Both lifetimes use AH years. Unknown bounds stay open. We skip "
        "placeholders, self-links and records with reversed dates. This is a floor. Only recorded years "
        "on both sides can rule out a hearing. Some lives overlap only before the student turns five.",
        f"Of {count(original.years.sum())} date conflicts, al-Mizzī lists the assigned teacher and student "
        f"in {count(cleared.years.sum())} occurrences. We clear those pairs at the existing high-confidence "
        "identity threshold. A missing citation can mean we could not check the names. The rule fixed before "
        "the run counted either a date conflict or a class gap, even for listed pairs. "
        "[Decisions D227 and D229](../DECISIONS.md).",
        "### Class gaps for description",
        "A gap of four or more Taqrīb classes cannot rule out a meeting because Ibn Ḥajar puts junior "
        "Successors who met one or two Companions in class 5, four classes from those very teachers.",
        table(["Student minus teacher", "Occurrences", "Listed by al-Mizzī", "Also a date conflict"],
              [["At least four classes", count(len(gaps)), count(cleared.generation.sum()), count(gaps.years.sum())]]),
        table(["Endpoint", "Written form", "Assigned ID", "Class-gap occurrences"],
              ([r.end, r.form, f"r{r.rawi_id}", count(r.generation)] for r in names.itertuples(index=False))),
    ])


def date_positions(read):
    flags = read("tightened_flagged_links")
    books = pd.read_parquet(paths.PARQUET_DIR / "books.parquet", columns=["id", "tasnif", "author_death_year"])
    late = books.author_death_year.gt(400)
    genres = books.tasnif.eq("تراجم وتواريخ") | (books.tasnif.eq("معاجم ومشيخات") & late)

    def cell(f):
        return f"{count(len(f))} / {count(f.sanad_id.nunique())}"

    def row(label, f):
        end = f.student_pos.eq(0)
        return [label, cell(f[end]), cell(f[~end]), cell(f)]

    rows = [row("All books", flags)]
    for mask, yes, no in [(genres, "Histories, biographies and late muʿjams or teachers’ registers", "Core (remaining books)"),
                          (late, "All genres, compiler died after 400 AH", "All genres, through 400 AH")]:
        selected = flags.book_id.isin(books.loc[mask, "id"])
        rows.extend([row(yes, flags[selected]), row(no, flags[~selected])])
    return "\n\n".join([
        "### Where the dates fail",
        "Each cell gives occurrences / distinct chains. A chain can appear in both positions. D200 grades "
        "individual identities. For this descriptive split we use the catalogue genres and call a muʿjam "
        "or register late if its compiler died after 400 AH. The last two rows split all genres by that date.",
        table(["Books", "Compiler’s end (0)", "Inside the oral chain (1+)", "Either"], rows),
        "An early namesake assigned to a late compiler’s teacher can break the first link, but dates alone "
        "cannot establish that error. Most flags sit inside the chain, often still close to the book "
        f"({count(flags.student_pos.isin([1, 2]).sum())} at positions 1 and 2), so even the core oral "
        "count includes later transmission.",
    ])


def chronology_kappas(read, prefix):
    units = read("units")
    units = units[units.unit.eq("C") | units.companion.ge(0)]
    filtered = read(prefix + "chronology_units").query("scope == 'corpus'")
    filtered = filtered[filtered.unit.eq("C") | filtered.companion.ge(0)]
    intact = units[~units.unit_id.isin(filtered.unit_id)]
    rows = {}
    for u in ("C", "R"):
        for t in N.load_thresholds():
            key = "k_" + t + "_all"
            before = units.loc[units.unit.eq(u), key].sum()
            after = filtered.loc[filtered.unit.eq(u), key].sum() + intact.loc[intact.unit.eq(u), key].sum()
            rows[u, t] = before, after
    return rows


def compare_kappa(read):
    first = chronology_kappas(read, "")
    tightened = chronology_kappas(read, "tightened_")
    return table(["Unit", "Threshold", "Face-value κ", "Fixed before run", "Dates screen", "Share lost, fixed / dates"],
                 ([u, t, count(before), count(after), count(tightened[u, t][1]),
                   f"{pct(1 - after / before)} / {pct(1 - tightened[u, t][1] / before)}"]
                  for (u, t), (before, after) in first.items()))


def stray_tables(read, prefix):
    rule = "Dates screen" if prefix else "Rule fixed before the run"
    filtered = read(prefix + "chronology_units").set_index(["scope", "unit_id"])
    moves = read(prefix + "link_moves")
    moves = moves[moves.unit.eq("C") | moves.companion.ge(0)].copy()
    corpus = moves[moves.scope.eq("corpus")]
    rows = []
    columns = ("lost", "gained", "downstream", "upstream")
    for (u, k, reason), sub in corpus.groupby(["unit", "k", "removal"]):
        a = sub.n_removed.gt(0).sum()
        n = sub.moves.ne("same").sum()
        c = sub.moves.value_counts()
        rows.append([u, k, reason, count(a), f"{count(n)} ({pct(n / len(sub))})",
                     *[count(c.get(v, 0)) for v in columns],
                     count(n - sum(c.get(v, 0) for v in columns))])
    overview = table(["Unit", "k", "Removal", "Units with removals", "Link sets changed (% of all units)",
                      "Lost", "Gained", "Downstream", "Upstream", "Other"], rows)
    names = pd.read_parquet(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "nickname"]).set_index("id").nickname
    label = lambda v: f"{names.get(int(v[1:]), v)} ({v})" if v.startswith("r") else v

    def show(v, maximum=4):
        if not len(v):
            return "—"
        return ", ".join(label(x) for x in v[:maximum]) + (f" and {len(v)-maximum} more" if len(v) > maximum else "")

    moved = corpus[corpus.moves.isin(["downstream", "upstream", "other", "expanded", "contracted"])].copy()
    transitions = []
    for (u, k, remove), sub in moved.groupby(["unit", "k", "removal"]):
        if remove == "combined":
            continue
        sub = sub.assign(source=sub.before.map(tuple), target=sub.after.map(tuple))
        counts = sub.groupby(["source", "target"]).size().sort_values(ascending=False)
        if len(counts):
            source, target = counts.index[0]
            transitions.append([u, k, remove, show(source), show(target), count(counts.iloc[0])])
    transition = table(["Unit", "k", "Removal", "From", "To", "Units"], transitions)

    context = {
        "innama_al_amal": (
            "Eight chains of this saying were corrected before this run (D269). In six (320050–320055) the "
            "«يحيى بن سعيد» who hears from Muḥammad b. Ibrāhīm al-Taymī was stored as al-Qaṭṭān, who was born "
            "in 120, about when al-Taymī died. Al-Anṣārī is meant, and al-Mizzī lists him and al-Taymī in both "
            "directions. The other two (349231 and 349232) had lost ʿAlqama, whom their text names, and so put "
            "al-Taymī (born 45) directly after ʿUmar (died 23).\n\n"
            "Before the correction these eight chains put the common link at ʿUmar for k = 2 and at al-Taymī "
            "for k = 3, and only the dates screen, which set them aside, moved it to ʿAlqama and to al-Anṣārī. "
            "The corrected chains give ʿAlqama and al-Anṣārī before any screen. In c319-100 and its ʿUmar "
            "report the dates screen now sets aside 6 chains, and no screen moves either link. "
            "[Al-Taymī’s entry](https://shamela.ws/book/3722/12815) · "
            "[Al-Anṣārī’s entry](https://shamela.ws/book/3722/16897)."
        ),
        "man_kadhaba": (
            "Removing 60 chains from c1-10700 takes the k = 2 set from 36 to 35. It loses Yazīd b. Asad "
            "al-Qasrī. Chain 502872 assigns Khālid b. ʿAbd Allāh al-Qasrī (died 126) as teacher of Aḥmad "
            "b. Ṣāliḥ (born 170), although the written name starts Khālid b. Yaḥyā. At k = 3 the set falls "
            "from 20 to 19, losing Sahl b. Abī Sahl al-Rāzī. Chain 533731 puts Ḥamza b. Yūsuf al-Sahmī "
            "(died 427) before Ibrāhīm b. Muḥammad al-Shāfiʿī (born 450). The largest named report keeps "
            "Anas at both values after losing 32 chains."
        ),
        "aisha_marital_age": (
            "Both c333-363000 and its largest named report keep ʿĀʾisha at k = 2 and 3. The two chains "
            "set aside (172508 and 446829) assign Ibn Durustawayh (died 334) as teacher of Ibn al-Faḍl (born 335). "
            "Hishām remains the hub of Little’s wording reconstruction."
        ),
    }
    cases = []
    for slug, title in (("innama_al_amal", "«إنما الأعمال بالنيات»"),
                        ("man_kadhaba", "«من كذب علي متعمدا»"),
                        ("aisha_marital_age", "ʿĀʾisha’s marital age")):
        d = moves[moves.scope.eq(slug)]
        a = []
        for (u, k, reason), x in d.groupby(["unit", "k", "removal"]):
            a.append([u, k, reason, count(x.n_removed.sum()), f"{count(x.moves.ne('same').sum())} / {count(len(x))}"])
        note = context[slug] + "\n\n" if prefix else ""
        cases.append(f"#### {title}\n\n{note}[Worked case](cases/{slug}.md)\n\n" +
                     table(["Unit", "k", "Removal", "Chain memberships removed", "Link sets changed / units"], a))
        a = []
        largest = (d[d.removal.eq("combined") & d.k.eq(2)].sort_values(["n_chains", "unit_id"], ascending=[False, True])
                   .drop_duplicates("unit").unit_id)
        for (uid, k), x in d[d.unit_id.isin(largest)].groupby(["unit_id", "k"]):
            x = x.set_index("removal")
            f = filtered.loc[(slug, uid)]
            a.append([uid, k, count(x.n_chains.iloc[0]), count(f.k_all_all), count(f.k_thiqa_up_all), show(x.before.iloc[0]),
                      *(f"{show(x.at[r, 'after'])} [{count(x.at[r, 'n_removed'])}]" for r in
                        ("chronology", "borrowed", "critic", "combined"))])
        cases.append("Largest C and named R in the case. κ is after the chronology screen. "
                     "Brackets count removed chains.\n\n" +
                     table(["Unit", "k", "Chains", "κ all", "κ trusted", "Face value", "Chronology",
                            "Borrowing", "Critic", "Combined"], a))

    summary = []
    if prefix:
        dates = corpus[corpus.removal.eq("chronology")]
        changes = dates.moves.ne("same").groupby([dates.unit, dates.k]).mean()
        summary.append("With dates alone, the common links change in "
                       f"{pct(changes['C', 2])} of clusters and {pct(changes['R', 2])} of named reports at k = 2. "
                       f"At k = 3 the shares are {pct(changes['C', 3])} and {pct(changes['R', 3])}.")
    return "\n\n".join([f"### {rule}", *summary, overview, "#### Most frequent named transitions", transition,
        f"Every unit's old and new common and partial links and removed chain IDs are in `{prefix}link_moves.parquet`. "
        f"`{prefix}chronology_units.parquet` stores recomputed units that had flagged chains, plus the worked cases. "
        "Other corpus units use their face-value κ. The dated cutoff and open κ columns follow `units.parquet`.",
        *cases])


def strata_intro():
    return ("Each screen starts with the face-value unit. The chronology screens set aside whole chains "
            "that contain a flagged adjacency. The borrowing screen applies [D220](cases/borrowing.md) to "
            "network dives around the face-value common links at the specified k. It sets aside all copies "
            "of a distinct oral route when most of its scored versions read as borrowed. The critic screen "
            "takes unambiguous exact or full corpus-version matches to a rejection in a high- or "
            "medium-confidence linked `final` case. When the case identifies a cluster, the removal applies "
            "there. Each combined screen takes the union once, then the network recomputes the book cuts and "
            "links. Dates in each retained chain use the original rules. A move is any change in the set of "
            "common-link nodes. Upstream and downstream are relative to reachability on the original oral "
            "graph. The other column includes changes in the size of a multi-link set and replacements in "
            "different branches. Version-level borrowing evidence is in `borrowing_evidence.parquet`. "
            "The cases use the worked cases' wording and reference rules within their identified clusters.")


def plain_chronology(read):
    kept = read("tightened_flagged_links")
    kappa = chronology_kappas(read, "tightened_")
    c, r = (kappa[unit, "all"] for unit in ("C", "R"))
    return ("We set aside a chain if the recorded dates leave no year for a hearing from age five "
            "and al-Mizzī does not list the assigned pair. A class gap alone never removes a chain. "
            f"The dates screen flags {count(len(kept))} links in {count(kept.sanad_id.nunique())} chains. "
            f"Counting all narrators, clusters lose {pct(1 - c[1] / c[0])} of their independent lines "
            f"and named reports lose {pct(1 - r[1] / r[0])}. Section 6 compares the rule fixed before the run.")


def chronology_conclusion(read):
    kappa = chronology_kappas(read, "tightened_")
    c, r = (kappa[unit, "all"] for unit in ("C", "R"))
    ct, rt = (kappa[unit, "thiqa_up"] for unit in ("C", "R"))
    moves = read("tightened_link_moves")
    umar = moves.query("scope == 'innama_al_amal' and unit == 'R' and companion == 5913 and removal == 'chronology'")
    umar = (umar.sort_values(["n_chains", "unit_id"], ascending=[False, True]).drop_duplicates("k").set_index("k"))
    names = {
        "r5719": "ʿAlqama", "r6796": "al-Taymī", "r8272": "Yaḥyā al-Anṣārī", "r5913": "ʿUmar",
    }

    def links(nodes):
        return ", ".join(names.get(node, node) for node in nodes) or "no common link"

    return (f"The dates screen removes {pct(1 - c[1] / c[0])} of all cluster lines and "
            f"{pct(1 - r[1] / r[0])} of named report lines. At the strictest trust threshold the losses are "
            f"{pct(1 - ct[1] / ct[0])} and {pct(1 - rt[1] / rt[0])}. For ʿUmar's largest report in the "
            f"intentions case it leaves {links(umar.at[2, 'after'])} at k = 2 and "
            f"{links(umar.at[3, 'after'])} at k = 3. These are sensitivity estimates. The dates test is a floor. "
            "Missing years can hide conflicts, and a wrong name can create one.")


def answer(chronology_conclusion):
    return f"""## 7. What changes about the paper's first answer

The network still looks like a record in which real transmission and copying account for much of the observed
growth, with weak and sometimes impossible routes alongside them. Splitting by words changes how much evidence
there is for particular explanations. No single account fits every scored test.
[Original network conclusion](network.md#14-in-plain-words).

- **Early independent lines.** At 261 AH the all-narrator ratio rises from 0.87 in G to 0.91 in C, across the
  0.90 scoring boundary. It is 0.96 in R. This changes the full-corpus P4 score in favor of progressive
  recording, although the two units give mixed P4 scores for that account in both halves. By 360 the ratios
  are close to one. The trusted lines still show no material shortfall. In the comparison over the same
  generations the trusted ratios are 0.98 in C and 1.00 in R by 261. Every trusted interval from the two
  benchmarks in both halves lies above 0.90. A claim of broad late multiplication
  in the trusted core has little support here. The companion shortfall in C is close to the boundary and
  its full-corpus score for progressive recording becomes unclear.
- **Where growth comes from.** Copies and later students at or below a common link still account for most
  classifiable later chains, including the listed chains that broke al-Ṭabarānī's claims. Above-link routes
  and newly attached companions still provide less than half of measured κ gain. High routes still have
  more distrusted narrators in R, with an unclear result in C. Changes to the law, geography and late
  appearance estimates lie within their original margins. Common links still move more than random draws
  by 261, with the all-narrator excess above the five-point margin for named R.
- **Dives.** Dives are still substantially weaker than routes through the common link, by about 23 points
  in C and 21 in R. Their dating still gives a median difference of zero years. The old majority claim
  changes. A distrusted narrator occurs on about half of C dives and fewer than half of R dives. The named
  books still have higher dive rates than their contemporaries. The rating-and-network test still misses
  its predictions, and the confirmed list sample remains below the floor.
- **How literally to read the graph.** {chronology_conclusion}

The wording studies already use clusters. Their finding that wording follows identifiable lines of transmission
still supplies the independent check. A common link identifies where the surviving graph branches. Earliest
writing, chronology flags and common links answer different questions, and the network cannot use them to
date the origin of a saying or settle the authenticity of a particular report.
[Wording](wording.md) · [Wording round 2](wording_round2.md).
"""


RERUN = ("*The scored tables were rerun on 18 December 2026 with the eight chains corrected in D269. No outcome changed. "
         "The numbers from before are in [the report at 4ab188b](https://github.com/haseeb-crescent/itibar/blob/4ab188b/reports/"
         "network_units.md). The counts in the critics’ screen moved for another reason: they read the ʿilal links as "
         "rebuilt on 16 December (D260).*")


def render(dest: Path):
    def read(name):
        return pd.read_parquet(dest / f"{name}.parquet")

    conclusion = plain_chronology(read)
    sections = ["# The network, one saying at a time", "**Post hoc robustness study**", RERUN,
                "## 1. In plain words", conclusion, mixing_tables(read), network_tables(read), scorecard(read),
                headline_table(read), "## 5. Chronology and homonyms", chronology_overview(read), date_positions(read),
                audit_tables(read, "tightened_"), audit_tables(read, ""),
                "## 6. Common links after setting aside routes", strata_intro(), compare_kappa(read),
                stray_tables(read, "tightened_"), stray_tables(read, ""), answer(chronology_conclusion(read))]
    return "\n\n".join(sections).rstrip() + "\n"


def main():
    d = paths.OUT_DIR / "network_units"
    (d / "network_units.md").write_text(render(d), encoding="utf-8")


if __name__ == "__main__":
    main()
