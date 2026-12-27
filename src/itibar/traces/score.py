"""The committed predictions (reports/invisible_traces_predictions.md) scored: met, not met or unclear, by whether the 95%
interval crosses the line. A line that counts dates has no interval."""

from __future__ import annotations

from itibar.answer_key.score import INF, verdict

NAMES = {"S": "skeptic", "R": "real transmission", "C": "the critics"}
SAME = (-.10, .10)


def dates_below(rows: list[dict], line: float, dates) -> int:
    return sum(r["below"] >= line for r in rows if r["after"] in dates)


def counted(n: int, lo: float, hi: float) -> str:
    return "met" if lo <= n <= hi else "not met"


def both(*v: str) -> str:
    return "met" if all(x == "met" for x in v) else "not met" if "not met" in v else "unclear"


def score(names: dict, invented: dict, say: dict, together: dict) -> list[dict]:
    """One row per prediction: the figure, and each account's verdict."""
    t, out = names["tests"], []

    def row(i, what, x, **lines):
        out.append({"id": i, "what": what, "figure": x, "verdicts": {k: verdict(x, *v) for k, v in lines.items()}})

    def count(i, what, n, **lines):
        out.append({"id": i, "what": what, "figure": {"count": n}, "verdicts": {k: counted(n, *v) for k, v in lines.items()}})
    d = [x for x in names["dating"] if x["kind"] == "known"]
    n = sum(abs(x["shift"]["value"]) <= 20 for x in d)
    out.append({"id": "N0", "what": "groups of known men dated to within 20 years", "figure": {"count": n, "of": len(d)},
                "verdicts": {"check": "passed" if n >= 5 else "failed"}})
    lie = {"S": (.30, INF), "R": (-INF, .15), "C": (-INF, .15)}
    row("N1", "placed 60–115, names from about 150", t["early_150"]["excess"], **lie)
    row("N2", "placed 90–165, names from about 200", t["middle_200"]["excess"], **lie)
    row("N3", "the same by the father's name", t["middle_200_father"]["excess"], **lie)
    row("N4", "rejected student less trusted student", t["rejected_less_trusted"], S=SAME, R=SAME, C=(.10, INF))
    row("N5", "exceptions on the ten busiest later narrators", names["gathers"]["student"]["on_top"],
        S=(1 / 3, INF), R=(-INF, .2), C=(1 / 3, INF))
    row("N6", "men called invented, names from the forger's time, above known men", invented["few"]["both"]["excess"],
        S=(.5, INF), C=(.5, INF))
    b = say["bands"]
    count("G1", "dates of four when trusted chains bring too much that is new", dates_below(b["trusted"], .975, (211, 241, 261, 303)),
          S=(2, 4), R=(0, 0), C=(0, 0))
    count("G2", "dates of five when weak chains do", dates_below(b["weak"], .95, (241, 261, 303, 360, 405)),
          S=(3, 5), R=(0, 1), C=(3, 5))
    g = [say["critics"]["after"][y]["without_odd"]["praised_less_faulted"] for y in ("261", "303")]
    out.append({"id": "G3", "what": "praised less faulted by early critics, already known", "figure": {"261": g[0], "303": g[1]},
                "verdicts": {k: both(*(verdict(x, *v) for x in g)) for k, v in
                             {"S": (-.05, .05), "R": (-.05, .05), "C": (.10, INF)}.items()}})
    row("G4", "trusted chains, 60 years after 303, already known", next(x for x in b["trusted"] if x["after"] == 303)["known"],
        S=(-INF, .75), R=(.85, INF), C=(.85, INF))
    at = say["lone"]["261"]
    row("L1", "lone sayings found by another road, weak and rejected over trusted", at["rates"]["ratio"],
        S=(-INF, .5), R=(.75, INF), C=(-INF, .5))
    row("L2", "lone sayings on men whose lone sayings are not found again", at["men"]["above_chance"],
        S=(.2, INF), R=(-INF, .1), C=(.2, INF))
    x = say["bayhaqi"]["all"]["theme"]["known"]
    out.append({"id": "B1", "what": "themes in books after 458 already in an earlier one", "figure": x,
                "verdicts": {"al-Bayhaqī": {"met": "right", "not met": "wrong" if x["high"] < .9 else "neither"}.get(
                    verdict(x, .95, INF), "unclear")}})
    w = say["lean"]
    gone = w["without_top"][0]["below"] < .975
    out.append({"id": "B2", "what": "the lean after 360 without the three compilers who add most",
                "figure": {"with": w["whole"][0]["below"], "without": w["without_top"][0]["below"]},
                "verdicts": {"lean": "no lean" if w["whole"][0]["below"] < .975 else "theirs" if gone else "general"}})
    row("T1", "sayings of unknown men with late names, first in a book after 261, points more",
        together["first_after"]["261"]["points"], S=(.10, INF), R=(-.05, .05), C=(.10, INF))
    return out
