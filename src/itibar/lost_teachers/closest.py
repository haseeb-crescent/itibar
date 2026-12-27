"""The version somebody really told. Of all the versions that a man's students have of one saying, this is the one closest to what the
other students tell, each of them having one vote. It is printed whole and unedited, before the voted text (D298).

`pick` chooses it. `against` is the harder comparison: the voted text beside this version, for the same hidden students and the same sheets. It was added after the review, and
changes no scored figure."""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key.words import BODY, likeness
from itibar.lost_teachers import texts, vote
from itibar.lost_teachers.base import Lines, Told, cfg
from itibar.lost_teachers.trial import spread

BEFORE, AFTER = {"formula", "blessing", "doubt", "insertion"}, {"blessing", "doubt", "insertion", "lacuna"}
KINDS = ("papyrus", "booklet", "collection")
CTX: dict = {}


def pick(V, versions: list[int], who: list[int]) -> int:
    """Which of these versions is closest to the other students': its place in the list. Each of the others has one vote, however many
    books carry him, and a student's own versions do not speak for each other."""
    n, words = Counter(who), [V[v].words for v in versions]
    if len(n) == 1:
        return vote.middle(words, [1.0] * len(words))
    bags = [Counter(x) for x in words]

    def near(i: int) -> float:
        return sum(2 * sum((bags[i] & bags[j]).values()) / (len(words[i]) + len(words[j])) / n[p] for j, p in enumerate(who) if p != who[i])
    return max(range(len(words)), key=lambda i: (round(near(i), 9), len(words[i]), words[i]))


def held(r: texts.Rebuilt, at: int, swaps) -> list[bool]:
    """For each word of this version: does every student have it at this place, or a stock swap of it?"""
    n, out = len(r.students), []
    for c in r.columns:
        x = next((x for x, ks in c.words.items() if at in ks), None)
        if x is not None:
            ks = [*c.words[x], *(k for y in swaps.get(x, ()) for k in c.words.get(y, ()))]
            out.append(len({r.student_of[k] for k in ks}) == n)
    return out


def usual(V, by: dict[int, list[int]], student: int) -> float:
    """How many words the other students have: the middle one, each by the version most like his own others."""
    return float(np.median([len(texts.one_text(V, vs)) for p, vs in by.items() if p != student]))


def apart(words: int, others: float) -> str:
    """'longer' or 'shorter' where he tells much more or much less than the other students."""
    k, least = float(cfg()["closest"]["times"]), int(cfg()["closest"]["words"])
    if abs(words - others) < least:
        return ""
    return "longer" if words >= k * others else "shorter" if words * k <= others else ""


def printed(w, vids) -> dict[int, tuple[str, list[tuple[int, int]], int, int, int]]:
    """Version -> its text as the book has it, where each of its counted words stands in it, the book, our source's number for it
    there, and the report's own number in our source, from which `itibar.numbering` gives the standard one. The text runs from the words that open it ("the Prophet said") to its last word. The compiler's remarks around it are left out."""
    out = {}
    for name in ("texts", "versions_extra"):                 # the second holds the reports our grouping leaves out
        path, left = paths.OUT_DIR / f"{name}.parquet", sorted(set(vids) - set(out))
        if not left or not path.exists():
            continue
        for i in range(0, len(left), 20000):
            ids = ",".join(map(str, left[i:i + 20000]))
            for v, raw, base, cmp_, seg, a, b, parts, book, no, hadith in w.con.execute(
                    f"""SELECT version_id, raw, seg_start, tok_cmp, tok_seg, tok_start, tok_end, segments, book_id, no_inbook, hadith_id
                        FROM read_parquet(?) WHERE version_id IN ({ids})""", [str(path)]).fetchall():
                at = [(x, y) for t, s, x, y in zip(cmp_, seg, a, b) if s in BODY and t]
                start, end = whole(json.loads(parts), at[0][0], at[-1][1])
                out[int(v)] = (raw[start - base:end - base], [(x - start, y - start) for x, y in at], int(book), int(no), int(hadith))
    return out


def whole(parts: list, first: int, last: int) -> tuple[int, int]:
    """From the first counted word back over what opens the text, and from the last one on over what closes it. The blessing on the
    companion, which ends the chain, is not part of it."""
    before = [p for p in parts if p[2] <= first]
    after = [p for p in parts if p[1] >= last]
    start, end = first, last
    for kind, a, _ in reversed(before):
        if kind not in BEFORE:
            break
        start = a if kind != "blessing" else start
    for kind, _, b in after:
        if kind not in AFTER:
            break
        end = b
    return start, end


def runs(text: str, at: list[tuple[int, int]], agreed: list[bool]) -> list[list[int]]:
    """The stretches of the printed text that every student has. A word that was not counted breaks a stretch."""
    out, open_ = [], False
    for (a, b), ok in zip(at, agreed):
        if not ok:
            open_ = False
            continue
        if open_ and not any(z.isalnum() for z in text[out[-1][1]:a]):
            out[-1][1] = b
        else:
            out.append([a, b])
        open_ = True
    return out


