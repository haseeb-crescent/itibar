"""Figures of 3b round 2 (`make wording2-report`), each a PNG and an SVG with a CSV of the plotted numbers beside it:
fig18 - the slot simulator's chain-blind check (step 3): each summary of the development sample against the check
        worlds, in the fit's scale;
fig19 - the node test's pass share, round 1 beside round 2 (development half, exploratory; held-out half, scored);
fig20 - Q7: the listed narrators' change rate against their peers' mean;
fig21 - the slot map: agreement between independent lines in the frame and in the slots, by carrier class pair."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from itibar import figures as F, paths  # noqa: E402
from itibar.wording import figures as WF  # noqa: E402

NOTE = "Source: hadith-kg (CC-BY-4.0), itibar 3b round 2 (reports/wording_round2.md)."
B = F.BLUE
ORANGE = "#eb6834"                      # the second list (network_figures' categorical second hue)


def _save(fig, name: str, df: pd.DataFrame) -> None:
    paths.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.005, NOTE, fontsize=7, color=F.MUTED)
    for ext in ("png", "svg"):
        fig.savefig(paths.FIGURES_DIR / f"{name}.{ext}", dpi=170)
    plt.close(fig)
    df.to_csv(paths.FIGURES_DIR / f"{name}.csv", index=False)


def fig18(fit: dict, check: pd.DataFrame, real: dict) -> None:
    cols = fit.get("summaries", [])
    if not cols or not len(check):
        return
    sc = fit["scale"]
    fig, ax = plt.subplots(figsize=(8.5, 0.42 * len(cols) + 1.2))
    rows = []
    for i, c in enumerate(cols):
        w = (check[c].to_numpy(float) - real[c]) / sc[c]
        lo, hi = np.percentile(w, [1, 99])
        ax.plot([lo, hi], [i, i], color=B[250], lw=6, solid_capstyle="butt",
                label="check worlds, central 98%" if i == 0 else None)
        ax.plot(np.median(w), i, "|", color=B[550], ms=12, mew=2, label="check worlds, median" if i == 0 else None)
        rows.append({"summary": c, "corpus": real[c], "scale": sc[c], "lo_1": lo, "median": float(np.median(w)),
                     "hi_99": hi})
    ax.axvline(0, color=F.INK, lw=1.2, label="development sample (0)")
    ax.set_yticks(range(len(cols)), cols)
    ax.invert_yaxis()
    ax.set_xlabel("difference from the corpus, in the fit's scale (robust spread of the fit worlds)")
    ax.set_title("The slot simulator's chain-blind check (step 3)")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.grid(axis="x", color=F.GRID, lw=0.6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig18_wording2_fit", pd.DataFrame(rows))


def fig19(r1: dict, dev: dict, held: dict) -> None:
    keys = [("pass_companion", "at the companion"), ("pass_below", "below the common link")]
    runs = [("round 1 (all data)", r1, B[250], "o"), ("round 2, development (exploratory)", dev, B[400], "s"),
            ("round 2, held-out (scored)", held, B[650], "D")]
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    rows = []
    for j, (lab, s, col, mk) in enumerate(runs):
        e = (s or {}).get("Q1", {}).get("estimates", {})
        for i, (k, _) in enumerate(keys):
            y = i + (j - 1) * 0.22
            WF._interval(ax, y, e.get(k), col, mk, label=lab if i == 0 else None)
            if e.get(k):
                rows.append({"run": lab, "where": k, **{x: e[k].get(x) for x in ("point", "lo", "hi")}})
    ax.set_yticks(range(len(keys)), [b for _, b in keys])
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("share of testable nodes whose students' versions sort by line (p ≤ 0.05)")
    ax.set_title("The node test, round 1 and round 2")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.grid(axis="x", color=F.GRID, lw=0.6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig19_wording2_rounds", pd.DataFrame(rows))


def fig20(q7: dict) -> None:
    t = pd.DataFrame(q7.get("narrators", []))
    if not len(t):
        return
    t = t[t["measured"] & np.isfinite(t["rate"]) & np.isfinite(t["peer_rate"]) & (t["peers"] > 0)]
    if not len(t):
        return
    fig, ax = plt.subplots(figsize=(6.2, 5.4))
    for lst, col, lab in (("wording", B[550], "known for the exact wording"),
                          ("meaning", ORANGE, "known to transmit by the meaning")):
        x = t[t["list"] == lst]
        ax.scatter(x["peer_rate"], x["rate"], s=30, color=col, edgecolor=F.SURFACE, lw=0.8, label=lab, zorder=3)
    lim = [min(t["rate"].min(), t["peer_rate"].min()) * 0.8, max(t["rate"].max(), t["peer_rate"].max()) * 1.2]
    lim[0] = max(lim[0], 1e-3)
    ax.plot(lim, lim, color=F.MUTED, lw=1, ls="--", label="as his peers")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("his peers' mean (same generation and region)")
    ax.set_ylabel("the narrator's own rate")
    ax.set_title("Q7: new variation per opportunity (held-out half)")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.grid(color=F.GRID, lw=0.6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig20_wording2_q7", t[["list", "narrator", "name", "opps", "rate", "peer_rate", "peers"]])


def fig21(sm: dict) -> None:
    bc = {k: v for k, v in (sm or {}).get("by_class", {}).items() if v.get("pairs", 0) >= 20}
    if not sm or not np.isfinite(sm.get("frame_agreement", np.nan)):
        return
    rows = [{"pair": "all", **{k: sm[k] for k in ("pairs", "frame_agreement", "slot_agreement")}}]
    rows += [{"pair": k, **{x: v[x] for x in ("pairs", "frame_agreement", "slot_agreement")}} for k, v in bc.items()]
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(df) + 1.3))
    y = np.arange(len(df))
    ax.barh(y - 0.18, df["frame_agreement"], height=0.34, color=B[300], label="frame (outside the slots)")
    ax.barh(y + 0.18, df["slot_agreement"], height=0.34, color=B[650], label="slots")
    ax.set_yticks(y, [f"{p} ({n:,} pairs)" for p, n in zip(df["pair"], df["pairs"])])
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlim(0, 1)
    ax.set_xlabel("share of positions where two independent lines' majority readings agree")
    ax.set_title("The slot map: frame and slots across independent lines (held-out half)")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.grid(axis="x", color=F.GRID, lw=0.6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig21_wording2_slots", df)


def main(held: dict, dev: dict, r1: dict) -> None:
    from itibar.wording2 import split as SP
    from itibar.wording2 import worlds2 as W2
    fp = W2.DIR / "fit.json"
    rp = W2.DIR / f"real_{SP.DEV}.json"
    if fp.exists() and rp.exists():
        fig18(json.loads(fp.read_text(encoding="utf-8")), W2.read_set("check"),
              json.loads(rp.read_text(encoding="utf-8")))
    if held or dev:
        fig19(r1, dev, held)
    if held:
        fig20(held.get("Q7", {}))
        fig21(held.get("slot_map", {}))
