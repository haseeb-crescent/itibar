"""Alignment (D137-D139): one table of sites per text cluster, one row per site x version (`out/sites.parquet`), and
one row per aligned version (`out/coverage.parquet`).

Method, per cluster (its text members, units.how = text):

1. Base: the member that contains most of the others' words (the sum of the share of each member's distinct
   words it has), so fragments and cut versions fall inside it; ties go to full texts, then mean Dice, the longer,
   the smaller version id.
2. Every member is aligned to the base: a global alignment with free end gaps on both sides (a version that starts
   late or stops early pays nothing for it), affine gaps (open -2, extend -0.5), and token scores +2 identical
   (comparison layer), +1.5 same spelling skeleton, +1 same stem after the proclitic, +0.5 same root (morph), -1
   otherwise. Ties in the traceback prefer the match, so a gap goes to its leftmost place (indels left-normalised).
   Very long pairs are cut at shared unique word triples first and aligned piece by piece.
3. Consensus: words the base has that most covering members lack are dropped, and words most of them insert at the
   same place are added; every member is aligned again to that consensus (once).
4. Columns are the consensus words and the slots between them. A member covers a column inside its aligned span
   (first to last consensus word it matches). A column is a variation column when the covering members read it
   in more than one way; adjacent variation columns form one site while the same members cover them and the
   members fall into the same reading groups.

For each site x member: coverage `covered` (the member reaches it), `cut` (it does not, and the compiler marked an
abridgement on that side or at that place: «فذكر الحديث», «إلى قوله»), `lacuna` (the source's own gap marks),
`fragment` (it simply does not reach it: never an omission), `divergent` (inside its span, but between two anchors
both it and the consensus have two or more words and one side more than MAX_SUB: a rewrite, with no word-level
reading). Covered members get the reading (comparison form and
raw text), a reading id (identical comparison forms share one id; 0 is the most common reading), the class of the
difference from reading 0 (classify.py), its size and weight, and whether the site sits at the edge of the member's
span. Members that only assert their text (same_as and the like, units.how = ref) get a row with coverage
`asserted` and their target's reading.

Deterministic: no randomness; every tie has a fixed order."""

from __future__ import annotations

import json
import os
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths
from itibar.text import classify as C
from itibar.text import morph as M
from itibar.text import normalize as N

VERSION = 1
S_MATCH, S_SPELL, S_STEM, S_ROOT, S_MIS = 2.0, 1.5, 1.0, 0.5, -2.0
GAP_OPEN, GAP_EXT = -2.0, -0.5
MAX_CELLS = 1_500_000           # above this a pair is cut at shared unique triples
CLIP = 5.0                      # the cost of leaving a member's unshared end out of the alignment
MAX_SUB = 5                     # between two anchors, more words than this on both sides is a rewrite
CLIPPED = -2                    # (i, CLIPPED): member word i was clipped (left out of the alignment)
NEG = -1e9


# ---------------------------------------------------------------- tokens

# the Prophet's titles share one pseudo-root, so «النبي» and «رسول الله» align with each other (and classify as
# prophet_title) instead of «النبي» going against «الله»
TITLE = "#title"
TITLE_WORDS = {N.normalize_text(w) for w in ("نبي", "النبي", "رسول", "الرسول", "نبيكم", "رسولكم", "نبيه", "رسوله",
                                             "نبينا", "رسولنا")}

class Seq:
    """One member's alignable tokens and their features."""
    __slots__ = ("vid", "cmp", "skel", "stem", "root", "roots", "seg", "start", "end", "raw", "base",
                 "cut_after", "lacuna_after", "cut_end", "cut_start", "kind")

    def __init__(self, vid, cmp, seg, start, end, raw, base, roots, cut_after, lacuna_after, cut_end, kind):
        self.vid = vid
        self.cmp = list(cmp)
        self.seg = list(seg)
        self.start, self.end = list(start), list(end)
        self.raw, self.base = raw, base
        self.skel = [N.skeleton(w) for w in self.cmp]
        self.stem = [N.stem(w)[1] for w in self.cmp]
        self.roots = roots
        self.root = [TITLE if st in TITLE_WORDS else (min(r) if r else None) for st, r in zip(self.stem, roots)]
        # a doubled final letter written once or twice is one stem («فليخط»/«فليخطط», «يمد»/«يمدد»)
        self.stem = [st[:-1] if len(st) >= 3 and st[-1] == st[-2] else st for st in self.stem]
        self.cut_after, self.lacuna_after = cut_after, lacuna_after
        self.cut_end, self.kind = cut_end, kind
        self.cut_start = -1 in cut_after          # a cut marker before its first kept word

    def __len__(self):
        return len(self.cmp)


def _ids(*cols):
    """Shared integer ids for several string lists (None -> -1-i, never equal)."""
    table: dict[str, int] = {}
    out = []
    neg = -1
    for col in cols:
        ids = np.empty(len(col), dtype=np.int64)
        for i, w in enumerate(col):
            if w is None:
                ids[i] = neg
                neg -= 1
            else:
                ids[i] = table.setdefault(w, len(table))
        out.append(ids)
    return out


