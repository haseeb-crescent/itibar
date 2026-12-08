"""What varies, from the texts alone (round 2, step 2; DECISIONS D178-).

Every measurement here reads the text layer's family-level sites, book dates and the meaning labels; none reads a
chain. They run on both halves of the split (chain-blind work, D174), and the same code measures a simulated world
(`summaries`), so the simulator is fitted to exactly what is measured on the corpus.

Outputs (out/wording2/):

  slots.parquet          one row per family-level site (a variable place): how many members cover it, how many
                         readings, how many members leave the family's majority reading, its width in consensus
                         words; with each family's consensus length the frame (places that never vary) follows
  lexicon.parquet        one row per alternation (a minority reading against its site's majority reading, as an
                         unordered pair of comparison forms), with its more general keys (the differing words'
                         stems, their lemmas, the shape of a change inside one lemma): in how many sites, clusters
                         and meaning groups each occurs, its class, and the share of its labelled items whose
                         sense changes (two-family labels, `itibar.text.labels`)
  compatibility.parquet  one row per informative family-level site: the four-gamete test against every other
                         informative site of its family that at least COMPAT_MIN members cover both
  telling.parquet        one row per informative reading at every level: the ingredients of its tellingness weight
                         (class reliability, recurrence, four-gamete conflict, meaning change; `telling_inputs`)
  vulgate.parquet        one row per member version: its share of covered family sites where it has the majority
                         reading, its family's mean, and its book's date and collection
  measure.json           the distributions and the chain-blind summaries (`summaries`)

    python -m itibar.wording2.measure            # all of it, on the corpus
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from itibar import paths
from itibar.text import normalize as N

OUT = paths.OUT_DIR / "wording2"
COMPAT_MIN = 4              # members covering both sites of a pair for the four-gamete test
STOCK_GROUPS = 3            # an alternation found in this many meaning groups or more is stock (D178)
MIN_FAMILY = 3              # families of this many members or more are measured
TOP_SHARE = 0.10            # concentration: the share of variation in this top share of places


# ---------------------------------------------------------------- reading the sites

def family_sites(out_dir: Path, versions: set | None = None) -> pd.DataFrame:
    """Covered rows of family-level sites in families of MIN_FAMILY members or more: one row per site x member."""
    t = pq.read_table(out_dir / "sites.parquet",
                      columns=["site_id", "cluster_id", "version_id", "coverage", "reading_id", "reading_cmp", "cls",
                               "size", "col_from", "col_to", "family", "level"],
                      filters=[("level", "=", "family"), ("coverage", "=", "covered")])
    t = t.drop(["level", "coverage"])
    if versions is not None:
        t = t.filter(pc.is_in(t.column("version_id"), pa.array(sorted(versions), pa.int64())))
    df = t.to_pandas(strings_to_categorical=True)
    fam = family_table(out_dir, versions)
    keep = set(zip(fam.loc[fam["members"] >= MIN_FAMILY, "cluster_id"], fam.loc[fam["members"] >= MIN_FAMILY,
                                                                                    "family"]))
    k = pd.Series(list(zip(df["cluster_id"].astype(str), df["family"].astype(int))), index=df.index).isin(keep)
    return df[k.to_numpy()].reset_index(drop=True)


def family_table(out_dir: Path, versions: set | None = None) -> pd.DataFrame:
    """One row per (cluster, family): members (aligned text members) and the consensus length in words."""
    cov = pq.read_table(out_dir / "coverage.parquet",
                        columns=["version_id", "cluster_id", "family", "consensus_len", "n_aligned"]).to_pandas()
    if versions is not None:
        cov = cov[cov["version_id"].isin(versions)]
    cov = cov[cov["family"].notna()]
    g = cov.groupby(["cluster_id", "family"], observed=True)
    out = g.agg(members=("version_id", "size"), L=("consensus_len", "max"), aligned=("n_aligned", "sum")).reset_index()
    out["family"] = out["family"].astype(int)
    return out


def group_of(out_dir: Path) -> dict[str, int]:
    u = pq.read_table(out_dir / "units.parquet", columns=["cluster_id", "group_id"]).to_pandas().dropna()
    return dict(zip(u["cluster_id"], u["group_id"].astype(int)))


def _span(col_from: int, col_to: int) -> int:
    """Consensus words a site spans (odd columns); none for a site between two words (an addition)."""
    lo = col_from + (1 - col_from % 2)
    return (col_to - lo) // 2 + 1 if col_to >= lo else 0


def _words_in(col_from: int, col_to: int) -> int:
    """Places a site takes: the consensus words it spans, at least one (a site between two words is one place)."""
    return max(1, _span(col_from, col_to))


def site_table(rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per site: members covering it, readings, members off the majority; per (site, reading): its count, form,
    class, size."""
    r = rows.groupby(["site_id", "reading_id"], observed=True).agg(
        n=("version_id", "size"), cmp=("reading_cmp", "first"), cls=("cls", "first"), size=("size", "first"),
        cluster_id=("cluster_id", "first"), family=("family", "first")).reset_index()
    r = r[r["n"] > 0]
    s = rows.groupby("site_id", observed=True).agg(
        cluster_id=("cluster_id", "first"), family=("family", "first"), n_cov=("version_id", "size"),
        n_readings=("reading_id", "nunique"), col_from=("col_from", "min"), col_to=("col_to", "max")).reset_index()
    dev = rows[rows["reading_id"] >= 1].groupby("site_id", observed=True).size()
    s["n_dev"] = s["site_id"].map(dev).fillna(0).astype(int)
    s = s[s["n_readings"] >= 2].copy()
    s["places"] = [_words_in(a, b) for a, b in zip(s["col_from"], s["col_to"])]
    s["span"] = [_span(a, b) for a, b in zip(s["col_from"], s["col_to"])]
    s["dev_rate"] = s["n_dev"] / s["n_cov"]
    major = r[r["reading_id"] == 0].set_index("site_id")["cmp"].astype(str)
    s["major"] = s["site_id"].map(major).fillna("")
    r = r[r["site_id"].isin(set(s["site_id"]))].reset_index(drop=True)
    for c in ("site_id", "cluster_id"):
        s[c] = s[c].astype(str)
        r[c] = r[c].astype(str)
    return s.reset_index(drop=True), r


