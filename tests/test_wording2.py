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
