"""Figures 8-13 for reports/network.md, each as PNG, SVG and a CSV of the plotted numbers.

Colours: the nested thresholds use the ordinal blue ramp of fig1. Two- and three-way comparisons use BLUE[450],
orange and aqua, which the dataviz validator passes for every pair. Cases no account can claim are neutral grey."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from itibar import figures as F, network as N, network_stats as S, paths  # noqa: E402

BLUE, ORANGE, AQUA, NEUTRAL, PALE = F.BLUE[450], "#eb6834", "#1baf7a", "#b9b7b0", "#e3e1da"
# Labels for the chart only. The English layer is not read here: nothing computed may read translations/ (D102).
BOOK_LABEL = {
    35: "Musnad (al-Bazzār)", 36: "Musnad (al-Bazzār), vols 10–13", 47: "Musnad Abī Ḥanīfa (al-Ḥaṣkafī)",
    48: "Musnad al-Shihāb (al-Quḍāʿī)", 56: "Musnad al-Rabīʿ (al-Warijlānī's arrangement)",
    65: "al-Muʿjam al-Ṣaghīr (al-Ṭabarānī)", 66: "al-Muʿjam al-Awsaṭ (al-Ṭabarānī)",
    67: "al-Muʿjam al-Kabīr (al-Ṭabarānī)", 140: "Amālī (Ibn Manda)", 150: "Amthāl al-Ḥadīth (Abū al-Shaykh)",
    266: "Akhlāq al-Nabī (Abū al-Shaykh)", 282: "Ansāb al-Ashrāf (al-Balādhurī)", 287: "Tārīkh (al-Ṭabarī)",
    295: "Tārīkh Jurjān (al-Sahmī)", 296: "Akhbār Iṣbahān (Abū Nuʿaym)", 333: "al-Zuhd (Hannād b. al-Sarī)",
    335: "al-Adab al-Mufrad (al-Bukhārī)", 387: "ʿAmal al-Yawm wa-l-Layla (Ibn al-Sunnī)",
    391: "al-Targhīb (Ibn Shāhīn)", 394: "Ṣifat al-Janna (Abū Nuʿaym)",
}
NOTE = "Source: hadith-kg (CC-BY-4.0), itibar. Dates are the compiler's death year: when a route was first written, never when it began."


def _save(fig, name: str, df: pd.DataFrame) -> None:
    paths.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.005, NOTE, fontsize=7, color=F.MUTED)
    for ext in ("png", "svg"):
        fig.savefig(paths.FIGURES_DIR / f"{name}.{ext}", dpi=170)
    plt.close(fig)
    df.to_csv(paths.FIGURES_DIR / f"{name}.csv", index=False)


def _labels():
    return dict(F.THRESHOLDS)


def fig8(r) -> None:
    """Mean κ of the reports attested by 261, in the books dated by each cutoff, by threshold."""
    tags = [*map(str, N.cutoffs()), "all"]
    x = np.arange(len(tags))
    rows = []
    runs = [("default", "κ, thresholds drop narrators (scored)"), ("attested", "κ, thresholds drop whole chains")]
    runs = [(n, t) for n, t in runs if n in r.runs]
    fig, axes = plt.subplots(1, len(runs), figsize=(5.4 * len(runs), 4.3), sharey=True, squeeze=False)
    for ax, (name, title) in zip(axes[0], runs):
        u = r.runs[name].t["units"]
        u = u[(u["unit"] == "G") & (u["earliest"] <= 261)]
        for (th, lab), col in zip(F.THRESHOLDS, F.ORDINAL):
            y = [u[f"k_{th}_{t}"].mean() for t in tags]
            rows += [{"run": name, "group": "all", "threshold": th, "books_by": t, "mean_kappa": v, "reports": len(u)}
                     for t, v in zip(tags, y)]
            ax.plot(x, y, color=col, lw=2, marker="o", ms=5, markeredgecolor=F.SURFACE, markeredgewidth=1.2, label=lab)
            ax.annotate(f"{y[-1]:.1f}", (x[-1], y[-1]), textcoords="offset points", xytext=(6, -3), fontsize=8,
                        color=F.INK2)
        ax.set_xticks(x, [f"by {t}" if t != "all" else "all" for t in tags])
        ax.set_xlim(-0.3, len(tags) - 0.5)
        ax.set_title(title)
        ax.grid(axis="y", color=F.GRID, lw=0.6)
    axes[0][0].set_ylim(bottom=0)
    axes[0][0].set_ylabel("mean κ per report")
    axes[0][0].legend(frameon=False, loc="upper left", fontsize=8)
    n = rows[0]["reports"] if rows else 0
    fig.suptitle(f"κ can only grow as books are added: mean κ of {n:,} reports attested by 261 AH", x=0.01, ha="left",
                 fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    # the same curves by collection class and by chapter, in the CSV only
    g = r.G.join(r.run.meta)
    g = g[g["earliest"] <= 261]
    groups = {"in the Ṣaḥīḥayn": g["in_sahihayn"].fillna(False).astype(bool),
              "in a ṣaḥīḥ-class book": g["in_sahih_class"].fillna(False).astype(bool),
              "law": g["law"].fillna(False).astype(bool), "not law": ~g["law"].fillna(True).astype(bool)}
    ch = g.explode("chapters")
    for c in sorted(ch["chapters"].dropna().unique()):
        groups[f"chapter: {c}"] = g["chapters"].map(lambda v, c=c: isinstance(v, list | np.ndarray) and c in list(v))
    for label, m in groups.items():
        z = g[m]
        rows += [{"run": "default", "group": label, "threshold": th, "books_by": t,
                  "mean_kappa": z[f"k_{th}_{t}"].mean(), "reports": len(z)}
                 for th in r.run.thresholds for t in tags]
    _save(fig, "fig8_kappa_growth", pd.DataFrame(rows))


def fig9(r) -> None:
    """Join classes of later chains by the period they were first written in."""
    j = r.run.t["joins"]
    j = j[j["unit"] == "G"]
    p = S.period(j["year"])
    groups = [("hands on an earlier book (a)", ["a"], BLUE), ("new student, at or below a common link (b)", ["b"], AQUA),
              ("above a common link, or a new companion (c, d, e)", ["c", "d", "e"], ORANGE),
              ("no common link yet, or a side strand (n, s)", ["n", "s"], NEUTRAL),
              ("no unbroken route (u)", ["u"], PALE)]
    rows = []
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    names = [n for i, n in enumerate(S.PERIOD_NAMES) if (p == i).any()]
    ys = np.arange(len(names))[::-1]
    left = np.zeros(len(names))
    for lab, cs, col in groups:
        w = np.array([j.loc[p == S.PERIOD_NAMES.index(n), "cls"].isin(cs).mean() for n in names])
        ax.barh(ys, w, left=left, color=col, edgecolor=F.SURFACE, linewidth=2, height=0.66, label=lab)
        for y, a, b in zip(ys, left, w):
            if b >= 0.05:
                ax.text(a + b / 2, y, f"{b:.0%}", ha="center", va="center", fontsize=8,
                        color="#ffffff" if col == BLUE else F.INK)
        left += w
        rows += [{"first_written": n, "classes": "+".join(cs), "share": v,
                  "chains": int((p == S.PERIOD_NAMES.index(n)).sum())} for n, v in zip(names, w)]
    ax.set_yticks(ys, [f"{n}  ({int((p == S.PERIOD_NAMES.index(n)).sum()):,})" for n in names])
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title("How chains first written after their report's first attestation join it, by when they were written")
    ax.legend(ncol=2, frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.45, -0.08), handlelength=1)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig9_join_classes", pd.DataFrame(rows))


def fig10(r) -> None:
    """Oral-only common links: death years by class, law against the rest, and the book boundary."""
    d = S.link_pairs(r.run, "G", "base")
    d = d[d["death_year"].notna()]
    edges = np.arange(0, 425, 25)
    mids = (edges[:-1] + edges[1:]) / 2
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.4))
    rows = []

    def line(ax, m, col, lab, panel):
        x = d.loc[m, "death_year"]
        share = np.histogram(x, edges)[0] / len(x)
        ax.plot(mids, share, color=col, lw=2, drawstyle="steps-mid", label=f"{lab} (n = {len(x):,})")
        rows.extend({"panel": panel, "series": lab, "from": int(a), "value": v, "n": len(x)}
                    for a, v in zip(edges[:-1], share))

    allm = pd.Series(True, index=d.index)
    for (lab, m), col in zip([("Ṣaḥīḥayn", d["in_sahihayn"].fillna(False).astype(bool)),
                              ("ṣaḥīḥ class", d["in_sahih_class"].fillna(False).astype(bool)), ("all", allm)],
                             [F.BLUE[700], BLUE, F.BLUE[250]]):
        line(axes[0], m, col, lab, "class")
    law = d["law"].fillna(False).astype(bool)
    line(axes[1], law, BLUE, "law", "law")
    line(axes[1], ~law, ORANGE, "the rest", "law")
    for ax, t in zip(axes[:2], ("By collection class", "Law against the rest (Schacht)")):
        ax.axvspan(100, 200, color=F.GRID, alpha=0.5, lw=0)
        ax.text(150, ax.get_ylim()[1] * 0.97, "2nd century AH", ha="center", va="top", fontsize=8, color=F.INK2)
        ax.set_xlabel("common link's death year (AH)")
        ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.grid(axis="y", color=F.GRID, lw=0.6)
        ax.set_title(t)
        ax.legend(frameon=False, fontsize=8)
    b, ax = r.boundary, axes[2]
    for col, n, c, lab in (("full_compilers", "full_n", ORANGE, "full bundle"),
                           ("oral_compilers", "oral_n", BLUE, "oral chains only")):
        # a decade with fewer than 20 common links is left out, and the line breaks there
        ax.plot(b["decade"] + 4.5, b[col].where(b[n] >= 20), color=c, lw=2, marker="o", ms=5,
                markeredgecolor=F.SURFACE, label=lab)
    ax.axvline(300, color=F.MUTED, lw=1, ls=(0, (4, 3)))
    ax.text(296, 0.62, "al-Dhahabī's line,\n300 AH", fontsize=8, color=F.INK2, ha="right", va="center")
    ax.set_ylim(0, 1.02)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("common link's death decade (AH)")
    ax.grid(axis="y", color=F.GRID, lw=0.6)
    ax.set_title("Common links who compiled a corpus book")
    ax.text(0, -0.2, "decades with at least 20 common links", transform=ax.transAxes, fontsize=7, color=F.MUTED)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for x in r.boundary.itertuples(index=False):
        rows += [{"panel": "boundary", "series": "full bundle", "from": int(x.decade), "value": x.full_compilers, "n": int(x.full_n)},
                 {"panel": "boundary", "series": "oral only", "from": int(x.decade), "value": x.oral_compilers, "n": int(x.oral_n)}]
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig10_common_links", pd.DataFrame(rows))


def fig11(r) -> None:
    """Dives against routes through the common link, and the books with the highest dive rates."""
    g = r.run.t["routes"]
    g = g[(g["unit"] == "G")]
    p = S.period(g["year"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [1.1, 1.1]})
    rows = []
    names = [n for i, n in enumerate(S.PERIOD_NAMES) if ((p == i) & (g["kind"] == "dive")).sum() >= 10]
    x = np.arange(len(names))
    for k, (kind, col, lab) in enumerate((("dive", ORANGE, "dives"), ("through", BLUE, "through a common link"))):
        v, n = [], []
        for nm in names:
            z = g[(p == S.PERIOD_NAMES.index(nm)) & (g["kind"] == kind) & g["distrusted"].notna()]
            v.append(z["distrusted"].astype(float).mean())
            n.append(len(z))
        a1.bar(x + (k - 0.5) * 0.4, v, width=0.36, color=col, label=lab)
        for xi, vi in zip(x + (k - 0.5) * 0.4, v):
            a1.text(xi, vi + 0.012, f"{vi:.0%}", ha="center", fontsize=7.5, color=F.INK2)
        rows += [{"panel": "by period", "label": nm, "series": lab, "value": a, "n": b} for nm, a, b in zip(names, v, n)]
    a1.set_xticks(x, names)
    a1.set_ylim(0, 1)
    a1.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    a1.set_xlabel("first written (AH). Distrusted: Taqrīb level 8–12, or unknown")
    a1.grid(axis="y", color=F.GRID, lw=0.6)
    a1.set_axisbelow(True)
    a1.set_title("Routes with a distrusted narrator")
    a1.tick_params(axis="x", labelsize=8)
    a1.legend(frameon=False, fontsize=8, loc="upper left")
    t = pd.DataFrame({"dives": g[g["kind"] == "dive"].groupby("book_id").size(), "routes": g.groupby("book_id").size()}).fillna(0)
    t = t[t["routes"] >= 300]
    t["rate"] = t["dives"] / t["routes"]
    t = t[t.index.isin(S.ODD_BOOKS) | (t["rate"].rank(ascending=False) <= 10)].sort_values("rate")
    y = np.arange(len(t))
    named = t.index.isin(S.ODD_BOOKS)
    a2.barh(y, t["rate"], color=np.where(named, ORANGE, F.BLUE[250]), height=0.62)
    labels = {b: BOOK_LABEL.get(int(b), f"book {int(b)}") for b in t.index}
    a2.set_yticks(y, [f"{labels[b]} ({int(r.run.books.at[b, 'year'])})" for b in t.index], fontsize=8)
    for yi, v in zip(y, t["rate"]):
        a2.text(v, yi, f" {v:.1%}", va="center", fontsize=7.5, color=F.INK2)
    a2.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    a2.grid(axis="x", color=F.GRID, lw=0.6)
    a2.set_axisbelow(True)
    a2.spines["left"].set_visible(False)
    a2.tick_params(axis="y", length=0)
    a2.set_title("Share of a book's routes that are dives")
    a2.set_xlabel("books with at least 300 routes: the ten highest rates, and the books Ibn Rajab names")
    a2.legend([plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=F.BLUE[250])],
              ["named by Ibn Rajab", "other books (ten highest rates)"], frameon=False, fontsize=8, loc="lower right")
    rows += [{"panel": "by book", "label": labels[b], "series": "named" if n else "other", "value": v, "n": int(k)}
             for b, n, v, k in zip(t.index, named, t["rate"], t["routes"])]
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig11_dives", pd.DataFrame(rows))


def fig12(r) -> None:
    """Taqrib level against solitude, and the tadlis tier against the share of «عن»."""
    f = S.filter_table(r.run)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 4.4), gridspec_kw={"width_ratios": [1.4, 1]})
    rows = []
    levels = [lv for lv in range(2, 13) if (f["rank_no"] == lv).sum() >= 20]
    rng = np.random.default_rng(S.SEED)
    for i, lv in enumerate(levels):
        v = f.loc[f["rank_no"] == lv, "solitude"].dropna().to_numpy()
        reps = [rng.choice(v, len(v)).mean() for _ in range(S.BOOT)]
        lo, hi = np.percentile(reps, [2.5, 97.5])
        a1.plot([i, i], [lo, hi], color=BLUE, lw=2, solid_capstyle="round")
        a1.plot(i, v.mean(), "o", ms=8, color=BLUE, markeredgecolor=F.SURFACE, markeredgewidth=1.5)
        rows.append({"panel": "level", "x": lv, "value": v.mean(), "lo": lo, "hi": hi, "n": len(v)})
    a1.set_xticks(np.arange(len(levels)), [f"{lv}\n{(f['rank_no'] == lv).sum():,}" for lv in levels])
    a1.set_xlabel("Taqrīb level (2 strongest, 12 weakest), with the number of narrators")
    a1.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    a1.grid(axis="y", color=F.GRID, lw=0.6)
    a1.set_title("Mean solitude rate: how often he is his teacher's only student")
    td = S.tadlis_table()
    for tier, z in td.groupby("tier"):
        jitter = rng.uniform(-0.12, 0.12, len(z))
        a2.plot(tier + jitter, z["muanan_share"], "o", ms=6, color=F.BLUE[300], alpha=0.75, markeredgecolor=F.SURFACE)
        a2.plot([tier - 0.22, tier + 0.22], [z["muanan_share"].median()] * 2, color=F.BLUE[700], lw=3)
        rows.append({"panel": "tadlis", "x": tier, "value": z["muanan_share"].median(), "lo": z["muanan_share"].min(),
                     "hi": z["muanan_share"].max(), "n": len(z)})
    a2.set_xticks(sorted(td["tier"].unique()), [f"{int(t)}\n{(td['tier'] == t).sum()}" for t in sorted(td["tier"].unique())])
    a2.set_xlabel("Ibn Ḥajar's tier of tadlīs (5 worst), with the number of narrators")
    a2.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    a2.grid(axis="y", color=F.GRID, lw=0.6)
    a2.set_title("Share of «ʿan» on his links (bar: median)")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    _save(fig, "fig12_ratings", pd.DataFrame(rows))


def fig13(r) -> None:
    """P4: early κ against random draws, on the three counts."""
    stats = [("κ, early ÷ draws", "κ (scored)", BLUE, "o"), ("open κ, early ÷ draws", "open κ", AQUA, "s"),
             ("same-horizon κ, early ÷ draws (added after the results)", "same generations (added later)", ORANGE, "D")]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), sharex=True, sharey=True)
    rows = []
    for ax, (u, title) in zip(axes, (("G", "Meaning groups"), ("K", "Companion reports"))):
        ax.axvspan(0.90, 1.10, color=F.GRID, alpha=0.55, lw=0)
        ax.axvline(1, color=F.MUTED, lw=1)
        y0 = 0
        ticks, labs = [], []
        for c in (261, 360):
            for th, lab in F.THRESHOLDS:
                for k, (s, name, col, mk) in enumerate(stats):
                    e = r.est("P4", s, u, th, c)
                    y = y0 + (k - 1) * 0.24
                    ax.plot([e.lo, e.hi], [y, y], color=col, lw=2, solid_capstyle="round")
                    ax.plot(e.point, y, mk, color=col, ms=6, markeredgecolor=F.SURFACE, markeredgewidth=1,
                            label=name if (c, th) == (261, "all") else None)
                    rows.append({"unit": u, "early_by": c, "threshold": th, "count": name, "ratio": e.point,
                                 "lo": e.lo, "hi": e.hi, "reports": e.n})
                ticks.append(y0)
                labs.append(f"{lab}, by {c}")
                y0 += 1
            y0 += 0.5
        ax.set_yticks(ticks, labs)
        ax.set_title(title)
        ax.set_xlabel("mean κ in the early books ÷ mean κ in random draws of the same size")
        ax.grid(axis="x", color=F.GRID, lw=0.6)
    axes[0].invert_yaxis()
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle("Do the early books hold fewer independent lines than recording order alone gives? (shaded: no material difference)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    _save(fig, "fig13_early_vs_draws", pd.DataFrame(rows))


def main(r) -> None:
    for f in (fig8, fig9, fig10, fig11, fig12, fig13):
        f(r)
