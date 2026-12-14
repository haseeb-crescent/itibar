"""Render companion tables from the committed analysis files, without scoring again."""

from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
from itibar.climb.bakeoff import SAVE, read
from itibar.climb.carriers_v2 import interval
from itibar.climb.route_v2 import table


def data(name):
    return json.loads((SAVE / (name + ".json")).read_text())


def points(x):
    return f"{x * 100:+.1f}".replace("-", "−")


def band(pair):
    return " to ".join(points(v) for v in pair)


def pct(v):
    return f"{v:.1%}"


def contrast(rows, level, summary):
    """Joint resampling preserves cases represented in both verdict groups."""
    names = ["rejected", "preferred"]
    counts = defaultdict(lambda: np.zeros((2, 2)))
    for r in rows:
        gap = r.get(level + "_gap")
        if gap is not None and r["verdict"] in names:
            counts[r["case"]][names.index(r["verdict"])] += [int(gap > 0), 1]
    totals = np.stack(list(counts.values()))
    null = [summary["verdict=" + v]["null"] for v in names]
    rng = np.random.default_rng(20261213)
    boot = totals[rng.integers(len(totals), size=(1999, len(totals)))].sum(axis=1)
    boot = boot[(boot[:, :, 1] > 0).all(1)]
    diffs = boot[:, :, 0] / boot[:, :, 1] - null
    delta = np.quantile(diffs[:, 0] - diffs[:, 1], [0.025, 0.975])
    observed = [summary["verdict=" + v]["excess"] for v in names]
    return observed[0] - observed[1], delta


def a_tables(tag):
    s = data(f"a-{tag}-analysis")
    rows = read(SAVE / f"a-{tag}-ledger.jsonl")
    lines = [
        "| Group | Found | Unfound | Skipped within unfound | Find rate |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, x in sorted(s["selection"].items()):
        label = k.replace("_", " ").replace("=", " · ")
        lines.append(
            f"| {label} | {x['found']} | {x['n'] - x['found']} | {x['skipped']} | {pct(x['found'] / x['n'])} |"
        )
    lines += [
        "",
        "Cases can name several critics. A missing direction stays unresolved. Legal categories use the linked meaning group when no witness is available.",
        "",
        "| Raised form | All | Graded pairs of sides | Lower minus higher (points) | 95% interval |",
        "|---|---:|---:|---:|---:|",
    ]
    for k in ("all", "rejected", "preferred", "unresolved"):
        subset = [r for r in rows if k == "all" or r["verdict"] == k]
        g = interval(subset)
        if g:
            n, est, ci = g
            lines.append(f"| {k} | {len(subset)} | {n} | {points(est)} | {band(ci)} |")
    for level in ("route", "saying"):
        lines += [
            "",
            "### " + level.title() + " order",
            "",
            "| Group | Dated | Later | Tied | Earlier | Within 30 AH | Shuffle later | Excess (points) | 95% interval |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for k, x in s[level].items():
            if not x or "excess" not in x:
                lines.append(f"| {k} | 0 | — | — | — | — | — | — | — |")
                continue
            lines.append(
                f"| {k.replace('_', ' ').replace('=', ' · ')} | {x['n']} | {x['later']} | {x['tie']} | {x['earlier']} | {x['near']} | {pct(x['null'])} | {points(x['excess'])} | {band(x['ci'])} |"
            )
        est, ci = contrast(rows, level, s[level])
        lines += [
            "",
            f"Rejected minus preferred excess is {points(est)} points (95% interval {band(ci)}).",
        ]
    p = s["pivots"]
    lines += [
        "",
        "### Pivots",
        "",
        f"Deaths in 101–200 AH account for {p['second']} of {p['dated']} dated pivots. The node control covers {p['n']} families. Each comparison draws one other identified person from the raised chains of each family.",
        "",
        "| Statistic | Observed | Control | Central 95% under shuffle |",
        "|---|---:|---:|---:|",
    ]
    for k in ("top20", "k2", "k3"):
        x = p[k]
        lines.append(
            f"| {k} | {pct(x['observed'])} | {pct(x['control'])} | {' to '.join(map(pct, x['null95']))} |"
        )
    lines += ["", "| Generation | Families |", "|---|---:|"]
    for k, v in sorted(p["generations"].items()):
        lines.append(f"| {k} | {v} |")
    lines += ["", "| Pivot ID | Families |", "|---|---:|"]
    for k, v in Counter(
        r["pivot"] for r in rows if r["found"] and r["pivot"]
    ).most_common(20):
        lines.append(f"| {k} | {v} |")
    return "\n".join(lines)


def b_tables():
    x = data("b-sealed-analysis")
    s = data("b-sealed-summary")
    lines = [
        "| Direction or group | All | Dated twins | Raised later | Same year | Raised earlier | Weighted later among dated | Shuffle | Excess (points) | 95% interval |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k, v in x["timing"].items():
        stats = (
            " | ".join(
                [pct(v["rate"]), pct(v["null"]), points(v["excess"]), band(v["ci"])]
            )
            if "rate" in v
            else "— | — | — | —"
        )
        lines.append(
            f"| {k.replace('_', ' ')} | {v['n']} | {v['dated']} | {v['later']} | {v['tie']} | {v['earlier']} | {stats} |"
        )
    lines += [
        "",
        "Counts are unweighted. The rejected group requires a high-confidence chain link to an explicit rejection of a raised branch in a rafʿ and waqf dispute. Other includes cases with no such link.",
        "",
        "### Search overlap",
        "",
        "| Stratum | Positive queries | M | W | P | MW | MP | WP | MWP |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for d, names in [
        ("up", ["ʿAbd al-Razzāq", "Ibn Abī Shayba", "Other"]),
        ("down", ["Legal", "Other chapters"]),
    ]:
        for name, r in zip(names, s[d]["details"], strict=True):
            lines.append(
                f"| {name} | {r['found']}/{r['n']} | "
                + " | ".join(map(str, r["patterns"].values()))
                + " |"
            )
    lines += [
        "",
        "M denotes meaning, W words and P people. Each pattern counts a candidate accepted within a query. Columns are disjoint and a query can contribute several candidates. The missed-query estimates instead count a query once per method.",
        "",
        "### Twin rates by domain",
        "",
        "| Domain | Group | Sample | Text | Ruling only | Neither |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for key in ("stratum", "level", "law", "companion"):
        for group, row in sorted(x[key].items(), key=lambda t: -t[1]["n"]):
            lines.append(
                f"| {key} | {group.replace('|', ', ')} | {row['n']} | {pct(row['text'])} | {pct(row['ruling'])} | {pct(row['no'])} |"
            )
    lines += [
        "",
        "Companion numbers refer to the corpus person IDs. Where a C unit has several companions, their joint set is a single category. Sparse rows describe the sample only. The level and law domains use B-up reader agreement. The legal and other chapter strata are the B-down sampling categories.",
    ]
    return "\n".join(lines)


def render():
    tasks = [
        ("a-dev", "A development"),
        ("a-held", "A held out"),
        ("b-pilot", "B pilot"),
        ("b-sealed", "B sealed"),
    ]
    out = [
        "# Climb v2 · supporting tables",
        "",
        "See the [main report](../climb.md) for definitions and interpretation.",
        "",
        "## Agreement by reader route",
        "",
        table(tasks),
        "",
        "## Study A held out",
        "",
        a_tables("held"),
        "",
        "## Study A development",
        "",
        a_tables("dev"),
        "",
        "## Study B",
        "",
        b_tables(),
    ]
    Path("reports/climb/v2-tables.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    render()
