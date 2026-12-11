"""Step 3: resolve every narrator the labels quote to a corpus narrator (DECISIONS D209).

A case names men the way the critics spoke: «الزهري», «ابن عيينة», «أبو إسحاق», «قبيصة». Each quoted name is
resolved against the narrator table, jointly with the other names of its dispute, by the same machinery that
decodes the supplemental chains (`itibar.chain_decode`, D188): candidates from the narrator index (names, kunyas,
nisbas, fathers' names, the two classical dictionaries' name forms), and a score for every teacher-student step
from the corpus's own chains, the dictionaries' cited teacher-student lists, death years, generations and places.

What is added for the ʿilal:

- **How the corpus writes the name.** Every narrator mention in the source's chains (`hadith_rawis`, the span of
  the name in the record's text) is counted under its name key. A short name is scored by the share of its uses
  that point to each candidate («الزهري» is Ibn Shihāb in most chains that write it so), bounded below at
  `names.usage_floor`, so a rare reading stays possible when its context demands it.
- **The dispute as a tree.** The pivot is the root. Each version's carriers are his students; each version's route
  is a chain of teachers going up from him (the pivot's teacher first). Max-product on that tree gives every name
  a max-marginal score; the margin is the best against the next best, and the bands are the supplemental parser's
  (config/audit_external.yaml `confidence`: high at a margin of 3 or more, medium at 1.5, below that unresolved).
  A nested dispute (`within`) is its own tree.
- **The case's companion and the critic.** The hadith's companion is resolved among companions only (others score
  `names.non_companion`), and a route's last name earns `names.companion_bonus` if it is a companion. A carrier or
  pivot born after the critic died scores `names.after_critic`.
- **Collective and unnamed carriers** («أصحاب شعبة», «جماعة», «الناس», «رجل») are kept as text with the reason.
- **The narrators blamed** take the identity of the same name elsewhere in the case when there is one; otherwise
  they are resolved alone, with only the critic's constraint.

Every name keeps its quote, its key, the candidates' count and the top three, and an unresolved name its reason:
`collective`, `unnamed`, `relative` (a «his father» the context does not settle), `no_candidate`, `ambiguous`
(margin under the bar) or `abstained` (the decoder preferred no corpus narrator).

    python -m itibar.ilal.names [--sets final,claude,codex]    # -> out/ilal/names.parquet
    python -m itibar.ilal.names validate                       # resolution checked on held-out corpus chains
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from itibar import config, data, paths
from itibar.chain_decode import Decoder, Mention, NarratorIndex, name_key
from itibar.identity_evidence import ClassicalEvidence
from itibar.ilal import cases as C
from itibar.ilal.text import NOTE_MARK, PAGE_MARK, nfc

COLLECTIVE = {"اصحاب", "اصحابه", "جماعه", "الجماعه", "الناس", "غيره", "غيرهما", "غيرهم", "اكثر", "الباقون",
              "بعضهم", "اهل", "عامه", "الحفاظ", "ثقات", "الثقات", "كلهم", "جميعا", "اخرون", "واحد", "غير", "عده",
              "جماعه", "الاكثر", "اكثرهم", "سائر", "رواه", "الكوفيون", "البصريون", "المدنيون", "الشاميون",
              "اصحابنا", "الباقين", "اخر", "اخرين", "غيرهن", "طاءفه", "قوم", "الحفاظ", "اصحابهم", "ولده", "ابناءه"}
UNNAMED_WORDS = {"رجل", "رجلا", "امراه", "شيخ", "بعض", "عمن", "مبهم", "رجلان", "اعرابي", "انسان", "فلان"}
RELATIVE = {"ابيه": "father", "ابوه": "father", "ابو": "father", "ابيها": "father", "جده": "grandfather",
            "جدها": "grandfather", "عمه": "uncle", "امه": "mother", "اخيه": "brother", "ابنه": "son",
            "خاله": "maternal_uncle", "مولاه": "mawla", "مولاته": "mawla", "ابيهما": "father", "ابن اخيه": "nephew"}
LEAD = {"حديث", "رواه", "روايه", "قول", "قال", "عن", "من", "حدثنا", "اخبرنا", "سمعت", "ورواه", "حديثه",
        "حديثا", "مرسلا", "موقوفا", "مرفوعا", "ثنا", "نا", "ان"}
TRAIL = {"عنه", "عنها", "عنهما", "عنهم", "رضي", "الله", "رحمه", "تعالي", "مرسلا", "موقوفا", "مرفوعا", "به",
         "قوله", "نحوه", "مثله"}
PROPHET_KEYS = {("النبي",), ("رسول", "الله"), ("نبي", "الله")}


def out_path():
    return C.out_dir() / "names.parquet"


def usage_path():
    return C.out_dir() / "name_usage.parquet"


def ncfg() -> dict:
    return C.cfg()["names"]


# ------------------------------------------------------------------------------------------------ quotes to keys

def clean_key(quote: str | None, known=None) -> tuple[tuple[str, ...], str]:
    """(name key, kind) for a quoted name. kind: name | collective | unnamed | relative | prophet | empty."""
    if not quote:
        return (), "empty"
    s = NOTE_MARK.sub(" ", PAGE_MARK.sub(" ", nfc(quote)))
    s = re.sub(r"[«»\"“”()\[\]{}:؛،,.؟?!]", " ", s)
    key = list(name_key(s))
    while key and key[0] in LEAD:
        key.pop(0)
    while key and key[-1] in TRAIL:
        key.pop()
    # a joined «و» or «ف» on the first word
    if key and len(key[0]) > 3 and key[0][0] in "وف":
        rest = key[0][1:]
        if known is None or (rest,) in known or tuple([rest, *key[1:]]) in known:
            key[0] = rest
    key = tuple(key)
    if not key:
        return (), "empty"
    if key in PROPHET_KEYS:
        return key, "prophet"
    joined = " ".join(key)
    if joined in RELATIVE or (key[0] in RELATIVE and len(key) == 1):
        return key, "relative"
    if any(w in COLLECTIVE for w in key[:2]) and not (len(key) >= 3 and key[1] == "بن"):
        return key, "collective"
    if key[0] in UNNAMED_WORDS:
        return key, "unnamed"
    return key, "name"


# ------------------------------------------------------------------------------------------------ the context

def build_usage(con=None) -> pd.DataFrame:
    """How the source's chains write each narrator: (key, rawi_id, n) over every mention span (hadith_rawis)."""
    con = con or data.views()
    raw = con.sql("""SELECT hr.rawi_id, substring(h.nass, hr.start + 1, hr."end" - hr.start) s, count(*) n
                     FROM hadith_rawis hr JOIN hadiths h ON h.id = hr.hadith_id
                     WHERE hr."end" > hr.start GROUP BY 1, 2""").df()
    keys: dict[str, tuple[str, ...]] = {}
    for s in raw["s"].unique():
        k, kind = clean_key(s)
        keys[s] = k if kind == "name" else ()
    raw["key"] = raw["s"].map(lambda s: " ".join(keys[s]))
    out = raw[raw["key"] != ""].groupby(["key", "rawi_id"], as_index=False)["n"].sum()
    C.out_dir().mkdir(parents=True, exist_ok=True)
    out.to_parquet(usage_path(), index=False)
    return out


