"""The rebuilt collections: who gets one, and for each saying the version closest to all the others, as a student really told it,
the voted text (the words most students share, in order), the words every student agrees on, who carries each word, the man the
teacher names, how likely it is that he taught it, and how close the voted text should be."""

from __future__ import annotations

import json
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from itibar.answer_key.base import NOBODY, World
from itibar.lost_teachers import closest, shelves, texts
from itibar.lost_teachers.base import Lines, Told, cfg, period
from itibar.lost_teachers.trial import Expected, by_saying, spread

NOT = NOBODY | {0}
CTX: dict = {}


def pilot_count(w: World, men) -> dict[int, int]:
    """Sayings with three or more students, as the first count had them: by chain, and with an unnamed man or a gap counted as
    a student. It is what put 84 men on the list. Named students who can have met the teacher give 82."""
    men, got = set(men), defaultdict(lambda: defaultdict(set))
    for s, v in w.rawis.items():
        for a, b in zip(v, v[1:]):
            if b in men:
                got[b][w.saying[s]].add(a)
    k = int(cfg()["page"]["students"])
    return {m: sum(len(p) >= k for p in got[m].values()) for m in men}


def listed(w: World, told: dict[int, Told], hid: pd.DataFrame) -> pd.DataFrame:
    """The teachers who get a collection. `why`: on the first list, or taken in because his text comes out as well."""
    s, nar = cfg()["page"], w.corpus.narrators
    first = {m for m, n in pilot_count(w, told).items() if n >= int(s["sayings"])}
    whole = {m: sum(len(x) >= int(s["students"]) for x in t.by.values()) for m, t in told.items()}
    g = by_saying(hid[hid["left"].ge(int(s["students"]))], ["likeness", "single"])
    mid = g.groupby("man")["likeness"].median()
    size = g.groupby("man").size()
    per = {m: period(int(nar.death[m])) for m in told}
    line = {p: float(np.median([mid[m] for m in first if per[m] == p and m in mid])) for p in set(per[m] for m in first)}
    rows = []
    for m in sorted(told):
        ok = m not in first and whole[m] >= int(s["fewer"]) and mid.get(m, 0) >= line.get(per[m], np.inf)
        if m in first or ok:
            rows.append((m, "first list" if m in first else "taken in", int(nar.death[m]), per[m], whole[m],
                         round(float(mid.get(m, np.nan)), 4), int(size.get(m, 0)), round(line[per[m]], 4)))
    return pd.DataFrame(rows, columns=["teacher", "why", "died", "period", "sayings", "likeness", "tried", "line"])


def _build(batch) -> list[dict]:
    lines, told, swaps, expected, shown, printed = (CTX[k] for k in ("lines", "told", "swaps", "expected", "shown", "printed"))
    nar, rows = lines.w.corpus.narrators, []
    for m, q in batch:
        t = told[m]
        r = texts.rebuild(lines, m, t.by[q])
        d = texts.detail(r, shown, lines.V, swaps)
        said = texts.sources(t, q, t.by[q])
        n = Counter(x for men in said.values() for x in men if x not in NOT)
        top = min(n, key=lambda x: (-n[x], x)) if n else None
        e = expected.of(int(nar.death[m]), len(r.students), r.fit)
        seams, apart = closest.seams(r, lines.V)
        rows.append({"teacher": m, "saying": q, "theme": lines.w.group[lines.V[r.versions[0]].chains[0]], "students": len(r.students),
                     "versions": len(r.versions), **closest.row(lines, t, t.by[q], r, printed, swaps), "voted_text": " ".join(d["words"]),
                     "seams": seams, "seams_apart": apart,
                     "agreed_words": sum(d["agreed"]), "words": len(d["words"]), "source": top,
                     "source_students": n[top] if n else 0, "sources": json.dumps(sorted(n.items(), key=lambda x: (-x[1], x[0]))),
                     "likely_low": e["low"], "likely": e["middle"], "likely_high": e["high"], "votes_needed": r.keep,
                     "student_ids": d["students"], "agreed": d["agreed"],
                     "carriers": [",".join(map(str, c)) for c in d["carriers"]],
                     "lost": json.dumps([[i, x["text"], x["students"]] for i, xs in enumerate(d["lost"]) for x in xs], ensure_ascii=False),
                     "passages": json.dumps([[p["after"], p["text"], p["students"]] for p in d["passages"]], ensure_ascii=False)})
    return rows


def build(w: World, lines: Lines, told: dict[int, Told], men, expected: Expected, swaps, workers: int = 4) -> pd.DataFrame:
    """Every saying these men have from two students or more. Two are enough to compare and too few to outvote anybody, so such
    texts are marked by their number of students and are not counted as recovered."""
    jobs = [(m, q) for m in sorted(men) for q, x in told[m].by.items() if len(x) > 1]
    vids = {v for m, q in jobs for xs in told[m].by[q].values() for v in xs}
    CTX.update(lines=lines, told=told, swaps=swaps, expected=expected, shown=texts.spellings(w, vids),
               printed=closest.printed(w, vids))
    d = pd.DataFrame(spread(_build, jobs, workers))
    s = shelves.table(w, lines, men)[["teacher", "saying", "students", "weakest_man", "odds_id", "odds", "legal"]]
    s = s.rename(columns={"students": "students_by_chain"})
    d = d.merge(s, on=["teacher", "saying"], how="left")
    d["source"] = d["source"].astype("Int64")
    return d
