"""Do a teacher's students agree on whom he had a saying from? And how often would two of them agree by luck? The companion
nearly settles that name (D287), so luck is how often the teacher's *other* sayings from the same companion name that man."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from itibar.answer_key.base import NOBODY, World
from itibar.lost_teachers.base import Lines, Told

NOT = NOBODY | {0}
MOST_PAIRS = 10


def behind(w: World, t: Told, lines: Lines) -> dict[tuple[str, int], dict[int, set[int]]]:
    """(saying, companion) -> student -> the men he names behind the teacher. Chains that end at no companion are left out,
    and so are those where the teacher names the companion himself: there the two questions are one."""
    out = defaultdict(lambda: defaultdict(set))
    for q, by in t.by.items():
        for p, vs in by.items():
            for v in vs:
                for s in lines.V[v].chains:
                    r = w.rawis[s]
                    i = r.index(t.man) + 1
                    if w.ends_companion(s) and i < len(r) - 1 and r[i] not in NOT:
                        out[(q, r[-1])][p].add(r[i])
    return out


def pairs(w: World, told: dict[int, Told], lines: Lines) -> pd.DataFrame:
    """Every two students of one teacher with the same saying from the same companion: do they name the same man? `chance`:
    see above. `open`: the teacher had three or more men for that companion, and none of them in half of the sayings."""
    rows = []
    for m, t in sorted(told.items()):
        got = behind(w, t, lines)
        held = defaultdict(dict)
        for (q, c), by in got.items():
            held[c][q] = frozenset().union(*by.values())
        wide, count = {}, {}
        for c, z in held.items():
            n = Counter(x for men in z.values() for x in men)
            wide[c] = len(n) >= 3 and max(n.values()) < len(z) / 2
            count[c] = (n, len(z))
        for (q, c), by in sorted(got.items()):
            if len(by) < 2 or len(held[c]) < 2:
                continue
            ps = list(combinations(sorted(by), 2))
            if len(ps) > MOST_PAIRS:
                rng = np.random.default_rng([m, c])
                ps = [ps[i] for i in sorted(rng.choice(len(ps), MOST_PAIRS, replace=False))]
            others = [z for r, z in held[c].items() if r != q]

            def luck(men):
                if len(men) == 1:
                    x = next(iter(men))
                    n, k = count[c]
                    return (n[x] - (x in held[c][q])) / (k - 1)
                return sum(bool(men & z) for z in others) / len(others)
            for a, b in ps:
                rows.append((m, q, c, a, b, bool(by[a] & by[b]), (luck(by[a]) + luck(by[b])) / 2, wide[c], len(others)))
    d = pd.DataFrame(rows, columns=["man", "saying", "companion", "a", "b", "same", "chance", "open", "others"])
    return d.assign(above=d["same"].astype(float) - d["chance"])