# ---------------------------------------------------------------- the stock lexicon

_NO_STEM = {N.normalize_text(w) for w in ("الله", "اللهم", "الا", "الي", "التي", "الذي", "الذين")}
_LEMMA: dict[str, str] = {}


def lemma_of(w: str) -> str:
    """A comparison form's lemma (`morph.parquet`, lex_cmp), else its stem."""
    if not _LEMMA:
        p = paths.OUT_DIR / "morph.parquet"
        if p.exists():
            d = pq.read_table(p, columns=["cmp", "lex_cmp"]).to_pydict()
            _LEMMA.update((c, lx) for c, lx in zip(d["cmp"], d["lex_cmp"]) if lx)
        _LEMMA.setdefault("", "")
    return _LEMMA.get(w) or (w if w in _NO_STEM else N.stem(w)[1])


def _diff(a: str, b: str) -> tuple[list[str], list[str]]:
    wa, wb = Counter(a.split()), Counter(b.split())
    return sorted((wa - wb).elements()), sorted((wb - wa).elements())


def _shape(x: str, y: str) -> str:
    """Two forms of one lemma: what changes once their common start and end are off («نيه/نيات» -> «ه>ات»)."""
    i = 0
    while i < min(len(x), len(y)) and x[i] == y[i]:
        i += 1
    j = 0
    while j < min(len(x), len(y)) - i and x[-1 - j] == y[-1 - j]:
        j += 1
    u, v = sorted((x[i:len(x) - j], y[i:len(y) - j]))
    return f"~{u}>{v}"


def pair_keys(a: str, b: str) -> tuple[str, str, str, str]:
    """An alternation's keys, from the most to the least specific: the unordered pair of forms; of the differing
    words' stems (proclitics off: «دنيا/لدنيا»); of their lemmas («ينكحها/يتزوجها» -> «انكح/تزوج»); and, for one word
    against one word of the same lemma, the shape of the change («بالنية/بالنيات» -> «ه>ات»), else empty."""
    x, y = sorted((a, b))
    da, db = _diff(a, b)
    sa = " ".join(sorted(w if w in _NO_STEM else N.stem(w)[1] for w in da))
    sb = " ".join(sorted(w if w in _NO_STEM else N.stem(w)[1] for w in db))
    la = " ".join(sorted(lemma_of(w) for w in da))
    lb = " ".join(sorted(lemma_of(w) for w in db))
    shape = ""
    if len(da) == 1 and len(db) == 1 and la == lb and la:
        shape = _shape(N.stem(da[0])[1], N.stem(db[0])[1])
    u, v = sorted((sa, sb))
    p, q = sorted((la, lb))
    return f"{x}|{y}", f"{u}|{v}", f"{p}|{q}", shape