def row(lines: Lines, t: Told, by: dict[int, list[int]], r: texts.Rebuilt, shown: dict, swaps) -> dict:
    """The version, for the data and the pages. `closest_with`: other students the book names beside him for the same words."""
    k = pick(lines.V, r.versions, r.student_of)
    v, p = r.versions[k], r.student_of[k]
    text, at, book, no, hadith = shown[v]
    n, others = len(lines.V[v].words), usual(lines.V, by, p) if len(by) > 1 else float(len(lines.V[v].words))
    return {"closest_text": text, "closest_student": p, "closest_with": sorted(t.shared[v] - {p}), "closest_book": book, "closest_no": no, "closest_hadith": hadith, "closest_version": v,
            "closest_marks": json.dumps(runs(text, at, held(r, k, swaps))), "closest_words": n, "others_words": others,
            "closest_length": apart(n, others)}


def seams(r: texts.Rebuilt, V) -> tuple[int, int]:
    """How many times two words stand side by side in the voted text that no version has side by side, and how many times no version
    has both of them anywhere."""
    pairs, vs = list(zip(r.words, r.words[1:])), [V[v].words for v in r.versions]
    beside, bags = {z for x in vs for z in zip(x, x[1:])}, [set(x) for x in vs]
    return sum(z not in beside for z in pairs), sum(not any(a in s and b in s for s in bags) for a, b in pairs)


# ---------------------------------------------------------------- the harder comparison

def _near(batch) -> list[float]:
    (lines, told), out = CTX["told"], []
    for m, q, p in batch:
        left = told[m].without(q, frozenset([p]))
        vids = [v for _, vs in sorted(left.items()) for v in vs]
        who = [s for s, vs in sorted(left.items()) for _ in vs]
        out.append(likeness(lines.V[vids[pick(lines.V, vids, who)]].words, texts.one_text(lines.V, told[m].by[q][p])))
    return out


def hidden(lines: Lines, told: dict[int, Told], d: pd.DataFrame, workers: int = 3) -> pd.DataFrame:
    """For every hidden student of the trial (`trial.hidden`, already run): how near this version comes to him. The students left and
    his own text are the ones the voted text was tried on. Nothing of the trial is run again."""
    CTX["told"] = lines, told
    jobs = [(int(m), q, int(p)) for m, q, p in zip(d["man"], d["saying"], d["hidden"])]
    return d[["man", "saying", "period", "left", "hidden", "likeness", "single"]].assign(closest=spread(_near, jobs, workers, 500))


def on_sheets(marker, ss, scored: pd.DataFrame, swaps) -> pd.DataFrame:
    """The same for every sheet's report that was found, from the match already made (`sheets.csv`): the version, and how near it comes."""
    from itibar.lost_teachers.sheets import hide
    V, at, found, rows = marker.V, {(s.id, r.no): (s, r) for s in ss for r in s.reports}, [], []
    without = lru_cache(maxsize=None)(lambda m, road: hide(marker.lines, marker.told[m], road))
    for x in scored[scored["found"].eq(1)].itertuples():
        s, r = at[(x.sheet, x.no)]
        t, q = without(r.teacher, s.road | r.road), marker.w.saying[V[int(x.best)].chains[0]]
        own = marker.group(t, int(x.best))[0] if q.startswith("x") else t.by[q]     # x: a report outside our grouping
        got = texts.rebuild(marker.lines, r.teacher, own)
        if " ".join(got.words) != x.rebuilt:
            raise ValueError(f"{s.id} {r.no}: the voted text is not the one that was scored")
        found.append((s, r, t, own, got, float(x.likeness)))
    shown = printed(marker.w, {v for z in found for v in z[4].versions})
    for s, r, t, own, got, like in found:
        c = row(marker.lines, t, own, got, shown, swaps)
        his = V[c["closest_version"]].words
        near = sum((Counter(r.words) & Counter(his)).values()) / len(r.words) if r.torn else likeness(r.words, his)
        rows.append({"sheet": s.id, "kind": s.kind, "no": r.no, "students": len(own), "likeness": like, "closest": near, **c})
    return pd.DataFrame(rows)


def against(d: pd.DataFrame, by: str) -> dict:
    """The voted text beside the closest real version: both, the gap, and how often each is nearer."""
    d = d.assign(gap=d["likeness"] - d["closest"])
    d = d.assign(voted=(d["gap"] > 1e-9).astype(float), real=(d["gap"] < -1e-9).astype(float), same=(d["gap"].abs() <= 1e-9).astype(float))
    return {c: T.rate(d, c, by=by) for c in ("likeness", "closest", "gap", "voted", "real", "same")}


def results(halves: dict[str, pd.DataFrame], s: pd.DataFrame) -> dict:
    """By half and period, one vote for each teacher and saying with three students or more left, and by kind of sheet."""
    out = {}
    for h, d in halves.items():
        g = d[d["left"].ge(3)].groupby(["period", "man", "saying"])[["likeness", "closest", "single"]].mean().reset_index()
        out[h] = {"all": against(g, "saying"), **{p: against(x, "saying") for p, x in g.groupby("period")}}
    s = s[s["kind"].isin(KINDS)].assign(row=lambda z: range(len(z)))
    out["sheets"] = {k: against(x, "row") for k, x in s.groupby("kind")}
    out["sheets_three"] = {k: against(x, "row") for k, x in s[s["students"].ge(3)].groupby("kind")}
    return out
