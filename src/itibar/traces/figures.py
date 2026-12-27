"""The two figures: names by generation, and the forecast against the count. Each as PNG and SVG with its numbers in a CSV."""

from __future__ import annotations

import pandas as pd

from itibar import paths
from itibar.figures import GRID, INK2, MUTED, SURFACE, plt

KNOWN, UNKNOWN = "#2a78d6", "#eb6834"
NAMES, SAYINGS = "fig28_names_by_generation", "fig29_forecast_and_count"


def save(fig, name: str, d: pd.DataFrame) -> None:
    plt.rcParams["svg.hashsalt"] = name      # the same file each time
    for ext in ("png", "svg"):
        fig.savefig(paths.FIGURES_DIR / f"{name}.{ext}", dpi=200, bbox_inches="tight", metadata={"Date": None} if ext == "svg" else None)
    d.to_csv(paths.FIGURES_DIR / f"{name}.csv", index=False)
    plt.close(fig)


def names(dating: list[dict]) -> pd.DataFrame:
    d = pd.DataFrame([{"kind": x["kind"], "from": x["from"], "to": x["to"], "men": x["men"], "place": x["place"],
                       **{f"names_{k}": round(x["place"] + v, 1) for k, v in x["shift"].items()},
                       **{f"muhammad_ahmad_{k}": v for k, v in x["muhammad_ahmad"].items()}} for x in dating])
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.6))
    for kind, col, off, mark in (("known", KNOWN, -1.2, "o"), ("unknown", UNKNOWN, 1.2, "s")):
        x = d[d["kind"] == kind].sort_values("from")
        for ax, c, k in ((a, "muhammad_ahmad", 100), (b, "names", 1)):
            v = x[f"{c}_value"] * k
            ax.errorbar(x["place"] + off, v, yerr=[v - x[f"{c}_low"] * k, x[f"{c}_high"] * k - v], fmt="none", ecolor=col,
                        elinewidth=1.5, capsize=0, alpha=.55)
            ax.plot(x["place"] + off, v, marker=mark, ms=8, lw=2 if ax is a else 0, color=col, markeredgecolor=SURFACE,
                    markeredgewidth=1.5, label=f"{kind} men")
    a.set_title("Called Muḥammad or Aḥmad")
    a.set_ylabel("percent of the men")
    a.set_ylim(0, 20)
    b.set_title("The year the names point to")
    b.set_ylabel("year (AH) at which the names fit best")
    b.plot([65, 220], [65, 220], color=MUTED, lw=1.2, zorder=0)
    b.annotate("names fit the place", (110, 110), xytext=(6, -12), textcoords="offset points", color=INK2, fontsize=8, rotation=0)
    for y in (150, 200):
        b.plot([65, y - 20], [y, y], color=MUTED, lw=1.2, ls=(0, (4, 3)), zorder=0)
        b.text(66, y + 3, f"if all were made up about {y}", color=INK2, fontsize=8)
    b.set_ylim(55, 235)
    for ax in (a, b):
        ax.set_xlabel("year (AH) his place in the chain calls for")
        ax.set_xlim(62, 224)
        ax.set_axisbelow(True)
    a.grid(True, axis="y", color=GRID, lw=.6)
    a.set_yticks(range(0, 21, 5))
    a.legend(frameon=False, loc="upper left", fontsize=8.5)
    fig.tight_layout(w_pad=3)
    save(fig, NAMES, d)
    return d


def sayings(bands: dict[str, list[dict]]) -> pd.DataFrame:
    title = {"trusted": "Every man trusted", "weak": "Weakest man weak or unknown", "rejected": "A rejected man in the chain"}
    d = pd.DataFrame([{"chains": b, **{k: x[k] for k in ("after", "past", "next", "forecast", "count")},
                       "shuffles_low": round(x["forecast"] + x["shuffled_low"], 4),
                       "shuffles_high": round(x["forecast"] + x["shuffled_high"], 4), "below": x["below"]}
                      for b in title for x in bands[b]])
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2), sharey=True)
    for ax, (b, t) in zip(axes, title.items()):
        x = d[d["chains"] == b].reset_index(drop=True)
        ax.vlines(x.index, 100 * x["shuffles_low"], 100 * x["shuffles_high"], color="#d3d1ca", lw=9, zorder=1,
                  label="range of the shuffles")
        ax.plot(x.index, 100 * x["forecast"], ls="none", marker="_", ms=16, mew=2.4, color=UNKNOWN, zorder=2, label="forecast")
        ax.plot(x.index, 100 * x["count"], ls="none", marker="o", ms=8, color=KNOWN, markeredgecolor=SURFACE, mew=1.5, zorder=3,
                label="count")
        ax.set_xticks(x.index, x["after"].astype(int))
        ax.set_xlim(-.6, len(x) - .4)
        ax.set_title(t)
        ax.set_xlabel("books of the 60 years after (AH)")
        ax.grid(True, axis="y", color=GRID, lw=.6)
        ax.set_axisbelow(True)
    axes[0].set_ylim(0, 100)
    axes[0].set_ylabel("percent of their sayings already known")
    axes[0].legend(frameon=False, loc="lower right", fontsize=8.5, handlelength=1.2)
    fig.tight_layout(w_pad=2)
    save(fig, SAYINGS, d)
    return d