def labelled_pairs() -> tuple[dict[str, Counter], dict[tuple[str, str], Counter]]:
    """Two-family labels (D141-D144) per form pair, and per (class, size bin); `unsure` left out."""
    from itibar.text import labels as LB
    items = LB.read_items()
    fin = LB.final_labels()
    by_pair: dict[str, Counter] = defaultdict(Counter)
    by_cls: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for k, f in fin.items():
        it = items.get(k)
        if it is None or len(f["families"]) < 2 or f["label"] == "unsure":
            continue
        by_pair[pair_keys(it["a"] or "", it["b"] or "")[0]][f["label"]] += 1
        by_cls[(it["cls"], size_bin(it["size"]))][f["label"]] += 1
    return by_pair, by_cls


def size_bin(n) -> str:
    n = int(n or 0)
    return "1" if n <= 1 else "2-3" if n <= 3 else "4+"


def lexicon(sites: pd.DataFrame, readings: pd.DataFrame, groups: dict[str, int]) -> pd.DataFrame:
    """Every alternation: a minority reading against its site's majority reading."""
    major = dict(zip(sites["site_id"], sites["major"]))
    m = readings[readings["reading_id"] >= 1]
    keys = [pair_keys(major[s], str(c) if c == c else "") for s, c in zip(m["site_id"], m["cmp"])]
    m = m.assign(pair=[k[0] for k in keys], stems=[k[1] for k in keys], lemmas=[k[2] for k in keys],
                 shape=[k[3] for k in keys], group_id=m["cluster_id"].map(groups))
    by_pair, by_cls = labelled_pairs()
    out = m.groupby("pair").agg(stems=("stems", "first"), lemmas=("lemmas", "first"), shape=("shape", "first"),
                                sites=("site_id", "nunique"),
                                clusters=("cluster_id", "nunique"), groups=("group_id", "nunique"),
                                holders=("n", "sum"), cls=("cls", lambda x: Counter(map(str, x)).most_common(1)[0][0]),
                                size=("size", "max")).reset_index()
    for key, col in (("stems", "stem_groups"), ("lemmas", "lemma_groups"), ("shape", "shape_groups")):
        g = m[m[key] != ""].groupby(key)["group_id"].nunique()
        out[col] = out[key].map(g).fillna(0).astype(int)
    out["recurrence"] = out[["groups", "stem_groups", "lemma_groups", "shape_groups"]].max(axis=1)
    lab = [by_pair.get(p, Counter()) for p in out["pair"]]
    out["labelled"] = [c["changed"] + c["same"] for c in lab]
    out["changed"] = [c["changed"] for c in lab]
    cls_rate = {k: (c["changed"] / (c["changed"] + c["same"])) for k, c in by_cls.items() if c["changed"] + c["same"]}
    out["change_rate"] = [(c["changed"] / (c["changed"] + c["same"])) if c["changed"] + c["same"] >= 3 else
                          cls_rate.get((cl, size_bin(sz)), np.nan) for c, cl, sz in zip(lab, out["cls"], out["size"])]
    out["change_basis"] = ["pair" if c["changed"] + c["same"] >= 3 else "class" for c in lab]
    out["stock"] = out["recurrence"] >= STOCK_GROUPS
    return out.sort_values(["groups", "pair"], ascending=[False, True]).reset_index(drop=True)


# ---------------------------------------------------------------- compatibility (four gametes)

