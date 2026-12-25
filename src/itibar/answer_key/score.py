"""The committed predictions (reports/answer_key_predictions.md) scored on one half's results.

A prediction is met when the figure passes its line and the 95% interval does not cross it, not met when both are on
the other side, and unclear otherwise. "No difference" is a ratio whose whole interval lies between 0.8 and 1.25; it is
not met when the interval leaves out 1."""

from __future__ import annotations

import math

INF = math.inf
SAME = (0.8, 1.25)


def get(r: dict, path: str):
    for k in path.split(">"):
        r = r[k]
    return r


def figure(x: dict) -> tuple[float | None, float, float]:
    """(figure, low, high) of a rate, a median or a difference. A missing upper bound is an unbounded ratio."""
    v = x.get("rate", x.get("median", x.get("value")))
    lo, hi = x.get("low"), x.get("high")
    return v, (-INF if lo is None else lo), (INF if hi is None else hi)


def verdict(x: dict, lo: float, hi: float) -> str:
    """The prediction says the figure lies in [lo, hi]."""
    v, a, b = figure(x)
    if v is None:
        return "unclear"
    if lo <= v <= hi and lo <= a and b <= hi:
        return "met"
    if (v < lo and b < lo) or (v > hi and a > hi):
        return "not met"
    return "unclear"


def same(x: dict) -> str:
    v, a, b = figure(x)
    if v is not None and SAME[0] <= a and b <= SAME[1]:
        return "met"
    return "not met" if a > 1 or b < 1 else "unclear"


def both(*vs: str) -> str:
    return "met" if all(v == "met" for v in vs) else "not met" if "not met" in vs else "unclear"


# id, what is measured, where it is, and each account's range
LINES = [
    ("1a", "points above fellow pupils, without the book's own transmitters", "citations>above_fellow_pupils",
     {"S": (-INF, .15), "R": (.30, INF), "C": (.30, INF)}),
    ("1b", "one student against three or more, the rest held fixed", "citations>held_fixed>all>one_student",
     {"S": (-INF, -.15), "R": (-.10, INF), "C": (-INF, -.15)}),
    ("1c", "abandoned or accused against trusted, the rest held fixed", "citations>held_fixed>all>abandoned",
     {"S": (-.05, INF), "R": (-.15, INF), "C": (-INF, -.15)}),
    ("1d", "books after 360 against books up to 261, the rest held fixed", "citations>held_fixed>all>after_360",
     {"S": (-INF, -.15), "R": (-.10, INF), "C": (-.10, INF)}),
    ("1e", "around Juynboll's common link against through him, the rest held fixed", "citations>held_fixed>all>around",
     {"S": (-INF, -.15), "R": (-.05, INF)}),
    ("1f", "lone sayings on Mālik's best-known routes: failing over checking", "citations>well_worn>all>ratio",
     {"S": "same", "R": "same", "C": (1.25, INF)}),
    ("1g", "a critic rejected the chain: failing over checking", "citations>failures>critic>ratio",
     {"S": "same", "R": (1.25, INF), "C": (2, INF)}),
    ("2a", "wording rebuilt from three or more students, median likeness", "words>rebuilt>all>by_students>3+",
     {"S": (-INF, .70), "R": (.85, INF), "C": (.85, INF)}),
    ("2b", "the same from one student, less 2a", "words>rebuilt>all>one_student_against_three",
     {"R": (-.10, .10), "C": (-INF, -.10)}),
    ("2c", "two pupils' books differ more than two versions from one book", "words>told_apart>pooled",
     {"S": (-INF, .65), "R": (.75, INF)}),
    ("3b", "where his rule names a man, the hidden book goes around him",
     "dating>180>juynboll_sources/juynboll/in_six>around_where_named", {"S": (-INF, .10), "R": (.25, INF)}),
    ("3c", "the earlier link, single strands counted, finds a man",
     "dating>180>juynboll_sources/strands/in_six>finds", {"R": (.70, INF)}),
    ("3d", "the same: right where it finds one", "dating>180>juynboll_sources/strands/in_six>right_where_named",
     {"R": (.95, INF)}),
    ("4a", "the measure flags a fellow pupil's book as borrowed", "borrowing>flagged>fellow_pupils",
     {"S": (-INF, .05), "R": (.05, .15)}),
    ("4", "the measure works: real borrowings flagged over fellow pupils flagged", "borrowing>ratio>all",
     {"measure": (2, INF)}),
]


def score(r: dict) -> list[dict]:
    out = []
    for pid, what, path, lines in LINES:
        x = get(r, path)
        v, lo, hi = figure(x)
        row = {"id": pid, "what": what, "figure": v, "low": None if lo == -INF else lo, "high": None if hi == INF else hi}
        for who, line in lines.items():
            row[who] = same(x) if line == "same" else verdict(x, *line)
        if pid == "1f":
            row["C"] = both(row["C"], verdict(get(r, "citations>well_worn>without_oddity_books>ratio"), 1.25, INF))
        out.append(row)
    return out
