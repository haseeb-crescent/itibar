"""Step 4: link each case to the report it is about (DECISIONS D210).

The report is a meaning group and a companion (the network's unit K). A case is linked from two kinds of evidence,
each kept with the link:

- **The chain.** The resolved names (step 3, high or medium) found in the group's chains: the pivot (and whether he
  hands the hadith on from the teacher a version names), the companion at the top of a chain, and the share of the
  versions' route men and carriers the group's chains contain.
- **The words.** 3a's comparison layer: the group's words (frame and quoted segments of its versions), weighted by
  idf over the groups. The case's opening (the quoted first words, or the case's description of the hadith) is
  scored by the share of its weight the group holds; the whole case text, without the words common to the ʿilal
  cases themselves (`link.case_stop_share`: the critics' vocabulary and the commonest names), likewise.

Candidates are the groups whose chains hold the resolved pivot (else the two rarest resolved names), and the groups
richest in the case's rarest words. Each is scored (`link.weights`), and the best is linked if it clears
`link.min_score`. The margin over the second sets the band: `high` with a margin of `link.high_margin` and the
pivot or the companion in its chains, `medium` with `link.medium_margin`, else `ambiguous` (kept, not used). The
companion of the unit is the case's resolved companion when the group's chains reach him at the top; when the case
names none, the companion its chains through the pivot most often reach; when it names one they do not reach, none.
al-Tirmidhī's continuation paragraphs are linked as a run (`runs`).

A case that is not linked keeps its reason: `not_a_case` (a listing, a narrator remark, other), `no_evidence` (no
resolved name and no words), `no_candidate`, `below_score` or `ambiguous`.

    python -m itibar.ilal.link [--sets final,claude,codex]    # -> out/ilal/links.parquet
    python -m itibar.ilal.link gold                           # labels/ilal/link_gold.jsonl: the 50 drawn
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import data, paths
from itibar.ilal import cases as C
from itibar.ilal import names as Nm
from itibar.ilal import split as S
from itibar.text import normalize as N
from itibar.text import units as U


def out_path():
    return C.out_dir() / "links.parquet"


def lcfg() -> dict:
    return C.cfg()["link"]


# ------------------------------------------------------------------------------------------------ the corpus side

class Corpus:
    """Per group: its chains' narrators, its chain tops, its adjacent pairs and its words with idf."""

    def __init__(self, con=None):
        con = con or data.views()
        t = time.time()
        rows = con.sql("""SELECT s.group_id, s.id, list(sr.rawi_id ORDER BY sr.pos, sr.rawi_id) r
                          FROM sanads s JOIN sanad_rawis sr ON sr.sanad_id = s.id
                          WHERE s.group_id IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2""").fetchall()
        self.chains: dict[int, list[tuple[int, ...]]] = defaultdict(list)
        self.members: dict[int, set[int]] = defaultdict(set)
        self.groups_of: dict[int, set[int]] = defaultdict(set)
        self.pairs: dict[int, set[tuple[int, int]]] = defaultdict(set)
        self.tops: dict[int, Counter] = defaultdict(Counter)
        for g, sid, r in rows:
            r = tuple(int(x) for x in r)
            self.chains[g].append(r)
            self.members[g].update(r)
            for a, b in zip(r, r[1:]):
                self.pairs[g].add((a, b))           # (student, teacher)
            if r:
                self.tops[g][r[-1]] += 1
        for g, m in self.members.items():
            for rid in m:
                self.groups_of[rid].add(g)
        print(f"link: chains of {len(self.chains):,} groups in {time.time() - t:.0f}s", flush=True)
        t = time.time()
        # every grouped version's words (frame and quoted), sorted by group; postings word -> version rows
        gids, vwords = [], []
        pf = pq.ParquetFile(paths.OUT_DIR / "texts.parquet")
        vids = []
        for b in pf.iter_batches(columns=["group_id", "tok_cmp", "tok_seg", "version_id"], batch_size=50_000):
            for g, tc, ts, vid in zip(*(b.column(i).to_pylist() for i in range(4))):
                if g is not None:
                    ws = set(U.words_of(tc, ts))
                    if ws:
                        gids.append(int(g))
                        vwords.append(ws)
                        vids.append(int(vid))
        order = np.lexsort((vids, gids))  # first maximum within a group has the lowest version ID
        self.vgroup = np.array(gids, dtype=np.int64)[order]
        self.vid = np.array(vids, dtype=np.int64)[order]
        un = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "cluster_id"]).to_pandas()
        self.cluster = dict(zip(un["version_id"].astype(int), un["cluster_id"]))
        vwords = [vwords[i] for i in order]
        self.group_ids, self.group_start = np.unique(self.vgroup, return_index=True)
        self.group_pos = {int(g): i for i, g in enumerate(self.group_ids)}
        df = Counter()
        for ws in vwords:
            df.update(ws)
        nv = len(vwords)
        self.nv = nv
        self.vdf = df
        self.idf = {w: math.log((nv + 1) / (c + 0.5)) for w, c in df.items()}
        post: dict[str, list[int]] = defaultdict(list)
        for i, ws in enumerate(vwords):
            for w in ws:
                post[w].append(i)
        self.post = {w: np.array(ix, dtype=np.int32) for w, ix in post.items()}
        self.vweight = np.array([sum(self.idf[w] for w in sorted(ws)) for ws in vwords])
        self.words = defaultdict(set)
        for g, ws in zip(self.vgroup, vwords):
            self.words[int(g)] |= ws
        cut = lcfg()["index_idf"]
        self.by_word: dict[str, list[int]] = defaultdict(list)
        for g, ws in self.words.items():
            for w in ws:
                if self.idf[w] >= cut:
                    self.by_word[w].append(g)
        n = len(self.words)
        self.nass = dict(con.sql("SELECT id, nass FROM meaning_groups").fetchall())
        print(f"link: words of {n:,} groups in {time.time() - t:.0f}s", flush=True)