def compatibility(rows: pd.DataFrame, sites: pd.DataFrame, by: tuple = ("cluster_id", "family")) -> pd.DataFrame:
    """Per informative site (two or more members off the majority, two or more on it): the four-gamete test against
    every other informative site of its family (or of whatever `by` groups: the cluster, for cluster-level sites)
    that COMPAT_MIN members or more cover both. Binary characters: the majority reading against any other."""
    inf = sites[(sites["n_dev"] >= 2) & (sites["n_cov"] - sites["n_dev"] >= 2)]
    keep = set(inf["site_id"])
    r = rows[rows["site_id"].astype(str).isin(keep)]
    out = []
    for _, g in r.groupby(list(by), observed=True, sort=True):
        sids = sorted(set(g["site_id"].astype(str)))
        if len(sids) < 2:
            if sids:
                out.append((sids[0], 0, 0))
            continue
        vids = sorted(set(g["version_id"]))
        vi = {v: i for i, v in enumerate(vids)}
        si = {s: i for i, s in enumerate(sids)}
        one = np.zeros((len(vids), len(sids)), np.float32)
        zero = np.zeros_like(one)
        rr = g["site_id"].astype(str).map(si).to_numpy()
        vv = g["version_id"].map(vi).to_numpy()
        dv = (g["reading_id"].to_numpy() >= 1)
        one[vv[dv], rr[dv]] = 1
        zero[vv[~dv], rr[~dv]] = 1
        cov = one + zero
        both = cov.T @ cov
        g11, g10, g01, g00 = one.T @ one, one.T @ zero, zero.T @ one, zero.T @ zero
        bad = (g11 > 0) & (g10 > 0) & (g01 > 0) & (g00 > 0)
        tested = both >= COMPAT_MIN
        np.fill_diagonal(tested, False)
        bad &= tested
        for s, i in si.items():
            out.append((s, int(tested[i].sum()), int(bad[i].sum())))
    df = pd.DataFrame(out, columns=["site_id", "tested", "incompatible"])
    df["share"] = np.where(df["tested"] > 0, df["incompatible"] / df["tested"].clip(lower=1), np.nan)
    return df


# ---------------------------------------------------------------- the tellingness inputs

def telling_inputs(out_dir: Path, lex: pd.DataFrame, versions: set | None = None) -> pd.DataFrame:
    """Per informative reading at every level (family, cluster, pair): the four ingredients of its tellingness
    weight (step 2), all from the texts: its class and the class's reliability on the bench (config/wording.yaml);
    the recurrence of its alternation against the site's reading 0 (meaning groups, the most general key the lexicon
    has: form, stems, lemmas or shape; 1 where the lexicon has none of them); its site's four-gamete conflict share
    (within its family, or within the cluster for a cluster or pair site; NaN where untested); and the share of its
    alternation's labelled items whose sense changes (its own pair where three or more are labelled, else its class
    and size)."""
    import yaml
    t = pq.read_table(out_dir / "sites.parquet",
                      columns=["site_id", "cluster_id", "version_id", "coverage", "reading_id", "reading_cmp", "cls",
                               "size", "col_from", "col_to", "family", "level"],
                      filters=[("coverage", "=", "covered")]).drop(["coverage"])
    if versions is not None:
        t = t.filter(pc.is_in(t.column("version_id"), pa.array(sorted(versions), pa.int64())))
    rows = t.to_pandas(strings_to_categorical=True)
    rows = rows[rows["reading_id"].notna()]
    rows["reading_id"] = rows["reading_id"].astype(int)
    rows["family"] = rows["family"].fillna(-1).astype(int)
    rows["unit"] = np.where(rows["level"].astype(str) == "family", rows["family"], -1)
    s, r = site_table(rows)
    s = s.merge(rows.groupby("site_id", observed=True)["level"].first().astype(str).rename("level"),
                left_on="site_id", right_index=True, how="left")
    comp = compatibility(rows, s, by=("cluster_id", "unit"))
    m = r[r["reading_id"] >= 1].copy()
    major = dict(zip(s["site_id"], s["major"]))
    keys = [pair_keys(major[x], str(c) if c == c else "") for x, c in zip(m["site_id"], m["cmp"])]
    look = [dict(zip(lex[k], lex[c])) for k, c in (("pair", "groups"), ("stems", "stem_groups"),
                                                   ("lemmas", "lemma_groups"), ("shape", "shape_groups"))]
    m["recurrence"] = [max([1] + [d.get(k, 0) for d, k in zip(look, kk) if k]) for kk in keys]
    m["pair"] = [k[0] for k in keys]
    rate = dict(zip(lex["pair"], lex["change_rate"]))
    basis = dict(zip(lex["pair"], lex["change_basis"]))
    _, by_cls = labelled_pairs()
    cls_rate = {k: (c["changed"] / (c["changed"] + c["same"])) for k, c in by_cls.items() if c["changed"] + c["same"]}
    m["change_rate"] = [rate.get(p, cls_rate.get((str(cl), size_bin(sz)), np.nan))
                        for p, cl, sz in zip(m["pair"], m["cls"], m["size"])]
    m["change_basis"] = [basis.get(p, "class") for p in m["pair"]]
    cw = yaml.safe_load((paths.ROOT / "config" / "wording.yaml").read_text(encoding="utf-8"))["class_weights"]
    m["class_w"] = [float(cw.get(str(c), 0.5)) for c in m["cls"]]
    m = m.merge(s[["site_id", "level", "n_cov", "n_dev"]], on="site_id", how="left")
    m = m.merge(comp.rename(columns={"share": "incompat_share", "tested": "compat_tested"}), on="site_id",
                how="left")
    cols = ["site_id", "reading_id", "cluster_id", "family", "level", "cls", "size", "n", "n_cov", "n_dev", "pair",
            "recurrence", "compat_tested", "incompatible", "incompat_share", "change_rate", "change_basis", "class_w"]
    return m[cols].sort_values(["site_id", "reading_id"]).reset_index(drop=True)


