"""Question 5: the oldest book there is, Hammām b. Munabbih's booklet, on its own. 137 sayings, all from Abū Hurayra."""

from __future__ import annotations

from collections import Counter

import pandas as pd

from itibar.answer_key import stats as T, words as W
from itibar.answer_key.base import NOBODY, World, authors, transmitters


def run(w: World, d: pd.DataFrame, V: dict[int, W.Version]) -> tuple[dict, pd.DataFrame]:
    """`d`: question 1's table. Links that could not have happened are dropped: some of these chains mean another
    Hammām, Hammām b. Yaḥyā, who lived a generation later."""
    (name, rid), = authors("hammam").items()
    ix, handed = w.author_index(rid), transmitters(name)
    x = d[d["author"].eq(name)]
    ok = x[~x["impossible"]]
    teacher = Counter(t for ts in ix.teachers.values() for t in ts).most_common(1)[0][0] if ix.teachers else None
    ok = ok[ok["teacher"].eq(teacher)]
    via = ok["student"].isin(handed)
    pupils = Counter()
    single = Counter()
    for q in ix.teachers:
        if not w.inside(q):
            continue
        men = {w.rawis[s][-2] for s in w.by_saying[q] if len(w.rawis[s]) > 1 and w.rawis[s][-1] == teacher
               and rid not in w.rawis[s]} - NOBODY
        pupils["0" if not men else "1" if len(men) == 1 else "2" if len(men) == 2 else "3+"] += 1
        got = set(ok[ok["saying"].eq(q)]["student"].dropna())
        single["not cited" if not got else "only through his transmitter" if got <= handed else "through others too"] += 1
    R = W.rebuilt(w, V, "hammam")
    scopes = {k: W.median_ci(y) for k, y in R.groupby("scope")} if len(R) else {}
    return {"sayings": sum(pupils.values()), "citations": len(x), "impossible": int(x["impossible"].sum()),
            "from_abu_hurayra": len(ok), "checks": T.rate(ok), "through_transmitter": T.rate(ok[via]),
            "through_others": T.rate(ok[~via]), "share_through_transmitter": T.rate(ok.assign(via=via), "via"),
            "cited_later": dict(single), "other_pupils_of_abu_hurayra": dict(pupils),
            "words": scopes}, R