# ------------------------------------------------------------------------------------------------ the case side

def case_stopwords(texts: list[str], share: float, corp: "Corpus", ratio: float) -> set[str]:
    """The critics' own vocabulary: words in at least `share` of the cases and at least `ratio` times more common
    in the cases than in the corpus's versions (رواه، خالفه، الصحيح، مرسلا …), and the function words."""
    df = Counter()
    for t in texts:
        if isinstance(t, str):
            df.update(set(N.cmp_tokens(N.tokens(t))))
    n = len(texts)
    out = set(N.FUNCTION_WORDS)
    for w, c in df.items():
        if c >= share * n and c / n >= ratio * corp.vdf.get(w, 0) / corp.nv:
            out.add(w)
    return out


def words_of_text(s, stop: set[str], also: set[str] = frozenset()) -> list[str]:
    if not isinstance(s, str):
        return []
    return [w for w in N.cmp_tokens(N.tokens(s)) if w not in stop and w not in also and len(w) > 1]


def best_version_cover(corp: "Corpus", ws: list[str]):
    """For every group: the largest share of the words' idf weight that one of its versions holds (a group's
    vocabulary as a whole would favour the largest groups), and the best Dice score of one version against the
    words (which favours the version the words make up most of, over a long composite text that merely holds
    them)."""
    ws = [w for w in dict.fromkeys(ws) if w in corp.post]
    tot = sum(corp.idf[w] for w in ws)
    if tot <= 0:
        return None
    ix = np.concatenate([corp.post[w] for w in ws])
    wt = np.concatenate([np.full(len(corp.post[w]), corp.idf[w]) for w in ws])
    inter = np.bincount(ix, weights=wt, minlength=corp.nv)
    cover = np.maximum.reduceat(inter, corp.group_start) / tot
    dice = np.maximum.reduceat(2 * inter / (corp.vweight + tot), corp.group_start)
    return cover, dice