# ---------------------------------------------------------------- the vulgate pull

def vulgate(rows: pd.DataFrame, out_dir: Path, books_dir: Path | None = None) -> pd.DataFrame:
    """Per member version: its share of covered family sites where it has the family's majority reading, against its
    book's date. Families of MIN_FAMILY or more; versions with three covered sites or more."""
    v = rows.groupby(["cluster_id", "family", "version_id"], observed=True).agg(
        sites=("reading_id", "size"), major=("reading_id", lambda x: int((x == 0).sum()))).reset_index()
    v = v[v["sites"] >= 3].copy()
    v["agree"] = v["major"] / v["sites"]
    fm = v.groupby(["cluster_id", "family"], observed=True)["agree"].transform("mean")
    v["centered"] = v["agree"] - fm
    tx = pq.read_table(out_dir / "texts.parquet", columns=["version_id", "book_id"]).to_pandas()
    v = v.merge(tx, on="version_id", how="left")
    bk = books(books_dir or out_dir)
    v = v.merge(bk, on="book_id", how="left")
    v["cluster_id"] = v["cluster_id"].astype(str)
    return v


def books(out_dir: Path) -> pd.DataFrame:
    p = out_dir / "books.parquet"
    if not p.exists():
        p = paths.OUT_DIR / "books.parquet"
    b = pq.read_table(p, columns=["book_id", "name", "year", "genre"]).to_pandas()
    return b.rename(columns={"name": "book", "year": "book_year"})


