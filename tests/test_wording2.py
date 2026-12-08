"""3b round 2 (docs/prompts/wording2.md; DECISIONS D174-)."""
from itibar.wording2 import split


def test_split_is_fixed_by_seed_and_group():
    c = split.cfg()
    forced = frozenset(int(g) for g in c["split_forced_held_out"])
    a = [split.half_of(g, c["split_seed"], forced) for g in range(200)]
    b = [split.half_of(g, c["split_seed"], forced) for g in range(200)]
    assert a == b
    assert 70 < sum(x == split.DEV for x in a) < 130          # about half
    other = [split.half_of(g, c["split_seed"] + 1, forced) for g in range(200)]
    assert other != a                                          # the seed decides


def test_gold_groups_are_held_out():
    c = split.cfg()
    forced = frozenset(int(g) for g in c["split_forced_held_out"])
    assert {319, 112, 6898, 177, 50} <= forced
    for g in forced:
        assert split.half_of(g, c["split_seed"], forced) == split.HELD
    df = split.assignment([1, 2, 3, 319, 50])
    assert set(df.loc[df["forced"], "group_id"]) == {319, 50}


# ---------------------------------------------------------------- step 2: the measurements (D178)

def test_alternation_keys_from_form_to_shape():
    from itibar.text import normalize as N
    from itibar.wording2 import measure as M
    a, b = N.normalize_text("بالنيات"), N.normalize_text("بالنية")
    pair, stems, lemmas, shape = M.pair_keys(a, b)
    assert pair == "|".join(sorted((a, b)))
    assert M.pair_keys(b, a) == (pair, stems, lemmas, shape)        # unordered
    assert shape.startswith("~")                                     # one word against one of the same lemma
    # a word against nothing: no shape; its keys still recur
    p2 = M.pair_keys(N.normalize_text("لدنيا"), N.normalize_text("دنيا"))
    assert p2[1] == "|".join(sorted(("", N.stem(N.normalize_text("دنيا"))[1]))) or p2[1].count("|") == 1


def test_span_counts_consensus_words_only():
    from itibar.wording2 import measure as M
    assert M._span(1, 1) == 1 and M._span(1, 5) == 3                # odd columns are consensus words
    assert M._span(2, 2) == 0 and M._words_in(2, 2) == 1             # an addition between two words
    assert M._span(2, 4) == 1


def test_four_gametes():
    import pandas as pd
    from itibar.wording2 import measure as M
    # five members, three informative sites: s1 and s2 nest (compatible); s3 cuts across s1 (all four gametes)
    st = {"s1": [1, 1, 0, 0, 0], "s2": [1, 1, 1, 0, 0], "s3": [1, 0, 1, 0, 1]}
    rows = pd.DataFrame([{"site_id": s, "cluster_id": "c", "family": 1, "version_id": v, "reading_id": x}
                         for s, xs in st.items() for v, x in enumerate(xs)])
    sites = pd.DataFrame({"site_id": list(st), "n_dev": [2, 3, 3], "n_cov": [5, 5, 5]})
    c = M.compatibility(rows, sites).set_index("site_id")
    assert c.loc["s1", "tested"] == 2 and c.loc["s1", "incompatible"] == 1
    assert c.loc["s2", "incompatible"] == 1 and c.loc["s3", "incompatible"] == 2


# ---------------------------------------------------------------- step 3: the slot simulator (bench v4, D179)

SEED = "يتزوجها الاعمال بالنيات امري"


def _gen(**kw):
    from itibar import bench as B
    p = {"pairs": {"substitution": []}, "traditions": [{"seed_text": SEED}], "rates": {c: 0.0 for c in B.CLASSES},
         "stock": {"يتزوجها": [["ينكحها", 5], ["يصيبها", 1]], "الاعمال": [["", 3]], "بالنيات": [["بالنيه", 2]]}}
    spec = B.Spec(version=4, slots=True, **kw)
    return B, B.Gen(p, 7, spec)


