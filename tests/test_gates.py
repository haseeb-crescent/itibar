"""Corpus-level gates over out/records.parquet and out/chains.parquet."""

import json
import re

import pytest

pytestmark = pytest.mark.gate

DOCUMENTED_CLASSES = {"compiler_strictly_weakest", "book_role_strictly_weakest"}


def test_weakest_link_matches_max_rank(chains_table):
    """Our weakest link per chain equals sanads.max_rank for > 99% of chains
    (like-for-like: whole stored chain, as the source computes it)."""
    t = chains_table
    share = t["agree_full"].mean()
    assert share > 0.99, f"agree_full = {share:.4%}"


def test_every_derived_disagreement_is_documented(chains_table):
    """The derived chain grade excludes the compiler at pos 0 and max_rank does
    not; every resulting disagreement must fall in a documented class."""
    t = chains_table
    bad = t[~t["agree_derived"]]
    classes = set(bad["disagreement_class"].dropna())
    assert classes <= DOCUMENTED_CLASSES, classes - DOCUMENTED_CLASSES
    assert bad["disagreement_class"].notna().all()
    # and the class means what it says
    cw = bad[bad["disagreement_class"] == "compiler_strictly_weakest"]
    assert (cw["compiler_rank_no"] == cw["max_rank"]).all()
    assert (cw["weakest_rank_no_derived"] < cw["max_rank"]).all()
    br = bad[bad["disagreement_class"] == "book_role_strictly_weakest"]
    assert br["transmitter_at_pos0"].all()            # a book transmitter (and the compiler after him) excluded
    assert (br["weakest_rank_no_derived"] < br["max_rank"]).all()


def test_companion_count_within_upstream_band(records):
    """Our chain-end companion count sits within the band the upstream audit
    shows against the declared sahaba_qty: for the most-narrated groups,
    upstream's recount <= ours <= declared; corpus-wide the median ratio
    ours/declared lies inside upstream's spot-check ratio range."""
    r = records[records["status"] == "ok"]
    top = r.sort_values("repeat_qty", ascending=False).head(10)
    assert (top["companions_upstream_def"] <= top["companions_chain_end"]).all()
    assert (top["companions_chain_end"] <= top["sahaba_qty"]).all()
    lo = (top["companions_upstream_def"] / top["sahaba_qty"]).min()
    hi = (top["companions_upstream_def"] / top["sahaba_qty"]).max()
    big = r[r["sahaba_qty"] >= 10]
    med = (big["companions_chain_end"] / big["sahaba_qty"]).median()
    assert lo <= med <= max(hi, 1.0), (lo, med, hi)
    assert (big["companions_chain_end"] > big["sahaba_qty"]).mean() < 0.02
    assert (r["companions_chain_end"] >= r["companions_upstream_def"]).all()


def test_one_record_per_group(records, con):
    n = con.sql("SELECT count(*) FROM meaning_groups").fetchall()[0][0]
    assert len(records) == n
    assert records["group_id"].is_unique


def test_thresholds_keep_whole_chains(records):
    """D123: each trust threshold's graph is the merged graph of the chains in which every narrator passes, a
    subgraph of the node rule's (structure version 5). So κ never exceeds the stored node count, and both are
    nested across thresholds. Report 319 has one trusted line, through ʿUmar."""
    r = records[records["status"] == "ok"]
    ths = ("above_matruk", "saduq_up", "thiqa_up")
    for th in ths:
        assert (r[f"kappa_{th}"] <= r[f"kappa_node_{th}"]).all(), th
    for rule in ("", "node_"):
        k = r[[f"kappa_{rule}{th}" for th in ths]].astype(float)
        assert (k.diff(axis=1).iloc[:, 1:] <= 0).all().all(), rule
    g = r[r["group_id"] == 319]
    if len(g):
        g = g.iloc[0]
        assert g["kappa_saduq_up"] == g["kappa_thiqa_up"] == 1
        assert g["kappa_node_thiqa_up"] == 2                      # the splice of D110
        assert list(g["cut_vertices_thiqa_up"]) == ["r5913", "r5719", "r6796", "r8272"]


