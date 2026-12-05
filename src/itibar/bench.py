"""The synthetic test bench (D150-D156): traditions with known answers, in the source's own parquet schema, so the
text layer (and 3b after it) runs on them unchanged.

Three steps, each its own command:

  params     (needs the full corpus and its text layer) -> bench/params.json: real chain trees from real reports
             (book layers included: a later compiler whose chain runs through an earlier one), their seed texts,
             the narrators' and books' source rows, per-class change rates measured on real within-cluster
             differences (a description of variation, not a comparison with chains), and the substitution pairs
             and added phrases actually observed in the corpus.
  generate   (deterministic from params.json and a seed) -> bench/parquet/*.parquet (the source schema) and
             bench/truth/*.parquet (the answers).
  evaluate   runs the text layer on bench/parquet (output in bench/out) and scores it against the truth ->
             bench/result.json, the bench section of reports/text.md.

What a generated tradition holds:

* Transmission. The seed text is the companion's version; it drifts down every edge of the chain tree. On each
  edge the number of changes of each class is Poisson(rate x words x carefulness of the student), carefulness a
  per-narrator lognormal recorded in truth/narrators.parquet and drawn independently of every rating. Changes
  are substitutions (observed pairs), same-root forms, function-word changes, spellings, additions (observed
  phrases), omissions and swaps of two words. Every change is inherited by everyone below.
* Book layers. An edge out of a compiler's own node (another compiler cites his book) copies nearly exactly.
* Compiler and editor effects. Cuts with «فذكر الحديث»; multi-chain records (ح) with the text of one chain,
  designated by «واللفظ له» or not (then the last or the first chain's text); later blocks «بمثله», «نحوه» and
  «بمثله غير أنه قال: …» with the chain's real reading; editorial noise per book (vowel marks dropped,
  ﷺ or صلى الله عليه وسلم, final ة/ه, hamza seats, punctuation), which must never become a variant.
* Planted forgeries (truth/forgeries.parquet): a branch whose chain is attached to a copy of another branch's
  version; a dive (a late narrator straight to the companion) carrying that late narrator's version; a swapped
  companion; a narrator who mixes two teachers' versions; a single strand invented above a real common link
  (undetectable by design: every version carries it).
* Two traditions share a meaning group in a few places, so clusters must split them from text alone."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from collections import Counter, defaultdict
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
N_TRADITIONS = 36
EDGES = 8.0                    # real differences from reading 0 are spread over about this many edges
CLASSES = ("substitution", "same_root", "function_word", "spelling", "addition", "omission", "order")
VERSION = 1


# ---------------------------------------------------------------- params (full corpus)

def params(n: int = N_TRADITIONS, seed: int = SEED) -> dict:
    import duckdb
    con = duckdb.connect()
    out_dir = paths.OUT_DIR
    pqd = paths.PARQUET_DIR
    con.execute(f"CREATE VIEW sites AS SELECT * FROM read_parquet('{out_dir / 'sites.parquet'}')")
    con.execute(f"CREATE VIEW cov AS SELECT * FROM read_parquet('{out_dir / 'coverage.parquet'}')")
    con.execute(f"CREATE VIEW units AS SELECT * FROM read_parquet('{out_dir / 'units.parquet'}')")
    con.execute(f"""CREATE VIEW texts AS SELECT version_id, hadith_id, book_id, kind, raw, tok_seg, chains, tok_cmp,
                           tok_start, tok_end, seg_start FROM read_parquet('{out_dir / 'texts.parquet'}')""")
    for t in ("sanad_rawis", "rawis", "books", "book_compilers"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{pqd / (t + '.parquet')}')")
    # rates: variant readings per aligned token, by class
    cnt = dict(con.execute("""SELECT cls, count(*) FROM sites WHERE coverage = 'covered' AND reading_id >= 1
                          GROUP BY 1""").fetchall())
    aligned = con.execute("SELECT sum(n_aligned) FROM cov").fetchone()[0]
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
    # traditions: reports (cluster x companion) with 8-60 distinct chains in 4+ books, a full base text
    cand = con.execute(f"""
        WITH m AS (SELECT u.report_id, u.group_id, u.companion, t.version_id, t.book_id, t.chains, t.kind
                   FROM units u JOIN texts t USING (version_id)
                   WHERE u.how = 'text' AND u.n_companions = 1 AND u.companion NOT IN ('none', 'unnamed')),
             r AS (SELECT report_id, any_value(group_id) g, any_value(companion) comp, count(DISTINCT book_id) books,
                          count(*) n, sum(len(chains)) nch FROM m GROUP BY 1)
        SELECT report_id, g, comp, books, n, nch FROM r WHERE books >= 4 AND nch BETWEEN 8 AND 60
        ORDER BY hash(report_id || '{seed}')""").fetchall()
    trads = []
    used_groups = set()
    for rid, g, comp, books, n, nch in cand:
        if len(trads) >= n_target(n):
            break
        if g in used_groups:
            continue
        members = con.execute(f"""SELECT t.version_id, t.book_id, t.chains, t.kind, t.raw, t.tok_seg, len(t.tok_cmp),
                                     t.tok_start, t.tok_end, t.seg_start
                              FROM units u JOIN texts t USING (version_id) WHERE u.report_id = '{rid}'
                              AND u.how = 'text' ORDER BY t.version_id""").fetchall()
        base = con.execute(f"""SELECT c.base_version FROM cov c JOIN units u USING (version_id)
                           WHERE u.report_id = '{rid}' LIMIT 1""").fetchone()
        if not base:
            continue
        seed_row = next((m for m in members if m[0] == base[0]), None)
        if seed_row is None or not (15 <= seed_row[6] <= 120) or seed_row[3] != "full":
            continue
        # the seed: the base version's own words (frame and quoted words, as written), no formula or remark
        raw, segs, st, en, base_off = seed_row[4], seed_row[5], seed_row[7], seed_row[8], seed_row[9]
        words = [raw[a - base_off:b - base_off] for a, b, sg in zip(st, en, segs) if sg in ("frame", "quoted")]
        if len(words) < 15:
            continue
        chains = []
        seen = set()
        for vid, book, chs, kind, *_ in members:
            for sid in chs or []:
                rawis = con.execute(f"SELECT list(rawi_id ORDER BY pos) FROM sanad_rawis WHERE sanad_id = {sid}").fetchone()[0]
                if not rawis or str(rawis[-1]) != str(comp) or len(rawis) < 3:
                    continue
                path = tuple(int(x) for x in reversed(rawis))       # companion first, compiler last
                if path in seen:
                    continue
                seen.add(path)
                chains.append({"rawis": list(path), "book_id": int(book)})
        if not (8 <= len(chains) <= 60) or len({c["book_id"] for c in chains}) < 4:
            continue
        trads.append({"id": f"t{len(trads) + 1:02d}", "source_report": rid, "group_id": int(g),
                      "companion": int(comp), "seed_text": " ".join(words),
                      "seed_frame": (segs or ["quoted"])[0] == "frame", "chains": chains})
        used_groups.add(g)
    # alternative companions (for the swapped-companion forgery): companions of the other traditions
    comps = sorted({t["companion"] for t in trads})
    for i, t in enumerate(trads):
        t["alt_companion"] = next(c for c in comps[i + 1:] + comps[:i + 1] if c != t["companion"])
    rawi_ids = sorted({r for t in trads for c in t["chains"] for r in c["rawis"]} | set(comps))
    book_ids = sorted({c["book_id"] for t in trads for c in t["chains"]})

    def rows(table, key, ids):
        df = con.execute(f"SELECT * FROM {table} WHERE {key} IN ({','.join(map(str, ids))}) ORDER BY {key}").df()
        return json.loads(df.to_json(orient="records", force_ascii=False))
    # spare narrators for invented strands: real narrators of the generations just after the companions
    spare = [r[0] for r in con.execute("""SELECT id FROM rawis WHERE tabaka BETWEEN 2 AND 5 AND rank_no BETWEEN 2 AND 4
                                       ORDER BY hash(id + 7) LIMIT 40""").fetchall()]
    out = {"version": VERSION, "seed": seed, "edges": EDGES, "rates": rates, "pairs": pairs, "additions": additions,
           "traditions": trads, "spare_rawis": spare,
           "rawis": rows("rawis", "id", sorted(set(rawi_ids) | set(spare))),
           "books": rows("books", "id", book_ids), "book_compilers": rows("book_compilers", "book_id", book_ids),
           "note": "rates = covered variant readings per aligned token in out/sites.parquet / edges; pairs and "
                   "additions = readings observed against reading 0 three times or more"}
    DIR.mkdir(parents=True, exist_ok=True)
    PARAMS.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    return {"traditions": len(trads), "chains": sum(len(t["chains"]) for t in trads), "rawis": len(out["rawis"]),
            "books": len(book_ids), "rates": rates}


def n_target(_n) -> int:
    return N_TRADITIONS


# ---------------------------------------------------------------- generation

_MARKS = "ًٌٍَُِّْ"


class Tok:
    """A word of a synthetic text with its lineage id (a changed word gets a new id)."""
    __slots__ = ("w", "id")

    def __init__(self, w: str, id_: int):
        self.w, self.id = w, id_


class Gen:
    def __init__(self, p: dict, seed: int):
        self.p = p
        self.rng = np.random.default_rng(seed)
        self.next_id = 1
        self.mutations: list[dict] = []
        self.pairs = {c: defaultdict(list) for c in p["pairs"]}
        for c, ps in p["pairs"].items():
            for a, b in ps:
                self.pairs[c][a].append(b)
        self.all_subs = [b for _, b in p["pairs"]["substitution"]]
        self.careful: dict[int, float] = {}

    def tid(self) -> int:
        self.next_id += 1
        return self.next_id

    def carefulness(self, rawi: int) -> float:
        """Errors per edge scale with this (1 = average). Drawn once per narrator, recorded as truth."""
        if rawi not in self.careful:
            self.careful[rawi] = float(round(math.exp(self.rng.normal(0.0, 0.7)), 4))
        return self.careful[rawi]

    def mutate(self, toks: list[Tok], factor: float, node: str, trad: str) -> list[Tok]:
        from itibar.text import normalize as N
        toks = list(toks)
        n = len(toks)
        for cls in CLASSES:
            k = self.rng.poisson(self.p["rates"][cls] * n * factor)
            for _ in range(k):
                if not toks:
                    break
                i = int(self.rng.integers(len(toks)))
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
        return toks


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


def generate(seed: int | None = None, parquet_dir: Path = PARQUET, truth_dir: Path = TRUTH) -> dict:
    from itibar.text import normalize as N
    p = json.loads(PARAMS.read_text(encoding="utf-8"))
    seed = seed or p["seed"]
    g = Gen(p, seed)
    rng = g.rng
    rawis = {r["id"]: r for r in p["rawis"]}
    from itibar import grades
    gaps = {k for k, v in grades.load().placeholders.items() if v["role"] == "gap"}
    compilers = {r["book_id"]: r.get("compiler_rawi_id") for r in p["book_compilers"]}
    compiler_rawis = {v for v in compilers.values() if v}
    H, HR, S, SR = [], [], [], []
    TV, TF = [], []
    next_hid, next_sid = 1, 1
    no_in_book: Counter = Counter()
    spare = list(p["spare_rawis"])
    trads = p["traditions"]
    # shared meaning groups: every sixth tradition joins the previous one's group
    group_of = {}
    for i, t in enumerate(trads):
        group_of[t["id"]] = group_of[trads[i - 1]["id"]] if i % 6 == 5 else 900000 + i
    forge_plan = {}
    kinds = ("copy_branch", "dive", "swap_companion", "mix_teachers", "invented_strand")
    for i, t in enumerate(trads):
        if i % 3 == 1:
            forge_plan[t["id"]] = kinds[(i // 3) % len(kinds)]
    for t in trads:
        tr = t["id"]
        chains = [list(c["rawis"]) for c in t["chains"]]
        books = [c["book_id"] for c in t["chains"]]
        forgery = forge_plan.get(tr)
        fdetail: dict = {}
        if forgery == "invented_strand":
            # the common link: the deepest position every chain shares; the strand above it is replaced
            depth = 0
            while all(len(c) > depth + 1 and c[depth] == chains[0][depth] for c in chains):
                depth += 1
            cl = depth - 1
            if cl >= 1 and len(spare) >= cl:
                inv = [t["alt_companion"]] + [spare.pop() for _ in range(cl - 1)]
                fdetail = {"common_link": chains[0][cl], "replaced": chains[0][:cl], "invented": inv}
                chains = [inv + c[cl:] for c in chains]
            else:
                forgery = None
        # the tree of path prefixes, companion first
        seed_toks = [Tok(w, g.tid()) for w in t["seed_text"].split()]
        text_at: dict[tuple, list[Tok]] = {(chains[0][0],): seed_toks}
        if forgery == "invented_strand":
            text_at = {}
        order = sorted({tuple(c[:k]) for c in chains for k in range(1, len(c) + 1)}, key=lambda x: (len(x), x))
        mix = None
        if forgery == "mix_teachers":
            mids = [x for x in order if len(x) == 3]
            pairs_ = [(a, b) for a in mids for b in mids if a[1] != b[1] and a < b]
            if pairs_:
                a, b = pairs_[int(rng.integers(len(pairs_)))]
                mix = (a, b)
                fdetail = {"mixer": a[-1], "own_teacher": a[-2], "other_teacher": b[-2], "other_path": list(b)}
            else:
                forgery = None
        for node in order:
            if node in text_at:
                continue
            parent = node[:-1]
            if not parent:
                text_at[node] = seed_toks
                continue
            ptoks = text_at[parent]
            factor = g.carefulness(node[-1])
            if parent[-1] in compiler_rawis and len(parent) > 1:
                factor *= 0.05                  # a later compiler copying an earlier book
            text_at[node] = g.mutate(ptoks, factor, "/".join(map(str, node)), tr)
            if mix and node == mix[0] and mix[1] in text_at:
                own, other = text_at[node], text_at[mix[1]]
                text_at[node] = own[:len(own) // 2] + other[len(other) // 2:]
        # versions at the leaves (compiler nodes); the forgeries that touch one chain
        leaf_text = {i: list(text_at[tuple(c)]) for i, c in enumerate(chains)}
        claimed = {i: list(c) for i, c in enumerate(chains)}
        if forgery == "copy_branch":
            tops = defaultdict(list)
            for i, c in enumerate(chains):
                tops[c[1]].append(i)
            if len(tops) >= 2:
                ks = sorted(tops)
                src, dst = tops[ks[0]][0], tops[ks[1]][-1]
                leaf_text[dst] = list(leaf_text[src])
                fdetail = {"chain": dst, "copied_from_chain": src}
            else:
                forgery = None
        elif forgery == "dive":
            deep = [i for i, c in enumerate(chains) if len(c) >= 5]
            if deep:
                i = deep[0]
                c = chains[i]
                new = [c[0]] + c[3:]
                chains.append(new)
                books.append(books[i])
                claimed[len(chains) - 1] = new
                leaf_text[len(chains) - 1] = list(leaf_text[i])
                fdetail = {"chain": len(chains) - 1, "copies_chain": i, "skipped": c[1:3]}
            else:
                forgery = None
        elif forgery == "swap_companion":
            i = len(chains) - 1
            claimed[i] = [t["alt_companion"]] + chains[i][1:]
            fdetail = {"chain": i, "true_companion": chains[i][0], "claimed_companion": t["alt_companion"]}
        # records per book
        by_book = defaultdict(list)
        for i, b in enumerate(books):
            by_book[b].append(i)
        chain_sid = {}
        for b in sorted(by_book):
            idx = by_book[b]
            rng.shuffle(idx)
            records: list[dict] = []
            if len(idx) >= 2 and rng.random() < .45:
                take = idx[:min(len(idx), int(rng.integers(2, 4)))]
                idx = idx[len(take):]
                mode = ["designated", "last", "first"][int(rng.integers(3))]
                src = take[int(rng.integers(len(take)))] if mode == "designated" else (take[-1] if mode == "last" else take[0])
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
                        diff = [w for w in mine if N.normalize_text(w) not in theirs and len(N.normalize_text(w)) > 2]
                        if diff:
                            stated = diff[0]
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
                               "tradition": tr, "group_id": group_of[tr], "book_id": b, "kind": bl["kind"],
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
    _write(parquet_dir / "meta.parquet", [{"key": "source", "value": "itibar synthetic bench"},
                                      {"key": "bench_version", "value": str(VERSION)},
                                      {"key": "seed", "value": str(seed)}], {"key": pa.string(), "value": pa.string()})
    _write(truth_dir / "versions.parquet", TV, {"hadith_id": pa.int64(), "block": pa.int64(), "version_id": pa.int64(),
           "tradition": pa.string(), "group_id": pa.int64(), "book_id": pa.int64(), "kind": pa.string(),
           "basis": pa.string(), "chains": pa.list_(pa.int64()), "source_chain": pa.int64(),
           "meeting_rawi": pa.int64(), "cut_at": pa.int64(), "stated": pa.string(), "mode": pa.string(), "companion": pa.int64(),
           "true_companion": pa.int64(), "text": pa.string(), "token_ids": pa.list_(pa.int64()),
           "chain_texts": pa.string()})
    _write(truth_dir / "mutations.parquet", [{"mid": m["mid"], "tradition": m["trad"], "node": m["node"],
           "cls": m["cls"], "old": m.get("old", []), "new": m.get("new", []),
           "old_w": " ".join(m.get("old_w", []) or []), "new_w": " ".join(m.get("new_w", []) or [])}
           for m in g.mutations],
           {"mid": pa.int64(), "tradition": pa.string(), "node": pa.string(), "cls": pa.string(),
            "old": pa.list_(pa.int64()), "new": pa.list_(pa.int64()), "old_w": pa.string(), "new_w": pa.string()})
    _write(truth_dir / "narrators.parquet", [{"rawi_id": r, "carefulness": c} for r, c in sorted(g.careful.items())],
           {"rawi_id": pa.int64(), "carefulness": pa.float64()})
    _write(truth_dir / "forgeries.parquet", TF, {"tradition": pa.string(), "type": pa.string(), "detail": pa.string(),
           "detectable": pa.bool_()})
    return {"traditions": len(trads), "records": len(H), "chains": len(S), "versions": len(TV),
            "mutations": len(g.mutations), "forgeries": dict(Counter(f["type"] for f in TF))}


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
    sites = pq.read_table(out_dir / "sites.parquet", columns=["site_id", "cluster_id", "version_id", "coverage",
                                                          "reading_id", "reading_cmp", "cls", "col_from"]).to_pylist()
    res: dict = {}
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
    # clusters: pairwise precision / recall of "same cluster" against "same tradition", within a meaning group
    groups = defaultdict(list)
    for t in tv:
        u = units.get(t["version_id"])
        if u and u["how"] == "text":
            groups[u["group_id"]].append((t["tradition"], u["cluster_id"]))
    tp = fp = fn = 0
    for ms in groups.values():
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                st, sc = ms[i][0] == ms[j][0], ms[i][1] == ms[j][1]
                tp += st and sc
                fp += sc and not st
                fn += st and not sc
    res["clusters"] = {"pairs_precision": round(tp / max(1, tp + fp), 3), "pairs_recall": round(tp / max(1, tp + fn), 3),
                       "text_members": sum(len(m) for m in groups.values())}
    # shared readings. The carriers of a change are the aligned versions whose words show it: for a new word, the
    # versions holding its id; for an omission, the versions in which the words on either side of the dropped ones
    # are adjacent. A change carried by two or more covering versions is recovered when one site has a reading
    # held by exactly the carriers among the versions covering it.
    vid_tr = {t["version_id"]: t["tradition"] for t in tv}
    seen_ids = {}
    for t in tv:
        ids = t["token_ids"][:t["cut_at"]] if t["cut_at"] else t["token_ids"]
        seen_ids[t["version_id"]] = ids
    text_vids = {vid for vid, u in units.items() if u["how"] == "text"}
    site_sets = defaultdict(lambda: defaultdict(set))
    site_cov = defaultdict(set)
    rows_at = defaultdict(dict)
    for r in sites:
        rows_at[r["site_id"]][r["version_id"]] = r
        if r["coverage"] == "covered":
            site_sets[r["site_id"]][r["reading_id"]].add(r["version_id"])
            site_cov[r["site_id"]].add(r["version_id"])
    sites_of_vid = defaultdict(set)
    for sid, cov in site_cov.items():
        for v in cov:
            sites_of_vid[v].add(sid)

    def adjacent(ids: list, a, b) -> bool:
        return any(x == a and y == b for x, y in zip(ids, ids[1:]))
    rec, cls_conf, exact, untestable = Counter(), Counter(), Counter(), Counter()
    for m in tm:
        if m["cls"] not in CLASSES or m["cls"] == "order":
            continue
        trv = [v for v in text_vids if vid_tr.get(v) == m["tradition"]]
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

        def judge(sid):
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
        for sid in sorted(set.union(*(sites_of_vid[v] for v in carriers))):
            j = judge(sid)
            if j:
                hit_words |= j[0]
                all_exact &= j[1]
                found = sid if found is None else found
        if hit_words != words:
            found = None
        exact[(m["cls"], found is not None and all_exact)] += 1
        rec[(m["cls"], found is not None)] += 1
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
    res["classes"] = {c: dict(sorted(Counter({b: n for (a, b), n in cls_conf.items() if a == c}).items()))
                      for c in CLASSES if any(a == c for a, _ in cls_conf)}
    agree = sum(n for (a, b), n in cls_conf.items() if a == b)
    res["class_agreement"] = round(agree / max(1, sum(cls_conf.values())), 3)
    # coverage: past its cut a cut version must read as cut, never as an omission. Past the cut is past the last
    # consensus position its own words align to (coverage.parquet span_to; column 2p+1 is position p). Measuring
    # from its last site with words instead counts the empty slots before a last word every version shares, which
    # is no site, as "past the cut".
    cut_vids = {t["version_id"] for t in tv if t["cut_at"]}
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "span_to"]).to_pydict()
    span_to = {v: s for v, s in zip(cov["version_id"], cov["span_to"]) if s is not None}
    past = Counter()
    for r in sites:
        v = r["version_id"]
        if v in cut_vids and v in span_to and r["col_from"] > 2 * span_to[v] + 1:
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
    res["version"] = VERSION
    if result is not None:
        result.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return res


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.bench")
    ap.add_argument("cmd", choices=["params", "generate", "run", "evaluate", "all"])
    a = ap.parse_args(argv)
    if a.cmd == "params":
        print(params())
    if a.cmd in ("generate", "all"):
        print(generate())
    if a.cmd in ("run", "all"):
        run_text_layer()
    if a.cmd in ("evaluate", "all"):
        print(json.dumps(evaluate(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