def pull(v: pd.DataFrame) -> dict:
    """The within-family slope of agreement with the majority on book date (per century), and the means by century
    (AH) and by collection."""
    x = v.dropna(subset=["book_year"])
    x = x[x.groupby(["cluster_id", "family"], observed=True)["book_year"].transform("nunique") >= 2]
    if len(x) < 10:
        return {"slope_per_century": None, "versions": int(len(x))}
    yc = x["book_year"] - x.groupby(["cluster_id", "family"], observed=True)["book_year"].transform("mean")
    slope = float((yc * x["centered"]).sum() / max(1e-9, (yc * yc).sum()) * 100)
    cent = (x["book_year"] // 100 + 1).astype(int)
    by_c = x.groupby(cent)["centered"].agg(["mean", "size"])
    top = x["book"].value_counts().head(25).index
    by_b = x[x["book"].isin(top)].groupby("book")[["centered", "book_year"]].agg(
        {"centered": ["mean", "size"], "book_year": "first"})
    by_b.columns = ["mean", "versions", "year"]
    return {"slope_per_century": slope, "versions": int(len(x)),
            "by_century": {int(k): {"mean": float(r["mean"]), "versions": int(r["size"])} for k, r in by_c.iterrows()},
            "by_collection": [{"book": k, "year": int(r["year"]), "mean": float(r["mean"]), "versions": int(r["versions"])}
                              for k, r in by_b.sort_values("year").iterrows()]}


# ---------------------------------------------------------------- summaries (corpus and worlds alike)

SUMMARIES = ("disagreement", "singletons", "own_family", "vary_share", "slot_share", "multi_share", "top_share",
             "stock_share", "incompat_mean", "incompat_any", "pull")


def summaries(out_dir: Path, versions: set | None = None, stock: set | None = None, books_dir: Path | None = None,
              detail: bool = False) -> dict:
    """The chain-blind summaries the simulator is fitted to (step 3), measured the same way on the corpus and on a
    world: off-majority readings per member and consensus word (disagreement); the share of minority readings one
    member holds (singletons); the share of versions that are a family of their own (own_family, round 1's
    "singletons"); the share of consensus words that vary at all (vary_share) and that two members or more leave
    (slot_share: a slot rather than a one-off slip; an addition between two words spans none); the share of variable
    sites with three readings or more (multi_share); the share of all variation in the most variable TOP_SHARE of
    words (top_share); the share of minority readings whose alternation is in the corpus's stock lexicon
    (stock_share; `stock`: its form and stem keys); the mean four-gamete conflict share of informative sites and the
    share of them with any conflict; the within-family slope of agreement with the majority on book date (pull, per
    century)."""
    rows = family_sites(out_dir, versions)
    fam = family_table(out_dir, versions)
    fam = fam[fam["members"] >= MIN_FAMILY]
    s, r = site_table(rows)
    out: dict = {"families": int(len(fam)), "versions": int(rows["version_id"].nunique()), "sites": int(len(s))}
    words = float((fam["L"] * fam["members"]).sum())
    out["disagreement"] = float(s["n_dev"].sum() / max(1.0, words))
    m = r[r["reading_id"] >= 1]
    out["singletons"] = float((m["n"] == 1).mean()) if len(m) else float("nan")
    L = float(fam["L"].sum())
    out["vary_share"] = float(s["span"].sum() / max(1.0, L))
    out["slot_share"] = float(s.loc[s["n_dev"] >= 2, "span"].sum() / max(1.0, L))
    out["multi_share"] = float((s["n_readings"] >= 3).mean()) if len(s) else float("nan")
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "family_size"]).to_pandas()
    if versions is not None:
        cov = cov[cov["version_id"].isin(versions)]
    out["own_family"] = float((cov["family_size"] == 1).mean()) if len(cov) else float("nan")
    # concentration: places ranked by their off-majority share, frame places (never varying) at zero
    per = np.repeat(s["n_dev"].to_numpy() / s["places"].to_numpy(), s["places"].to_numpy())
    per = np.sort(per)[::-1]
    k = max(1, int(round(TOP_SHARE * L)))
    out["top_share"] = float(per[:k].sum() / max(1e-9, per.sum())) if per.size else float("nan")
    if stock is not None:
        major = dict(zip(s["site_id"], s["major"]))
        keys = [pair_keys(major[x], str(c) if c == c else "") for x, c in zip(m["site_id"], m["cmp"])]
        out["stock_share"] = float(np.mean([is_stock(k, stock) for k in keys])) if keys else float("nan")
    comp = compatibility(rows, s)
    t = comp[comp["tested"] > 0]
    out["incompat_mean"] = float(t["share"].mean()) if len(t) else float("nan")
    out["incompat_any"] = float((t["incompatible"] > 0).mean()) if len(t) else float("nan")
    v = vulgate(rows, out_dir, books_dir)
    pl = pull(v)
    out["pull"] = pl["slope_per_century"]
    if detail:
        out["_rows"], out["_sites"], out["_readings"], out["_comp"], out["_vulgate"], out["_pull"] = rows, s, r, comp, v, pl
        out["_families"] = fam
    return out


def stock_keys(lex: pd.DataFrame) -> set[str]:
    """Every key of an alternation that recurs in STOCK_GROUPS meaning groups or more, tagged by kind."""
    out = set()
    for key, col in (("pair", "groups"), ("stems", "stem_groups"), ("lemmas", "lemma_groups"),
                     ("shape", "shape_groups")):
        out |= {f"{key}:{k}" for k in lex.loc[lex[col] >= STOCK_GROUPS, key] if k}
    return out


