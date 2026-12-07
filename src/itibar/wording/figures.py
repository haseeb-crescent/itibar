"""Figures of 3b (`make wording-report`), each a PNG and an SVG with a CSV of the plotted numbers beside it:
fig14 - the node test's pass share by depth, against the honest and heavy-borrowing worlds;
fig15 - reports by testable and verified depth;
fig16 - the worlds' mismatch rate per edge by carrier class, under the main worlds and the simulator variants;
fig17 - the critics' levels against measured change rates (calibration)."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from itibar import figures as F, paths  # noqa: E402
from itibar.wording import worlds  # noqa: E402

NOTE = "Source: hadith-kg (CC-BY-4.0), itibar 3b (reports/wording.md)."
B = F.BLUE


def _save(fig, name: str, df: pd.DataFrame) -> None:
    paths.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.005, NOTE, fontsize=7, color=F.MUTED)
    for ext in ("png", "svg"):
        fig.savefig(paths.FIGURES_DIR / f"{name}.{ext}", dpi=170)
    plt.close(fig)
    df.to_csv(paths.FIGURES_DIR / f"{name}.csv", index=False)


def _interval(ax, y, e, col, mk="o", label=None, horizontal=True):
    if not e or e.get("point") is None:
        return
    lo, hi = e.get("lo"), e.get("hi")
    if horizontal:
        if lo is not None:
            ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle="round")
        ax.plot(e["point"], y, mk, color=col, ms=7, markeredgecolor=F.SURFACE, markeredgewidth=1, label=label)
    else:
        if lo is not None:
            ax.plot([y, y], [lo, hi], color=col, lw=2, solid_capstyle="round")
        ax.plot(y, e["point"], mk, color=col, ms=7, markeredgecolor=F.SURFACE, markeredgewidth=1, label=label)


def fig14(s: dict, post: dict) -> None:
    q = s["Q1"]
    dep = q["secondary"]["depth"]
    anc = post.get("anchors", {})
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    rows = []
    for r in dep:
        _interval(ax, r["depth"], r["pass"], B[550], horizontal=False,
                  label="corpus, testable nodes" if r["depth"] == 0 else None)
        ax.annotate(f"{r['nodes']:,}", (r["depth"], r["pass"]["point"]), xytext=(9, -3), textcoords="offset points",
                    fontsize=7, color=F.INK2)
        rows.append({"depth": r["depth"], "nodes": r["nodes"], **{k: r["pass"].get(k) for k in ("point", "lo", "hi")}})
    for k, lab, col, ls in (("R", "honest worlds (R-anchors)", F.INK2, "-"), ("H", "heavy-borrowing worlds", F.MUTED,
                                                                              "--")):
        a = anc.get(k, {})
        for summ, x0, x1 in (("pass_companion", -0.3, 0.3), ("pass_below", 0.7, 5.3)):
            v = a.get(summ, {}).get("mean")
            if v is not None:
                ax.plot([x0, x1], [v, v], color=col, lw=1.2, ls=ls, label=lab if summ == "pass_companion" else None)
                rows.append({"depth": f"{k} anchors, {summ}", "point": v})
    ax.axhline(0.05, color=F.GRID, lw=1)
    ax.text(5.3, 0.06, "5%: chance", fontsize=7, color=F.MUTED, ha="right", va="bottom")
    ax.set_xticks(range(6), ["companion", "1", "2", "3", "4", "5+"])
    ax.set_xlabel("depth of the node below the companion (anchor lines: at the companion; below the common link)")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylim(0, 1)
    ax.set_ylabel("share of testable nodes that pass")
    ax.grid(axis="y", color=F.GRID, lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_title("Do students' versions resemble each other more than other lines? (numbers: testable nodes)")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig14_wording_nodes", pd.DataFrame(rows))


def fig15(s: dict) -> None:
    q = s["Q2"]
    t, v = q["testable"]["depth"], q["verified"]["depth"]
    ks = sorted({int(k) for k in t} | {int(k) for k in v})
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    w = 0.38
    xt = np.asarray(ks) - w / 2 - 0.01
    xv = np.asarray(ks) + w / 2 + 0.01
    ax.bar(xt, [t.get(str(k), 0) for k in ks], width=w, color=B[250], label="testable depth (highest testable node)")
    ax.bar(xv, [v.get(str(k), 0) for k in ks], width=w, color=B[600], label="verified depth (highest declared node)")
    ax.set_xticks(ks, ["companion" if k == 0 else ("5+" if k >= 5 else str(k)) for k in ks])
    ax.set_xlabel("depth below the companion")
    ax.set_ylabel("reports")
    ax.grid(axis="y", color=F.GRID, lw=0.6)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("How far up each report the words confirm separate transmission")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig15_wording_depth", pd.DataFrame({"depth": ks, "testable": [t.get(str(k), 0) for k in ks],
                                                    "verified": [v.get(str(k), 0) for k in ks]}))


def fig16(post: dict) -> None:
    runs = [("main worlds", post.get("main", {}).get("estimates", {}))]
    runs += [(f"variant: {k}", v) for k, v in (post.get("variants") or {}).items()]
    classes = [("trusted", B[300]), ("middle", B[450]), ("distrusted", B[650])]
    fig, ax = plt.subplots(figsize=(9, 0.75 * len(runs) + 1.6))
    rows, ticks, labs, y = [], [], [], 0
    for name, est in runs:
        for k, (c, col) in enumerate(classes):
            e = est.get(c)
            if not e:
                continue
            _interval(ax, y + k * 0.25, {"point": e["0.5"], "lo": e["0.025"], "hi": e["0.975"]}, col,
                      label=f"{c} carriers" if name == "main worlds" else None)
            rows.append({"run": name, "class": c, "median": e["0.5"], "lo": e["0.025"], "hi": e["0.975"]})
        ticks.append(y + 0.25)
        labs.append(name)
        y += 1
    ax.set_yticks(ticks, labs)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_xlim(0, 1)
    ax.set_xlabel("wording from another line, per edge: 1 − (1 − μ)(1 − γ), posterior median and 95% interval")
    ax.grid(axis="x", color=F.GRID, lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_ylim(y - 0.25, -0.35)
    passed = post.get("ppc", {}).get("passed")
    flag = "" if passed else " — the predictive check did not pass: no rate is claimed" if "ppc" in post else \
        " — predictive check not run"
    ax.set_title("Simulated worlds on the corpus's chain trees, matched to its summaries")
    if flag:
        ax.text(0.99, 0.03, flag.strip(" —"), transform=ax.transAxes, fontsize=8, color=F.INK2, ha="right")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig16_wording_worlds", pd.DataFrame(rows))


def fig17(s: dict) -> None:
    cal = [r for r in s["Q4"].get("calibration", []) if r["level"] >= 1]
    if not cal:
        return
    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    x = [r["level"] for r in cal]
    y = [r["rate"] for r in cal]
    ax.plot(x, y, color=B[550], lw=2)
    ax.plot(x, y, "o", color=B[550], ms=7, markeredgecolor=F.SURFACE, markeredgewidth=1)
    for r in cal:
        ax.annotate(f"{r['narrators']:,}", (r["level"], r["rate"]), xytext=(0, 8), textcoords="offset points",
                    fontsize=7, color=F.INK2, ha="center")
    ax.axhline(1.0, color=F.GRID, lw=1)
    for x0, x1, lab in ((0.5, 3.5, "trusted"), (3.5, 7.5, "middle"), (7.5, 12.5, "distrusted")):
        ax.text((x0 + x1) / 2, 0.02, lab, transform=ax.get_xaxis_transform(), ha="center", fontsize=8,
                color=F.MUTED)
        ax.axvline(x1, color=F.GRID, lw=0.8)
    ax.set_xticks(range(1, 13))
    ax.set_xlim(0.5, 12.5)
    ax.set_xlabel("Taqrīb level (1 = companion … 12 = liar)")
    ax.set_ylabel("shrunken change rate (1 = as expected)")
    ax.grid(axis="y", color=F.GRID, lw=0.6)
    rho = s["Q4"]["estimates"].get("rho", {})
    rtxt = f"ρ = {rho['point']:.3f} [{rho['lo']:.3f}, {rho['hi']:.3f}]" if rho.get("lo") is not None else ""
    ax.set_title("The critics' levels against changes measured in the words")
    ax.text(0.99, 0.97, f"{rtxt}\nnumbers: ranked narrators", transform=ax.transAxes, ha="right", va="top",
            fontsize=8, color=F.INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig17_wording_fidelity", pd.DataFrame(cal))


def main(scores_path=None, posterior_path=None) -> None:
    s = json.loads((scores_path or paths.OUT_DIR / "wording" / "scores.json").read_text(encoding="utf-8"))
    pp = posterior_path or worlds.DIR / "posterior.json"
    post = json.loads(pp.read_text(encoding="utf-8")) if pp.exists() else {}
    fig14(s, post)
    fig15(s)
    if post:
        fig16(post)
    fig17(s)