def link_case(corp: Corpus, case: dict, nm: pd.DataFrame, stop: set[str]) -> dict:
    cfg = lcfg()
    w = cfg["weights"]
    res = {"group_id": None, "companion_rawi": None, "confidence": "none", "reason": None, "score": None,
           "margin": None, "second_group": None, "evidence": None, "version_id": None, "cluster_id": None}
    if case["kind"] != "case":
        res["reason"] = "not_a_case"
        return res
    ok = nm[nm["confidence"].isin(["high", "medium"]) & nm["rawi_id"].notna()]
    pivots = [int(x) for x in ok[ok["role"] == "pivot"]["rawi_id"]]
    route = [int(x) for x in ok[ok["role"] == "route"]["rawi_id"]]
    carriers = [int(x) for x in ok[ok["role"] == "carrier"]["rawi_id"]]
    comp = [int(x) for x in ok[ok["role"] == "companion"]["rawi_id"]]
    # the pivot of the first dispute, and his teacher in each version
    first = ok[(ok["role"] == "pivot")]
    pivot = int(first.iloc[0]["rawi_id"]) if len(first) else None
    d1 = first.iloc[0]["dispute"] if len(first) else None
    heads = {int(x) for x in ok[(ok["role"] == "route") & (ok["pos"] == 0) & (ok["dispute"] == d1)]["rawi_id"]} if d1 else set()
    own = {w for k in nm["key"].dropna() for w in str(k).split()}      # the case's own name words
    open_ws = words_of_text(case.get("opening"), stop, own)
    case_ws = words_of_text(case.get("text"), stop, own)
    cov_open = best_version_cover(corp, open_ws) if open_ws else None
    cov_case = best_version_cover(corp, case_ws) if case_ws else None
    if not (pivots or route or carriers or comp) and not open_ws:
        res["reason"] = "no_evidence"
        return res
    cand: set[int] = set()
    if pivots:
        for p in set(pivots):
            cand |= corp.groups_of.get(p, set())
    else:
        named = sorted({*route, *carriers, *comp}, key=lambda r: (len(corp.groups_of.get(r, ())), r))
        named = [r for r in named if corp.groups_of.get(r)]
        if len(named) >= 2:
            cand |= corp.groups_of[named[0]] & corp.groups_of[named[1]]
        elif named:
            cand |= corp.groups_of[named[0]]
    # the groups richest in the case's rarest words
    rare = sorted({x for x in open_ws + case_ws if x in corp.idf}, key=lambda x: (-corp.idf[x], x))[: cfg["rare_words"]]
    hits = Counter()
    for x in rare:
        for g in corp.by_word.get(x, ()):
            hits[g] += corp.idf[x]
    cand.update(sorted(hits, key=lambda g: (-hits[g], g))[:cfg["text_candidates"]])
    if not cand:
        res["reason"] = "no_candidate"
        return res
    names_all = set(route) | set(carriers)
    rows = []
    for g in cand:
        mem = corp.members.get(g, set())
        if not mem and not corp.words.get(g):
            continue
        gi = corp.group_pos.get(g)
        o = float(cov_open[0][gi]) if cov_open is not None and gi is not None else 0.0
        c = float(cov_case[0][gi]) if cov_case is not None and gi is not None else 0.0
        dz = max(float(cov_open[1][gi]) if cov_open is not None and gi is not None else 0.0,
                 float(cov_case[1][gi]) if cov_case is not None and gi is not None else 0.0)
        piv = 1.0 if pivot is not None and pivot in mem else (0.5 if any(p in mem for p in pivots) else 0.0)
        top = 1.0 if any(corp.tops[g].get(x, 0) for x in comp) else (0.5 if any(x in mem for x in comp) else 0.0)
        rf = (sum(1 for x in names_all if x in mem) / len(names_all)) if names_all else 0.0
        adj = 1.0 if pivot is not None and any((pivot, h) in corp.pairs[g] for h in heads) else 0.0
        nn = sum(1 for x in names_all if x in mem)
        s = (w["opening"] * o + w["case"] * c + w["dice"] * dz + w["pivot"] * piv + w["companion"] * top
             + w["names"] * rf + w["adjacent"] * adj)
        rows.append((s, g, o, c, piv, top, rf, adj, dz, nn))
    if not rows:
        res["reason"] = "no_candidate"
        return res
    rows.sort(key=lambda x: (-x[0], x[1]))
    s, g, o, c, piv, top, rf, adj, dz, nn = rows[0]
    s2 = rows[1][0] if len(rows) > 1 else 0.0
    res.update(score=round(s, 4), margin=round(s - s2, 4), second_group=rows[1][1] if len(rows) > 1 else None,
               evidence=json.dumps({"opening": round(o, 3), "case_words": round(c, 3), "dice": round(dz, 3), "pivot": piv,
                                    "companion": top, "names": round(rf, 3), "adjacent": adj,
                                    "candidates": len(rows)}))
    if s < cfg["min_score"]:
        res["reason"] = "below_score"
        return res
    # The chain is strong when the group's chains have the pivot handing it on from a teacher a version names, or
    # the pivot and the companion at a chain's top, or two of the versions' men; weak with the pivot alone (a
    # prolific man is in thousands of groups) or the companion alone (Abū Hurayra tops thousands).
    strong = adj > 0 or (piv >= 1.0 and top >= 1.0) or nn >= 2
    weak = piv > 0 or top > 0
    text_ok = max(o, c) >= cfg["min_text"]
    if s - s2 >= cfg["high_margin"] and strong and text_ok:
        res["confidence"] = "high"
    elif s - s2 >= cfg["medium_margin"] and ((weak and text_ok) or strong or (text_ok and dz >= cfg["text_only_dice"])):
        res["confidence"] = "medium"
    else:
        res["confidence"] = "ambiguous"
        res["reason"] = "ambiguous"
    res["group_id"] = int(g)
    # the version that best holds the case's words, and its text cluster (3a)
    gi = corp.group_pos[g]
    a, b = corp.group_start[gi], (corp.group_start[gi + 1] if gi + 1 < len(corp.group_start) else corp.nv)
    ws = [x for x in dict.fromkeys(open_ws or case_ws) if x in corp.post]
    if ws:
        sc = np.zeros(b - a)
        for x in ws:
            p = corp.post[x]
            p = p[(p >= a) & (p < b)]
            sc[p - a] += corp.idf[x]
        res["version_id"] = int(corp.vid[a + int(np.argmax(sc))])
        res["cluster_id"] = corp.cluster.get(res["version_id"])
    # The unit's companion: the case's, when the group's chains reach him at the top. When the case names no
    # companion, the one its chains through the pivot reach most. When it names one the chains do not reach (al-Barāʾ
    # in a group whose chains are ʿĀʾisha's), the unit is left open: the gold found the fallback wrong there (D210).
    tops = corp.tops[g]
    cc = [x for x in comp if tops.get(x, 0)]
    if cc:
        res["companion_rawi"] = min(cc)
    elif not (nm["role"] == "companion").any():
        through = Counter(ch[-1] for ch in corp.chains[g] if pivot is not None and pivot in ch)
        counts = through or tops
        res["companion_rawi"] = min(counts, key=lambda r: (-counts[r], r), default=None)
    return res