def is_stock(keys: tuple[str, str, str, str], stock: set[str]) -> bool:
    return any(f"{kind}:{k}" in stock for kind, k in zip(("pair", "stems", "lemmas", "shape"), keys) if k)


# ---------------------------------------------------------------- the corpus

def corpus(out_dir: Path = paths.OUT_DIR) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    groups = group_of(out_dir)
    first = summaries(out_dir, detail=True)
    s, r, comp, v, fam = first["_sites"], first["_readings"], first["_comp"], first["_vulgate"], first["_families"]
    lex = lexicon(s, r, groups)
    stock = stock_keys(lex)
    # the stock share needs the lexicon, which needs the sites: measured once the lexicon is in
    m = r[r["reading_id"] >= 1]
    major = dict(zip(s["site_id"], s["major"]))
    keys = [pair_keys(major[x], str(c) if c == c else "") for x, c in zip(m["site_id"], m["cmp"])]
    first["stock_share"] = float(np.mean([is_stock(k, stock) for k in keys]))
    split = pq.read_table(OUT / "split.parquet").to_pandas()
    half = dict(zip(split["group_id"].astype(int), split["half"]))
    s["group_id"] = s["cluster_id"].map(groups)
    s["half"] = s["group_id"].map(half)
    s = s.merge(comp, on="site_id", how="left")
    pq.write_table(pa.Table.from_pandas(s, preserve_index=False), OUT / "slots.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pandas(lex, preserve_index=False), OUT / "lexicon.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pandas(comp, preserve_index=False), OUT / "compatibility.parquet", compression="zstd")
    tell = telling_inputs(out_dir, lex)
    pq.write_table(pa.Table.from_pandas(tell, preserve_index=False), OUT / "telling.parquet", compression="zstd")
    v["group_id"] = v["cluster_id"].map(groups)
    v["half"] = v["group_id"].map(half)
    pq.write_table(pa.Table.from_pandas(v.drop(columns=["genre"], errors="ignore"), preserve_index=False),
                   OUT / "vulgate.parquet", compression="zstd")
    res = {k: first[k] for k in first if not k.startswith("_")}
    res["distributions"] = distributions(s, lex, fam)
    res["pull_detail"] = first["_pull"]
    res["by_half"] = {}
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "cluster_id"]).to_pandas()
    cov["half"] = cov["cluster_id"].map(groups).map(half)
    for h in ("development", "held_out"):
        vs = set(cov.loc[cov["half"] == h, "version_id"])
        res["by_half"][h] = {k: x for k, x in summaries(out_dir, vs, stock).items() if not k.startswith("_")}
    (OUT / "measure.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float) + "\n",
                                      encoding="utf-8")
    return res


def distributions(s: pd.DataFrame, lex: pd.DataFrame, fam: pd.DataFrame) -> dict:
    """The slot map's distributions: off-majority share per place, readings per site, recurrence of alternations."""
    L = float(fam["L"].sum())
    rate = s["dev_rate"]
    out = {"places": int(L), "variable_places": int(s["span"].sum()),
           "variable_share": float(s["span"].sum() / max(1.0, L)),
           "slot_places": int(s.loc[s["n_dev"] >= 2, "span"].sum()),
           "additions_between_words": int((s["span"] == 0).sum()),
           "dev_rate_quantiles": {str(q): float(rate.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9, 0.99)},
           "readings_per_site": {str(k): int(v) for k, v in s["n_readings"].clip(upper=6).value_counts().sort_index()
                                 .items()},
           "alternations": int(len(lex)), "stock_alternations": int(lex["stock"].sum()),
           "recurrence": {str(k): int(v) for k, v in lex["groups"].clip(upper=20).value_counts().sort_index().items()},
           "readings_in_stock": float(lex.loc[lex["stock"], "sites"].sum() / max(1, lex["sites"].sum()))}
    by_cls = lex.groupby("cls").agg(alternations=("pair", "size"), stock=("stock", "mean"),
                                    change_rate=("change_rate", "mean"))
    out["by_class"] = {k: {kk: float(vv) for kk, vv in r.items()} for k, r in by_cls.iterrows()}
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording2.measure")
    ap.parse_args(argv)
    r = corpus()
    print(json.dumps({k: v for k, v in r.items() if k not in ("distributions", "pull_detail")}, indent=1,
                     default=float)[:3000])


if __name__ == "__main__":
    main()
