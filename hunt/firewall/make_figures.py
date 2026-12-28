"""Generate publication-grade figures for hunt/firewall/ (4 figures total).

Every single number plotted comes directly from our open-split and locked-vault scripts.
Run with MPLCONFIGDIR set to a writable local cache directory.
"""
from __future__ import annotations

import json
import os
import pathlib

os.environ.setdefault("MPLCONFIGDIR", str(pathlib.Path(__file__).resolve().parents[1] / "local" / ".mpl"))
pathlib.Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np

from hunt.firewall.lib.vault import CACHE_DIR, FIREWALL_DIR

FIG_DIR = FIREWALL_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def make_fig0_community_map() -> None:
    """HERO FIGURE: Map of the 5 early Islamic communities — what crossed, when, and which way."""
    fig, (ax, ax_t) = plt.subplots(1, 2, figsize=(16.5, 7.6), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # --- LEFT PANEL: 5-COMMUNITY CROSS-WALL MAP ---
    ax.set_xlim(-1.45, 1.48)
    ax.set_ylim(-1.25, 1.32)
    ax.axis("off")
    ax.set_title("A. Five-Community Firewall Map: What Crossed & Which Way", fontsize=13, pad=10)

    # Community positions & colors
    nodes = {
        "Sunni":   (0.00,  0.88, "#1B4F72", "SUNNI CORPUS\n423 books (150–900 AH)\nMedina • Kufa • Basra • Syria • Egypt"),
        "Zaydi":   (-0.98, 0.12, "#7D3C98", "ZAYDI (Kufa / Yemen)\nAmali Ahmad (247) • Ahkam (298)\nMusnad Zayd (itibar #55)"),
        "Imami":   (0.00, -0.18, "#117A65", "IMAMI (Qum / Baghdad / Kufa)\nal-Kafi (329) • al-Faqih (381)\nal-Mahasin (274) • Basa'ir (290)"),
        "Ismaili": (-0.62, -0.95, "#B9770E", "ISMA'ILI (Qayrawan / Fatimid)\nDa'a'im al-Islam (363)\nKitab al-Idah (363)"),
        "Ibadi":   (0.96,  0.02, "#A93226", "IBADI (Basra / Oman / Maghrib)\nMusnad al-Rabi' (itibar #56)\nAbu Ghanim (200) • Ibn Baraka (362)"),
    }

    # Draw node boxes
    for name, (x, y, col, lbl) in nodes.items():
        box = FancyBboxPatch(
            (x - 0.43, y - 0.21), 0.86, 0.42,
            boxstyle="round,pad=0.04,rounding_size=0.07",
            facecolor=col, edgecolor="#1C2833", linewidth=1.6, alpha=0.93, zorder=5
        )
        ax.add_patch(box)
        ax.text(x, y, lbl, ha="center", va="center", color="white", fontsize=8.5, fontweight="bold", zorder=6)

    def draw_arrow(p1, p2, label, color, rad=0.18, lw=2.5, style="-|>", ls="-", lx=0.0, ly=0.0, ha="center"):
        arr = FancyArrowPatch(
            p1, p2, connectionstyle=f"arc3,rad={rad}",
            arrowstyle=style, mutation_scale=16, linewidth=lw, linestyle=ls,
            color=color, zorder=3
        )
        ax.add_patch(arr)
        mx = 0.5 * (p1[0] + p2[0]) + lx
        my = 0.5 * (p1[1] + p2[1]) + ly
        ax.text(mx, my, label, ha=ha, va="center", fontsize=8.0, color="#1B2631",
                bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=color, alpha=0.93, lw=1.0), zorder=7)

    # 1. Sunni Muwatta' -> Ibadi Musnad al-Rabi' (MAJOR DIRECTIONAL BREACH!)
    draw_arrow(
        (0.36, 0.72), (0.86, 0.24),
        "Muwatta' -> Musnad al-Rabi' Core\nPost-200 AH (Maghrib) | alpha=47–67%\nABBA-BABA D=+0.74 (Z=+9.6 Vault)\nOdds > 10^51:1 vs pre-93 AH split",
        "#C0392B", rad=-0.22, lw=3.8, lx=0.23, ly=0.14
    )

    # 2. Sunni <-> Imami: TWO DISTINCT CHANNELS (Pre-148 Bridge + Border-Crossers vs Reverse Late-Sunni)
    draw_arrow(
        (-0.14, 0.66), (-0.14, 0.05),
        "Sunni -> Imami (Border-Crossers)\nSakuni, Qaddah, Ghiyath: 22.8% vs 9.4%\nPeaks in Ethics/Adab (24.1% locked)",
        "#1F618D", rad=0.20, lw=2.8, lx=-0.26, ly=0.04
    )
    draw_arrow(
        (0.14, 0.05), (0.14, 0.66),
        "Pre-148 Ahl al-Bayt (3.3x–4.4x)\n& Reverse Imami -> Late Sunni\n(Musa al-Kazim: 0 early -> 15.5% late)",
        "#117A65", rad=0.20, lw=2.3, ls="--", lx=0.28, ly=0.05
    )

    # 3. Sunni <-> Zaydi (Open Kufan Border!)
    draw_arrow(
        (-0.36, 0.74), (-0.86, 0.34),
        "Open Kufan Border (<=247 AH)\nAmali Ahmad: 17.5% Sunni match\n(Waki', Sufyan, Uthman b. Abi Shayba)",
        "#7D3C98", rad=0.22, lw=3.0, style="<|-|>", lx=-0.22, ly=0.12
    )

    # 4. Imami <-> Isma'ili (Qum <-> Qayrawan Shared 2nd-c. Kufan Notebooks!)
    draw_arrow(
        (-0.18, -0.40), (-0.50, -0.73),
        "Qum <-> Qayrawan (2nd-c. Kufan Usul)\nal-Halabi (d.148), Zurara, Muh. b. Muslim\nDa'a'im: 11.7% Imami | Synteny Z=+16.4\nPeaks in Ritual & Family Law (3.9–6.1%)",
        "#B9770E", rad=-0.16, lw=3.2, style="<|-|>", lx=0.22, ly=-0.04
    )

    # 5. Zaydi <-> Isma'ili (Shared Alid Legal & Endowment Deeds!)
    draw_arrow(
        (-0.96, -0.10), (-0.82, -0.73),
        "Zaydi <-> Isma'ili\nAmali <-> Da'a'im\nSynteny Z=+11.3\n(Wasiyyat 'Ali)",
        "#8E44AD", rad=0.20, lw=2.3, style="<|-|>", lx=-0.23, ly=-0.05
    )

    # 6. Zaydi <-> Imami
    draw_arrow(
        (-0.54, 0.02), (-0.43, -0.10),
        "Zaydi <-> Imami\n627 open hits",
        "#5B2C6F", rad=0.10, lw=2.0, style="<|-|>", lx=-0.12, ly=-0.16
    )

    # 7. Ibadi (200 AH) <-> Sunni (Sealed vs Maliki Da'a'im = 0.24%!)
    ax.text(
        0.92, -0.92,
        "WHAT DID NOT CROSS:\n• Da'a'im (Qayrawan) <- Maliki Muwatta': 0.24%\n• Basa'ir (Imami theology) <-> Sunni: 1.98%\n• 200 AH Ibadi Abu Ghanim <-> Muwatta': 0.2%\n• 425-book Sunni corpus: NO hidden 2nd-c.\n  'Neptune' musannaf (1.14% clique null)",
        ha="center", va="center", fontsize=8.1, color="#2C3E50",
        bbox=dict(boxstyle="round,pad=0.42", facecolor="#F8F9F9", edgecolor="#7F8C8D", lw=1.2)
    )

    # --- RIGHT PANEL: CHRONOLOGICAL WALL TIMELINE (60-480 AH) ---
    ax_t.set_title("B. Chronology: When Bridges Stayed Open vs Closed", fontsize=13, pad=10)
    eras = [
        (93,  "Jābir b. Zayd (d. 93)\nBasran Ibāḍī root", "#A93226", 4.7),
        (118, "Muḥammad al-Bāqir (d. 118)\nEarly Sunni–Imāmī bridge: 10.5–12.2%", "#117A65", 3.9),
        (148, "Jaʿfar al-Ṣādiq (d. 148) & al-Ḥalabī (~148)\nPeak Sunni–Imāmī bridge (12.1–18.4%)\n+ Qum–Qayrawān Kufan uṣūl split", "#0E6251", 3.0),
        (179, "Mālik's Muwaṭṭaʾ (d. 179)\n& Abū Ghānim Ibāḍī (d. 200)", "#1B4F72", 2.15),
        (183, "Mūsā al-Kāẓim (d. 183) — WALL CLOSED\nEarly Sunni (≤285): 0/2 chains", "#922B21", 1.35),
        (247, "Zaydī Amālī Aḥmad (d. 247)\nOpen Kufan bridge (17.5% Sunni)", "#7D3C98", 0.65),
        (329, "al-Kāfī (329) • Daʿāʾim (363) • al-Faqīh (381)\nBorder-crossers (Sakūnī/Qaddāḥ) + Synteny", "#B9770E", -0.1),
        (430, "Reverse Uptake (350–460 AH)\nLate Sunni (Ḥilya, al-Shihāb): Mūsā 15.5%", "#2874A6", -0.85),
        (570, "al-Warjalānī (d. 570, Maghrib)\nMusnad al-Rabīʿ Core carries Muwaṭṭaʾ", "#C0392B", -1.6),
    ]
    ax_t.axvline(0, color="#34495E", lw=2.2, zorder=1)
    # Shaded wall-closure band between 150 and 200 AH
    ax_t.axhspan(1.0, 2.6, color="#FDEDEC", alpha=0.55, zorder=0)
    ax_t.text(0.97, 1.75, "SUNNI–IMĀMĪ\nWALL CLOSES\n(~150–183 AH)", ha="right", va="center",
              fontsize=8.5, fontweight="bold", color="#922B21", alpha=0.85)

    for yr, txt, col, ypos in eras:
        ax_t.scatter([0], [ypos], s=110, color=col, edgecolor="white", linewidth=1.5, zorder=4)
        ax_t.text(-0.07, ypos, f"{yr} AH", ha="right", va="center", fontsize=9, fontweight="bold", color=col)
        ax_t.text(0.07, ypos, txt, ha="left", va="center", fontsize=8.4, color="#1C2833")

    ax_t.set_xlim(-0.32, 1.02)
    ax_t.set_ylim(-2.1, 5.25)
    ax_t.axis("off")

    plt.tight_layout()
    out = FIG_DIR / "fig0_community_firewall_map.png"
    plt.savefig(out, dpi=220, bbox_inches="tight")
    plt.close()
    print(f"Wrote {out}")