def test_thresholds_match_the_networks_attested_variant(records, con, corpus):
    """D123: structure's κ at each trust threshold is the network's `attested` κ (the chains that pass, merged by a
    bundle of their own), on every report of the fixture and on a fixed sample of the corpus's."""
    from itibar import load
    from itibar import network as N
    r = records[records["status"] == "ok"].sort_values("group_id")
    if len(r) > 400:
        r = r.iloc[::max(1, len(r) // 400)]
    by = load.chains_by_group(con, [int(g) for g in r["group_id"]])
    for row in r.itertuples():
        att = N.kappas(int(row.group_id), by[int(row.group_id)], corpus, trust="attested")
        for th in ("above_matruk", "saduq_up", "thiqa_up"):
            assert att[th][0] == getattr(row, f"kappa_{th}"), (row.group_id, th)


def test_kappa_lower_is_the_minimum_over_three_hypotheses(records):
    """kappa_lower = min(unmerged, merged, nocompat). We store nocompat and the
    name of the hypothesis attaining the minimum; the bound never exceeds kappa
    or nocompat, and nocompat (edges removed from the unmerged graph) never
    exceeds kappa."""
    r = records[records["status"] == "ok"]
    for th in ("all", "above_matruk", "saduq_up", "thiqa_up"):
        assert (r[f"kappa_lower_{th}"] <= r[f"kappa_{th}"]).all(), th
        assert (r[f"kappa_lower_{th}"] <= r[f"kappa_nocompat_{th}"]).all(), th
        assert (r[f"kappa_nocompat_{th}"] <= r[f"kappa_{th}"]).all(), th
        assert set(r[f"kappa_lower_source_{th}"]) <= {"unmerged", "merged", "nocompat"}, th
        nc = r[r[f"kappa_lower_source_{th}"] == "nocompat"]
        assert (nc[f"kappa_lower_{th}"] == nc[f"kappa_nocompat_{th}"]).all(), th
    assert (records["structure_version"] == 6).all()
    assert (records["derive_version"] == 5).all()
    # dropping only the years-incompatible links removes a subset of what nocompat drops
    for th in ("all", "above_matruk", "saduq_up", "thiqa_up"):
        assert (r[f"kappa_nocompat_{th}"] <= r[f"kappa_nocompat_years_{th}"]).all(), th
        assert (r[f"kappa_nocompat_years_{th}"] <= r[f"kappa_{th}"]).all(), th
    # thresholds are nested: a stricter threshold never raises kappa
    assert (r["kappa_above_matruk"] <= r["kappa_all"]).all()
    assert (r["kappa_saduq_up"] <= r["kappa_above_matruk"]).all()
    assert (r["kappa_thiqa_up"] <= r["kappa_saduq_up"]).all()


def test_every_zero_kappa_has_a_reason_and_none_is_other(records):
    """kappa_zero_reason is set exactly when there is no PROPHET -> book route at
    `everyone`, and every such group is explained by its chains: no chains, no
    chain ending in a companion, or a break marker in every companion-ending
    chain. `other` (a continuous chain exists yet no route) must not occur."""
    reason = records["kappa_zero_reason"]
    zero = (records["status"] == "no_chains") | (records["kappa_all"] == 0)
    assert (reason.notna() == zero).all()
    assert ((reason == "no_chains") == (records["status"] == "no_chains")).all()
    assert (reason == "other").sum() == 0, records.loc[reason == "other", "group_id"].head(10).tolist()
    nce = records[reason == "no_companion_end"]
    assert (nce["n_chains_companion_end"] == 0).all()
    bo = records[reason == "broken_only"]
    assert (bo["n_chains_companion_end"] > 0).all() and (bo["n_chains_connected"] == 0).all()
    ok = records[records["status"] == "ok"]
    assert (ok.loc[ok["n_chains_connected"] > 0, "kappa_all"] > 0).all()
    # The converse does not hold: a route can be assembled from chains broken at
    # different places (DECISIONS D31); those groups are listed in the audit, §9.
    spliced = ok[(ok["kappa_all"] > 0) & (ok["n_chains_connected"] == 0)]
    assert len(spliced) <= 0.001 * len(ok), len(spliced)


def test_cut_vertices_iff_kappa_one(records):
    r = records[(records["status"] == "ok") & (records["kappa_all"] > 0)]
    has_cut = r["n_cut_vertices"] > 0
    assert (has_cut == (r["kappa_all"] == 1)).all()
    # bypass paths are zero iff the common links form a cut
    one_cl = r[r["n_common_links"] == 1]
    cl_is_cut = [cl[0] in set(cv) for cl, cv in zip(one_cl["common_links"], one_cl["cut_vertices"])]
    assert ((one_cl["bypass_paths"] == 0).to_numpy() == cl_is_cut).all()


def test_recorded_values_are_never_overwritten(records, con):
    mg = con.sql("SELECT id AS group_id, matn_no, sahaba_qty FROM meaning_groups").df()
    m = records.merge(mg, on="group_id", suffixes=("", "_src"))
    assert (m["matn_no_group"] == m["matn_no"]).all()
    assert (m["sahaba_qty"] == m["sahaba_qty_src"]).all()


VERDICT_WORDS = re.compile(r"\b(?:weak|fabricat\w*|forged|spurious|authentic|unreliable|liar)\b", re.I)


def test_outputs_issue_no_verdict_words(records):
    """itibar reports structure and derives grades mechanically; its own text
    never uses verdict words (source labels are quoted in Arabic)."""
    for col in ("receipt", "receipt_v2", "derived_level", "status", "rule_v2_ibn_hajar", "rule_v2_ibn_al_salah",
                "divergence_v2_ibn_hajar", "number_class", "number_class_width", "gharib_cut_kind"):
        vals = records[col].dropna().astype(str)
        hits = vals[vals.str.contains(VERDICT_WORDS)]
        assert hits.empty, (col, hits.head(3).tolist())
    rc = json.loads(records.dropna(subset=["receipt"])["receipt"].iloc[0])
    assert [s["check"] for s in rc][:3] == ["chains read", "best chain selection", "chain grade"]


def test_v2_rules_are_consistent(chains_table, records):
    """Fatal chains keep their v1 code and unrepairable ones max(v1 code, 2); an upgrade
    always names an attested witness chain and its divergence class, a witness from
    another group is always a shahid; codes follow the rule; light defects and notes are
    disjoint (an 'an accepted or covered is not a defect). No agreement gate: agreement
    with the recorded grades is a reported result (reports/audit.md, section 11)."""
    t = chains_table
    for rs in ("ibn_hajar", "ibn_al_salah"):
        fatal = t[t[f"rule_v2_{rs}"] == "fatal"]
        assert (fatal[f"code_v2_{rs}"] == fatal["chain_code"]).all(), rs
        nr = t[t[f"rule_v2_{rs}"] == "not_repairable"]
        assert (nr[f"code_v2_{rs}"] == nr["chain_code"].clip(lower=2)).all(), rs
        up = t[t[f"rule_v2_{rs}"].isin(["hasan_li_ghayrihi", "sahih_li_ghayrihi"])]
        assert up[f"divergence_v2_{rs}"].notna().all(), rs
        assert up[f"witness_sanad_v2_{rs}"].notna().all(), rs        # derive.corroboration.witness: attested
        cross = t[t[f"witness_group_v2_{rs}"].notna()]
        assert (cross[f"divergence_v2_{rs}"] == "shahid").all(), rs
        assert (cross["group_id"] != cross[f"witness_group_v2_{rs}"]).all(), rs
        codes = {"sahih_li_dhatihi": 0, "sahih_li_ghayrihi": 0, "hasan_li_dhatihi": 1, "hasan_li_ghayrihi": 1,
                 "daif": 2}
        for rule, code in codes.items():
            assert (t.loc[t[f"rule_v2_{rs}"] == rule, f"code_v2_{rs}"] == code).all(), (rs, rule)
    r = records[records["status"] == "ok"]
    assert r["code_v2_ibn_hajar"].notna().all() and r["code_v2_ibn_al_salah"].notna().all()


def test_number_class_follows_its_definition(records):
    """number_class is kappa_all with the configured cut points, gharib split by whether
    a companion is among the cut vertices (gharib_cut_kind); number_class_width is read
    off min_width, gharib split by whether layer 1 is a tafarrud layer."""
    import math

    from itibar import structure
    N = structure.tawatur_n()
    r = records[records["status"] == "ok"]
    for mw, taf, nc in zip(r["min_width"], r["tafarrud_layers"], r["number_class_width"]):
        exp = structure.number_class(None if math.isnan(mw) else int(mw), list(taf) if taf is not None else [], N)
        nc = nc if isinstance(nc, str) else None
        assert nc == exp, (mw, taf, nc, exp)
    for k, nk, kind in zip(r["kappa_all"], r["number_class"], r["gharib_cut_kind"]):
        c = structure.class_of_count(int(k), N)
        nk = nk if isinstance(nk, str) else None
        if c == "gharib":
            assert nk == ("gharib_mutlaq" if kind == "companion" else "gharib_nisbi"), (k, nk, kind)
        else:
            assert nk == c, (k, nk)


def test_qarain_flags_follow_their_definitions(records):
    r = records[records["status"] == "ok"]
    assert (r["sound_distinct_routes"] == (r["kappa_saduq_up"] >= 3)).all()
    assert not r.loc[r["huffaz_chain"], "number_class"].isin(["gharib_mutlaq", "gharib_nisbi"]).any()
    assert (r.loc[r["huffaz_chain"], "n_huffaz_chains"] > 0).all()
    assert (r["in_sahihayn"] <= r["in_sahih_class"]).all()


def test_pr6_unnamed_companion_and_residue_are_consistent(records, chains_table):
    """PR 6: an unnamed companion ends his chain at a companion (the chain reaches PROPHET); splitting
    the merged node never lowers kappa; every disagreeing group has a direction and a primary tag
    among its tags, agreeing groups none; residue texts carry no verdict words."""
    r = records[records["status"] == "ok"]
    t = chains_table
    u = t[t["unnamed_companion"].fillna(False).astype(bool)]
    assert u["ends_companion"].all()
    assert u["top_unnamed"].isin(["companion", "ansar_muhajir"]).all()
    s = r[r["kappa_unnamed_split"].notna()]
    assert (s["kappa_unnamed_split"] >= s["kappa_all"]).all()
    assert (r["unnamed_companion_node"] == r["kappa_unnamed_split"].notna()).all()
    src = r["matn_no_group"]
    d = r[r["residue_disagree"] == True]  # noqa: E712
    assert (d["code_v2_ibn_hajar"] != d["matn_no_group"]).all()
    assert ((d["residue_direction"] == "stricter") == (d["code_v2_ibn_hajar"] > d["matn_no_group"])).all()
    assert all(p in list(tags) for p, tags in zip(d["residue_primary"], d["residue_tags"]))
    a = r[(r["residue_disagree"] == False) & src.between(0, 5)]  # noqa: E712
    assert a["residue_primary"].isna().all() and (a["code_v2_ibn_hajar"] == a["matn_no_group"]).all()
    for col in ("residue_primary", "residue_direction", "residue_conditional"):
        vals = r[col].dropna().astype(str)
        assert vals[vals.str.contains(VERDICT_WORDS)].empty, col


def test_pr7_residue_layers_add_up(records):
    """PR 7: the residue's three layers sum to the disagreement count, and in every disagreeing group the layers'
    signed differences add up to recorded - v2 (aggregation + chain + substance)."""
    r = records[(records["status"] == "ok") & records["matn_no_group"].between(0, 5)]
    d = r[r["residue_disagree"] == True]  # noqa: E712
    assert d["residue_layer"].isin(["aggregation", "chain", "substance"]).all()
    assert d["residue_layer"].value_counts().sum() == len(d)
    tot = d["residue_d_aggregation"] + d["residue_d_chain"] + d["residue_d_substance"]
    assert (tot == d["matn_no_group"] - d["code_v2_ibn_hajar"]).all()
    assert (d["residue_d_aggregation"] == d["matn_no_group"] - d["matn_no_best_chain"]).all()
    assert (d["residue_d_substance"] == d["code_source_template"] - d["code_v2_ibn_hajar"]).all()


def test_pr7_every_claim_span_is_in_its_hadith_text(con):
    """PR 7: every parsed claim's quoted span is a substring of its hadith text, at its offsets."""
    from itibar import paths, verdicts
    import pandas as pd
    p = verdicts.out_path()
    if not p.exists():
        pytest.skip(f"no {p} (run `make verdicts`)")
    v = pd.read_parquet(p, columns=["hadith_id", "span", "span_start", "span_end"])
    if not len(v):
        return
    con.execute("CREATE OR REPLACE TEMP TABLE _vh AS SELECT unnest(?::BIGINT[]) AS hid", [sorted(set(v["hadith_id"]))])
    nass = dict(con.sql("SELECT id, nass FROM hadiths WHERE id IN (SELECT hid FROM _vh)").fetchall())
    bad = [(h, s) for h, s, a, b in zip(v["hadith_id"], v["span"], v["span_start"], v["span_end"])
           if s not in (nass.get(h) or "") or (nass.get(h) or "")[int(a):int(b)] != s]
    assert not bad, bad[:5]


# ---------------------------------------------------------------- the network over time (docs/prompts/network.md)

@pytest.fixture(scope="session")
def network():
    """out/network's default tables (the variants are not needed for the gates)."""
    import pandas as pd

    from itibar import network as N
    d = N.out_dir()
    if not (d / "units.parquet").exists():
        pytest.skip(f"no {d} (run `make network`)")
    return {t: pd.read_parquet(d / f"{t}.parquet") for t in N.TABLES}


def test_network_every_chain_has_a_first_written_year_or_a_reason(network, chains_table):
    c = network["chains"]
    assert set(c["sanad_id"]) == set(chains_table["sanad_id"]) and c["sanad_id"].is_unique
    dated = c["first_written"].notna()
    assert c.loc[~dated, "undated_reason"].notna().all() and c.loc[dated, "undated_reason"].isna().all()
    assert set(c["written_basis"]) <= {"book", "addition", "undated"}


def test_network_every_book_is_dated_or_has_a_reason(con):
    import pandas as pd

    from itibar import paths, timeline as T
    b = pd.read_parquet(paths.OUT_DIR / "books.parquet")
    assert set(b["book_id"]) == {r[0] for r in con.execute("SELECT id FROM books").fetchall()}
    assert (b["year"].notna() ^ b["undated_reason"].notna()).all()
    cited = T.cited()["cited"]
    corrected = b[b["correction"].notna()]
    assert set(corrected["book_id"]) == set(cited)
    have = {json.loads(x)["key"] for x in
            (paths.ROOT / "lists/source/network_quotes.jsonl").read_text(encoding="utf-8").splitlines()}
    for bid, e in cited.items():
        assert set(e["quotes"]) <= have, (bid, e["quotes"])
        assert e["quotes"] or e.get("basis") in ("rawis", "edition"), f"book {bid} is corrected with no source"


def test_network_join_classes_partition_the_later_chains(network):
    from itibar import network as N
    c, j, u = network["chains"], network["joins"], network["units"]
    g = u[u["unit"] == "G"].set_index("group_id")["earliest"]
    later = c[c["first_written"].notna() & (c["first_written"] > c["group_id"].map(g))]
    jg = j[j["unit"] == "G"]
    assert set(jg["sanad_id"]) == set(later["sanad_id"]) and jg["sanad_id"].is_unique
    assert set(j["cls"]) | set(j["cls_departure"]) <= set(N.CLASSES)
    assert not j.duplicated(["unit", "group_id", "companion", "sanad_id"]).any()
    assert not j.loc[j["unit"] == "K", "cls"].isin(["d", "e"]).any()      # a new companion exists only in a group


def test_network_oral_common_links_are_full_ones_or_explained(network):
    """The brief's gate (oral-only common links are a subset of all common links) cannot hold as written: without
    book copying the next man down can become the uppermost. Each exception has one of three named reasons, and
    unambiguous passages (same_link) never make a branch the full bundle lacks (D116)."""
    from itibar import network as N
    d, x = network["links"], network["exceptions"]
    d = d[d["unit"] == "G"]
    pairs = {v: set(zip(g["group_id"], g["node"])) for v, g in d.groupby("variant")}
    for rule, variant in (("report", "base"), ("same_link", "same_link")):
        e = x[x["rule"] == rule] if len(x) else x
        listed = set(zip(e["group_id"], e["node"])) if len(x) else set()
        assert pairs.get(variant, set()) - pairs.get("full", set()) == listed
    if len(x):
        assert set(x["reason"]) <= set(N.EXCEPTIONS)
        assert not ((x["rule"] == "same_link") & (x["reason"] == "made_by_cut")).any()


def test_network_kappa_over_time_reconciles_with_the_records(network, records):
    import pandas as pd

    from itibar import network as N
    r = records[records["status"] == "ok"].set_index("group_id")
    missing = [c for c in N.record_columns() if c not in r.columns]
    assert not missing, f"records lack {missing} (run `make network` after `make bundles`)"
    g = network["units"]
    g = g[g["unit"] == "G"].set_index("group_id")
    nothing_undated = (g["n_dated"] == g["n_chains"]).reindex(r.index)
    for t in N.load_thresholds():
        cols = [f"kappa_{t}_by_{c}" for c in N.cutoffs()] + [f"kappa_{t}_dated"]
        k = r[cols].astype("Int64").astype(float)
        assert (k.diff(axis=1).iloc[:, 1:] >= 0).all().all(), f"κ falls as books are added at {t}"
        # the network's thresholds drop narrators (its committed rule); the records keep that count beside their own
        same = r["kappa_all" if t == "all" else f"kappa_node_{t}"].astype(float) == k[f"kappa_{t}_dated"]
        assert same[nothing_undated].all(), f"κ_{t} over all dated books differs from the record"
    a = r[[f"kappa_{t}_dated" for t in N.load_thresholds()]].astype(float)
    assert (a.diff(axis=1).iloc[:, 1:] <= 0).all().all()                    # thresholds are nested
    assert (r["earliest_attestation"].notna() == (r["n_dated_chains"] > 0)).all()
    counts = r[[f"n_join_{c}" for c in N.CLASSES]].sum().sum()
    assert counts == (network["joins"]["unit"] == "G").sum()
    assert pd.isna(records.loc[records["status"] != "ok", "earliest_attestation"]).all()


def test_network_draws_are_like_for_like(network):
    d = network["draws"]
    if not len(d):
        pytest.skip("no report is large enough for the benchmark")
    assert ((d["n_early"] > 0) & (d["n_early"] < d["n_routes"])).all()
    for t in ("all", "thiqa_up"):
        # κ of the early routes cannot exceed κ of every route, nor the number of routes drawn
        assert (d[f"k_early_{t}"] <= d["n_early"]).all() and (d[f"k_draws_{t}"] <= d["n_early"] + 1e-9).all()


def test_network_every_prediction_is_scored(con, network):
    """Every test of the committed predictions gets a mechanical score for each account (on the fixture, many
    are `too few`)."""
    import pandas as pd

    from itibar import load, network_report as R, network_stats as S, paths
    corpus = load.corpus(con)
    books = pd.read_parquet(paths.OUT_DIR / "books.parquet").set_index("book_id")
    run = S.Run("default", network, S.report_meta(con), S.narrator_table(con, corpus), books,
                list(corpus.scale.thresholds))
    stats, scores = S.evaluate(run)
    assert {s["test"] for s in scores} == set(R.predictions()) == {f"P{i}" for i in range(1, 14)}
    assert {s["score"] for s in scores} <= {"met", "not met", "unclear", "mixed", "too few", "none"}
    assert all({s["account"] for s in scores if s["test"] == t} == {"S", "R", "C"} for t in R.predictions())
    for s in stats:                                                          # an interval contains its point
        if s["lo"] == s["lo"] and s["hi"] == s["hi"] and "median" not in s["stat"]:
            assert s["lo"] - 1e-9 <= s["point"] <= s["hi"] + 1e-9 or s["n"] < 30, s