def score_matrix(a: Seq, b: Seq, ia=None, ib=None) -> np.ndarray:
    ia = slice(None) if ia is None else ia
    ib = slice(None) if ib is None else ib
    ca, cb = _ids(a.cmp[ia], b.cmp[ib])
    ka, kb = _ids(a.skel[ia], b.skel[ib])
    sa, sb = _ids(a.stem[ia], b.stem[ib])
    ra, rb = _ids(a.root[ia], b.root[ib])
    S = np.full((len(ca), len(cb)), S_MIS, dtype=np.float32)
    S[ra[:, None] == rb[None, :]] = S_ROOT
    S[sa[:, None] == sb[None, :]] = S_STEM
    S[ka[:, None] == kb[None, :]] = S_SPELL
    S[ca[:, None] == cb[None, :]] = S_MATCH
    return S


# ---------------------------------------------------------------- pairwise alignment

def dp(S: np.ndarray, lead: bool = True, trail: bool = True) -> list[tuple[int, int]]:
    """Affine-gap alignment of rows (a, the member) against columns (b, the base) of score matrix S; returns
    [(i or -1, j or -1 or CLIPPED)] pairs in order.

    lead/trail: the alignment may start/stop anywhere on that side. Where one sequence has not begun (or has
    ended) the other's words cost nothing (an overlap alignment: a version that starts late or stops early pays
    nothing). Where both go on, the member's remaining words are clipped for a fixed CLIP (local alignment with a
    clipping penalty): words of the member the base does not have at that end stay out of the alignment (marked
    (i, CLIPPED)) instead of being forced against the base's words. A short differing tail (fewer than
    about CLIP words) is still cheaper to align, so it reads as a variant. With lead/trail off that end is global."""
    n, m = S.shape
    if n == 0 or m == 0:
        return [(i, -1) for i in range(n)] + [(-1, j) for j in range(m)]
    Mx = np.full((n + 1, m + 1), NEG, dtype=np.float32)
    X = np.full((n + 1, m + 1), NEG, dtype=np.float32)    # a_i against a gap (vertical)
    Y = np.full((n + 1, m + 1), NEG, dtype=np.float32)    # b_j against a gap (horizontal)
    Mx[0, 0] = 0.0
    jj = np.arange(m + 1, dtype=np.float32)
    clip = np.float32(-CLIP)
    if lead:
        # a free start feeds the match state only: the alignment begins with a match, so a member's first words
        # are never an insertion that follows a stretch of the base it does not reach (and the reverse)
        H_prev = np.zeros(m + 1, dtype=np.float32)
    else:
        X[1:, 0] = GAP_OPEN + GAP_EXT * np.arange(n, dtype=np.float32)
        Y[0, 1:] = GAP_OPEN + GAP_EXT * np.arange(m, dtype=np.float32)
        H_prev = np.maximum(np.maximum(Mx[0], X[0]), Y[0])
    for i in range(1, n + 1):
        prev = H_prev[:-1]
        if lead and i > 1:
            prev = np.maximum(prev, clip)
            prev[0] = 0.0
        Mx[i, 1:] = prev + S[i - 1]
        X[i, 1:] = np.maximum(np.maximum(Mx[i - 1, 1:] + GAP_OPEN, X[i - 1, 1:] + GAP_EXT), Y[i - 1, 1:] + GAP_OPEN)
        P = np.maximum(Mx[i], X[i])
        Q = P + GAP_OPEN - GAP_EXT * (jj + 1)
        Cq = np.maximum.accumulate(Q)
        Y[i, 1:] = np.maximum(Y[i, 1:], GAP_EXT * jj[1:] + Cq[:-1])
        H_prev = np.maximum(np.maximum(Mx[i], X[i]), Y[i])
    ops: list[tuple[int, int]] = []
    # the end: both sequences end (any state); or, on a match, the member ends (the rest of the base is not
    # reached), the base ends (the rest of the member follows it), or both go on (the member's rest is clipped)
    if trail:
        i, j = n, m
        best = max(Mx[n, m], X[n, m], Y[n, m])
        jb = int(np.argmax(Mx[n, 1:m])) + 1 if m > 1 else 0
        if jb and Mx[n, jb] > best:
            best, i, j = Mx[n, jb], n, jb
        ib = int(np.argmax(Mx[1:n, m])) + 1 if n > 1 else 0
        if ib and Mx[ib, m] > best:
            best, i, j = Mx[ib, m], ib, m
        clipped_end = False
        if n > 1 and m > 1:
            inner = Mx[1:n, 1:m]
            k = int(np.argmax(inner))
            ki, kj = divmod(k, m - 1)
            if inner[ki, kj] + clip > best:
                best, i, j, clipped_end = inner[ki, kj] + clip, ki + 1, kj + 1, True
        if lead and best <= 0:
            # nothing worth aligning (about six shared words in a row, fewer at an end): the whole member is clipped
            return [(t, CLIPPED) for t in range(n)] + [(-1, t) for t in range(m)]
        for t in range(n - 1, i - 1, -1):
            ops.append((t, CLIPPED) if clipped_end else (t, -1))
    else:
        i, j = n, m
    for t in range(m - 1, j - 1, -1):
        ops.append((-1, t))
    cands = (Mx[i, j], X[i, j], Y[i, j])
    state = 0 if cands[0] >= cands[1] and cands[0] >= cands[2] else (1 if cands[1] >= cands[2] else 2)
    while i > 0 and j > 0:
        if state == 0:
            ops.append((i - 1, j - 1))
            v = Mx[i, j] - S[i - 1, j - 1]
            i, j = i - 1, j - 1
            c = (Mx[i, j], X[i, j], Y[i, j])
            if lead and (i == 0 or j == 0):
                break
            if lead and max(c) < v:
                # started here: the member's words before i are clipped, the base's before j not reached
                for t in range(i - 1, -1, -1):
                    ops.append((t, CLIPPED))
                i = 0
                break
            state = 0 if c[0] >= c[1] and c[0] >= c[2] else (1 if c[1] >= c[2] else 2)
        elif state == 1:
            ops.append((i - 1, -1))
            v = X[i, j]
            i -= 1
            state = 0 if v == Mx[i, j] + GAP_OPEN else (1 if v == X[i, j] + GAP_EXT else 2)
        else:
            ops.append((-1, j - 1))
            v = Y[i, j]
            j -= 1
            state = 0 if v == Mx[i, j] + GAP_OPEN else (2 if v == Y[i, j] + GAP_EXT else 1)
    while i > 0:
        ops.append((i - 1, -1))
        i -= 1
    while j > 0:
        ops.append((-1, j - 1))
        j -= 1
    ops.reverse()
    return ops