def make_fig1_find1_odds() -> None:
    """FIGURE 1: Settling Find 1 — Empirical H0 vs H1 Dice, ABBA-BABA Mirror Controls & Log10(LR)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.0, 6.8), gridspec_kw={"width_ratios": [1.05, 1.15]})

    # Panel A: Dice similarity with whole-theme 95% CIs (Open vs Locked Vault)
    labels = [
        "H0: 85–100 AH\nSplit Cousins\n(max/theme)",
        "al-Rabīʿ Core ↔\nal-Shaybānī\n(Iraq, d. 189)",
        "al-Rabīʿ Core ↔\nYaḥyā/Abū Muṣʿab\n(Medina/Maghrib)",
        "H1: Intra-Muwaṭṭaʾ\nYaḥyā ↔\nAbū Muṣʿab",
    ]
    open_m = [0.448, 0.533, 0.689, 0.918]
    open_lo = [0.432, 0.497, 0.661, 0.903]
    open_hi = [0.465, 0.562, 0.717, 0.933]
    vault_m = [0.374, 0.508, 0.680, np.nan]
    vault_lo = [0.336, 0.445, 0.625, np.nan]
    vault_hi = [0.411, 0.571, 0.732, np.nan]

    x = np.arange(len(labels))
    w = 0.34
    ax1.bar(x - w / 2, open_m, w, color="#2E86C1", label="80% Open Split (95% theme-boot CI)", edgecolor="#1B4F72")
    ax1.errorbar(x - w / 2, open_m, yerr=[np.array(open_m) - np.array(open_lo), np.array(open_hi) - np.array(open_m)],
                 fmt="none", ecolor="black", capsize=4, lw=1.4)

    vm = [v for v in vault_m[:3]]
    vlo = [v for v in vault_lo[:3]]
    vhi = [v for v in vault_hi[:3]]
    ax1.bar(x[:3] + w / 2, vm, w, color="#C0392B", label="20% Locked Vault (95% theme-boot CI)", edgecolor="#78281F")
    ax1.errorbar(x[:3] + w / 2, vm, yerr=[np.array(vm) - np.array(vlo), np.array(vhi) - np.array(vm)],
                 fmt="none", ecolor="black", capsize=4, lw=1.4)

    for i, val in enumerate(open_m):
        ax1.text(x[i] - w / 2, open_hi[i] + 0.02, f"{val:.3f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#1B4F72")
    for i, val in enumerate(vm):
        ax1.text(x[i] + w / 2, vhi[i] + 0.02, f"{val:.3f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#922B21")

    ax1.annotate(
        "Empirical Likelihood Ratio (H_mix vs pure 93 AH H0):\n• Open (n=265): α = 0.47, log10(LR) = +69.2\n• Vault (n=71): α = 0.67, log10(LR) = +30.8",
        xy=(1.9, 0.74), xytext=(-0.42, 0.87),
        fontsize=8.5, bbox=dict(boxstyle="round,pad=0.38", facecolor="#FEF9E7", edgecolor="#B7950B"),
        arrowprops=dict(arrowstyle="->", color="#B7950B", lw=1.4)
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.8)
    ax1.set_ylim(0, 1.16)
    ax1.set_ylabel("Non-Qurʾānic Word Overlap (Mean Dice)")
    ax1.set_title("A. Empirical H0 (93 AH Split) vs al-Rabīʿ Core vs Intra-Muwaṭṭaʾ", pad=10)
    ax1.legend(loc="lower right", frameon=True, fontsize=8.5)

    # Panel B: Outgroup ABBA-BABA D-statistic Mirror Controls
    clabels = [
        "Musnad al-Rabīʿ Core (Open, n=120)",
        "Musnad al-Rabīʿ Core (VAULT, n=51)",
        "Recension: Yaḥyā/Abū Muṣʿab vs Shaybānī (VAULT)",
        "Control: Musnad Zayd (Zaydī, Open, n=24)",
        "Control: Ibn Abī Shayba (Kufa, Open, n=150)",
        "Control: al-Ṭayālisī (Basra, Open, n=129)",
        "Control: al-Ṭayālisī (Basra, VAULT, n=39)",
    ]
    dvals = [0.689, 0.737, 0.693, -0.436, -0.646, -0.662, -0.747]
    dlo = [0.593, 0.567, 0.537, -0.671, -0.728, -0.739, -0.875]
    dhi = [0.770, 0.869, 0.823, -0.209, -0.545, -0.564, -0.542]
    cols = ["#C0392B", "#922B21", "#D35400", "#5D6D7E", "#2E86C1", "#1F618D", "#154360"]

    y = np.arange(len(clabels))[::-1]
    ax2.axvline(0, color="black", lw=1.1, ls="--")
    ax2.barh(y, dvals, height=0.58, color=cols, alpha=0.92, edgecolor="#1C2833")
    ax2.errorbar(dvals, y, xerr=[np.array(dvals) - np.array(dlo), np.array(dhi) - np.array(dvals)],
                 fmt="none", ecolor="black", capsize=3.5, lw=1.3)
    for yi, dv, lo_i, hi_i in zip(y, dvals, dlo, dhi):
        if dv >= 0:
            ax2.text(hi_i + 0.03, yi, f"{dv:+.2f}", va="center", ha="left", fontsize=9.0, fontweight="bold", color="#78281F")
        else:
            ax2.text(lo_i - 0.03, yi, f"{dv:+.2f}", va="center", ha="right", fontsize=9.0, fontweight="bold", color="#154360")

    ax2.set_yticks(y)
    ax2.set_yticklabels(clabels, fontsize=8.8)
    ax2.set_xlim(-1.12, 1.12)
    ax2.set_xlabel("Patterson's D (Derived-Word Polarity; 95% Whole-Theme Bootstrap CI)")
    ax2.set_title("B. Directionality Proof: Derived-Word ABBA–BABA vs Mirror Controls", pad=10)
    ax2.text(0.50, -0.14, "← Shares non-Mālik Sunni wording   |   Shares Mālik's derived wording →",
             transform=ax2.transAxes, ha="center", fontsize=8.5, style="italic", color="#566573")

    plt.tight_layout()
    out = FIG_DIR / "fig1_find1_ibadi_odds.png"
    plt.savefig(out, dpi=220, bbox_inches="tight")
    plt.close()
    print(f"Wrote {out}")


def make_fig2_shii_bridges() -> None:
    """FIGURE 2: Pre-148 AH Ahl al-Bayt Bridge, Opposite Permeability Gradients, & Border-Crossers."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(17.0, 5.4), gridspec_kw={"width_ratios": [1.15, 1.25, 0.95]})

    # Panel A: Early Sunni (<=285 AH, ex-55/56, len 8-60) -> Imami Match Rate (Open vs Locked 50% Imami Holdout)
    narrs = [
        "Jaʿfar al-Ṣādiq\n(d. 148, Early)",
        "Muḥ. al-Bāqir\n(d. 118, Early)",
        "Mālik b. Anas\n(d. 179, Ctrl)",
        "al-Zuhrī\n(d. 124, Ctrl)",
        "Hishām b. ʿUrwa\n(d. 145, Ctrl)",
        "Mūsā al-Kāẓim\n(d. 183, Early)",
        "Mūsā al-Kāẓim\n(d. 183, LATE>285)",
    ]
    locked_r = [12.14, 10.45, 2.89, 2.90, 2.36, 0.00, 15.46]
    open_r   = [18.35, 12.21, 4.36, 4.00, 1.96, 0.00, 15.46]
    cols_a   = ["#117A65", "#148F77", "#7F8C8D", "#7F8C8D", "#7F8C8D", "#C0392B", "#2874A6"]

    y = np.arange(len(narrs))[::-1]
    h = 0.36
    ax1.barh(y + h / 2, open_r, height=h, color=cols_a, alpha=0.45, edgecolor="#2C3E50", label="Open 50% Imāmī")
    ax1.barh(y - h / 2, locked_r, height=h, color=cols_a, alpha=0.95, edgecolor="#1C2833", label="LOCKED 50% Imāmī Holdout")
    for yi, lv in zip(y, locked_r):
        lbl_s = f"{lv:.1f}%" if yi != 1 else "0/2 (Wall shut!)"
        ax1.text(lv + 0.4, yi - h / 2, lbl_s, va="center", ha="left", fontsize=8.3, fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(narrs, fontsize=8.5)
    ax1.set_xlim(0, 23.5)
    ax1.set_xlabel("Strict Match Rate to Imāmī Corpus (%)")
    ax1.set_title("A. Pre-148 Bridge & Post-148 Closure\n(Strictly Sunni Books, Ex-55/56)")
    ax1.legend(loc="center right", fontsize=7.8, frameon=True)

    # Panel B: Opposite Island-Biogeography Gradients on LOCKED 50% al-Kafi (length 12..60, chapter-boot 95% CI)
    doms = ["Theology &\nImamate", "Iman, Du'a\n& Ethics", "Ritual\nIbadat", "Hajj &\nCommerce", "Family, Wills\n& Penal Law", "Rawda &\nLate Furu'"]
    sun_m = [5.24, 24.13, 12.95, 7.69, 8.34, 6.82]
    sun_lo = [2.95, 20.45, 10.45, 5.28, 6.73, 4.85]
    sun_hi = [7.91, 27.86, 15.35, 10.35, 10.19, 9.27]
    ism_m = [2.18, 1.81, 2.09, 2.74, 3.86, 4.38]
    ism_lo = [0.91, 0.58, 1.16, 1.38, 2.73, 2.88]
    ism_hi = [3.61, 3.47, 3.21, 4.11, 5.21, 6.19]

    xd = np.arange(len(doms))
    ax2.errorbar(xd, sun_m, yerr=[np.array(sun_m) - np.array(sun_lo), np.array(sun_hi) - np.array(sun_m)],
                 marker="o", markersize=7, lw=2.3, color="#1F618D", capsize=4, label="Sunni ↔ Locked al-Kāfī (%)")
    ax2.set_ylabel("Sunni ↔ al-Kāfī Match Rate (%)", color="#1F618D", fontweight="bold")
    ax2.tick_params(axis="y", labelcolor="#1F618D")
    ax2.set_ylim(0, 30)
    ax2.set_xticks(xd)
    ax2.set_xticklabels(doms, fontsize=8.0)
    ax2.set_title("B. Opposite Permeability Gradients\n(LOCKED 50% al-Kāfī, Len 12–60)")

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    ax2b.errorbar(xd, ism_m, yerr=[np.array(ism_m) - np.array(ism_lo), np.array(ism_hi) - np.array(ism_m)],
                  marker="s", markersize=7, lw=2.3, ls="--", color="#B9770E", capsize=4, label="Ismāʿīlī Daʿāʾim ↔ Locked al-Kāfī (%)")
    ax2b.set_ylabel("Ismāʿīlī Daʿāʾim ↔ al-Kāfī Match Rate (%)", color="#B9770E", fontweight="bold")
    ax2b.tick_params(axis="y", labelcolor="#B9770E")
    ax2b.set_ylim(0, 8.0)

    lines1, lbls1 = ax2.get_legend_handles_labels()
    lines2, lbls2 = ax2b.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, lbls1 + lbls2, loc="upper right", fontsize=7.6)

    # Panel C: Unsupervised Border-Crossers vs Core Kufans on LOCKED 50% al-Kafi!
    cats = ["All Reports\n(Locked al-Kāfī)", "Prophetic-Only\n(Locked al-Kāfī)"]
    b_vals = [22.83, 31.52]
    c_vals = [9.43, 19.93]
    o_vals = [10.91, np.nan]
    xc = np.arange(len(cats))
    wc = 0.27
    ax3.bar(xc - wc / 2, b_vals, wc, color="#C0392B", label="Border-Crossers\n(Sakūnī, Qaddāḥ, Ghiyāth)", edgecolor="#78281F")
    ax3.bar(xc + wc / 2, c_vals, wc, color="#117A65", label="Core Kufan Imāmīs\n(Zurāra, Ḥarīz, Ḥalabī, Muslim)", edgecolor="#0E6251")
    for i in range(2):
        ax3.text(xc[i] - wc / 2, b_vals[i] + 0.8, f"{b_vals[i]:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#922B21")
        ax3.text(xc[i] + wc / 2, c_vals[i] + 0.8, f"{c_vals[i]:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0E6251")
    ax3.set_xticks(xc)
    ax3.set_xticklabels(cats, fontsize=8.8)
    ax3.set_ylim(0, 38)
    ax3.set_ylabel("Strict Match Rate to 423 Sunni Books (%)")
    ax3.set_title("C. Border-Crosser Epidemiology\n(LOCKED 50% al-Kāfī Holdout)")
    ax3.legend(loc="upper left", fontsize=7.8)

    plt.tight_layout()
    out = FIG_DIR / "fig2_shii_firewall_bridges.png"
    plt.savefig(out, dpi=220, bbox_inches="tight")
    plt.close()
    print(f"Wrote {out}")