def build(sets: list[str] | None = None, corp: Corpus | None = None) -> pd.DataFrame:
    t0 = time.time()
    corp = corp or Corpus()
    names = Nm.read()
    cases_df = C.read("cases")
    stop = case_stopwords(cases_df[cases_df["labelset"] == C.cfg()["headline_labelset"]]["text"].tolist(),
                          lcfg()["case_stop_share"], corp, lcfg()["case_stop_ratio"])
    out = []
    for s in sets or C.labelsets():
        cs = cases_df[cases_df["labelset"] == s]
        nm_s = {cid: d for cid, d in names[names["labelset"] == s].groupby("case_id")}
        empty = names.iloc[0:0]
        for case in cs.to_dict("records"):
            r = link_case(corp, case, nm_s.get(case["case_id"], empty), stop)
            out.append({"labelset": s, "case_id": case["case_id"], "work": case["work"], **r})
        df = pd.DataFrame([x for x in out if x["labelset"] == s])
        print(f"links[{s}]: " + ", ".join(f"{k} {v:,}" for k, v in df["confidence"].value_counts().items())
              + f" ({time.time() - t0:.0f}s)", flush=True)
    df = pd.DataFrame(out)
    for col in ("group_id", "companion_rawi", "second_group", "version_id"):
        df[col] = df[col].astype("Int64")
    df = runs(df, cases_df)
    df = assign_halves(df)
    df.to_parquet(out_path(), index=False)
    return df


# the first word of a paragraph that carries on the discussion before it (al-Tirmidhī: «قلت له», «قال», «وروي»)
CONTINUE = {"قال", "قلت", "فقال", "وقال", "وروي", "وقد", "الصحيح", "ورواه", "قيل", "فقلت", "وهذا", "وهو", "ويروي",
            "وروى", "روي", "فانه", "وانما"}