@dataclass
class Context:
    index: NarratorIndex
    decoder: Decoder
    usage: dict[tuple[str, ...], dict[int, int]]
    chains: np.ndarray          # chains per narrator (prominence)
    cfg: dict
    critic_death: dict[str, int]
    birth: np.ndarray
    known: set = field(default_factory=set)


def context(con=None, excluded: set[int] | None = None, usage: pd.DataFrame | None = None,
            with_identity: bool = True) -> Context:
    con = con or data.views()
    classical = ClassicalEvidence() if with_identity else None
    index = NarratorIndex(con, classical)
    decoder = Decoder(index, con, excluded or set(), config.load("audit_external")["confidence"])
    if usage is None:
        usage = pd.read_parquet(usage_path()) if usage_path().exists() else build_usage(con)
    u: dict[tuple[str, ...], dict[int, int]] = defaultdict(dict)
    for k, rid, n in zip(usage["key"], usage["rawi_id"], usage["n"]):
        u[tuple(k.split())][int(rid)] = int(n)
    n = max(index.person) + 1
    chains = np.zeros(n, dtype=np.int64)
    for rid, cnt in con.sql("SELECT rawi_id, count(*) FROM sanad_rawis GROUP BY 1").fetchall():
        if 0 <= rid < n:
            chains[rid] = cnt
    birth = np.full(n, -1, dtype=np.int32)
    for rid, p in index.person.items():
        birth[rid] = p.birth
    known = set(index.names) | set(u)
    return Context(index, decoder, dict(u), chains, ncfg(), {k: v["death"] for k, v in C.critics().items()},
                   birth, known)