def _anchors(a: Seq, b: Seq) -> list[tuple[int, int]]:
    """Shared word triples unique in both, as an increasing chain (longest increasing subsequence on b)."""
    def uniq(s):
        c = Counter(tuple(s.cmp[k:k + 3]) for k in range(len(s) - 2))
        return {tuple(s.cmp[k:k + 3]): k for k in range(len(s) - 2) if c[tuple(s.cmp[k:k + 3])] == 1}
    ua, ub = uniq(a), uniq(b)
    pairs = sorted((ua[t], ub[t]) for t in ua.keys() & ub.keys())
    # LIS on second coordinate
    import bisect
    tails, idx, prev = [], [], [-1] * len(pairs)
    for k, (_, y) in enumerate(pairs):
        pos = bisect.bisect_left(tails, y)
        if pos == len(tails):
            tails.append(y)
            idx.append(k)
        else:
            tails[pos] = y
            idx[pos] = k
        prev[k] = idx[pos - 1] if pos > 0 else -1
    chain = []
    k = idx[-1] if idx else -1
    while k >= 0:
        chain.append(pairs[k])
        k = prev[k]
    chain.reverse()
    # keep non-overlapping anchors
    out, la, lb = [], -1, -1
    for x, y in chain:
        if x > la and y > lb:
            out.append((x, y))
            la, lb = x + 2, y + 2
    return out


