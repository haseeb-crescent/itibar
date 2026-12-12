"""Publish only the ungated census and parser diagnostics."""

import json
import shutil

import matplotlib

matplotlib.use("Agg")
import pandas as pd
from matplotlib import pyplot as plt

from itibar import paths
from itibar.climb.census import EARLY


def run():
    root = paths.OUT_DIR / "climb"
    dest = paths.REPORTS_DIR / "climb"
    dest.mkdir(exist_ok=True)
    for name in (
        "books",
        "genres",
        "centuries",
        "strata",
        "speakers",
        "codes",
        "profiles_with",
        "profiles_without",
        "ata",
    ):
        shutil.copyfile(root / f"{name}.csv", dest / f"{name}.csv")
    audit = pd.DataFrame(json.loads((root / "audit.json").read_text()))
    audit.to_csv(dest / "audit.csv", index=False)
    books = pd.read_csv(root / "books.csv").set_index("book_id").loc[list(EARLY)]
    labels = [
        "Mālik · Yaḥyā",
        "Mālik · al-Shaybānī",
        "Mālik · Abū Muṣʿab",
        "Ibn Wahb",
        "ʿAbd al-Razzāq",
        "Ibn Abī Shayba",
    ]
    fig, ax = plt.subplots(figsize=(10, 4.3), layout="constrained")
    left = pd.Series(0.0, index=books.index)
    for col, label, color in zip(
        ["p", "c", "s", "other"],
        ["Prophetic / qudsī", "Companion", "Successor", "Other code"],
        ["#18445b", "#237d74", "#e6ae54", "#b5bcc0"],
    ):
        share = books[col] / books.n
        ax.barh(labels, share, left=left, color=color, height=0.68, label=label)
        for i, (x, dx) in enumerate(zip(left, share)):
            if dx >= 0.085:
                ax.text(
                    x + dx / 2,
                    i,
                    f"{dx:.1%}",
                    ha="center",
                    va="center",
                    color="white" if col in ("p", "c") else "#162d3d",
                    fontsize=10,
                )
        left += share
    for i, r in enumerate(books.itertuples()):
        ax.text(1.02, i, f"{r.n:,}", va="center", fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.14)
    ax.set_xticks([])
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.46, 0))
    ax.set_title(
        "Attribution in six early collections", loc="left", fontweight="bold", pad=14
    )
    fig.savefig(dest / "levels.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    run()