def test_slots_switch_among_stock_forms_and_back():
    B, g = _gen(invariant=0.0, tail=0.5, stock_rate=0.5, alts=3)
    seed = [B.Tok(w, g.tid()) for w in SEED.split()]
    g.set_slots("t", seed)
    assert g.slot_rate["t"][3] == 0                                  # «امري» has no stock form: it never switches
    assert [w for w, _ in g.slot_alts["t"][0]] == ["يتزوجها", "ينكحها", "يصيبها"]     # its own form first
    toks = seed
    for k in range(200):
        toks = g.mutate(toks, 1.0, f"n{k}", "t")
    sw = [m for m in g.mutations if m["cls"] == "stock"]
    assert sw and any(m["back"] for m in sw)                          # a switch can go back to the seed's form
    ids = {i for alts in g.slot_alts["t"] for _, i in alts}
    for m in sw:                                                      # a form keeps one id wherever it is chosen
        assert m["new"][0] in ids
    assert toks[3].id == seed[3].id


def test_invariant_words_never_switch_and_pull_restores():
    B, g = _gen(invariant=1.0, stock_rate=1.0)
    seed = [B.Tok(w, g.tid()) for w in SEED.split()]
    g.set_slots("t", seed)
    assert not g.slot_rate["t"].any()
    assert [t.id for t in g.mutate(seed, 5.0, "n", "t")] == [t.id for t in seed]
    B, g = _gen(invariant=0.0, stock_rate=1.0, pull=1.0)
    seed = [B.Tok(w, g.tid()) for w in SEED.split()]
    g.set_slots("t", seed)
    moved = g.mutate(seed, 3.0, "n", "t")
    assert g.pull_back(moved, 150, "n/book", "t") == moved           # before PULL_FROM: no pull
    back = g.pull_back(moved, B.PULL_FROM + 100, "n/book", "t")       # a century after: every switched word back
    assert [t.id for t in back] == [t.id for t in seed]


def test_polygenesis_switches_at_the_leaf_only():
    B, g = _gen(invariant=0.0, stock_rate=0.5, polygenesis=True)
    seed = [B.Tok(w, g.tid()) for w in SEED.split()]
    g.set_slots("t", seed)
    assert [t.id for t in g.mutate(seed, 5.0, "n", "t")] == [t.id for t in seed]    # nothing inherited on edges
    leaves = [g.leaf_switch(seed, 6, f"leaf{k}", "t") for k in range(50)]
    assert any([t.id for t in x] != [t.id for t in seed] for x in leaves)            # each line switches on its own
    assert all(m["cls"] == "stock" and m["node"].endswith(tuple("0123456789")) for m in g.mutations)


# ---------------------------------------------------------------- step 4: the credit rule (D181)

def test_strand_credit_is_shared_equally_and_opportunities_alike():
    import pandas as pd
    from itibar.wording2 import credit
    # one opportunity: the strand 1 -> 2 -> 3 (teacher 1 has another line; 2 and 3 have one student each)
    opps = pd.DataFrame([{"cluster_id": "c", "node": "9/1", "narrator": 1, "strand": [2, 3], "n_desc": 4,
                          "book_share": 0.0, "words": 10.0}])
    # an entry whose carriers part below narrator 3: entry node 9/1/2/3, strand above it 2, 1
    entries = pd.DataFrame([{"cluster_id": "c", "node": "9/1/2/3", "strand": [2, 1], "placed": "entry",
                             "mode": False, "cls": "addition", "site_id": "s", "reading_id": 1}])
    es = credit.entry_shares(entries, opps, {"addition": 1.0})
    assert sorted(es["narrator"]) == [1, 2, 3] and abs(es["share"].sum() - 1) < 1e-9
    os_ = credit.opp_shares(opps)
    assert sorted(os_["narrator"]) == [1, 2, 3] and abs(os_["share"].sum() - 1) < 1e-9
    # an entry on a strand that is no opportunity (no sibling line at its top) is not counted
    entries2 = entries.assign(node="8/5/6", strand=[[5]])
    assert not len(credit.entry_shares(entries2, opps, {"addition": 1.0}))