def align_pair(a: Seq, b: Seq) -> list[tuple[int, int]]:
    """a (member) against b (base/consensus)."""
    if len(a) * len(b) <= MAX_CELLS:
        return dp(score_matrix(a, b))
    anchors = _anchors(a, b)
    if not anchors:
        # no shared anchor: align the first MAX_CELLS-sized window only (still deterministic)
        lim = max(1, MAX_CELLS // max(1, len(b)))
        ops = dp(score_matrix(a, b, slice(0, lim), None))
        return ops + [(i, -1) for i in range(lim, len(a))]
    ops: list[tuple[int, int]] = []
    pa_, pb_ = 0, 0
    first = True
    for x, y in anchors + [(len(a), len(b))]:
        seg_a, seg_b = slice(pa_, x), slice(pb_, y)
        if (x - pa_) * (y - pb_) > MAX_CELLS * 4:      # a gap between anchors too large: no alignment inside
            sub = [(i, -1) for i in range(x - pa_)] + [(-1, j) for j in range(y - pb_)]
        else:
            sub = dp(score_matrix(a, b, seg_a, seg_b), lead=first, trail=x == len(a))
        ops.extend(((i + pa_) if i >= 0 else -1, (j + pb_) if j >= 0 else j) for i, j in sub)
        if x < len(a):
            ops.extend((x + k, y + k) for k in range(3))
        pa_, pb_ = x + 3, y + 3
        first = False
    return ops


# ---------------------------------------------------------------- one cluster

def _mapping(ops, L):
    """pos_tok[p] (member token at consensus position p or -1), slot_toks[s] for s in -1..L-1 (member tokens
    inserted after position s)."""
    pos_tok = [-1] * L
    slots: dict[int, list[int]] = defaultdict(list)
    last_p = -1
    for i, j in ops:
        if j >= 0:
            if i >= 0:
                pos_tok[j] = i
            last_p = j
        elif i >= 0 and j != CLIPPED:
            slots[last_p].append(i)
    return pos_tok, slots


def _medoid(seqs: list[Seq]) -> int:
    """The base: the member that contains most of the others' words (sum over members of the share of their
    distinct words it has), so fragments fall inside it rather than it inside a fragment. Ties: full texts, then
    the higher mean Dice, the longer, the smaller version id."""
    sets = [set(s.cmp) for s in seqs]
    full = [s.kind == "full" for s in seqs]
    sample = list(range(len(seqs)))
    if len(sample) > 80:
        step = len(sample) / 80
        sample = [int(k * step) for k in range(80)]
    best, best_key = 0, None
    for k, a in enumerate(sets):
        con = dic = 0.0
        for j in sample:
            if j == k:
                continue
            b = sets[j]
            inter = len(a & b)
            con += inter / len(b) if b else 0.0
            dic += 2 * inter / (len(a) + len(b)) if a or b else 0.0
        key = (round(con, 3), full[k], round(dic, 6), len(seqs[k]), -seqs[k].vid)
        if best_key is None or key > best_key:
            best, best_key = k, key
    return best


class Cons:
    """A consensus sequence built from tokens of members (for scoring, it behaves like a Seq)."""
    def __init__(self, toks: list[tuple[Seq, int]]):
        self.cmp = [s.cmp[i] for s, i in toks]
        self.skel = [s.skel[i] for s, i in toks]
        self.stem = [s.stem[i] for s, i in toks]
        self.root = [s.root[i] for s, i in toks]

    def __len__(self):
        return len(self.cmp)


def _consensus(base: Seq, seqs: list[Seq], maps) -> list[tuple[Seq, int]] | None:
    """The base corrected by its cluster: a base word that only the base has, where most members covering it have
    nothing, is dropped (a word two or more members share stays: dropping it would make each of them read it as a
    substitution for the next word); a run most members add at one place is added. None if nothing changes."""
    L = len(base)
    cov_pos = [0] * L
    gap_pos = [0] * L
    slot_votes: dict[int, Counter] = defaultdict(Counter)
    slot_cov: Counter = Counter()
    example: dict[tuple[int, tuple], tuple[Seq, list[int]]] = {}
    for s, (pos_tok, slots) in zip(seqs, maps):
        hit = [p for p in range(L) if pos_tok[p] >= 0]
        if not hit:
            continue
        lo, hi = hit[0], hit[-1]
        for p in range(lo, hi + 1):
            cov_pos[p] += 1
            if pos_tok[p] < 0:
                gap_pos[p] += 1
        for sl in range(lo, hi):
            slot_cov[sl] += 1
            ins = tuple(s.cmp[i] for i in slots.get(sl, ()))
            if ins:
                slot_votes[sl][ins] += 1
                example.setdefault((sl, ins), (s, slots[sl]))
    changed = False
    out: list[tuple[Seq, int]] = []
    for p in range(L):
        if cov_pos[p] >= 3 and gap_pos[p] * 2 > cov_pos[p] and cov_pos[p] - gap_pos[p] < 2:
            changed = True
        else:
            out.append((base, p))
        votes = slot_votes.get(p)
        if votes and slot_cov[p] >= 3:
            ins, c = max(votes.items(), key=lambda kv: (kv[1], kv[0]))
            if c * 2 > slot_cov[p]:
                s, idx = example[(p, ins)]
                out.extend((s, i) for i in idx)
                changed = True
    return out if changed else None


def _subalign(tups: dict[int, tuple[str, ...]]) -> tuple[int, dict[int, list[int]]]:
    """Columns inside one insertion slot. Members that add words at the same place add different runs
    («للزبير ليس», «للزبير حديث ليس», «ليس»); the runs are merged into one ordered list of sub-columns, the most common
    run first, each further run by its longest common subsequence with the list so far (same skeleton), words
    between two common words pairing one to one when both sides have as many, else becoming sub-columns of their
    own. Returns the number of sub-columns and, per member, the sub-column of each of its words."""
    cnt = Counter(t for t in tups.values() if t)
    ref: list[int] = []
    rep: dict[int, str] = {}
    amap: dict[tuple, list[int]] = {}
    for t in sorted(cnt, key=lambda t: (-cnt[t], -len(t), t)):
        if not ref:
            ref = list(range(len(t)))
            rep.update(enumerate(t))
            amap[t] = list(ref)
            continue
        R = [N.skeleton(rep[q]) for q in ref]
        T = [N.skeleton(w) for w in t]
        n, m = len(R), len(T)
        dp = [[0] * (m + 1) for _ in range(n + 1)]
        for i in range(n - 1, -1, -1):
            for j in range(m - 1, -1, -1):
                dp[i][j] = dp[i + 1][j + 1] + 1 if R[i] == T[j] else max(dp[i + 1][j], dp[i][j + 1])
        pairs, i, j = [], 0, 0
        while i < n and j < m:
            if R[i] == T[j]:
                pairs.append((i, j))
                i += 1
                j += 1
            elif dp[i + 1][j] >= dp[i][j + 1]:
                i += 1
            else:
                j += 1
        ids: list[int] = [0] * m
        new_ref: list[int] = []
        pi = pj = 0
        for ai, aj in pairs + [(n, m)]:
            r_seg, t_seg = ref[pi:ai], range(pj, aj)
            new_ref.extend(r_seg)
            if len(r_seg) == len(t_seg):
                for q, tj in zip(r_seg, t_seg):
                    ids[tj] = q
            else:
                for tj in t_seg:
                    q = len(rep)
                    rep[q] = t[tj]
                    ids[tj] = q
                    new_ref.append(q)
            if ai < n:
                ids[aj] = ref[ai]
                new_ref.append(ref[ai])
            pi, pj = ai + 1, aj + 1
        ref = new_ref
        amap[t] = ids
    index = {q: i for i, q in enumerate(ref)}
    return len(ref), {k: [index[q] for q in amap[t]] if t else [] for k, t in tups.items()}


def align_cluster(args) -> tuple[list[tuple], list[tuple]]:
    """Rows for sites.parquet and coverage.parquet of one cluster."""
    cid, seqs, asserted, idf = args
    if len(seqs) < 2:
        return [], []
    b = _medoid(seqs)
    base = seqs[b]
    cons = base
    maps = [_mapping(align_pair(s, base), len(base)) if s is not base else
            (list(range(len(base))), {}) for s in seqs]
    ctoks = _consensus(base, seqs, maps)
    if ctoks is not None and len(ctoks) > 0:
        cons = Cons(ctoks)
        maps = [_mapping(align_pair(s, cons), len(cons)) for s in seqs]
    L = len(cons)
    ncol = 2 * L + 1          # col 0: slot before position 0; col 2p+1: position p; col 2p+2: slot after p

    spans = []
    for s, (pos_tok, slots) in zip(seqs, maps):
        hit = [p for p in range(L) if pos_tok[p] >= 0]
        spans.append((hit[0], hit[-1]) if hit else None)

    # Anchors: positions where the member has the consensus word (identical, same spelling or same stem) inside a
    # run of two, or a content word on its own. Between two anchors (or the span's ends) the member is a variant
    # unit only while one side is empty (an addition or omission of any size) or neither side has more than
    # MAX_SUB words; a longer stretch with two or more words on both sides is a rewrite (one word against many is an
    # omission beside a one-word variant: «فإن لم يجد فليخط» against «فإن لم يكن معه شيء … فليخط»): its columns are
    # `divergent` for that
    # member (no word-level reading, never an omission).
    div: list[set[int]] = [set() for _ in seqs]
    for k, (s, (pos_tok, _)) in enumerate(zip(seqs, maps)):
        if spans[k] is None:
            continue
        good = [p for p in range(spans[k][0], spans[k][1] + 1) if pos_tok[p] >= 0 and (
            cons.cmp[p] == s.cmp[pos_tok[p]] or cons.skel[p] == s.skel[pos_tok[p]]
            or cons.stem[p] == s.stem[pos_tok[p]])]
        gs = set(good)
        strong = {p for p in good
                  if (p - 1 in gs and pos_tok[p - 1] == pos_tok[p] - 1) or (p + 1 in gs and pos_tok[p + 1] == pos_tok[p] + 1)
                  or (cons.cmp[p] not in N.FUNCTION_WORDS and len(cons.cmp[p]) >= 3)}
        pts = sorted(strong | {spans[k][0], spans[k][1]})
        for p1, p2 in zip(pts, pts[1:]):
            gc, gm = p2 - p1 - 1, pos_tok[p2] - pos_tok[p1] - 1
            if min(gc, gm) > 1 and max(gc, gm) > MAX_SUB:
                div[k].update(range(2 * p1 + 2, 2 * p2 + 1))

    def col_tokens(k, c):
        pos_tok, slots = maps[k]
        if c % 2 == 1:
            t = pos_tok[(c - 1) // 2]
            return [t] if t >= 0 else []
        return list(slots.get(c // 2 - 1, ()))

    def covers(k, c):
        sp = spans[k]
        if sp is None or c in div[k]:
            return False
        lo, hi = sp
        if c % 2 == 1:
            p = (c - 1) // 2
            return lo <= p <= hi
        sl = c // 2 - 1
        if col_tokens(k, c):
            return True
        return lo <= sl and sl + 1 <= hi

    def uncovered_kind(k, c):
        s, sp = seqs[k], spans[k]
        if c in div[k]:
            return "divergent"
        if sp is None:
            return "fragment"
        lo, hi = sp
        p = (c - 1) / 2 if c % 2 == 1 else c / 2 - 0.5
        if p > hi:
            return "cut" if s.cut_end else "fragment"
        if p < lo:
            return "cut" if s.cut_start else "fragment"
        return "fragment"

    def gap_kind(k, c):
        """Inside the span but no token: an inner cut or lacuna between the neighbouring tokens, else omission."""
        s = seqs[k]
        pos_tok, slots = maps[k]
        p = (c - 1) // 2 if c % 2 == 1 else c // 2 - 1
        before = [pos_tok[q] for q in range(0, p + (0 if c % 2 == 1 else 1)) if pos_tok[q] >= 0]
        after = [pos_tok[q] for q in range(p + 1 if c % 2 == 1 else p + 1, L) if pos_tok[q] >= 0]
        if before and after:
            lo_t, hi_t = max(before), min(after)
            if any(lo_t <= x < hi_t for x in s.cut_after):
                return "cut"
            if any(lo_t <= x < hi_t for x in s.lacuna_after):
                return "lacuna"
        return "covered"

    # virtual columns: every column, with an insertion slot whose members add different runs of two or more words
    # split into sub-columns (_subalign), so that a word several members add is one column even when some of them
    # add more words beside it
    vcols: list[tuple[int, int | None]] = []
    sub_of: dict[int, dict[int, list[int]]] = {}
    for c in range(ncol):
        if c % 2 == 0:
            tups = {k: tuple(seqs[k].cmp[t] for t in col_tokens(k, c)) for k in range(len(seqs)) if covers(k, c)}
            runs = {t for t in tups.values() if t}
            if len(runs) > 1 and max(len(t) for t in runs) > 1:
                nsub, sub_of[c] = _subalign(tups)
                vcols.extend((c, j) for j in range(nsub))
                continue
        vcols.append((c, None))
    nv = len(vcols)

    def vtoks(k, v):
        c, j = vcols[v]
        toks = col_tokens(k, c)
        if j is None or not toks:
            return toks
        return [t for t, jj in zip(toks, sub_of[c][k]) if jj == j]

    def prev_tok(k, v):
        """The member's last token in a column before v (-1: none)."""
        for vv in range(v - 1, -1, -1):
            t = vtoks(k, vv)
            if t:
                return t[-1]
        return -1

    # readings per column
    col_reading: list[dict[int, str]] = []
    col_cover: list[set[int]] = []
    for v in range(nv):
        c = vcols[v][0]
        rd, cv = {}, set()
        for k in range(len(seqs)):
            if covers(k, c):
                toks = vtoks(k, v)
                if not toks and gap_kind(k, c) != "covered":
                    continue
                cv.add(k)
                rd[k] = " ".join(seqs[k].cmp[t] for t in toks)
        col_reading.append(rd)
        col_cover.append(cv)

    def partition(c):
        rd = col_reading[c]
        groups: dict[str, int] = {}
        return tuple(groups.setdefault(rd[k], len(groups)) for k in sorted(rd))

    variant = [len(set(col_reading[c].values())) > 1 for c in range(nv)]
    sites: list[list[int]] = []
    cur: list[int] = []
    for c in range(nv):
        if not variant[c]:
            if cur and vcols[c][0] % 2 == 0 and all(v == "" for v in col_reading[c].values()):
                continue          # an empty slot between two variation columns does not break a site
            if cur:
                sites.append(cur)
                cur = []
            continue
        if cur and (col_cover[c] != col_cover[cur[-1]] or partition(c) != partition(cur[-1])):
            sites.append(cur)
            cur = []
        cur.append(c)
    if cur:
        sites.append(cur)

    # transpositions: with mismatches dearer than gaps, «أنت كنت / كنت أنت» aligns as an addition and an omission
    # one word apart; two sites at most two words apart merge (with the words between) when some member's reading
    # of the whole stretch is the reference reading in another order
    def stretch_readings(cols_):
        return {k: tuple(seqs[k].cmp[t] for c in cols_ for t in vtoks(k, c))
                for k in range(len(seqs)) if all(k in col_cover[c] for c in cols_)}
    merged: list[list[int]] = []
    i = 0
    while i < len(sites):
        cur = sites[i]
        while i + 1 < len(sites) and sites[i + 1][0] - cur[-1] <= 4:
            span = list(range(cur[0], sites[i + 1][-1] + 1))
            rd = stretch_readings(span)
            cnt = Counter(rd.values())
            if len(cnt) < 2:
                break
            ref = max(cnt, key=lambda r: (cnt[r], r))
            if not any(v != ref and Counter(v) == Counter(ref) for v in cnt):
                break
            cur = span
            i += 1
        merged.append(cur)
        i += 1
    sites = merged

    rows = []
    vid_of = [s.vid for s in seqs]
    for si, cols in enumerate(sites):
        site_id = f"{cid}:{si}"
        cfrom, cto = vcols[cols[0]][0], vcols[cols[-1]][0]
        readings: dict[int, tuple[list[int], str]] = {}
        for k in range(len(seqs)):
            if all(k in col_cover[c] for c in cols):
                toks = [t for c in cols for t in vtoks(k, c)]
                readings[k] = (toks, " ".join(seqs[k].cmp[t] for t in toks))
        cnt = Counter(r for _, r in readings.values())
        order = sorted(cnt, key=lambda r: (-cnt[r], r))
        rid = {r: i for i, r in enumerate(order)}
        ref = order[0] if order else ""
        ref_k = next((k for k in sorted(readings) if readings[k][1] == ref), None)
        cls_cache: dict[str, tuple[str, int, float]] = {}
        for k in range(len(seqs)):
            s = seqs[k]
            if k in readings:
                toks, rcmp = readings[k]
                if rcmp not in cls_cache:
                    if ref_k is not None:
                        rt = readings[ref_k][0]
                        rs = seqs[ref_k]
                        cls_cache[rcmp] = C.classify(
                            rcmp.split() if rcmp else [], ref.split() if ref else [],
                            [s.roots[t] for t in toks], [rs.roots[t] for t in rt],
                            [s.seg[t] for t in toks], [rs.seg[t] for t in rt], idf)
                    else:
                        cls_cache[rcmp] = ("same", 0, 0.0)
                cls, size, w = cls_cache[rcmp]
                raw = s.raw[s.start[toks[0]] - s.base:s.end[toks[-1]] - s.base] if toks else ""
                lo, hi = spans[k]
                edge = cfrom <= 2 * lo + 1 or cto >= 2 * hi + 1
                if toks:
                    t_from, t_to = toks[0], toks[-1]
                else:                       # an empty reading: the place it would be (tok_to = tok_from - 1)
                    t_from = prev_tok(k, cols[0]) + 1
                    t_to = t_from - 1
                rows.append((site_id, cid, si, vid_of[k], "covered", rid[rcmp], rcmp, raw, cls, size, w, edge,
                             t_from, t_to, cfrom, cto, len(order)))
            else:
                kinds = [uncovered_kind(k, c) if not covers(k, c) else gap_kind(k, c)
                         for c in sorted({vcols[v][0] for v in cols})]
                cov = next((x for x in ("cut", "lacuna", "divergent") if x in kinds), "fragment")
                rows.append((site_id, cid, si, vid_of[k], cov, None, None, None, None, None, None, None, None, None,
                             cfrom, cto, len(order)))
        # members asserted to share a member's text (same_as and the like): the target's reading
        for avid, target in asserted:
            if target in vid_of:
                k = vid_of.index(target)
                if k in readings:
                    toks, rcmp = readings[k]
                    rows.append((site_id, cid, si, avid, "asserted", rid[rcmp], rcmp, None, cls_cache[rcmp][0],
                                 cls_cache[rcmp][1], cls_cache[rcmp][2], None, None, None, cfrom, cto, len(order)))
                else:
                    rows.append((site_id, cid, si, avid, "asserted", None, None, None, None, None, None, None, None,
                                 None, cfrom, cto, len(order)))
    cov_rows = []
    for k, s in enumerate(seqs):
        sp = spans[k]
        aligned = sum(1 for t in maps[k][0] if t >= 0)
        cov_rows.append((vid_of[k], cid, seqs[b].vid, L, sp[0] if sp else None, sp[1] if sp else None, len(s),
                         aligned, round((sp[1] - sp[0] + 1) / L, 4) if sp and L else 0.0, s.cut_end,
                         len(s.cut_after), sum(1 for c in div[k] if c % 2 == 1), len(sites)))
    return rows, cov_rows


SITE_SCHEMA = pa.schema([
    ("site_id", pa.string()), ("cluster_id", pa.string()), ("site_no", pa.int32()), ("version_id", pa.int64()),
    ("coverage", pa.string()), ("reading_id", pa.int16()), ("reading_cmp", pa.string()), ("reading_raw", pa.string()),
    ("cls", pa.string()), ("size", pa.int16()), ("weight", pa.float32()), ("edge", pa.bool_()),
    ("tok_from", pa.int32()), ("tok_to", pa.int32()), ("col_from", pa.int32()), ("col_to", pa.int32()),
    ("n_readings", pa.int16()),
])
COV_SCHEMA = pa.schema([
    ("version_id", pa.int64()), ("cluster_id", pa.string()), ("base_version", pa.int64()),
    ("consensus_len", pa.int32()), ("span_from", pa.int32()), ("span_to", pa.int32()), ("n_tok", pa.int32()),
    ("n_aligned", pa.int32()), ("span_share", pa.float32()), ("cut_end", pa.bool_()), ("inner_cuts", pa.int16()),
    ("divergent", pa.int32()), ("cluster_sites", pa.int32()),
])


# ---------------------------------------------------------------- inputs

def _marks_after(segments: str, tok_start: list[int], kinds=("cut",)) -> list[int]:
    """Indices of kept tokens after which a segment of the given kind sits (-1: before the first)."""
    out = []
    if not segments:
        return out
    import bisect
    for lab, a, _ in json.loads(segments):
        if lab in kinds:
            out.append(bisect.bisect_left(tok_start, a) - 1)
    return out


def load_clusters(min_members: int = 2):
    units = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "cluster_id", "how"]).to_pydict()
    cl_of, how_of = {}, {}
    for v, c, h in zip(units["version_id"], units["cluster_id"], units["how"]):
        cl_of[v], how_of[v] = c, h
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=[
        "version_id", "kind", "tok_cmp", "tok_seg", "tok_start", "tok_end", "tok_ana", "raw", "seg_start",
        "segments", "cut_end", "ref_target"]).to_pydict()
    morph = M.load()
    members: dict[str, list] = defaultdict(list)
    asserted: dict[str, list] = defaultdict(list)
    for i, v in enumerate(t["version_id"]):
        c = cl_of.get(v)
        if c is None:
            continue
        if how_of[v] == "ref":
            # the version its reference chain ends at, if a text member
            tgt = t["ref_target"][i]
            asserted[c].append((v, tgt))
            continue
        members[c].append(i)
    clusters = []
    text_members = {}
    for c, rows in members.items():
        if len(rows) < min_members:
            continue
        seqs = []
        for i in rows:
            roots = [morph.get(a, {}).get("roots", frozenset()) for a in t["tok_ana"][i]]
            seqs.append(Seq(t["version_id"][i], t["tok_cmp"][i], t["tok_seg"][i], t["tok_start"][i],
                            t["tok_end"][i], t["raw"][i], t["seg_start"][i], roots,
                            _marks_after(t["segments"][i], t["tok_start"][i], ("cut",)),
                            _marks_after(t["segments"][i], t["tok_start"][i], ("lacuna",)),
                            bool(t["cut_end"][i]), t["kind"][i]))
        seqs.sort(key=lambda s: s.vid)
        for s in seqs:
            text_members[s.vid] = c
        clusters.append((c, seqs, asserted.get(c, [])))
    # an asserted member whose target is itself asserted: follow to a text member of the cluster
    tgt_of = {v: tg for c in asserted for v, tg in asserted[c]}
    fixed = []
    for c, seqs, ass in clusters:
        vids = {s.vid for s in seqs}
        out = []
        for v, tg in ass:
            hops = 0
            while tg is not None and tg not in vids and hops < 6:
                tg = tgt_of.get(tg)
                hops += 1
            out.append((v, tg if tg in vids else None))
        fixed.append((c, seqs, out))
    return fixed


def idf_words() -> dict[str, float]:
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["tok_cmp", "kind"]).to_pydict()
    df: Counter = Counter()
    n = 0
    for toks, k in zip(t["tok_cmp"], t["kind"]):
        if k in ("full", "partial") and toks:
            n += 1
            df.update(set(toks))
    import math
    return {w: round(math.log((n + 1) / (c + 0.5)), 3) for w, c in df.items()}