# ------------------------------------------------------------------------------------------------ one tree

@dataclass
class Node:
    quote: str | None
    role: str                   # pivot | carrier | route | companion
    meta: dict
    key: tuple[str, ...] = ()
    kind: str = "name"
    cands: np.ndarray = field(default_factory=lambda: np.zeros(1, dtype=np.int64))
    emit: np.ndarray = field(default_factory=lambda: np.zeros(1))
    parent: int | None = None
    child_is_student: bool = True
    children: list[int] = field(default_factory=list)


def emissions(ctx: Context, key: tuple[str, ...], kind: str, role: str, critic_death: int | None,
              prev_cands: list[int] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Candidate ids (0 = no corpus narrator) and their scores for one quoted name."""
    c = ctx.cfg
    scores: dict[int, float] = {}
    if kind == "name":
        for rid, s in ctx.index.candidates(key):
            scores[rid] = float(s)
        use = ctx.usage.get(key, {})
        total = sum(use.values())
        for rid, k in use.items():
            # a candidate known only from how the chains write the form needs a real share of its uses (one
            # mis-tagged span should not make a candidate)
            if rid in ctx.index.person and rid not in scores and k >= c["usage_only_min"] \
                    and k >= c["usage_only_share"] * total:
                scores[rid] = float(c["usage_only_score"])
        if scores:
            ids = np.array(sorted(scores), dtype=np.int64)
            em = np.array([scores[r] for r in ids])
            if total >= c["usage_min"]:
                share = np.array([use.get(int(r), 0) for r in ids], dtype=float)
                em += c["usage_weight"] * np.maximum(c["usage_floor"], np.log((share + 0.5) / (total + 0.5)))
            else:
                em += c["prominence_weight"] * np.log1p(ctx.chains[ids])
        else:
            ids, em = np.zeros(0, dtype=np.int64), np.zeros(0)
    elif kind == "relative" and prev_cands:
        mention = Mention(" ".join(key), 0, 0, ("ابيه",) if RELATIVE.get(" ".join(key), RELATIVE.get(key[0])) == "father" else key, "", "relative")
        opts = ctx.decoder._options(mention, [(int(r), 0.0) for r in prev_cands[: c["max_candidates"]] if r])
        opts = [(r, s) for r, s in opts if r]
        ids = np.array([r for r, _ in opts], dtype=np.int64)
        em = np.array([s for _, s in opts], dtype=float) + 3.0
    else:
        ids, em = np.zeros(0, dtype=np.int64), np.zeros(0)
    if len(ids):
        if role == "companion":
            comp = np.array([int(r) in ctx.index.companions for r in ids])
            em = em + np.where(comp, 0.0, c["non_companion"])
        if critic_death and role in ("carrier", "pivot"):
            em = em + np.where(ctx.birth[ids] >= critic_death, c["after_critic"], 0.0)
        if len(ids) > c["max_candidates"]:
            keep = np.argsort(-em, kind="stable")[: c["max_candidates"]]
            keep.sort()
            ids, em = ids[keep], em[keep]
    # abstention: no corpus narrator
    return np.concatenate([[0], ids]).astype(np.int64), np.concatenate([[c["abstain"]], em])


def _trans(ctx: Context, child: Node, parent: Node) -> np.ndarray:
    """|child| x |parent| transition scores."""
    d = ctx.decoder
    a, b = child.cands.tolist(), parent.cands.tolist()
    if child.child_is_student:
        return d._matrix(a, b)
    return d._matrix(b, a).T


def solve(ctx: Context, nodes: list[Node]) -> list[dict]:
    """Max-product over a forest; returns per node {rawi_id, margin, confidence, n, top}."""
    n = len(nodes)
    order = []                      # post-order
    roots = [i for i, x in enumerate(nodes) if x.parent is None]
    stack = [(r, False) for r in roots]
    while stack:
        i, done = stack.pop()
        if done:
            order.append(i)
            continue
        stack.append((i, True))
        for ch in nodes[i].children:
            stack.append((ch, False))
    T = {i: _trans(ctx, nodes[i], nodes[nodes[i].parent]) for i in range(n) if nodes[i].parent is not None}
    inside = [None] * n             # emit + messages from children
    up = [None] * n                 # message to parent (over parent's candidates)
    for i in order:
        x = nodes[i]
        v = x.emit.copy()
        for ch in x.children:
            v = v + up[ch]
        inside[i] = v
        if x.parent is not None:
            up[i] = (v[:, None] + T[i]).max(axis=0)
    mm = [None] * n
    for i in reversed(order):
        x = nodes[i]
        if x.parent is None:
            mm[i] = inside[i]
        else:
            outside = mm[x.parent] - up[i]
            mm[i] = inside[i] + (T[i] + outside[None, :]).max(axis=1)
    bands = config.load("audit_external")["confidence"]
    res = []
    for i, x in enumerate(nodes):
        m = mm[i]
        j = int(np.argmax(m))
        rid = int(x.cands[j])
        margin = None
        if len(m) > 1:
            rest = np.delete(m, j)
            margin = float(m[j] - rest.max())
        top = [(int(x.cands[k]), round(float(m[k]), 3)) for k in np.argsort(-m, kind="stable")[:3]]
        if x.kind != "name" and x.kind != "relative":
            conf, reason, rid = "unresolved", x.kind, None
        elif len(x.cands) <= 1:
            conf, reason, rid = "unresolved", ("no_candidate" if x.kind == "name" else "relative"), None
        elif rid == 0:
            conf, reason, rid = "unresolved", "abstained", None
        elif margin is None or margin < bands["unresolved_margin_min"]:
            conf, reason, rid = "unresolved", "ambiguous", None
        else:
            conf = "high" if margin >= bands["high_margin_min"] else "medium"
            reason = None
        res.append({"rawi_id": rid, "best": int(x.cands[j]) or None, "margin": margin, "confidence": conf,
                    "reason": reason, "n_candidates": int(len(x.cands) - 1), "top": json.dumps(top)})
    return res


def _node(ctx: Context, quote, role, meta, critic_death, prev=None) -> Node:
    key, kind = clean_key(quote, ctx.known)
    x = Node(quote, role, meta, key, kind)
    if kind in ("name", "relative"):
        x.cands, x.emit = emissions(ctx, key, kind, role, critic_death, prev)
    return x


def _same_man(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    if not a or not b:
        return False
    return a == b or (len(a) < len(b) and b[:len(a)] == a) or (len(b) < len(a) and a[:len(b)] == b)


def dedup_route(route: list[str], ctx: Context) -> list[tuple[int, str]]:
    """The route's names with their positions, a name quoted twice in a row (the same man written twice, «أبو
    قلابة … أبي قلابة») kept once: the longer quote."""
    out: list[tuple[int, str]] = []
    prev_key = None
    for k, q in enumerate(route):
        key = clean_key(q, ctx.known)[0]
        if out and _same_man(key, prev_key):
            if len(key) > len(prev_key):
                out[-1] = (out[-1][0], q)
                prev_key = key
            continue
        out.append((k, q))
        prev_key = key
    return out


def dispute_nodes(ctx: Context, d: dict, critic_death: int | None, companion_quote: str | None) -> list[Node]:
    nodes: list[Node] = []

    def add(x: Node, parent: int | None, child_is_student: bool) -> int:
        x.parent, x.child_is_student = parent, child_is_student
        nodes.append(x)
        i = len(nodes) - 1
        if parent is not None:
            nodes[parent].children.append(i)
        return i

    root = None
    if d["pivot"]:
        root = add(_node(ctx, d["pivot"], "pivot", {"pos": 0}, critic_death), None, True)
    for v in d["versions"]:
        top = root
        # the route goes up from the pivot: each name is the teacher of the one before it
        prev = nodes[root].cands.tolist() if root is not None else None
        route_root = None
        route = dedup_route(v["route"], ctx)
        for k, q in route:
            last = k == route[-1][0]
            x = _node(ctx, q, "route", {"version": v["id"], "pos": k}, None, prev)
            if last and len(x.cands) > 1:
                comp = np.array([int(r) in ctx.index.companions for r in x.cands])
                x.emit = x.emit + np.where(comp, ctx.cfg["companion_bonus"], 0.0)
            if top is None:
                i = add(x, None, True)
                route_root = i
            else:
                i = add(x, top, False)       # x is the teacher of `top`
            top = i
            prev = x.cands.tolist()
        anchor = root if root is not None else route_root
        for k, q in enumerate(v["carriers"]):
            x = _node(ctx, q, "carrier", {"version": v["id"], "pos": k}, critic_death)
            add(x, anchor, True)             # the carrier is the student of the pivot (or of the route's first man)
    return nodes


def resolve_label(ctx: Context, row: dict, work: str) -> list[dict]:
    """Every quoted name of one label, resolved."""
    out = []
    crit = C.critics()
    deaths = [crit[v["by"]]["death"] for v in row["verdicts"] if v["by"] in crit]
    critic_death = max(deaths) if deaths else crit[C.cfg()["work_answerer"][work]]["death"]
    h = row.get("hadith") or {}
    resolved_keys: dict[tuple[str, ...], dict] = {}
    for d in row["disputes"]:
        nodes = dispute_nodes(ctx, d, critic_death, h.get("companion"))
        if not nodes:
            continue
        res = solve(ctx, nodes)
        for x, r in zip(nodes, res):
            rec = {"dispute": d["id"], "within": d["within"], "role": x.role, "version": x.meta.get("version"),
                   "pos": x.meta.get("pos", 0), "quote": x.quote, "key": " ".join(x.key), "kind": x.kind, **r}
            out.append(rec)
            if r["rawi_id"] and x.key:
                prev = resolved_keys.get(x.key)
                if prev is None or (r["margin"] or 0) > (prev["margin"] or 0):
                    resolved_keys[x.key] = r
    # the companion
    if h.get("companion"):
        x = _node(ctx, h["companion"], "companion", {}, None)
        same = resolved_keys.get(x.key)
        if same and same["rawi_id"] in ctx.index.companions:
            r = dict(same)
        else:
            r = solve(ctx, [x])[0]
        out.append({"dispute": None, "within": None, "role": "companion", "version": None, "pos": 0,
                    "quote": x.quote, "key": " ".join(x.key), "kind": x.kind, **r})
    # the blamed
    for i, v in enumerate(row["verdicts"]):
        for k, q in enumerate(v["blamed"]):
            x = _node(ctx, q, "blamed", {}, critic_death)
            same = resolved_keys.get(x.key)
            if same is None and x.key:
                # a shorter or longer form of a name resolved in the case: the same man
                for kk, rr in resolved_keys.items():
                    if (len(x.key) < len(kk) and kk[:len(x.key)] == x.key) or (len(kk) < len(x.key) and x.key[:len(kk)] == kk):
                        same = rr
                        break
            r = dict(same) if same else solve(ctx, [x])[0]
            if same:
                r["reason"] = r.get("reason")
            out.append({"dispute": v["dispute"], "within": None, "role": "blamed", "version": None, "pos": k,
                        "verdict_no": i, "quote": q, "key": " ".join(x.key), "kind": x.kind, **r})
    return out


def build(sets: list[str] | None = None, ctx: Context | None = None) -> pd.DataFrame:
    t0 = time.time()
    ctx = ctx or context()
    print(f"names: context in {time.time() - t0:.0f}s", flush=True)
    from itibar.ilal import labels
    frames = []
    for s in sets or C.labelsets():
        rows = labels.read_family(s)
        out = []
        for cid in sorted(rows):
            work = C.work_of(cid)
            for rec in resolve_label(ctx, rows[cid], work):
                out.append({"labelset": s, "case_id": cid, "work": work, **rec})
        df = pd.DataFrame(out)
        frames.append(df)
        named = df[df["kind"] == "name"]
        print(f"names[{s}]: {len(df):,} quoted names, {len(named):,} personal; "
              f"high {(named['confidence'] == 'high').mean():.1%}, medium {(named['confidence'] == 'medium').mean():.1%} "
              f"({time.time() - t0:.0f}s)", flush=True)
    df = pd.concat(frames, ignore_index=True)
    if "verdict_no" in df:
        df["verdict_no"] = df["verdict_no"].astype("Int64")
    df["rawi_id"] = df["rawi_id"].astype("Int64")
    df["best"] = df["best"].astype("Int64")
    df.to_parquet(out_path(), index=False)
    return df


def read(labelset: str | None = None) -> pd.DataFrame:
    df = pd.read_parquet(out_path())
    return df[df["labelset"] == labelset].reset_index(drop=True) if labelset else df


# ------------------------------------------------------------------------------------------------ validation

def validate(n: int | None = None, seed: int | None = None) -> dict:
    """The resolver on corpus chains whose narrators are known (DECISIONS D209). A sample of chains is drawn by a
    keyed hash; their records are withheld from the decoder's adjacencies and from the usage counts, and their
    names are read back as the corpus writes them, shaped like an ʿilal version: the pivot's student as the
    carrier, the pivot, and up to three teachers above him. Precision is reported by band and role."""
    c = ncfg()["validate"]
    n, seed = n or c["n"], seed or c["seed"]
    con = data.views()
    sample = con.sql(f"""
        WITH s AS (SELECT s.id sanad_id, s.hadith_id, s.length FROM sanads s
                   WHERE s.length >= 5 AND hash(s.id + {int(seed)}) % 1000 < 3)
        SELECT * FROM s ORDER BY hash(sanad_id + {int(seed)}) LIMIT {int(n)}""").df()
    hids = set(int(x) for x in sample["hadith_id"])
    usage = pd.read_parquet(usage_path()) if usage_path().exists() else build_usage(con)
    # withhold the sampled records' own mentions from the usage counts
    con.execute("CREATE OR REPLACE TEMP TABLE vh AS SELECT unnest(?::BIGINT[]) id", [sorted(hids)])
    own = con.sql("""SELECT hr.rawi_id, substring(h.nass, hr.start + 1, hr."end" - hr.start) s, hr.hadith_id,
                            hr.seq, hr.start
                     FROM hadith_rawis hr JOIN hadiths h ON h.id = hr.hadith_id
                     WHERE hr.hadith_id IN (SELECT id FROM vh) AND hr."end" > hr.start""").df()
    own["key"] = own["s"].map(lambda s: " ".join(clean_key(s)[0]))
    own = own[own["rawi_id"].notna()]
    sub = own.groupby(["key", "rawi_id"]).size().rename("m").reset_index()
    u2 = usage.merge(sub, on=["key", "rawi_id"], how="left").fillna({"m": 0})
    u2["n"] = u2["n"] - u2["m"]
    u2 = u2[u2["n"] > 0][["key", "rawi_id", "n"]]
    ctx = context(con, excluded=hids, usage=u2)
    chain_rawis = {sid: r for sid, r in con.sql("""SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis
                                                    WHERE sanad_id IN (SELECT unnest(?::BIGINT[])) GROUP BY 1""",
                                                 params=[sample["sanad_id"].tolist()]).fetchall()}
    forms = defaultdict(dict)
    for hid, rid, s in zip(own["hadith_id"], own["rawi_id"], own["s"]):
        if pd.notna(rid):
            forms[int(hid)].setdefault(int(rid), s)       # the first way the record writes him
    rows = []
    rng = np.random.default_rng(seed)
    for sid, hid in zip(sample["sanad_id"], sample["hadith_id"]):
        r = chain_rawis.get(int(sid))
        if not r or len(r) < 5:
            continue
        f = forms[int(hid)]
        # pos 0 is the compiler's teacher; going up: carrier (student), pivot, teachers above
        p = int(rng.integers(1, len(r) - 2))
        carrier, pivot, route = r[p - 1], r[p], r[p + 1:p + 4]
        if any(x not in f for x in [carrier, pivot, *route]):
            continue
        d = {"id": "d1", "within": None, "pivot": f[pivot], "pivot_basis": "implied",
             "versions": [{"id": "v1", "carriers": [f[carrier]], "route": [f[x] for x in route], "form": [],
                           "wording": None, "asked": False, "in_sahih": False}]}
        nodes = dispute_nodes(ctx, d, None, None)
        res = solve(ctx, nodes)
        truth = [pivot, *route, carrier]
        for x, rr, t in zip(nodes, res, truth):
            if x.kind != "name":
                continue
            rows.append({"role": x.role, "confidence": rr["confidence"], "correct": rr["rawi_id"] == t,
                         "best_correct": rr["best"] == t})
    df = pd.DataFrame(rows)
    out = {"n_names": len(df), "seed": seed}
    for role in ["all", "pivot", "carrier", "route"]:
        d = df if role == "all" else df[df["role"] == role]
        out[role] = {
            "n": len(d),
            "high_share": round(float((d["confidence"] == "high").mean()), 4),
            "medium_share": round(float((d["confidence"] == "medium").mean()), 4),
            "high_precision": round(float(d[d["confidence"] == "high"]["correct"].mean()), 4),
            "medium_precision": round(float(d[d["confidence"] == "medium"]["correct"].mean()), 4),
            "best_guess_accuracy": round(float(d["best_correct"].mean()), 4),
        }
    (C.out_dir() / "names_validation.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.ilal.names")
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "usage", "validate"])
    ap.add_argument("--sets", default=None)
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if a.cmd == "usage":
        print(len(build_usage()))
    elif a.cmd == "validate":
        print(json.dumps(validate(), indent=2))
    else:
        build(a.sets.split(",") if a.sets else None)


if __name__ == "__main__":
    main()