def runs(df: pd.DataFrame, cases_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """al-Tirmidhī's editors number paragraphs, so one discussion can run over several numbers: tk:0232-0235 are
    al-Bukhārī's answer about the Khathʿamiyya hadith, asked at the end of tk:0231 (whose own link is the hadith of
    the Abṭaḥ). A run of consecutive tk cases with no opening of their own, each beginning with a word that carries
    on (`CONTINUE`), is linked as one: when its members' high and medium links name one group, the members without
    a link of their own take it, at medium, with the reason `run`. The case before the run is not part of it."""
    cases_df = C.read("cases") if cases_df is None else cases_df
    tk = cases_df[cases_df["work"] == "tirmidhi_kabir"]

    def first(t) -> str:
        ws = N.normalize_text(t[:80]).split() if isinstance(t, str) else []
        return ws[0] if ws else ""

    cont = {(s, c) for s, c, k, o, t in zip(tk["labelset"], tk["case_id"], tk["kind"], tk["opening"], tk["text"])
            if k == "case" and not isinstance(o, str) and first(t) in CONTINUE}
    df = df.copy()
    pos = {(s, c): i for i, (s, c) in enumerate(zip(df["labelset"], df["case_id"]))}
    for s in df["labelset"].unique():
        ids = sorted(c for (ss, c) in cont if ss == s)
        groups: list[list[str]] = []
        for c in ids:
            n = int(c.split(":")[1])
            if groups and int(groups[-1][-1].split(":")[1]) == n - 1:
                groups[-1].append(c)
            else:
                groups.append([c])
        for run in groups:
            rows = [pos[(s, c)] for c in run]
            ok = df.iloc[rows]
            got = ok[ok["confidence"].isin(["high", "medium"])]
            gs = set(got["group_id"].dropna().astype(int))
            if len(gs) != 1:
                continue
            src = got.iloc[0]
            for i in rows:
                if df.at[df.index[i], "confidence"] not in ("high", "medium"):
                    for col in ("group_id", "companion_rawi", "version_id", "cluster_id"):
                        df.at[df.index[i], col] = src[col]
                    df.at[df.index[i], "confidence"] = "medium"
                    df.at[df.index[i], "reason"] = "run"
                    df.at[df.index[i], "evidence"] = json.dumps({"run": run, "from": src["case_id"]})
    return df


def assign_halves(df: pd.DataFrame) -> pd.DataFrame:
    """The split (ground rule 2; D192): the hadith key is the final labels' linked group (high or medium), else the
    case itself; the same case is in the same half in every label set."""
    head = df[df["labelset"] == C.cfg()["headline_labelset"]]
    key = {}
    for cid, g, conf in zip(head["case_id"], head["group_id"], head["confidence"]):
        key[cid] = S.key_for(cid, int(g) if pd.notna(g) and conf in ("high", "medium") else None)
    df["split_key"] = df["case_id"].map(key)
    seed, prefix = C.cfg()["split_seed"], C.cfg()["split_prefix"]       # read once (half_of reads the file per call)
    half = {k: S.half_of(k, seed, prefix) for k in df["split_key"].unique()}
    df["half"] = df["split_key"].map(half)
    return df


def read(labelset: str | None = None) -> pd.DataFrame:
    df = pd.read_parquet(out_path())
    return df[df["labelset"] == labelset].reset_index(drop=True) if labelset else df


# ------------------------------------------------------------------------------------------------ the gold

GOLD = paths.ROOT / "labels" / "ilal" / "link_gold.jsonl"


def draw_gold(n: int | None = None) -> list[dict]:
    """The links to check by hand: drawn by a keyed hash from the final labels' high and medium links, in
    proportion to the works (at least five from each), and the reading's record (D210)."""
    cfg = lcfg()["gold"]
    n = n or cfg["n"]
    df = read(C.cfg()["headline_labelset"])
    df = df[df["confidence"].isin(["high", "medium"])].copy()
    df["h"] = df["case_id"].map(lambda c: hashlib.sha256(f"{cfg['salt']}{c}".encode()).hexdigest())
    share = df["work"].value_counts(normalize=True)
    want = {w: max(cfg["min_per_work"], round(n * s)) for w, s in share.items()}
    while sum(want.values()) > n:
        big = min(want, key=lambda w: (-want[w], w))
        want[big] -= 1
    out = []
    for w, k in want.items():
        out.extend(df[df["work"] == w].sort_values(["h", "case_id"]).head(k).to_dict("records"))
    return sorted(out, key=lambda r: r["case_id"])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.ilal.link")
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "gold"])
    ap.add_argument("--sets", default=None)
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if a.cmd == "gold":
        for r in draw_gold():
            print(r["case_id"], r["group_id"], r["confidence"])
    else:
        build(a.sets.split(",") if a.sets else None)


if __name__ == "__main__":
    main()
