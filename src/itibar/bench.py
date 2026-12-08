"""The synthetic test bench (D150-D156): traditions with known answers, in the source's own parquet schema, so the
text layer (and 3b after it) runs on them unchanged.

Three steps, each its own command:

  params     (needs the full corpus and its text layer) -> bench/params.json: real chain trees from real reports
             (book layers included: a later compiler whose chain runs through an earlier one), their seed texts,
             the narrators' and books' source rows, per-class change rates measured on real within-family
             differences (a description of variation, not a comparison with chains), and the substitution pairs
             and added phrases actually observed in the corpus.
  generate   (deterministic from params.json and a seed) -> bench/parquet/*.parquet (the source schema) and
             bench/truth/*.parquet (the answers).
  evaluate   runs the text layer on bench/parquet (output in bench/out) and scores it against the truth ->
             bench/result.json, the bench section of reports/text.md.

What the bench holds (D156): 640 plain traditions (reports with 8-60 distinct chains in 4+ books), 5 big reports
(200+ versions each), 40 siblings and 40 composites, and 120 planted forgeries of each of five types.

* Transmission. The seed text is the companion's version; it drifts down every edge of the chain tree. On each
  edge the number of changes of each class is Poisson(rate x words x carefulness of the student), carefulness a
  per-narrator lognormal recorded in truth/narrators.parquet and drawn independently of every rating. Changes
  are substitutions (observed pairs), same-root forms, function-word changes, spellings, additions (observed
  phrases), omissions and swaps of two words, at the rates measured inside the corpus's families; and, more
  rarely, two neighbouring passages swapped, a passage reworded, or the whole text retold in a narrator's own
  words (narration by meaning: the variation between families, at a rate that brings the bench's share of
  members that are a family of their own close to the corpus's). Every change is inherited by everyone below.
* Book layers. An edge out of a compiler's own node (another compiler cites his book) copies nearly exactly.
* Compiler and editor effects. Cuts with «فذكر الحديث»; multi-chain records (ح) with the text of one chain,
  designated by «واللفظ له» or not (then the last or the first chain's text); later blocks «بمثله», «نحوه» and
  «بمثله غير أنه قال: …» with the chain's real reading; editorial noise per book (vowel marks dropped,
  ﷺ or صلى الله عليه وسلم, final ة/ه, hamza seats, punctuation), which must never become a variant.
* Planted forgeries (truth/forgeries.parquet): a branch whose chain is attached to a copy of another branch's
  version; a dive (a late narrator straight to the companion) carrying that late narrator's version; a swapped
  companion; a narrator who mixes two teachers' versions; a single strand invented above a real common link
  (undetectable by design: every version carries it). Every sixth tradition carries none; the others carry the
  type with the fewest plants so far that their chain tree allows, until each type has 120.
* Meaning groups of one to four sayings: the sayings of a bench group are reports of one real meaning group in
  different clusters (related words, different sayings), so clusters must split them from text alone.
* Siblings: another real chain tree and companion carrying a plain tradition's saying, drifted at the root by
  4 to 48 edges' worth of change (the same saying through another companion, which 3b compares across
  families). Composites: a real text of their own with a plain tradition's saying inside it.
* truth/traditions.parquet gives each tradition's role, partner, saying, group, companion and seed."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths

DIR = paths.ROOT / "bench"
PARAMS = DIR / "params.json"
PARQUET = DIR / "parquet"
TRUTH = DIR / "truth"
OUT = DIR / "out"
RESULT = DIR / "result.json"
SEED = 20261205
N_TRADITIONS = 640             # plain traditions: reports with 8-60 distinct chains in 4+ books
N_BIG = 5                      # big reports: 200+ versions in the corpus, at least BIG_MIN chains
BIG_MIN = 240
BIG_CHAINS = 450
N_SIBLINGS = 40                # the same saying through another companion
N_COMPOSITES = 40              # a longer text that contains a plain tradition's saying
CANDIDATES = 13000             # ordinary candidate reports read (hash order) to find them: all of them
N_SPARE = 500                  # spare narrators for invented strands
PER_KIND = 120                 # forgeries planted of each type (D154: at least 100 each)
DRIFT_LO, DRIFT_HI = 4.0, 48.0 # a sibling's seed drifts from its partner's by this many edges' worth of change, spread
                               # evenly over the siblings (a composite's copy of its partner's saying by half as much)
REORDER_RATE = 0.02            # passages (3-6 words each) swapped, per edge and text, x the student's carefulness
REWRITE_RATE = 0.02            # passages (5-12 words) retold in other words, per edge and text, x carefulness
RETELL_RATE = 0.055            # a whole text retold (narration by meaning), per edge, x carefulness (at most x3) ...
RETELL_DRIFT = 30.0            # ... as this many edges' worth of change at once
GROUP_SIZES = (1, 1, 1, 2, 3, 4)   # sayings per meaning group, in turn
EDGES = 8.0                    # real differences from reading 0 are spread over about this many edges
CLASSES = ("substitution", "same_root", "function_word", "spelling", "addition", "omission", "order")
VERSION = 2


@dataclass(frozen=True)
class Spec:
    """What a generated bench holds beyond its params. The default is the text layer's bench (v2, D150-D156); 3b's
    bench (v3, reports/wording_predictions.md §6, DECISIONS D159-) adds honest contamination, recurrent changes and a
    null twin, from params with 120 siblings."""
    version: int = VERSION
    contamination: float = 0.0     # per edge: one passage replaced with another line's text (an honest mismatch)
    recurrent: float = 0.0         # share of spelling, function-word and one-word omission changes that fall on one
    unstable: int = 4              # ... of this many unstable places per class and text (homoplasy)
    null: bool = False             # leaf texts shuffled among chains, half the books harmonised, no forgeries
    # 3b's simulated worlds (reports/wording_predictions.md §3.7, `itibar.wording.worlds`): no forgeries; texts drift
    # at `drift` x the measured rates and retell at `retell` x RETELL_RATE; on each edge the wording comes from
    # elsewhere with probability mu[class of the student] (trusted, middle, distrusted); contamination replaces a
    # passage of contam_frac of the text; traditions keep their real meaning groups
    world: bool = False
    drift: float = 1.0
    retell: float = 1.0
    mu: tuple = (0.0, 0.0, 0.0)
    contam_frac: tuple = ()
    # round 2 (v4, docs/prompts/wording2.md step 3, D179): slots. A text's words switch among a few stock
    # alternatives (from the measured lexicon, params["stock"]) at heavy-tailed rates, `invariant` of them never;
    # a switch can go back; the other changes (round 1's classes and passages) run at `telling` x their rates; a
    # book written after PULL_FROM sets each switched word back to the seed's form with chance `pull` per century
    slots: bool = False
    invariant: float = 0.4
    tail: float = 1.0
    stock_rate: float = 0.01
    telling: float = 1.0
    pull: float = 0.0
    alts: int = 3
    polygenesis: bool = False      # gate 8: no switch is inherited; each line's slots switch on their own at its leaf


WORDING_DIR = DIR / "wording"      # 3b's bench: params.json, main/ and null/ (each parquet/, truth/, out/)
WORDING_SIBLINGS = 120
WORDING_SPEC = Spec(version=3, contamination=0.02, recurrent=0.9, unstable=2)
PULL_FROM = 200                    # AH: the vulgate pull acts on books written after this year (v4)


# ---------------------------------------------------------------- params (full corpus)

def params(seed: int = SEED, n_siblings: int = N_SIBLINGS, path: Path = PARAMS) -> dict:
    import duckdb
    con = duckdb.connect()
    out_dir = paths.OUT_DIR
    pqd = paths.PARQUET_DIR
    con.execute(f"CREATE VIEW sites AS SELECT * FROM read_parquet('{out_dir / 'sites.parquet'}') WHERE level = 'family'")
    con.execute(f"CREATE VIEW cov AS SELECT * FROM read_parquet('{out_dir / 'coverage.parquet'}')")
    con.execute(f"CREATE VIEW units AS SELECT * FROM read_parquet('{out_dir / 'units.parquet'}')")
    con.execute(f"""CREATE VIEW texts AS SELECT version_id, hadith_id, book_id, kind, raw, tok_seg, chains, tok_cmp,
                           tok_start, tok_end, seg_start FROM read_parquet('{out_dir / 'texts.parquet'}')""")
    for t in ("sanad_rawis", "rawis", "books", "book_compilers"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{pqd / (t + '.parquet')}')")
    # rates: variant readings per aligned token, by class
    cnt = dict(con.execute("""SELECT cls, count(*) FROM sites WHERE coverage = 'covered' AND reading_id >= 1
                          GROUP BY 1""").fetchall())
    aligned = con.execute("SELECT sum(n_aligned) FROM cov").fetchall()[0][0]
    rates = {c: round(cnt.get(c, 0) / aligned / EDGES, 6) for c in CLASSES}
    # observed pairs (one word against one word) and added phrases
    pairs = {}
    for c in ("substitution", "same_root", "function_word", "spelling"):
        rows = con.execute(f"""
            WITH v AS (SELECT site_id, reading_cmp FROM sites WHERE coverage = 'covered' AND reading_id >= 1
                       AND cls = '{c}' AND size = 1 AND reading_cmp NOT LIKE '% %' AND reading_cmp <> ''),
                 r AS (SELECT DISTINCT site_id, reading_cmp FROM sites WHERE coverage = 'covered' AND reading_id = 0
                       AND reading_cmp NOT LIKE '% %' AND reading_cmp <> '')
            SELECT r.reading_cmp a, v.reading_cmp b, count(*) n FROM v JOIN r USING (site_id)
            GROUP BY 1, 2 HAVING count(*) >= 3 ORDER BY n DESC, a, b LIMIT 3000""").fetchall()
        pairs[c] = [[a, b] for a, b, _ in rows]
    adds = con.execute("""SELECT reading_cmp, count(*) n FROM sites WHERE coverage = 'covered' AND reading_id >= 1
                      AND cls = 'addition' AND size BETWEEN 1 AND 3 AND reading_cmp <> ''
                      GROUP BY 1 HAVING count(*) >= 3 ORDER BY n DESC, 1 LIMIT 2000""").fetchall()
    additions = [a.split() for a, _ in adds]
    # candidate reports (cluster x companion, one named companion): ordinary ones with 8-60 distinct chains in 4+
    # books, big ones with 200+ versions (at most BIG_CHAINS chains). Hash order, so the choice is reproducible
    cand = con.execute(f"""
        WITH m AS (SELECT u.report_id, u.group_id, u.companion, t.version_id, t.book_id, t.chains
                   FROM units u JOIN texts t USING (version_id)
                   WHERE u.how = 'text' AND u.n_companions = 1 AND u.companion NOT IN ('none', 'unnamed')),
             r AS (SELECT report_id, any_value(group_id) g, any_value(companion) comp, count(DISTINCT book_id) books,
                          count(*) n, sum(len(chains)) nch FROM m GROUP BY 1)
        SELECT report_id, g, comp, n, nch FROM r
        WHERE books >= 4 AND (nch BETWEEN 8 AND 60 OR (n >= 200 AND nch <= {BIG_CHAINS}))
        ORDER BY hash(report_id || '{seed}')""").fetchall()
    big_ids = [c[0] for c in cand if c[3] >= 200]
    small = [c for c in cand if c[3] < 200][:CANDIDATES]
    pool = [c for c in cand if c[0] in set(big_ids)] + small
    con.execute("CREATE TEMP TABLE want(report_id VARCHAR)")
    con.executemany("INSERT INTO want VALUES (?)", [(c[0],) for c in pool])
    mem = defaultdict(list)
    for row in con.execute("""
            SELECT u.report_id, t.version_id, t.book_id, t.chains, t.kind, t.raw, t.tok_seg, len(t.tok_cmp),
                   t.tok_start, t.tok_end, t.seg_start
            FROM units u JOIN texts t USING (version_id)
            WHERE u.how = 'text' AND u.report_id IN (SELECT report_id FROM want)
            ORDER BY u.report_id, t.version_id""").fetchall():
        mem[row[0]].append(row[1:])
    # the seed: the most common base among the report's members (its main family's base), ties to the smaller id
    base_of = {}
    for rid, b, _ in con.execute("""
            SELECT u.report_id, c.base_version, count(*) n FROM cov c JOIN units u USING (version_id)
            WHERE u.report_id IN (SELECT report_id FROM want) AND c.base_version IS NOT NULL
            GROUP BY 1, 2 ORDER BY 1, n DESC, 2""").fetchall():
        base_of.setdefault(rid, b)
    sids = sorted({sid for ms in mem.values() for m in ms for sid in (m[2] or [])})
    con.execute("CREATE TEMP TABLE ws(sid BIGINT)")
    con.executemany("INSERT INTO ws VALUES (?)", [(x,) for x in sids])
    path_of = {sid: rs for sid, rs in con.execute("""
            SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis WHERE sanad_id IN (SELECT sid FROM ws)
            GROUP BY 1""").fetchall()}

    def build(rid, g, comp, big):
        members = mem.get(rid, [])
        seed_row = next((m for m in members if m[0] == base_of.get(rid)), None)
        if seed_row is None or not (15 <= seed_row[6] <= 120) or seed_row[3] != "full":
            return None
        # the seed: the base version's own words (frame and quoted words, as written), no formula or remark
        raw, segs, st, en, base_off = seed_row[4], seed_row[5], seed_row[7], seed_row[8], seed_row[9]
        words = [raw[a - base_off:b - base_off] for a, b, sg in zip(st, en, segs) if sg in ("frame", "quoted")]
        if len(words) < 15:
            return None
        chains, seen = [], set()
        for vid, book, chs, kind, *_ in members:
            for sid in chs or []:
                rawis = path_of.get(sid)
                if not rawis or str(rawis[-1]) != str(comp) or len(rawis) < 3:
                    continue
                path = tuple(int(x) for x in reversed(rawis))       # companion first, compiler last
                if path in seen and not big:      # a big report keeps a compiler's repeats of one chain
                    continue
                seen.add(path)
                chains.append({"rawis": list(path), "book_id": int(book)})
        books = len({c["book_id"] for c in chains})
        if books < 4 or not (len(chains) >= BIG_MIN if big else 8 <= len(chains) <= 60):
            return None
        return {"source_report": rid, "group_id": int(g), "companion": int(comp), "seed_text": " ".join(words),
                "seed_frame": (segs or ["quoted"])[0] == "frame", "chains": chains}

    # plain traditions come in meaning groups of GROUP_SIZES sayings in turn; the sayings of one bench group are
    # reports of one real meaning group in different clusters (related words, different sayings); big reports,
    # siblings and composites each from a real group of their own
    by_g = defaultdict(list)
    for c in small:
        by_g[c[1]].append(c)
    trads, extra, used_groups = [], [], set()
    n_big = 0
    for rid, g, comp, n, nch in pool:
        if n >= 200 and n_big < N_BIG and g not in used_groups:
            t = build(rid, g, comp, True)
            if t:
                t["role"], t["bench_group"] = "big", -1 - n_big
                trads.append(t)
                used_groups.add(g)
                n_big += 1
    cyc = 0
    for g in dict.fromkeys(c[1] for c in small):
        if len(trads) - n_big >= N_TRADITIONS:
            break
        if g in used_groups:
            continue
        size = min(GROUP_SIZES[cyc % len(GROUP_SIZES)], N_TRADITIONS - (len(trads) - n_big))
        got, clusters = [], set()
        for rid, _, comp, n, nch in by_g[g]:
            cl = rid.rsplit("-", 1)[0]
            if cl in clusters:
                continue
            t = build(rid, g, comp, False)
            if t:
                got.append(t)
                clusters.add(cl)
            if len(got) == size:
                break
        if len(got) < size:
            continue
        for t in got:
            t["role"], t["bench_group"] = "plain", cyc
        trads.extend(got)
        used_groups.add(g)
        cyc += 1
    for rid, g, comp, n, nch in small:
        if len(extra) >= n_siblings + N_COMPOSITES:
            break
        if g in used_groups:
            continue
        t = build(rid, g, comp, False)
        if t:
            extra.append(t)
            used_groups.add(g)
    plain = [t for t in trads if t["role"] == "plain"]
    # siblings: another report's chain tree carries a plain tradition's saying, drifted at its root (the same saying
    # through another companion); composites: another report's own text with a plain tradition's saying inside it
    for k, t in enumerate(extra):
        sib = k < n_siblings
        step = len(plain) // (n_siblings if sib else N_COMPOSITES)
        partner = plain[(k if sib else k - n_siblings) * step + (3 if sib else step // 2)]
        t["role"] = "sibling" if sib else "composite"
        t["partner"] = partner["source_report"]
        # how far the partner's saying drifts at the root, spread evenly from DRIFT_LO to DRIFT_HI edges' worth
        j, m = (k, n_siblings) if sib else (k - n_siblings, N_COMPOSITES)
        t["drift"] = round(DRIFT_LO + (DRIFT_HI - DRIFT_LO) * j / max(1, m - 1), 2)
        trads.append(t)
    trads.sort(key=lambda t: ({"plain": 0, "big": 1, "sibling": 2, "composite": 3}[t["role"]], t["bench_group"]
                             if t["role"] == "plain" else 0, t["source_report"]))
    for i, t in enumerate(trads):
        t["id"] = f"t{i + 1:03d}"
    ids = {t["source_report"]: t["id"] for t in trads}
    for t in trads:
        if "partner" in t:
            t["partner"] = ids[t["partner"]]
    # alternative companions (for the swapped-companion forgery): companions of the other traditions
    comps = sorted({t["companion"] for t in trads})
    for i, t in enumerate(trads):
        j = comps.index(t["companion"])
        t["alt_companion"] = comps[(j + 1 + i % (len(comps) - 1)) % len(comps)]
        if t["alt_companion"] == t["companion"]:
            t["alt_companion"] = comps[(j + 1) % len(comps)]
    rawi_ids = sorted({r for t in trads for c in t["chains"] for r in c["rawis"]} | set(comps))
    book_ids = sorted({c["book_id"] for t in trads for c in t["chains"]})

    def rows(table, key, ids):
        """A source table's rows as (columns, row lists): the source's own column order, no key repeated."""
        df = con.execute(f"SELECT * FROM {table} WHERE {key} IN ({','.join(map(str, ids))}) ORDER BY {key}").df()
        return list(df.columns), json.loads(df.to_json(orient="values", force_ascii=False))
    # spare narrators for invented strands: real narrators of the generations just after the companions
    spare = [r[0] for r in con.execute(f"""SELECT id FROM rawis WHERE tabaka BETWEEN 2 AND 5 AND rank_no BETWEEN 2 AND 4
                                       ORDER BY hash(id + 7) LIMIT {N_SPARE}""").fetchall()]
    out = {"version": VERSION, "seed": seed, "edges": EDGES, "rates": rates, "pairs": pairs, "additions": additions,
           "traditions": trads, "spare_rawis": spare}
    for name, table, key, ids in (("rawis", "rawis", "id", sorted(set(rawi_ids) | set(spare))),
                                  ("books", "books", "id", book_ids),
                                  ("book_compilers", "book_compilers", "book_id", book_ids)):
        out[name + "_columns"], out[name] = rows(table, key, ids)
    out.update({
           "note": "rates = covered variant readings per aligned token in out/sites.parquet (family level) / edges; "
                   "pairs and additions = readings observed against reading 0 three times or more"})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_dump(out), encoding="utf-8")
    return {"traditions": len(trads), "roles": dict(Counter(t["role"] for t in trads)),
            "chains": sum(len(t["chains"]) for t in trads), "rawis": len(out["rawis"]), "books": len(book_ids),
            "rates": rates}


# ---------------------------------------------------------------- generation

_MARKS = "ًٌٍَُِّْ"


class Tok:
    """A word of a synthetic text with its lineage id (a changed word gets a new id)."""
    __slots__ = ("w", "id")

    def __init__(self, w: str, id_: int):
        self.w, self.id = w, id_


RECURRENT = ("spelling", "function_word", "omission")


def _recur(cls: str, c: str) -> str | None:
    """The one change a recurrent class makes at an unstable word (normalised `c`): the same wherever it falls, so
    independent edges can make it twice. None where the word allows none."""
    if cls == "function_word":
        return c[1:] if c[:1] in ("و", "ف") and len(c) > 3 else ("و" + c if len(c) >= 2 else None)
    if cls == "spelling":
        j = c.find("ا", 1)
        return (c[:j] + c[j + 1:]) if 0 < j < len(c) - 1 else None
    return "" if c else None


class Gen:
    def __init__(self, p: dict, seed: int, spec: Spec = Spec()):
        self.p = p
        self.spec = spec
        self.unstable: dict[str, dict[str, set]] = {}
        self.rng = np.random.default_rng(seed)
        self.next_id = 1
        self.mutations: list[dict] = []
        self.pairs = {c: defaultdict(list) for c in p["pairs"]}
        for c, ps in p["pairs"].items():
            for a, b in ps:
                self.pairs[c][a].append(b)
        self.all_subs = [b for _, b in p["pairs"]["substitution"]]
        self.other_words = [w for t in p["traditions"] for w in t["seed_text"].split()]
        self.careful: dict[int, float] = {}
        # slots (v4): token id -> (tradition, slot); per tradition and slot its rate and its alternatives as
        # [form, token id] (the seed's form first); a switch to an alternative reuses its id, so two lines that
        # make one switch independently share a reading, as in the texts
        self.slot_of: dict[int, tuple[str, int]] = {}
        self.slot_rate: dict[str, np.ndarray] = {}
        self.slot_alts: dict[str, list[list[list]]] = {}
        self.stock = {w: [(a, float(n)) for a, n in alts] for w, alts in p.get("stock", {}).items()}

    def tid(self) -> int:
        self.next_id += 1
        return self.next_id

    def carefulness(self, rawi: int) -> float:
        """Errors per edge scale with this (1 = average). Drawn once per narrator, recorded as truth."""
        if rawi not in self.careful:
            self.careful[rawi] = float(round(math.exp(self.rng.normal(0.0, 0.7)), 4))
        return self.careful[rawi]

    def set_slots(self, trad: str, toks: list[Tok]) -> None:
        """A text's slots (v4): each seed word never switches (share `invariant`, and words with no stock
        alternative) or switches at a rate drawn from a lognormal of sigma `tail`, scaled to mean 1 over the text's
        switching words; its alternatives are its seed form and up to alts-1 stock forms, drawn by weight."""
        if not self.spec.slots:
            return
        from itibar.text import normalize as N
        rates = np.zeros(len(toks))
        alts: list[list[list]] = []
        for i, t in enumerate(toks):
            c = N.normalize_text(t.w)
            cand = [(a, n) for a, n in self.stock.get(c, ()) if a != c]
            alt = [[t.w, t.id]]
            if cand and self.rng.random() >= self.spec.invariant:
                w = np.asarray([n for _, n in cand], dtype=float)
                k = min(self.spec.alts - 1, len(cand))
                pick = self.rng.choice(len(cand), size=k, replace=False, p=w / w.sum())
                alt += [[cand[int(j)][0], self.tid()] for j in sorted(pick)]
                rates[i] = float(np.exp(self.rng.normal(0.0, self.spec.tail)))
            alts.append(alt)
            for _, x in alt:
                self.slot_of[x] = (trad, i)
        if rates.sum() > 0:
            rates *= (rates > 0).sum() / rates.sum()
        self.slot_rate[trad] = rates
        self.slot_alts[trad] = alts

    def _switch(self, toks: list[Tok], factor: float, node: str, trad: str) -> None:
        """Stock switches on one edge: Poisson(stock_rate x factor x the text's switching words), each at a word
        drawn by its rate, to another of its alternatives (the seed's form among them)."""
        rates = self.slot_rate.get(trad)
        if rates is None:
            return
        at = [(i, self.slot_of[t.id][1]) for i, t in enumerate(toks) if t.id in self.slot_of
              and self.slot_of[t.id][0] == trad and rates[self.slot_of[t.id][1]] > 0]
        if not at:
            return
        w = np.asarray([rates[j] for _, j in at])
        for _ in range(self.rng.poisson(self.spec.stock_rate * factor * len(at))):
            i, j = at[int(self.rng.choice(len(at), p=w / w.sum()))]
            alts = self.slot_alts[trad][j]
            cur = next(k for k, (_, x) in enumerate(alts) if x == toks[i].id)
            k = int(self.rng.choice([q for q in range(len(alts)) if q != cur]))
            old = toks[i]
            toks[i] = Tok(alts[k][0], alts[k][1])
            self.mutations.append({"mid": len(self.mutations), "trad": trad, "node": node, "cls": "stock",
                                   "slot": j, "old": [old.id], "new": [toks[i].id], "old_w": [old.w],
                                   "new_w": [alts[k][0]], "back": k == 0})

    def leaf_switch(self, toks: list[Tok], edges: int, node: str, trad: str) -> list[Tok]:
        """Polygenesis (gate 8's bench): each switching word of a leaf's text goes to another of its forms with
        chance 1 - exp(-stock_rate x its rate x the chain's edges), on its own, inheriting nothing."""
        rates = self.slot_rate.get(trad)
        if not self.spec.polygenesis or rates is None:
            return toks
        out = list(toks)
        for i, t in enumerate(out):
            sl = self.slot_of.get(t.id)
            if sl is None or sl[0] != trad or rates[sl[1]] <= 0:
                continue
            if self.rng.random() < 1 - math.exp(-self.spec.stock_rate * rates[sl[1]] * edges):
                alts = self.slot_alts[trad][sl[1]]
                cur = next(k for k, (_, x) in enumerate(alts) if x == t.id)
                k = int(self.rng.choice([q for q in range(len(alts)) if q != cur]))
                out[i] = Tok(alts[k][0], alts[k][1])
                self.mutations.append({"mid": len(self.mutations), "trad": trad, "node": node, "cls": "stock",
                                       "slot": sl[1], "old": [t.id], "new": [alts[k][1]], "old_w": [t.w],
                                       "new_w": [alts[k][0]], "back": k == 0})
        return out

    def pull_back(self, toks: list[Tok], year: int | None, node: str, trad: str) -> list[Tok]:
        """The vulgate pull at the book (v4): each switched word set back to the seed's form with chance
        pull x (year - PULL_FROM) / 100."""
        if not self.spec.slots or self.spec.pull <= 0 or not year or year <= PULL_FROM:
            return toks
        pr = min(1.0, self.spec.pull * (year - PULL_FROM) / 100.0)
        out = list(toks)
        for i, t in enumerate(out):
            sl = self.slot_of.get(t.id)
            if sl is None or sl[0] != trad:
                continue
            seed_form, seed_id = self.slot_alts[trad][sl[1]][0]
            if t.id != seed_id and self.rng.random() < pr:
                out[i] = Tok(seed_form, seed_id)
                self.mutations.append({"mid": len(self.mutations), "trad": trad, "node": node, "cls": "vulgate",
                                       "slot": sl[1], "old": [t.id], "new": [seed_id], "old_w": [t.w],
                                       "new_w": [seed_form], "back": True})
        return out

    def set_unstable(self, trad: str, toks: list[Tok]) -> None:
        """A text's unstable places (v3): per recurrent class, a few of its seed words where that change can fall."""
        if self.spec.recurrent <= 0:
            return
        from itibar.text import normalize as N
        out = {}
        for cls in RECURRENT:
            ok = [t.id for t in toks if _recur(cls, N.normalize_text(t.w)) is not None]
            k = min(self.spec.unstable, len(ok))
            out[cls] = {ok[int(j)] for j in self.rng.choice(len(ok), size=k, replace=False)} if k else set()
        self.unstable[trad] = out

    def _recurrent(self, toks: list[Tok], cls: str, node: str, trad: str) -> bool:
        """A recurrent change at one of the text's unstable places still holding its seed word; False if none."""
        from itibar.text import normalize as N
        places = self.unstable.get(trad, {}).get(cls, set())
        at = [i for i, t in enumerate(toks) if t.id in places]
        if not at:
            return False
        i = at[int(self.rng.integers(len(at)))]
        old = toks[i]
        c = N.normalize_text(old.w)
        new = _recur(cls, c)
        rec = {"mid": len(self.mutations), "trad": trad, "node": node, "cls": cls, "recurrent": True}
        if cls == "omission":
            del toks[i]
            rec.update(old=[old.id], new=[], old_w=[c])
        else:
            t = Tok(new, self.tid())
            toks[i] = t
            rec.update(old=[old.id], new=[t.id], old_w=[c], new_w=[new])
        self.mutations.append(rec)
        return True

    def mutate(self, toks: list[Tok], factor: float, node: str, trad: str) -> list[Tok]:
        from itibar.text import normalize as N
        toks = list(toks)
        if self.spec.slots:
            if not self.spec.polygenesis:
                self._switch(toks, factor, node, trad)
            factor *= self.spec.telling
        n = len(toks)
        for cls in CLASSES:
            k = self.rng.poisson(self.p["rates"][cls] * n * factor)
            for _ in range(k):
                if not toks:
                    break
                if (self.spec.recurrent > 0 and cls in RECURRENT and self.rng.random() < self.spec.recurrent
                        and self._recurrent(toks, cls, node, trad)):
                    continue
                i = int(self.rng.integers(len(toks)))
                if not toks[i].w:                   # a slot's empty alternative (v4): nothing to change there
                    continue
                rec = {"mid": len(self.mutations), "trad": trad, "node": node, "cls": cls}
                if cls in ("substitution", "same_root", "function_word", "spelling"):
                    old = toks[i]
                    c = N.normalize_text(old.w)
                    new = None
                    if cls == "function_word":
                        new = c[1:] if c[:1] in ("و", "ف") and len(c) > 3 else ("و" + c if self.rng.random() < .5 else "ف" + c)
                    elif cls == "spelling":
                        j = c.find("ا", 1)
                        new = (c[:j] + c[j + 1:]) if 0 < j < len(c) - 1 else None
                    else:
                        opts = self.pairs[cls].get(c)
                        if opts:
                            new = opts[int(self.rng.integers(len(opts)))]
                        elif cls == "substitution" and self.all_subs:
                            new = self.all_subs[int(self.rng.integers(len(self.all_subs)))]
                    if not new or new == c:
                        continue
                    t = Tok(new, self.tid())
                    toks[i] = t
                    rec.update(old=[old.id], new=[t.id], old_w=[c], new_w=[new])
                elif cls == "addition":
                    phrase = self.p["additions"][int(self.rng.integers(len(self.p["additions"])))]
                    new = [Tok(w, self.tid()) for w in phrase]
                    toks[i:i] = new
                    rec.update(old=[], new=[t.id for t in new], new_w=phrase, after=toks[i - 1].id if i else None)
                elif cls == "omission":
                    size = int(self.rng.integers(1, 4))
                    gone = toks[i:i + size]
                    del toks[i:i + size]
                    rec.update(old=[t.id for t in gone], new=[], old_w=[N.normalize_text(t.w) for t in gone])
                elif cls == "order":
                    if i + 1 >= len(toks):
                        continue
                    a, b = toks[i], toks[i + 1]
                    if N.normalize_text(a.w) == N.normalize_text(b.w):
                        continue
                    na, nb = Tok(b.w, self.tid()), Tok(a.w, self.tid())
                    toks[i], toks[i + 1] = na, nb
                    rec.update(old=[a.id, b.id], new=[na.id, nb.id])
                self.mutations.append(rec)
        # passages: two neighbouring stretches swapped (the same things told in another order), and a stretch
        # retold in other words (words of other traditions' texts, so nothing aligns there)
        for cls, rate in (("passage_order", REORDER_RATE), ("rewrite", REWRITE_RATE)):
            for _ in range(self.rng.poisson(rate * factor)):
                if len(toks) < 12:
                    break
                rec = {"mid": len(self.mutations), "trad": trad, "node": node, "cls": cls}
                if cls == "passage_order":
                    la, lb = int(self.rng.integers(3, 7)), int(self.rng.integers(3, 7))
                    i = int(self.rng.integers(0, len(toks) - la - lb + 1))
                    a, b = toks[i:i + la], toks[i + la:i + la + lb]
                    toks[i:i + la + lb] = b + a
                    rec.update(old=[t.id for t in a + b], new=[t.id for t in b + a])
                else:
                    ln = int(self.rng.integers(5, 13))
                    i = int(self.rng.integers(0, max(1, len(toks) - ln + 1)))
                    j = int(self.rng.integers(0, len(self.other_words) - ln))
                    gone = toks[i:i + ln]
                    new = [Tok(w, self.tid()) for w in self.other_words[j:j + ln]]
                    toks[i:i + ln] = new
                    rec.update(old=[t.id for t in gone], new=[t.id for t in new],
                               old_w=[N.normalize_text(t.w) for t in gone], new_w=[N.normalize_text(t.w) for t in new])
                self.mutations.append(rec)
        return toks


# words a compiler does not state as a difference on their own («غير أنه قال: فقال»): speech verbs, titles, particles
_STATE_NOT = frozenset("""قال فقال وقال قالوا قالت فقالت يقول يقولون الله رسول النبي بنت ابن بن الي إلى على علي وهو
وهي هو هي في من عن أن ان إن كان وكان فكان ذلك هذا هذه""".split())


_TRANSMIT = __import__("re").compile(r"^[وف]?(?:سمع|حدث|اخبر|انبا|نبا|عن$|قال$)")


def _name(rawi: dict) -> str:
    """A short form of a narrator's name for the chain text: his name and his father's («عبد الله بن عمرو»)."""
    words = (rawi.get("name") or "فلان").split()
    out, i = [], 0

    def unit():
        nonlocal i
        if i < len(words):
            n = 2 if words[i] in ("عبد", "أبو", "أبي", "أبا", "أم", "ابن") and i + 1 < len(words) else 1
            out.extend(words[i:i + n])
            i += n
    unit()
    if i < len(words) and words[i] in ("بن", "بنت"):
        out.append(words[i])
        i += 1
        unit()
    return " ".join(out)


def _noise(text: str, book: int, rng: np.random.Generator) -> str:
    """Editorial differences between books: none of them may become a variant."""
    style = book % 4
    if style in (0, 3):
        text = "".join(ch for ch in text if ch not in _MARKS)
    if style == 1:
        text = text.replace("ﷺ", "صلى الله عليه وسلم")
    words = text.split(" ")
    for i, w in enumerate(words):
        r = rng.random()
        if w.endswith("ة") and r < .3:
            words[i] = w[:-1] + "ه"
        elif w.startswith("أ") and r < .2:
            words[i] = "ا" + w[1:]
    return " ".join(words)


KINDS = ("copy_branch", "dive", "swap_companion", "mix_teachers", "invented_strand")


def _common_link(chains: list[list[int]]) -> int:
    """Index (companion first) of the deepest narrator every chain shares, the companion being 0."""
    depth = 0
    while all(len(c) > depth + 1 and c[depth] == chains[0][depth] for c in chains):
        depth += 1
    return depth - 1


def _dump(out: dict) -> str:
    """params.json: sorted keys, one element of each list per line (compact, and a change diffs as lines)."""
    def one(v):
        return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    parts = []
    for k in sorted(out):
        v = out[k]
        if isinstance(v, list) and v:
            parts.append(json.dumps(k) + ":[\n" + ",\n".join(one(x) for x in v) + "\n]")
        else:
            parts.append(json.dumps(k) + ":" + one(v))
    return "{\n" + ",\n".join(parts) + "\n}\n"


def load_params(path: Path = PARAMS) -> dict:
    """params.json with its source tables as row dicts again."""
    p = json.loads(path.read_text(encoding="utf-8"))
    for name in ("rawis", "books", "book_compilers"):
        cols = p.pop(name + "_columns")
        p[name] = [dict(zip(cols, r)) for r in p[name]]
    return p


def _forge_plan(trads: list[dict], n_spare: int) -> tuple[dict, dict]:
    """Which forgery each tradition carries: every sixth tradition none; the others, in order, the type with the
    fewest plants so far among those its chain tree allows, until each type has PER_KIND (D154)."""
    plan, cl_of, n = {}, {}, Counter()
    for i, t in enumerate(trads):
        if i % 6 == 5:
            continue
        chains = [c["rawis"] for c in t["chains"]]
        ok = {"swap_companion"}
        if len({c[1] for c in chains}) >= 2:
            ok.add("copy_branch")
        if any(len(c) >= 5 for c in chains):
            ok.add("dive")
        mids = {tuple(c[:3]) for c in chains if len(c) >= 3}
        if any(a[1] != b[1] for a in mids for b in mids):
            ok.add("mix_teachers")
        cl = _common_link(chains)
        if cl >= 1 and n_spare >= cl - 1:
            ok.add("invented_strand")
        can = [k for k in KINDS if k in ok and n[k] < PER_KIND]
        if not can:
            continue
        k = min(can, key=lambda x: (n[x], KINDS.index(x)))
        plan[t["id"]] = k
        n[k] += 1
        if k == "invented_strand":
            cl_of[t["id"]] = cl
            n_spare -= cl - 1
    return plan, cl_of


class _World:
    """Where a world's wording comes from (§3.7). On each edge below the companion, with probability mu[class of the
    student], the student's text comes from elsewhere, by one of four mechanisms in equal shares: a copy of another
    line's text at his depth (a brother line first), a dive (deferred until the tree is done: the text of a later
    generation in another line), a mix (the first half his teacher's, the second another teacher's line at his
    depth), a swap (the text at his depth in another companion's report of the same cluster, where one is in the
    world and already written; else a copy). A source must be in another line; with none, the edge is honest."""
    KINDS = ("copy", "dive", "mix", "swap")

    def __init__(self, g: "Gen", spec: Spec, p: dict, trads: list[dict]):
        self.g, self.spec, self.rng = g, spec, g.rng
        self.rank = {r["id"]: (0 if r.get("is_stub") else int(r.get("rank_no") or 0)) for r in p["rawis"]}
        self.cluster = {t["id"]: t["source_report"].rsplit("-", 1)[0] for t in trads}
        self.texts: dict[str, dict] = {}          # tradition -> node -> tokens, once written
        self.edges = Counter()                    # (class, borrowed kind or "") over edges below the companion
        self.dives: dict[str, list] = defaultdict(list)

    def cls(self, rawi: int) -> int:
        lv = self.rank.get(rawi, 0)
        return 0 if 1 <= lv <= 3 else (1 if 4 <= lv <= 7 else 2)

    @staticmethod
    def _other(node: tuple, x: tuple) -> bool:
        return x[:len(node)] != node and node[:len(x)] != x

    def source(self, tr: str, node: tuple, ptoks: list, text_at: dict) -> list:
        if len(node) < 2:
            return ptoks
        c = self.cls(node[-1])
        mu = self.spec.mu[c]
        if mu <= 0 or self.rng.random() >= mu:
            self.edges[(c, "")] += 1
            return ptoks
        kind = self.KINDS[int(self.rng.integers(4))]
        same = [x for x in text_at if len(x) == len(node) and self._other(node, x)]
        bros = [x for x in same if x[:-1] == node[:-1]]
        out = None
        if kind == "dive":
            self.dives[tr].append(node)
            self.edges[(c, "dive")] += 1
            return ptoks
        if kind == "swap":
            others = [t for t, txt in self.texts.items() if self.cluster[t] == self.cluster[tr] and t != tr]
            if others:
                t = others[int(self.rng.integers(len(others)))]
                cand = sorted(self.texts[t], key=lambda x: (abs(len(x) - len(node)), x))
                out = list(self.texts[t][cand[0]]) if cand else None
            if out is None:
                kind = "copy"
        if kind == "mix":
            other = [x for x in same if x[:-1] != node[:-1]] or bros
            if other:
                o = text_at[other[int(self.rng.integers(len(other)))]]
                out = list(ptoks[:len(ptoks) // 2]) + list(o[len(o) // 2:])
        if kind == "copy":
            pool = bros or same
            if pool:
                out = list(text_at[pool[int(self.rng.integers(len(pool)))]])
        if out is None:
            self.edges[(c, "")] += 1
            return ptoks
        self.edges[(c, kind)] += 1
        return out

    def finish(self, tr: str, order: list, text_at: dict, compiler_rawis: set) -> None:
        """The deferred dives, top down: the student's text is a later generation's in another line, and his line is
        written again below him."""
        for node in self.dives.get(tr, []):
            later = [x for x in text_at if len(x) > len(node) and self._other(node, x)]
            if not later:
                later = [x for x in text_at if len(x) == len(node) and self._other(node, x)]
            if not later:
                continue
            deep = max(len(x) for x in later)
            pool = [x for x in later if len(x) >= min(deep, len(node) + 2)]
            src = pool[int(self.rng.integers(len(pool)))]
            text_at[node] = self.g.mutate(text_at[src], self.g.carefulness(node[-1]) * self.spec.drift,
                                          "/".join(map(str, node)), tr)
            for x in order:
                if len(x) > len(node) and x[:len(node)] == node:
                    f = self.g.carefulness(x[-1]) * (0.05 if x[-2] in compiler_rawis and len(x) > 2 else 1.0)
                    text_at[x] = self.g.mutate(text_at[x[:-1]], f * self.spec.drift, "/".join(map(str, x)), tr)
        self.texts[tr] = text_at

    def summary(self) -> dict:
        names = ("trusted", "middle", "distrusted")
        out = {}
        for c, nm in enumerate(names):
            n = sum(v for (k, _), v in self.edges.items() if k == c)
            out[nm] = {"edges": n, **{kind: self.edges[(c, kind)] for kind in self.KINDS}}
        return out


def generate(seed: int | None = None, parquet_dir: Path = PARQUET, truth_dir: Path = TRUTH,
             params_path: Path = PARAMS, spec: Spec = Spec()) -> dict:
    from itibar.text import normalize as N
    p = load_params(params_path)
    seed = seed or p["seed"]
    g = Gen(p, seed, spec)
    rng = g.rng
    rawis = {r["id"]: r for r in p["rawis"]}
    from itibar import grades
    gaps = {k for k, v in grades.load().placeholders.items() if v["role"] == "gap"}
    compilers = {r["book_id"]: r.get("compiler_rawi_id") for r in p["book_compilers"]}
    year_of = {r["id"]: r.get("author_death_year") for r in p["books"]}
    compiler_rawis = {v for v in compilers.values() if v}
    H, HR, S, SR = [], [], [], []
    TV, TF = [], []
    next_hid, next_sid = 1, 1
    no_in_book: Counter = Counter()
    spare = list(p["spare_rawis"])
    trads = p["traditions"]
    # meaning groups: plain traditions in groups of GROUP_SIZES sayings in turn; a big report alone; a sibling or a
    # composite in its partner's group. A saying is a plain or big tradition's; a sibling carries its partner's
    # saying; a composite is a saying of its own that contains its partner's
    group_of, saying_of, contains_of = {}, {}, {}
    for t in trads:
        if t["role"] == "plain":
            group_of[t["id"]] = 900000 + t["bench_group"]
    for t in trads:
        saying_of[t["id"]] = t["partner"] if t["role"] == "sibling" else t["id"]
        contains_of[t["id"]] = t["partner"] if t["role"] == "composite" else None
        if t["role"] == "big":
            group_of[t["id"]] = 800000 + int(t["id"][1:])
        elif t["role"] in ("sibling", "composite"):
            group_of[t["id"]] = group_of[t["partner"]]
    if spec.world:
        group_of = {t["id"]: int(t["group_id"]) for t in trads}
    forge_plan, cl_of = _forge_plan(trads, len(spare)) if not spec.world else ({}, {})
    if spec.null:
        forge_plan, cl_of = {}, {}
    W = _World(g, spec, p, trads) if spec.world else None
    seed_of: dict[str, list[Tok]] = {}
    TT = []
    for t in trads:
        tr = t["id"]
        chains = [list(c["rawis"]) for c in t["chains"]]
        books = [c["book_id"] for c in t["chains"]]
        forgery = forge_plan.get(tr)
        fdetail: dict = {}
        if forgery == "invented_strand":
            # the common link: the deepest position every chain shares; the strand above it is replaced
            cl = cl_of[tr]
            inv = [t["alt_companion"]] + [spare.pop() for _ in range(cl - 1)]
            fdetail = {"common_link": chains[0][cl], "replaced": chains[0][:cl], "invented": inv}
            chains = [inv + c[cl:] for c in chains]
        # the companion's text: the seed; a sibling's is its partner's saying drifted at the root; a composite's is
        # its own text with its partner's saying (drifted half as far) in the middle
        if t["role"] == "sibling":
            seed_toks = g.mutate(seed_of[t["partner"]], t["drift"], f"{tr}/root", tr)
        elif t["role"] == "composite":
            own = [Tok(w, g.tid()) for w in t["seed_text"].split()]
            inner = g.mutate(seed_of[t["partner"]], t["drift"] / 2, f"{tr}/root", tr)
            seed_toks = own[:len(own) // 2] + inner + own[len(own) // 2:]
        else:
            seed_toks = [Tok(w, g.tid()) for w in t["seed_text"].split()]
        seed_of[tr] = seed_toks
        g.set_unstable(tr, seed_toks)
        g.set_slots(tr, seed_toks)
        TT.append({"tradition": tr, "role": t["role"], "partner": t.get("partner"), "drift": t.get("drift"),
                   "saying": saying_of[tr],
                   "contains": contains_of[tr], "group_id": group_of[tr], "companion": chains[0][0],
                   "source_report": t["source_report"], "chains": len(chains),
                   "seed_text": " ".join(x.w for x in seed_toks), "seed_ids": [x.id for x in seed_toks]})
        # the tree of path prefixes, companion first
        text_at: dict[tuple, list[Tok]] = {}
        order = sorted({tuple(c[:k]) for c in chains for k in range(1, len(c) + 1)}, key=lambda x: (len(x), x))
        mix = None
        if forgery == "mix_teachers":
            # the mixer (a, generated after b) takes the second half of b's text: a narrator who heard two teachers
            mids = [x for x in order if len(x) == 3]
            pairs_ = [(a, b) for a in mids for b in mids if a[1] != b[1] and b < a]
            a, b = pairs_[int(rng.integers(len(pairs_)))]
            mix = (a, b)
            fdetail = {"mixer": a[-1], "own_teacher": a[-2], "other_teacher": b[-2], "other_path": list(b)}
        for node in order:
            if node in text_at:
                continue
            parent = node[:-1]
            if not parent:
                text_at[node] = seed_toks
                continue
            ptoks = text_at.get(parent) if len(parent) > 1 else text_at.get(parent, seed_toks)
            factor = g.carefulness(node[-1])
            if parent[-1] in compiler_rawis and len(parent) > 1:
                factor *= 0.05                  # a later compiler copying an earlier book
            if W is not None:
                ptoks = W.source(tr, node, ptoks, text_at)
            text_at[node] = g.mutate(ptoks, factor * spec.drift, "/".join(map(str, node)), tr)
            # narration by meaning: now and then a student retells the whole text in his own words (the word-level
            # rates are measured inside families; this is the variation between them)
            if rng.random() < RETELL_RATE * spec.retell * min(factor, 3.0):
                text_at[node] = g.mutate(text_at[node], RETELL_DRIFT, "/".join(map(str, node)) + "/retold", tr)
            if mix and node == mix[0] and mix[1] in text_at:
                own, other = text_at[node], text_at[mix[1]]
                text_at[node] = own[:len(own) // 2] + other[len(other) // 2:]
            # honest contamination (v3): a passage replaced with another line's text at the same depth, a brother
            # line where there is one (no forgery: recorded as a source of mismatch)
            if spec.contamination > 0 and rng.random() < spec.contamination:
                same = [x for x in text_at if len(x) == len(node) and x != node]
                sib = [x for x in same if x[:-1] == parent]
                pool = sib or same
                if pool:
                    src_node = pool[int(rng.integers(len(pool)))]
                    own, src_t = list(text_at[node]), text_at[src_node]
                    ln = int(rng.integers(5, 13)) if not spec.contam_frac else max(2, int(round(
                        len(own) * (spec.contam_frac[0] + (spec.contam_frac[1] - spec.contam_frac[0]) * rng.random()))))
                    if len(own) >= ln + 2 and len(src_t) >= ln + 2:
                        i = int(rng.integers(0, len(own) - ln + 1))
                        j = min(len(src_t) - ln, int(round(i * len(src_t) / len(own))))
                        gone = own[i:i + ln]
                        own[i:i + ln] = src_t[j:j + ln]
                        text_at[node] = own
                        g.mutations.append({"mid": len(g.mutations), "trad": tr, "node": "/".join(map(str, node)),
                                            "cls": "contamination", "source": "/".join(map(str, src_node)),
                                            "old": [x.id for x in gone], "new": [x.id for x in src_t[j:j + ln]],
                                            "old_w": [N.normalize_text(x.w) for x in gone],
                                            "new_w": [N.normalize_text(x.w) for x in src_t[j:j + ln]]})
        if W is not None:
            W.finish(tr, order, text_at, compiler_rawis)
        # versions at the leaves (compiler nodes); the forgeries that touch one chain
        leaf_text = {i: list(text_at[tuple(c)]) for i, c in enumerate(chains)}
        if spec.slots:
            # the vulgate pull at the book, then a slot's empty alternative leaves no word in the text
            leaf_text = {i: [x for x in g.pull_back(
                g.leaf_switch(toks, len(chains[i]) - 1, "/".join(map(str, chains[i])) + "/leaf", tr),
                year_of.get(books[i]), "/".join(map(str, chains[i])) + "/book", tr) if x.w]
                for i, toks in leaf_text.items()}
        if spec.null:
            # the null twin: the leaf texts shuffled among the chains, so wording carries no branch
            perm = rng.permutation(len(chains))
            base = leaf_text
            leaf_text = {i: list(base[int(perm[i])]) for i in range(len(chains))}
        claimed = {i: list(c) for i, c in enumerate(chains)}
        if forgery == "copy_branch":
            tops = defaultdict(list)
            for i, c in enumerate(chains):
                tops[c[1]].append(i)
            ks = sorted(tops)
            src, dst = tops[ks[0]][0], tops[ks[1]][-1]
            leaf_text[dst] = list(leaf_text[src])
            fdetail = {"chain": dst, "copied_from_chain": src}
        elif forgery == "dive":
            i = next(i for i, c in enumerate(chains) if len(c) >= 5)
            c = chains[i]
            new = [c[0]] + c[3:]
            chains.append(new)
            books.append(books[i])
            claimed[len(chains) - 1] = new
            leaf_text[len(chains) - 1] = list(leaf_text[i])
            fdetail = {"chain": len(chains) - 1, "copies_chain": i, "skipped": c[1:3]}
        elif forgery == "swap_companion":
            i = len(chains) - 1
            claimed[i] = [t["alt_companion"]] + chains[i][1:]
            fdetail = {"chain": i, "true_companion": chains[i][0], "claimed_companion": t["alt_companion"]}
        # records per book
        by_book = defaultdict(list)
        for i, b in enumerate(books):
            by_book[b].append(i)
        if spec.null:
            # ... and in half the books every version of the tradition harmonised to one of them
            for b, idx in by_book.items():
                if (b + seed) % 2 == 0:
                    for i in idx:
                        leaf_text[i] = list(leaf_text[min(idx)])
        chain_sid = {}
        for b in sorted(by_book):
            idx = by_book[b]
            rng.shuffle(idx)
            records: list[dict] = []
            if len(idx) >= 2 and rng.random() < .45:
                take = idx[:min(len(idx), int(rng.integers(2, 4)))]
                mode = ["designated", "last", "first"][int(rng.integers(3))]
                # a compiler joins chains with «ح» only where each has a narrator of its own below the one they
                # meet at (else there is nothing to write before «قالا»), and designates «واللفظ له» on a teacher
                # who heads one chain only (else the designation names two)
                meet = 0
                while all(len(claimed[i]) > meet + 1 and claimed[i][meet] == claimed[take[0]][meet] for i in take):
                    meet += 1
                if all(len(claimed[i]) - 1 > meet for i in take):
                    idx = idx[len(take):]
                    heads = Counter(claimed[i][-2] for i in take)
                    own = [i for i in take if heads[claimed[i][-2]] == 1]
                    if mode == "designated" and not own:
                        mode = "last"
                    src = own[int(rng.integers(len(own)))] if mode == "designated" else (
                        take[-1] if mode == "last" else take[0])
                    records.append({"chains": take, "mode": mode, "src": src})
            while idx:
                i = idx.pop()
                rec = {"chains": [i], "mode": "single", "src": i, "after": []}
                if idx and rng.random() < .35:
                    j = idx.pop()
                    rec["after"] = [(j, ["same_as", "similar_to", "same_except"][int(rng.integers(3))])]
                records.append(rec)
            for rec in records:
                hid = next_hid
                next_hid += 1
                no_in_book[b] += 1
                parts, ments = [], []
                pos = 0

                def put(s: str, rawi: int | None = None):
                    nonlocal pos
                    if rawi is not None:
                        ments.append((rawi, pos, pos + len(s)))
                    parts.append(s)
                    pos += len(s)
                cs = rec["chains"]
                meet = 0
                while all(len(claimed[i]) > meet + 1 and claimed[i][meet] == claimed[cs[0]][meet] for i in cs):
                    meet += 1
                meet -= 1                       # index (companion first) of the last shared narrator
                for k, i in enumerate(cs):
                    c = claimed[i]
                    lower = list(reversed(c[meet + 1:-1])) if len(cs) > 1 else list(reversed(c[:-1]))
                    put("حدثنا " if k == 0 else " ح وحدثنا ")
                    for m, r in enumerate(lower):
                        if m:
                            put(" ، حدثنا " if m < 2 else " ، عن ")
                        put(_name(rawis.get(r, {})), r)
                        if m == 0 and rec["mode"] == "designated" and i == rec["src"]:
                            put(" ، واللفظ له")
                    if len(cs) == 1:
                        break
                if len(cs) > 1:
                    upper = list(reversed(claimed[cs[0]][:meet + 1]))
                    put(" ، قالوا : حدثنا " if len(cs) > 2 else " ، قالا : حدثنا ")
                    for m, r in enumerate(upper):
                        if m:
                            put(" ، عن ")
                        put(_name(rawis.get(r, {})), r)
                frame = t["seed_frame"]
                put(" ، قال : " if frame else " ، عن النبي ﷺ ، قال : ")
                body = leaf_text[rec["src"]]
                cut_at = None
                if rng.random() < .07 and len(body) > 12:
                    cut_at = int(len(body) * (0.4 + 0.4 * rng.random()))
                text_words = [x.w for x in body[:cut_at]] if cut_at else [x.w for x in body]
                text = _noise(" ".join(text_words), b, rng)
                mstart = pos
                put(text)
                if cut_at:
                    put(" فذكر الحديث")
                mend = pos
                kind = "partial" if cut_at else "full"
                if len(cs) == 1:
                    basis = "single"
                elif rec["mode"] == "designated":
                    basis = "designated"
                else:
                    basis = "meeting"
                # the meeting narrator: the one nearest the compiler that every chain passes through (D132); it
                # is the last narrator written once («قالا: حدثنا …») unless the lines part and rejoin below it.
                # A break placeholder («موضع انقطاع») is no narrator and never the meeting
                common = set.intersection(*(set(claimed[i][:-1]) for i in cs)) - gaps
                meeting = next((r for r in reversed(claimed[cs[0]][:-1]) if r in common), None)
                blocks = [{"block": 0, "chains": cs, "kind": kind, "basis": basis, "src": rec["src"],
                           "cut_at": cut_at, "meeting": meeting if len(cs) > 1 else None,
                           "mode": rec["mode"]}]
                for j, how in rec.get("after", []):
                    c = claimed[j]
                    put(" . وحدثنا ")
                    for m, r in enumerate(reversed(c[:-1])):
                        if m:
                            put(" ، عن ")
                        put(_name(rawis.get(r, {})), r)
                    stated = None
                    if how == "same_as":
                        put(" ، بمثله")
                    elif how == "similar_to":
                        put(" ، نحوه")
                    else:
                        mine = [x.w for x in leaf_text[j]]
                        theirs = {N.normalize_text(x.w) for x in body}
                        # the first word of its own that is text (no speech verb, title, particle, transmission
                        # word or name), stated with its neighbours, as compilers quote a difference
                        nw = [N.normalize_text(w) for w in mine]
                        diff = [k for k, w in enumerate(nw) if w not in theirs and len(w) > 2 and w not in _STATE_NOT
                                and not _TRANSMIT.match(w) and not (k + 1 < len(nw) and nw[k + 1] in ("بن", "بنت"))
                                and not (k and nw[k - 1] in ("بن", "بنت", "ابو", "ابي", "ابا", "عبد"))]
                        if diff:
                            k = diff[0]
                            stated = " ".join(mine[max(0, k - 1):k + 2])
                            put(f" ، بمثله غير أنه قال : {stated}")
                        else:
                            how = "same_as"
                            put(" ، بمثله")
                    blocks.append({"block": len(blocks), "chains": [j], "kind": how, "basis": "single", "src": j,
                                   "cut_at": None, "meeting": None, "stated": stated})
                nass = "".join(parts)
                H.append({"id": hid, "book_id": b, "no_inbook": no_in_book[b], "page_no": 1, "type_no": 1,
                          "type": "مرفوع", "matn_no": None, "matn": None, "group_id": group_of[tr], "takhrij": None,
                          "taraf_nass": None, "nass": nass, "matn_start": mstart, "matn_end": mend})
                for k, (r, a, e) in enumerate(ments):
                    HR.append({"hadith_id": hid, "seq": k, "rawi_id": r, "start": a, "end": e})
                for bl in blocks:
                    for i in bl["chains"]:
                        sid = next_sid
                        next_sid += 1
                        chain_sid[i] = sid
                        c = claimed[i]
                        S.append({"id": sid, "hadith_id": hid, "matn_no": None, "matn": None, "hukum": None,
                                  "group_id": group_of[tr], "takhrij": None, "max_rank": None, "length": len(c)})
                        for pos_, r in enumerate(reversed(c)):
                            SR.append({"sanad_id": sid, "pos": pos_, "rawi_id": r})
                    true_text = [x.w for x in leaf_text[bl["src"]]]
                    TV.append({"hadith_id": hid, "block": bl["block"], "version_id": hid * 100 + bl["block"],
                               "tradition": tr, "saying": saying_of[tr], "contains": contains_of[tr],
                               "role": t["role"], "group_id": group_of[tr], "book_id": b, "kind": bl["kind"],
                               "basis": bl["basis"], "chains": [chain_sid[i] for i in bl["chains"]],
                               "source_chain": chain_sid[bl["src"]], "meeting_rawi": bl["meeting"],
                               "cut_at": bl["cut_at"], "stated": bl.get("stated"), "mode": bl.get("mode", "single"),
                               "companion": claimed[bl["chains"][0]][0],
                               "true_companion": chains[bl["chains"][0]][0] if bl["chains"][0] < len(chains) else None,
                               "text": " ".join(true_text), "token_ids": [x.id for x in leaf_text[bl["src"]]],
                               "chain_texts": json.dumps({str(chain_sid[i]): " ".join(x.w for x in leaf_text[i])
                                                          for i in bl["chains"]}, ensure_ascii=False)})
        if forgery:
            d = dict(fdetail)
            for key in ("chain", "copied_from_chain", "copies_chain"):
                if key in d:
                    d[key] = chain_sid.get(d[key])
            TF.append({"tradition": tr, "type": forgery, "detail": json.dumps(d, ensure_ascii=False),
                       "detectable": forgery != "invented_strand"})
    # tables
    parquet_dir.mkdir(parents=True, exist_ok=True)
    truth_dir.mkdir(parents=True, exist_ok=True)
    used = {r["rawi_id"] for r in SR} | {r["rawi_id"] for r in HR}
    _write(parquet_dir / "hadiths.parquet", H, {"id": pa.int64(), "book_id": pa.int64(), "no_inbook": pa.int64(),
           "page_no": pa.int64(), "type_no": pa.int64(), "type": pa.string(), "matn_no": pa.int64(),
           "matn": pa.string(), "group_id": pa.int64(), "takhrij": pa.int64(), "taraf_nass": pa.string(),
           "nass": pa.string(), "matn_start": pa.int64(), "matn_end": pa.int64()})
    _write(parquet_dir / "hadith_rawis.parquet", HR, {"hadith_id": pa.int64(), "seq": pa.int64(), "rawi_id": pa.int64(),
           "start": pa.int64(), "end": pa.int64()})
    _write(parquet_dir / "sanads.parquet", S, {"id": pa.int64(), "hadith_id": pa.int64(), "matn_no": pa.int64(),
           "matn": pa.string(), "hukum": pa.string(), "group_id": pa.int64(), "takhrij": pa.int64(),
           "max_rank": pa.int64(), "length": pa.int64()})
    _write(parquet_dir / "sanad_rawis.parquet", SR, {"sanad_id": pa.int64(), "pos": pa.int64(), "rawi_id": pa.int64()})
    _write_rows(parquet_dir / "rawis.parquet", [r for r in p["rawis"] if r["id"] in used])
    _write_rows(parquet_dir / "books.parquet", p["books"])
    _write_rows(parquet_dir / "book_compilers.parquet", p["book_compilers"])
    groups = sorted(set(group_of.values()))
    _write(parquet_dir / "meaning_groups.parquet", [{"id": gid, "taraf_id": gid, "is_qudsi": 0, "matn_no": None,
           "sahaba_qty": None, "repeat_qty": None, "nass": None} for gid in groups],
           {"id": pa.int64(), "taraf_id": pa.int64(), "is_qudsi": pa.int64(), "matn_no": pa.int64(),
            "sahaba_qty": pa.int64(), "repeat_qty": pa.int64(), "nass": pa.string()})
    meta = [{"key": "source", "value": "itibar synthetic bench"}, {"key": "bench_version", "value": str(spec.version)},
            {"key": "seed", "value": str(seed)}]
    if spec != Spec():
        meta.append({"key": "spec", "value": json.dumps(spec.__dict__, sort_keys=True)})
    _write(parquet_dir / "meta.parquet", meta, {"key": pa.string(), "value": pa.string()})
    _write(truth_dir / "versions.parquet", TV, {"hadith_id": pa.int64(), "block": pa.int64(), "version_id": pa.int64(),
           "tradition": pa.string(), "saying": pa.string(), "contains": pa.string(), "role": pa.string(),
           "group_id": pa.int64(), "book_id": pa.int64(), "kind": pa.string(),
           "basis": pa.string(), "chains": pa.list_(pa.int64()), "source_chain": pa.int64(),
           "meeting_rawi": pa.int64(), "cut_at": pa.int64(), "stated": pa.string(), "mode": pa.string(), "companion": pa.int64(),
           "true_companion": pa.int64(), "text": pa.string(), "token_ids": pa.list_(pa.int64()),
           "chain_texts": pa.string()})
    mschema = {"mid": pa.int64(), "tradition": pa.string(), "node": pa.string(), "cls": pa.string(),
               "old": pa.list_(pa.int64()), "new": pa.list_(pa.int64()), "old_w": pa.string(), "new_w": pa.string()}
    if spec.version >= 3:
        mschema.update(recurrent=pa.bool_(), source=pa.string())
    if spec.slots:
        mschema.update(slot=pa.int64(), back=pa.bool_())
    _write(truth_dir / "mutations.parquet", [{"mid": m["mid"], "tradition": m["trad"], "node": m["node"],
           "cls": m["cls"], "old": m.get("old", []), "new": m.get("new", []),
           "old_w": " ".join(m.get("old_w", []) or []), "new_w": " ".join(m.get("new_w", []) or []),
           "recurrent": bool(m.get("recurrent")), "source": m.get("source"), "slot": m.get("slot"),
           "back": m.get("back")} for m in g.mutations], mschema)
    _write(truth_dir / "narrators.parquet", [{"rawi_id": r, "carefulness": c} for r, c in sorted(g.careful.items())],
           {"rawi_id": pa.int64(), "carefulness": pa.float64()})
    _write(truth_dir / "traditions.parquet", TT, {"tradition": pa.string(), "role": pa.string(),
           "partner": pa.string(), "drift": pa.float64(), "saying": pa.string(), "contains": pa.string(), "group_id": pa.int64(),
           "companion": pa.int64(), "source_report": pa.string(), "chains": pa.int64(), "seed_text": pa.string(),
           "seed_ids": pa.list_(pa.int64())})
    _write(truth_dir / "forgeries.parquet", TF, {"tradition": pa.string(), "type": pa.string(), "detail": pa.string(),
           "detectable": pa.bool_()})
    out = {"traditions": len(trads), "roles": dict(Counter(t["role"] for t in trads)), "records": len(H),
           "chains": len(S), "versions": len(TV),
           "mutations": len(g.mutations), "forgeries": dict(Counter(f["type"] for f in TF))}
    if W is not None:
        out["world"] = W.summary()
    return out


def _write(path: Path, rows: list[dict], schema: dict) -> None:
    cols = {k: pa.array([r.get(k) for r in rows], t) for k, t in schema.items()}
    pq.write_table(pa.table(cols), path, compression="zstd")


def _write_rows(path: Path, rows: list[dict]) -> None:
    import pandas as pd
    pq.write_table(pa.Table.from_pandas(pd.DataFrame(rows), preserve_index=False), path, compression="zstd")


# ---------------------------------------------------------------- run and evaluate

def run_text_layer(parquet_dir: Path = PARQUET, out_dir: Path = OUT) -> None:
    """The text layer on the bench, in a subprocess with the bench as the source (the same code as the corpus)."""
    env = dict(os.environ, ITIBAR_PARQUET_DIR=str(parquet_dir), ITIBAR_OUT_DIR=str(out_dir))
    out_dir.mkdir(parents=True, exist_ok=True)
    for mod in ("itibar.text.versions", "itibar.text.morph", "itibar.text.units", "itibar.text.align"):
        subprocess.run([sys.executable, "-m", mod], env=env, check=True, stdout=subprocess.DEVNULL)


def evaluate(truth_dir: Path = TRUTH, out_dir: Path = OUT, result: Path | None = RESULT) -> dict:
    """How well the text layer recovers the bench's truth. Writes bench/result.json (unless result is None)."""
    from itibar.text import normalize as N
    tv = pq.read_table(truth_dir / "versions.parquet").to_pylist()
    tm = pq.read_table(truth_dir / "mutations.parquet").to_pylist()
    tf = pq.read_table(truth_dir / "forgeries.parquet").to_pylist()
    texts = {r["version_id"]: r for r in pq.read_table(out_dir / "texts.parquet", columns=[
        "version_id", "kind", "attrib_basis", "attrib_chains", "meeting_rawi", "alt_chains", "ref_target",
        "notes", "cut_end", "tok_cmp"]).to_pylist()}
    units = {r["version_id"]: r for r in pq.read_table(out_dir / "units.parquet").to_pylist()}
    all_sites = pq.read_table(out_dir / "sites.parquet", columns=[
        "site_id", "cluster_id", "version_id", "coverage", "reading_id", "reading_cmp", "cls", "col_from", "level"]
        ).to_pylist()
    sites = [r for r in all_sites if r["level"] == "family"]
    xsites = [r for r in all_sites if r["level"] == "cluster"]
    res: dict = {}
    vid_tr = {t["version_id"]: t["tradition"] for t in tv}
    role_of = {t["tradition"]: t["role"] for t in tv}
    # attribution (block 0 of every record): the basis, the designated chain, the meeting narrator; and the stored
    # alternative («the last chain owns the text») where the truth is that the last chain's text was written
    att, alt = Counter(), Counter()
    for t in tv:
        v = texts.get(t["version_id"])
        if t["block"] != 0 or v is None:
            continue
        exp = t["basis"]
        ok = v["attrib_basis"] == exp
        if ok and exp == "designated":
            ok = sorted(v["attrib_chains"] or []) == [t["source_chain"]]
        if ok and exp == "meeting":
            ok = v["meeting_rawi"] == t["meeting_rawi"]
        att[(exp, ok)] += 1
        if exp == "meeting":
            alt[(t["mode"], (v["alt_chains"] or [None])[0] == t["source_chain"])] += 1

    def rate(c: Counter, k) -> dict:
        n = c[(k, True)] + c[(k, False)]
        return {"n": n, "correct": round(c[(k, True)] / max(1, n), 3)}
    res["attribution"] = {b: rate(att, b) for b in ("single", "designated", "meeting")}
    res["alternative_last_chain"] = {"truth_last": rate(alt, "last"), "truth_first": rate(alt, "first")}
    # kinds
    kc = Counter()
    for t in tv:
        v = texts.get(t["version_id"])
        kc[(t["kind"], v["kind"] if v else "missing")] += 1
    res["kinds"] = {}
    for k in sorted({k for k, _ in kc}):
        n = sum(x for (a, _), x in kc.items() if a == k)
        res["kinds"][k] = {"n": n, "correct": round(kc[(k, k)] / max(1, n), 3),
                           "got": {b: x for (a, b), x in sorted(kc.items()) if a == k}}
    # references: «بمثله», «نحوه», «بمثله غير أنه قال» resolve to block 0 of their record
    ref = [(t, texts.get(t["version_id"])) for t in tv if t["block"] > 0]
    ok = sum(1 for t, v in ref if v and v["ref_target"] == t["hadith_id"] * 100)
    res["references"] = {"n": len(ref), "resolved_correctly": round(ok / max(1, len(ref)), 3)}
    # clusters, against the sayings (D156): two versions belong together when they carry one saying (a sibling
    # carries its partner's); a composite and the saying it contains are their own row, neither right nor wrong
    # together. Pairs are counted inside meaning groups (no cluster crosses one). Every version with words of its
    # own counts: one that is grouped by its words in no cluster is a miss, not left out
    say = {t["version_id"]: t["saying"] for t in tv}
    holds = {t["version_id"]: t["contains"] for t in tv}
    own_words = [t for t in tv if t["kind"] in ("full", "partial") or t["kind"] == "same_except"]
    groups = defaultdict(list)
    lost = 0
    for t in own_words:
        u = units.get(t["version_id"])
        if u and u["how"] == "text":
            groups[t["group_id"]].append((t["version_id"], u["cluster_id"]))
        else:
            lost += 1
    tp = fp = fn = sib_n = sib_tog = comp_n = comp_tog = 0
    for ms in groups.values():
        for i in range(len(ms)):
            vi, ci = ms[i]
            for j in range(i + 1, len(ms)):
                vj, cj = ms[j]
                sc = ci == cj
                if holds[vi] == say[vj] or holds[vj] == say[vi]:
                    comp_n += 1
                    comp_tog += sc
                    continue
                st = say[vi] == say[vj]
                tp += st and sc
                fp += sc and not st
                fn += st and not sc
                if st and vid_tr[vi] != vid_tr[vj]:
                    sib_n += 1
                    sib_tog += sc
    res["clusters"] = {"pairs_precision": round(tp / max(1, tp + fp), 3), "pairs_recall": round(tp / max(1, tp + fn), 3),
                       "pairs_same_saying": tp + fn, "pairs_together": tp + fp,
                       "text_members": sum(len(m) for m in groups.values()), "not_grouped_by_text": lost,
                       "sibling_pairs": sib_n, "sibling_pairs_together": round(sib_tog / max(1, sib_n), 3),
                       "composite_pairs": comp_n, "composite_pairs_together": round(comp_tog / max(1, comp_n), 3)}
    # families against the traditions (one chain tree and companion each): how pure the families are, and how
    # much of a tradition's text, inside one cluster, its largest family holds
    covr = {r["version_id"]: r for r in pq.read_table(out_dir / "coverage.parquet").to_pylist()}
    fam_members = defaultdict(list)
    for v, r in covr.items():
        if v in vid_tr:
            fam_members[(r["cluster_id"], r["family"])].append(v)
    pure = tot_f = 0
    for ms in fam_members.values():
        c = Counter(vid_tr[v] for v in ms)
        pure += c.most_common(1)[0][1]
        tot_f += len(ms)
    in_largest = tot_t = 0
    tr_fams = defaultdict(Counter)
    for (cid, f), ms in fam_members.items():
        for v in ms:
            tr_fams[(cid, vid_tr[v])][f] += 1
    for c in tr_fams.values():
        in_largest += max(c.values())
        tot_t += sum(c.values())
    res["families"] = {"members": tot_f, "families": len(fam_members),
                       "purity": round(pure / max(1, tot_f), 3),
                       "tradition_in_its_largest_family": round(in_largest / max(1, tot_t), 3)}
    # across families: a sibling or a composite and its partner in one cluster. One family; or different families
    # of which one is the anchor (family 0), met when the other side's members carry words onto it (x_aligned);
    # or two families neither of which is the anchor, which the cluster level does not compare (a known limit)
    tt = {r["tradition"]: r for r in pq.read_table(truth_dir / "traditions.parquet").to_pylist()}
    by_tr = defaultdict(list)
    for v, tr in vid_tr.items():
        if v in covr:
            by_tr[tr].append(v)
    across = {r: Counter() for r in ("sibling", "composite")}
    carried = []
    for tr, row in sorted(tt.items()):
        if row["role"] not in across:
            continue
        mine, theirs = by_tr.get(tr, []), by_tr.get(row["partner"], [])
        for cid in sorted({covr[v]["cluster_id"] for v in mine} & {covr[v]["cluster_id"] for v in theirs}):
            a = Counter(covr[v]["family"] for v in mine if covr[v]["cluster_id"] == cid).most_common(1)[0][0]
            b = Counter(covr[v]["family"] for v in theirs if covr[v]["cluster_id"] == cid).most_common(1)[0][0]
            if a == b:
                across[row["role"]]["one family"] += 1
            elif 0 in (a, b):
                other = [v for v in (mine if b == 0 else theirs) if covr[v]["cluster_id"] == cid]
                met = sorted(covr[v]["x_aligned"] or 0 for v in other)
                ok = met[len(met) // 2] > 0
                across[row["role"]]["met across families" if ok else "not met"] += 1
                if row["role"] == "composite" and ok:
                    n_say = len(tt[row["partner"]]["seed_ids"])
                    carried.append(min(1.0, met[len(met) // 2] / max(1, n_say)))
            else:
                across[row["role"]]["neither family the anchor"] += 1
        if not ({covr[v]["cluster_id"] for v in mine} & {covr[v]["cluster_id"] for v in theirs}):
            across[row["role"]]["different clusters"] += 1
    res["across_families"] = {r: dict(sorted(c.items())) for r, c in across.items()}
    carried.sort()
    res["across_families"]["composite_saying_carried_median"] = round(carried[len(carried) // 2], 3) if carried else None
    # partial alignment by cluster size, as reports/text.md gives it for the corpus
    csize = Counter(r["cluster_id"] for r in covr.values())
    part = defaultdict(Counter)
    for r in covr.values():
        if not r["n_tok"]:
            continue
        n = csize[r["cluster_id"]]
        b = "2-9" if n < 10 else "10-49" if n < 50 else "50-199" if n < 200 else "200+"
        part[b]["members"] += 1
        alone = r["family_size"] == 1
        low = (r["n_aligned"] or 0) / r["n_tok"] < 0.5
        part[b]["family_of_own"] += alone
        part[b]["under_half_in_family"] += (not alone) and low
        part[b]["either"] += alone or low
    res["partial_alignment"] = {b: {**dict(c), "either_share": round(c["either"] / max(1, c["members"]), 3)}
                                for b, c in sorted(part.items(), key=lambda x: ["2-9", "10-49", "50-199", "200+"].index(x[0]))}
    # shared readings. The carriers of a change are the aligned versions whose words show it: for a new word, the
    # versions holding its id; for an omission, the versions in which the words on either side of the dropped ones
    # are adjacent. A change carried by two or more covering versions is recovered when one site has a reading
    # held by exactly the carriers among the versions covering it.
    seen_ids = {}
    for t in tv:
        ids = t["token_ids"][:t["cut_at"]] if t["cut_at"] else t["token_ids"]
        seen_ids[t["version_id"]] = ids
    text_vids = {vid for vid, u in units.items() if u["how"] == "text"}
    tr_vids = defaultdict(list)
    for v in sorted(text_vids):
        if v in vid_tr:
            tr_vids[vid_tr[v]].append(v)
    def index(rows):
        site_sets = defaultdict(lambda: defaultdict(set))
        site_cov = defaultdict(set)
        rows_at = defaultdict(dict)
        for r in rows:
            rows_at[r["site_id"]][r["version_id"]] = r
            if r["coverage"] == "covered":
                site_sets[r["site_id"]][r["reading_id"]].add(r["version_id"])
                site_cov[r["site_id"]].add(r["version_id"])
        sites_of_vid = defaultdict(set)
        for sid, cov in site_cov.items():
            for v in cov:
                sites_of_vid[v].add(sid)
        return site_sets, site_cov, rows_at, sites_of_vid
    FAM, XL = index(sites), index(xsites)
    site_sets, site_cov, rows_at, sites_of_vid = FAM
    fam_of = {v: (r["cluster_id"], r["family"]) for v, r in covr.items()}

    def adjacent(ids: list, a, b) -> bool:
        return any(x == a and y == b for x, y in zip(ids, ids[1:]))
    rec, cls_conf, exact, untestable, rec_big = Counter(), Counter(), Counter(), Counter(), Counter()
    rec_x = Counter()
    for m in tm:
        if m["cls"] not in CLASSES or m["cls"] == "order":
            continue
        trv = tr_vids.get(m["tradition"], [])
        if m["new"]:
            new = set(m["new"])
            carriers = {v for v in trv if new <= set(seen_ids[v])}
        else:
            old = list(m["old"])
            ref_ids = next((seen_ids[v] for v in trv if adjacent(seen_ids[v], old[0], old[1]) or (
                len(old) == 1 and old[0] in seen_ids[v])), None) if len(old) > 1 else next(
                (seen_ids[v] for v in trv if old[0] in seen_ids[v]), None)
            if ref_ids is None:
                continue
            i0 = ref_ids.index(old[0])
            i1 = i0 + len(old)
            if i0 == 0 or i1 >= len(ref_ids):
                continue
            before, after = ref_ids[i0 - 1], ref_ids[i1]
            carriers = {v for v in trv if adjacent(seen_ids[v], before, after)}
        if len(carriers) < 2:
            continue
        # testable only where some version without the change reaches the place: it holds the replaced or dropped
        # words, or, for an addition, the words on either side of the added ones next to each other
        if m["old"]:
            holders = [v for v in trv if v not in carriers and set(m["old"]) <= set(seen_ids[v])]
        else:
            ids0 = seen_ids[next(iter(sorted(carriers)))]
            i0 = ids0.index(m["new"][0])
            i1 = i0 + len(m["new"])
            holders = [v for v in trv if v not in carriers and 0 < i0 and i1 < len(ids0)
                       and adjacent(seen_ids[v], ids0[i0 - 1], ids0[i1])]
        if not holders:
            untestable[m["cls"]] += 1
            continue
        # where it can show: inside a family that holds two carriers and a version without the change (family
        # sites); a change whose carriers and the others are never in one family is a difference between
        # families, scored on the cluster level's sites instead
        fc, fh = Counter(fam_of.get(v) for v in carriers), Counter(fam_of.get(v) for v in holders)
        between = not any(n >= 2 and fh[f] for f, n in fc.items() if f is not None)
        S = XL if between else FAM
        # the sites must be this change's: the carriers' reading holds new words, or the others' readings dropped
        # ones. Recovered: every changed word is at a site where every carrier covering it holds one and the same
        # reading and some covering version without the change holds another (a change of several words may span
        # several sites, where other versions changed some of those words on their own). Clean: at each such site
        # no version that disagrees with the carriers about those words (holds a dropped word, lacks an added one)
        # shares their reading.
        wlist = N.normalize_text(m["new_w"] if m["new"] else m["old_w"]).split()
        words = set(wlist)
        ids_m = list(m["new"] or m["old"])
        id_of = dict(zip(wlist, ids_m)) if len(wlist) == len(ids_m) else {w: x for w in wlist for x in ids_m}

        def judge(sid, S=S):
            site_sets, site_cov, rows_at, _ = S
            want = carriers & site_cov[sid]
            if len(want) < 2:
                return None
            rids = {rows_at[sid][v]["reading_id"] for v in want}
            if len(rids) != 1:
                return None
            vs = site_sets[sid][rids.pop()]
            if len(vs) == len(site_cov[sid]):
                return None
            mine = set(rows_at[sid][next(iter(want))]["reading_cmp"].split())
            if m["new"]:
                got = words & mine
            else:
                others = set(w for v in site_cov[sid] - vs for w in rows_at[sid][v]["reading_cmp"].split())
                got = (words & others) - mine
            if not got:
                return None
            gid = {id_of[w] for w in got if w in id_of}
            if m["new"]:
                clean = all(gid <= set(seen_ids[v]) for v in vs)
            else:
                clean = not any(gid & set(seen_ids[v]) for v in vs)
            return got, clean
        hit_words, all_exact, found = set(), True, None
        for sid in sorted(set.union(*(S[3][v] for v in carriers))):
            j = judge(sid)
            if j:
                hit_words |= j[0]
                all_exact &= j[1]
                found = sid if found is None else found
        if hit_words != words:
            found = None
        if between:
            rec_x[found is not None] += 1
            continue
        exact[(m["cls"], found is not None and all_exact)] += 1
        rec[(m["cls"], found is not None)] += 1
        rec_big[(role_of.get(m["tradition"]) == "big", found is not None)] += 1
        if found is not None:
            # the class as the site reports it for the change's direction: the carriers' reading against reading 0,
            # or, where the carriers hold reading 0, the others' reading with addition and omission swapped
            car = next(iter(carriers & site_cov[found]))
            row = rows_at[found][car]
            got = row["cls"]
            if row["reading_id"] == 0:
                other = next((r for v, r in rows_at[found].items() if v not in carriers and r["coverage"] == "covered"
                              and r["reading_id"] != 0), None)
                got = other["cls"] if other else got
                got = {"addition": "omission", "omission": "addition"}.get(got, got)
            cls_conf[(m["cls"], got)] += 1
    res["shared_readings"] = {c: rate(rec, c) for c in CLASSES if rec[(c, True)] + rec[(c, False)]}
    for c in res["shared_readings"]:
        res["shared_readings"][c]["recovered"] = res["shared_readings"][c].pop("correct")
        res["shared_readings"][c]["clean"] = rate(exact, c)["correct"]
        res["shared_readings"][c]["untestable"] = untestable[c]
    tot = sum(rec.values())
    res["shared_readings_all"] = round(sum(v for (c, ok), v in rec.items() if ok) / max(1, tot), 3)
    res["shared_readings_by_size"] = {"big reports": rate(rec_big, True), "the others": rate(rec_big, False)}
    res["shared_readings_between_families"] = {"n": rec_x[True] + rec_x[False],
                                               "recovered": round(rec_x[True] / max(1, rec_x[True] + rec_x[False]), 3)}
    res["classes"] = {c: dict(sorted(Counter({b: n for (a, b), n in cls_conf.items() if a == c}).items()))
                      for c in CLASSES if any(a == c for a, _ in cls_conf)}
    agree = sum(n for (a, b), n in cls_conf.items() if a == b)
    res["class_agreement"] = round(agree / max(1, sum(cls_conf.values())), 3)
    # coverage: past its cut a cut version must read as cut, never as an omission. Past the cut is past the last
    # consensus position its own words align to (coverage.parquet span_to; column 2p+1 is position p) and past the
    # insertion slot right after it (column 2p+2, where words it has after its last shared one sit). Measuring
    # from its last site with words instead counts the empty slots before a last word every version shares, which
    # is no site, as "past the cut".
    cut_vids = {t["version_id"] for t in tv if t["cut_at"]}
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "span_to"]).to_pydict()
    span_to = {v: s for v, s in zip(cov["version_id"], cov["span_to"]) if s is not None}
    past = Counter()
    for r in sites:
        v = r["version_id"]
        if v in cut_vids and v in span_to and r["col_from"] > 2 * span_to[v] + 2:
            past["omission" if r["coverage"] == "covered" else r["coverage"]] += 1
    res["coverage_past_cut"] = dict(sorted(past.items()))
    # editorial noise: versions with the same words (book copies with their own marks, blessings and spelling)
    # must never differ at a site
    same_words = defaultdict(list)
    for t in tv:
        if t["version_id"] in text_vids:
            same_words[(t["tradition"], tuple(seen_ids[t["version_id"]]))].append(t["version_id"])
    pairs = noise = 0
    for vs in same_words.values():
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                pairs += 1
                both = sites_of_vid[vs[i]] & sites_of_vid[vs[j]]
                noise += sum(1 for sid in both if rows_at[sid][vs[i]]["reading_id"] != rows_at[sid][vs[j]]["reading_id"])
    res["noise"] = {"identical_pairs": pairs, "sites_where_they_differ": noise}
    res["forgeries"] = dict(sorted(Counter(f["type"] for f in tf).items()))
    res["traditions"] = dict(sorted(Counter(r["role"] for r in tt.values()).items()))
    big_n = Counter(t["tradition"] for t in tv if t["role"] == "big")
    res["big_reports_versions"] = sorted(big_n.values())
    res["version"] = VERSION
    if result is not None:
        result.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return res


def wording(null: bool = False, text_layer: bool = True) -> dict:
    """3b's bench (v3): the main bench or its null twin from bench/wording/params.json -> bench/wording/<main|null>/
    {parquet, truth} and the text layer's output in out/ (none of it committed: it regenerates byte for byte)."""
    from dataclasses import replace
    d = WORDING_DIR / ("null" if null else "main")
    res = generate(parquet_dir=d / "parquet", truth_dir=d / "truth", params_path=WORDING_DIR / "params.json",
                   spec=replace(WORDING_SPEC, null=null))
    if text_layer:
        run_text_layer(d / "parquet", d / "out")
    return res


WORDING2_DIR = DIR / "wording2"    # round 2's bench (v4, D179): params.json, spec.json, main/, null/, stock/


def wording2_params() -> dict:
    """Round 2's bench params: 3b's (bench/wording/params.json, unchanged) with the stock table for its seeds' words
    from the corpus lexicon (`itibar.wording2.worlds2.stock_table`)."""
    from itibar.text import normalize as N
    from itibar.wording2 import worlds2
    p = json.loads((WORDING_DIR / "params.json").read_text(encoding="utf-8"))
    words = {N.normalize_text(w) for t in p["traditions"] for w in t["seed_text"].split()}
    p["stock"] = worlds2.stock_table(words)
    p["version"] = 4
    p["note"] = (p.get("note", "") + "; v4 (round 2): stock alternatives from out/wording2/lexicon.parquet").lstrip("; ")
    WORDING2_DIR.mkdir(parents=True, exist_ok=True)
    (WORDING2_DIR / "params.json").write_text(_dump(p), encoding="utf-8")
    return {"traditions": len(p["traditions"]), "stock_words": len(p["stock"]), "seed_words": len(words)}


def wording2_spec(kind: str = "main") -> Spec:
    """Round 2's bench spec: 3b's (honest contamination 2%, 120 siblings, the five forgeries) with the slot model at
    the chain-blind fit's values (bench/wording2/spec.json); round 1's recurrent places off (the slots carry the
    homoplasy). `null`: the null twin; `stock`: gate 8's bench, where stock switches are the only change and arise
    in every line on its own (polygenesis), so the wording carries no branch."""
    from dataclasses import replace
    v = json.loads((WORDING2_DIR / "spec.json").read_text(encoding="utf-8"))["slots"]
    sp = replace(WORDING_SPEC, version=4, recurrent=0.0, slots=True, invariant=float(v["invariant"]),
                 tail=float(v["tail"]), stock_rate=float(v["stock_rate"]), telling=float(v["telling"]),
                 pull=float(v["pull"]), alts=int(v["alts"]), retell=float(v["retell"]))
    if kind == "null":
        sp = replace(sp, null=True)
    elif kind == "stock":
        sp = replace(sp, telling=0.0, retell=0.0, contamination=0.0, polygenesis=True)
    return sp


def wording2(kind: str = "main", text_layer: bool = True) -> dict:
    """Round 2's bench (v4) -> bench/wording2/<main|null|stock>/{parquet, truth, out} (not committed)."""
    d = WORDING2_DIR / kind
    res = generate(parquet_dir=d / "parquet", truth_dir=d / "truth", params_path=WORDING2_DIR / "params.json",
                   spec=wording2_spec(kind))
    if text_layer:
        run_text_layer(d / "parquet", d / "out")
    return res


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.bench")
    ap.add_argument("cmd", choices=["params", "generate", "run", "evaluate", "all", "wording-params", "wording",
                                    "wording2-params", "wording2"])
    a = ap.parse_args(argv)
    if a.cmd == "params":
        print(params())
    if a.cmd == "wording-params":
        print(params(n_siblings=WORDING_SIBLINGS, path=WORDING_DIR / "params.json"))
    if a.cmd == "wording":
        print(wording(False))
        print(wording(True))
    if a.cmd == "wording2-params":
        print(wording2_params())
    if a.cmd == "wording2":
        for kind in ("main", "null", "stock"):
            print(kind, wording2(kind))
    if a.cmd in ("generate", "all"):
        print(generate())
    if a.cmd in ("run", "all"):
        run_text_layer()
    if a.cmd in ("evaluate", "all"):
        print(json.dumps(evaluate(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
