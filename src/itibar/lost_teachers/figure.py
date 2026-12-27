"""The shelves of the cities as one picture: what was taught where, and when. PNG and SVG, from `data/by_city.csv`."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from itibar import figures as F  # noqa: E402
from itibar.lost_teachers.pages import DATA, HOME  # noqa: E402

PLACES = ["Medina", "Mecca", "Kufa", "Basra", "Wasit", "Baghdad", "Damascus", "Homs", "Rest of Syria", "Syria, no city given", "Egypt",
          "Yemen", "Yamama", "The Jazira", "Khurasan and the East", "North Africa and Spain"]
QUARTERS = {100: "90–100", 125: "101–125", 150: "126–150", 175: "151–175", 200: "176–200", 225: "201–215"}
PANELS = [("all", "All sayings"), ("legal", "Only the legal chapters")]


def shelves() -> None:
    d = pd.read_csv(DATA / "by_city.csv")
    cm = LinearSegmentedColormap.from_list("blue", [F.SURFACE, *F.BLUE.values()])
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 7.6), sharey=True, gridspec_kw={"wspace": 0.05})
    top = np.sqrt(d[d["place"].isin(PLACES)]["several students"].max())
    for ax, (key, title) in zip(axes, PANELS):
        x = d[d["chapters"].eq(key)].set_index(["place", "quarter"])
        for i, p in enumerate(PLACES):
            for j, q in enumerate(QUARTERS):
                many, every = (int(x.loc[(p, q), c]) if (p, q) in x.index else 0 for c in ("several students", "sayings"))
                z = np.sqrt(many) / top
                ax.add_patch(plt.Rectangle((j + .02, i + .03), .96, .94, color=cm(z), lw=0))
                if not every:
                    ax.text(j + .5, i + .5, "–", ha="center", va="center", fontsize=8, color=F.MUTED)
                    continue
                ink = "white" if z > .5 else F.INK
                ax.text(j + .5, i + .4, f"{many:,}", ha="center", va="center", fontsize=9.5, color=ink)
                ax.text(j + .5, i + .76, f"of {every:,}", ha="center", va="center", fontsize=6.5, color=ink)
        ax.set_xlim(0, len(QUARTERS))
        ax.set_ylim(len(PLACES), 0)
        ax.set_xticks(np.arange(len(QUARTERS)) + .5, list(QUARTERS.values()))
        ax.xaxis.tick_top()
        ax.set_yticks(np.arange(len(PLACES)) + .5, PLACES, fontsize=9.5)
        ax.tick_params(length=0)
        ax.set_title(title, pad=22)
        for s in ax.spines.values():
            s.set_visible(False)
    fig.suptitle("What could have been learned where: sayings taught in each place, by the years in which their teachers died (AH)", x=.012, y=.985,
                 ha="left", fontsize=12.5, fontweight="bold")
    fig.text(.012, .938, "Large number and colour: sayings known through three or more of a teacher’s students. Small number: every saying "
             "that some chain says was taught there.", fontsize=9, color=F.INK2)
    fig.text(.012, .012, "1,335 teachers who left no book that we have. A teacher recorded in several places counts in each of them. The table does not say "
             "that anyone in the city knew the saying.\nBaghdad was founded in 145: its row has seven men who had died by then. Source: hadith-kg (CC-BY-4.0), itibar.", fontsize=7.5, color=F.MUTED)
    fig.subplots_adjust(left=.155, right=.99, top=.855, bottom=.065)
    for ext in ("png", "svg"):
        fig.savefig(HOME / f"shelves.{ext}", dpi=150)
    plt.close(fig)