def _tables(rows, cov_rows) -> tuple[pa.Table, pa.Table]:
    rows = sorted(rows, key=lambda r: (r[2], r[3]))
    st = pa.table({n: [r[i] for r in rows] for i, n in enumerate(SITE_SCHEMA.names)}, schema=SITE_SCHEMA)
    ct = pa.table({n: [r[i] for r in cov_rows] for i, n in enumerate(COV_SCHEMA.names)}, schema=COV_SCHEMA)
    return st, ct


def _job(args) -> tuple[pa.Table, pa.Table]:
    return _tables(*align_cluster(args))


def build(workers: int | None = None) -> dict:
    """sites.parquet and coverage.parquet for every cluster with two or more text members, written in cluster id
    order as the workers finish (the files are the same on every run)."""
    t0 = time.time()
    clusters = load_clusters()
    idf = idf_words()
    clusters.sort(key=lambda x: x[0])
    jobs = [(c, seqs, ass, {w: idf.get(w, 1.0) for s in seqs for w in s.cmp}) for c, seqs, ass in clusters]
    del clusters
    workers = workers or min(8, os.cpu_count() or 2)
    paths.OUT_DIR.mkdir(parents=True, exist_ok=True)
    sw = pq.ParquetWriter(paths.OUT_DIR / "sites.parquet", SITE_SCHEMA, compression="zstd")
    cov_parts = []
    cov: Counter = Counter()
    cls: Counter = Counter()
    n_rows = n_sites = 0
    buf: list[pa.Table] = []
    buf_rows = 0

    def take(st: pa.Table, ct: pa.Table):
        nonlocal n_rows, n_sites, buf_rows
        if st.num_rows:
            buf.append(st)
            buf_rows += st.num_rows
            n_rows += st.num_rows
            n_sites += len(set(st.column("site_no").to_pylist()))
            d = st.select(["coverage", "cls"]).to_pydict()
            cov.update(d["coverage"])
            cls.update(c for v, c in zip(d["coverage"], d["cls"]) if v == "covered")
        cov_parts.append(ct)
        if buf_rows >= 1_000_000:
            flush()

    def flush():
        nonlocal buf, buf_rows
        if buf:
            sw.write_table(pa.concat_tables(buf), row_group_size=1_000_000)
        buf, buf_rows = [], 0

    try:
        if workers > 1 and len(jobs) > 20:
            with ProcessPoolExecutor(workers) as ex:
                for st, ct in ex.map(_job, jobs, chunksize=8):
                    take(st, ct)
        else:
            for j in jobs:
                take(*_job(j))
        flush()
    finally:
        sw.close()
    ct = pa.concat_tables(cov_parts) if cov_parts else COV_SCHEMA.empty_table()
    ct = ct.sort_by([("version_id", "ascending")])
    pq.write_table(ct, paths.OUT_DIR / "coverage.parquet", compression="zstd")
    stats = {"clusters_aligned": len(jobs), "versions_aligned": ct.num_rows, "sites": n_sites, "rows": n_rows,
             "coverage": dict(cov), "classes": dict(cls), "seconds": round(time.time() - t0, 1),
             "version": VERSION}
    print(stats)
    return stats


if __name__ == "__main__":
    build()