def test_tellingness_multipliers():
    import pandas as pd
    from itibar.wording2 import instrument
    t = pd.DataFrame({"recurrence": [1, 100, 1, 1], "incompat_share": [0.0, 0.0, 0.5, float("nan")],
                      "change_rate": [0.2, 0.2, 0.2, 0.6]})
    m = instrument.multipliers(t, 1.0, 1.0, 1.0)
    assert abs(m.mean() - 1) < 1e-9
    assert m[1] < m[0] and m[2] < m[0] and m[3] > m[0]          # stock, conflicting, meaning-changing
    assert (instrument.multipliers(t, 0.0, 0.0, 0.0) == 1).all()


def test_q7_peers_and_ratio(tmp_path):
    import numpy as np
    import pandas as pd
    from itibar.wording2 import q7
    # six listed wording men at rate 0.5 against peers at 1.0, all in tabaqa 3; one peer elsewhere is not a peer
    rows = [{"narrator": i, "opps": 10.0, "tabaka": 3, "rate": 0.5, "rate_stock": 0.5, "rate_telling": 0.5,
             "meaning_share": 0.2, "measured": True} for i in range(1, 7)]
    rows += [{"narrator": 100 + i, "opps": 10.0, "tabaka": 3, "rate": 1.0, "rate_stock": 1.0, "rate_telling": 1.0,
              "meaning_share": 0.4, "measured": True} for i in range(6)]
    rows += [{"narrator": 200, "opps": 10.0, "tabaka": 7, "rate": 9.0, "rate_stock": 9.0, "rate_telling": 9.0,
              "meaning_share": 0.9, "measured": True}]
    t = pd.DataFrame(rows)
    p = tmp_path / "q7.yaml"
    p.write_text("wording:\n" + "".join(f"  - {{rawi_id: {i}}}\n" for i in range(1, 7)) + "meaning: []\n",
                 encoding="utf-8")
    region = {i: "kufa" for i in range(1, 7)} | {100 + i: ("kufa" if i < 3 else "basra") for i in range(6)}
    pe = q7.peers(t, {1, 2, 3, 4, 5, 6}, region)
    assert pe[1] == [100, 101, 102]                       # same tabaqa and region
    region2 = region | {1: "mecca"}
    assert sorted(q7.peers(t, {1, 2, 3, 4, 5, 6}, region2)[1]) == list(range(100, 106))   # tabaqa alone
    out = q7.score(t, region, p)
    assert abs(out["estimates"]["wording"]["R"]["point"] - 0.5) < 1e-9
    assert abs(out["estimates"]["wording"]["dm"]["point"] + 0.2) < 1e-9
    c = [x for x in out["predictions"] if x["account"] == "C"][0]
    assert c["score"] == "met"
    s = [x for x in out["predictions"] if x["account"] == "S"][0]
    assert s["score"] == "too few"                         # the meaning list is empty
    assert np.isnan(out["estimates"]["wording_over_meaning"]["point"])


def test_slot_map_frame_and_slots():
    from collections import Counter
    from itibar.wording2 import slotmap
    # two branches A = (1, 2), B = (3, 4) over words 0..9; site s1 (word 2) uniform in both, alike; s2 (word 5)
    # uniform in both, different; s3 (word 7) varies inside A, majority alike
    span = {"s1": (5, 5), "s2": (11, 11), "s3": (15, 15)}
    rd = {1: {"s1": 0, "s2": 0, "s3": 0}, 2: {"s1": 0, "s2": 0, "s3": 0},
          3: {"s1": 0, "s2": 1, "s3": 0}, 4: {"s1": 0, "s2": 1, "s3": 1}}
    rng = {x: (0, 9) for x in rd}
    c = slotmap._pair([1, 2], [3, 4], rd, span, rng)
    assert c == Counter(pairs=1, frame=9, frame_same=8, slot=1, slot_same=1)