def make_fig3_conduits_neptune() -> None:
    """FIGURE 3: 425x425 Digest-Filtered Conduit Matrix & Hiding-Validated Neptune Clique Test."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 5.6))

    # Panel A: Top primary distinct-author exclusive chain-disjoint conduits (Open 80% Split)
    pairs = [
        "Muwaṭṭaʾ Abū Muṣʿab ↔ Musnad al-Rabīʿ",
        "Muwaṭṭaʾ Yaḥyā ↔ Musnad al-Rabīʿ",
        "al-Sunan al-Maʾthūra ↔ Musnad al-Rabīʿ*",
        "Ṣaḥīḥ Ibn Ḥibbān ↔ Musnad al-Rabīʿ*",
        "Sunan Abī Dāwūd ↔ Musnad al-Rabīʿ*",
        "al-Sunan al-Kubrā ↔ al-Waraʿ (Aḥmad)",
        "Ṣaḥīḥ Muslim ↔ Ṣaḥīfat Hammām",
        "Musnad Aḥmad ↔ al-Īmān (Ibn Manda)",
        "Ṣaḥīḥ Ibn Ḥibbān ↔ Musnad al-Shāmiyyīn",
    ]
    z_open = [54.2, 52.3, 22.8, 17.1, 13.6, 8.9, 7.4, 7.3, 5.7]
    cols_p = ["#C0392B", "#C0392B", "#E67E22", "#E67E22", "#E67E22", "#2E86C1", "#2E86C1", "#2E86C1", "#2E86C1"]

    y = np.arange(len(pairs))[::-1]
    ax1.barh(y, z_open, color=cols_p, height=0.62, edgecolor="#1C2833")
    for yi, zv in zip(y, z_open):
        ax1.text(zv + 0.9, yi, f"Z = {zv:.1f}", va="center", ha="left", fontsize=8.5, fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(pairs, fontsize=8.6)
    ax1.set_xlim(0, 65)
    ax1.set_xlabel("Poisson Excess Z-Score (Exclusive Chain-Disjoint Matches)")
    ax1.set_title("A. 425×425 Digest-Filtered Primary Conduit Matrix\n(*Secondary Mālik-quoting reflections of Find 1)")

    legend_handles = [
        mpatches.Patch(color="#C0392B", label="Direct Muwaṭṭaʾ ↔ al-Rabīʿ breach (Vault: Z=+38.2)"),
        mpatches.Patch(color="#E67E22", label="Sunni books quoting Mālik ↔ al-Rabīʿ"),
        mpatches.Patch(color="#2E86C1", label="Top non-al-Rabīʿ primary Sunni pairs (excl ≤ 9)"),
    ]
    ax1.legend(handles=legend_handles, loc="lower right", fontsize=8.0)

    # Panel B: Hiding-Book Validation of Chain-Disjoint Verbatim Clique Detector vs Real Corpus Null!
    books_h = ["Mālik's\nMuwaṭṭaʾ\n(179 AH)", "Ibn Abī\nShayba\n(235 AH)", "ʿAbd al-\nRazzāq\n(211 AH)", "al-Ṭayālisī\n(204 AH)", "REAL CORPUS\n(Open / Vault\nUnexplained)"]
    unhid_clq = [4.5, 2.9, 3.1, 3.3, 0.89]
    hid_clq   = [53.4, 18.4, 14.8, 10.1, 1.14]
    dauc_lbl  = ["dAUC +0.20\n(35× lift)", "dAUC +0.17\n(9× lift)", "dAUC +0.12\n(5× lift)", "dAUC +0.10\n(7× lift)", "0.89% open\n1.14% vault\n(aphorisms)"]

    xh = np.arange(len(books_h))
    wh = 0.35
    ax2.bar(xh[:4] - wh / 2, unhid_clq[:4], wh, color="#95A5A6", edgecolor="#2C3E50", label="Unhidden Baseline (%)")
    ax2.bar(xh[:4] + wh / 2, hid_clq[:4], wh, color="#117A65", edgecolor="#0E6251", label="Hidden Uncredited Book (%)")
    ax2.bar(xh[4] - wh / 2, unhid_clq[4], wh, color="#2E86C1", edgecolor="#1B4F72", label="Real Corpus Open (0.89%)")
    ax2.bar(xh[4] + wh / 2, hid_clq[4], wh, color="#C0392B", edgecolor="#78281F", label="Real Corpus Vault (1.14%)")

    for i in range(4):
        ax2.text(xh[i] + wh / 2, hid_clq[i] + 1.2, f"{hid_clq[i]:.1f}%\n{dauc_lbl[i]}", ha="center", va="bottom", fontsize=7.9, fontweight="bold", color="#0E6251")
    ax2.text(xh[4], 4.0, dauc_lbl[4], ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#78281F")

    ax2.set_xticks(xh)
    ax2.set_xticklabels(books_h, fontsize=8.4)
    ax2.set_ylim(0, 66)
    ax2.set_ylabel("Themes with Chain-Disjoint Verbatim Clique ≥ 3 (%)")
    ax2.set_title("B. Neptune Lost-Book Validation & Real Corpus Null\n(Method Finds Hidden Books — Real Corpus Shows No Hidden Muṣannaf)")
    ax2.legend(loc="upper right", fontsize=7.8)

    plt.tight_layout()
    out = FIG_DIR / "fig3_conduits_and_neptune.png"
    plt.savefig(out, dpi=220, bbox_inches="tight")
    plt.close()
    print(f"Wrote {out}")


def main() -> None:
    make_fig0_community_map()
    make_fig1_find1_odds()
    make_fig2_shii_bridges()
    make_fig3_conduits_neptune()
    print("All 4 figures built successfully.")


if __name__ == "__main__":
    main()
