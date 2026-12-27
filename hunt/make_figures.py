"""Generate clean, publication-grade 10-second figures for all finds in hunt/figures/.

Reads ONLY precomputed outputs in hunt/local/ (no additional vault exploration!).
"""
from __future__ import annotations

import json
import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from hunt.lib.vault import HUNT_ROOT, LOCAL_DIR

FIG_DIR = HUNT_ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "figure.dpi": 180,
})


def make_fig1_ibadi_firewall() -> None:
    scan = pd.read_parquet(LOCAL_DIR / "probe_n_425book_muwatta_scan.parquet")
    chromo = pd.read_parquet(LOCAL_DIR / "probe_j_rabi_chromo.parquet")
    with open(LOCAL_DIR / "vault_results.json") as f:
        vr = json.load(f)["claim1_ibadi_firewall"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))

    # Panel A: All 168 Non-Malik books scatter
    others = scan[scan["book_id"] != 56]
    rabi = scan[scan["book_id"] == 56].iloc[0]
    ax1.scatter(others["mean_dice_muwatta"], others["p80"], s=np.clip(others["n"] * 0.25, 18, 120),
                color="#64748b", alpha=0.55, edgecolors="white", linewidth=0.5, label="167 other non-Mālik books (open)")

    # Highlight notable reference books
    highlights = {
        29: ("al-Ṭayālisī\n(Basra, 204)", (-12, 16)),
        1: ("al-Bukhārī\n(non-Mālik)", (-18, -28)),
        2: ("Muslim\n(non-Mālik)", (8, -24)),
        203: ("al-Mudawwana\n(Mālikī law)", (8, 8)),
        86: ("Ismāʿīl b. Jaʿfar\n(Medina, 180)", (8, -14)),
    }
    for bid, (lbl, offset) in highlights.items():
        row = scan[scan["book_id"] == bid]
        if len(row) == 1:
            r = row.iloc[0]
            ax1.scatter([r["mean_dice_muwatta"]], [r["p80"]], s=70, color="#1d4ed8", zorder=4, edgecolors="white")
            ax1.annotate(lbl, (r["mean_dice_muwatta"], r["p80"]), xytext=offset, textcoords="offset points",
                         fontsize=8, color="#1e3a8a", arrowprops=dict(arrowstyle="-", color="#94a3b8", lw=0.8))

    # Highlight Musnad al-Rabi' (Open + Vault!)
    ax1.scatter([rabi["mean_dice_muwatta"]], [rabi["p80"]], s=180, color="#dc2626", zorder=6,
                edgecolors="black", linewidth=1.2, label="Musnad al-Rabīʿ (Ibāḍī, open: n=356)")
    ax1.scatter([vr["rabi_mean_dice"]], [vr["rabi_p80"]], s=160, marker="D", color="#f97316", zorder=6,
                edgecolors="black", linewidth=1.1, label=f"Musnad al-Rabīʿ (LOCKED VAULT: n={vr['rabi_n']})")
    ax1.annotate("Musnad al-Rabīʿ (Ibāḍī)\n#1 of 168 open / #1 of 147 Vault\n(ZERO Mālik on any chain!)",
                 (rabi["mean_dice_muwatta"], rabi["p80"]), xytext=(-145, -42), textcoords="offset points",
                 fontsize=8.5, fontweight="bold", color="#991b1b",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#dc2626", lw=0.9),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.2))

    # Add Zaydi control point from Probe I / Vault
    ax1.scatter([0.230], [0.0], s=100, marker="s", color="#059669", zorder=5, edgecolors="black",
                label="Musnad Zayd (Zaydī control: 0% ≥0.80)")
    ax1.annotate("Musnad Zayd\n(Zaydī control)", (0.230, 0.0), xytext=(-26, 48), textcoords="offset points",
                 fontsize=8, color="#065f46", arrowprops=dict(arrowstyle="->", color="#059669", lw=1.0))

    ax1.set_xlabel("Mean word similarity (Dice) to Mālik's Muwaṭṭaʾ\n(strictly non-Mālik chains only)", fontsize=10)
    ax1.set_ylabel("Share of texts ≥ 80% alike to Muwaṭṭaʾ (%)", fontsize=10)
    ax1.set_title("A. All 168 Non-Mālik Books: One Massive Outlier", fontsize=11.5, fontweight="bold")
    ax1.set_xlim(0.16, 0.68)
    ax1.set_ylim(-2.5, 39)
    ax1.legend(loc="upper left", fontsize=7.6, frameon=True, framealpha=0.92)

    # Panel B: Chromosome Painting across no_inbook of Musnad al-Rabi'
    bins = [(1, 150), (151, 300), (301, 450), (451, 600), (601, 750), (751, 900)]
    xs, y_muw, y_tay, y_ov = [], [], [], []
    labels = []
    for lo, hi in bins:
        s = chromo[(chromo["no"] >= lo) & (chromo["no"] <= hi)]
        xs.append(0.5 * (lo + hi))
        y_muw.append(s["s8"].mean())
        y_tay.append(s["s29"].mean())
        y_ov.append(s["s8"].notna().mean())
        labels.append(f"{lo}–{hi}")

    ax2.axvspan(0, 750, color="#fef2f2", alpha=0.55, label="Core Parts I–II (no ≤ 750)")
    ax2.axvspan(750, 920, color="#f0fdf4", alpha=0.75, label="Appendix Part III (no > 750)")
    ax2.axvline(750, color="#991b1b", linestyle="--", lw=1.4)
    ax2.plot(xs, y_muw, "o-", color="#dc2626", lw=2.5, markersize=8, label="Mean Dice vs Mālik's Muwaṭṭaʾ (Medina)")
    ax2.plot(xs, y_ov, "s--", color="#f97316", lw=1.8, markersize=6, label="Share of themes present in Muwaṭṭaʾ")
    ax2.plot(xs, y_tay, "^-", color="#2563eb", lw=2.0, markersize=7, label="Mean Dice vs al-Ṭayālisī (Basran contemp.)")

    ax2.text(370, 0.815, "Core Parts I–II: 69–76% Muwaṭṭaʾ overlap\nMālik wins 52% vs ALL 424 non-Mālik books (Vault)",
             ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#991b1b",
             bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#dc2626", alpha=0.95))
    ax2.text(835, 0.56, "Cliff at\n#750\n(0% ≥.80)", ha="center", fontsize=8.5, fontweight="bold", color="#065f46")

    ax2.set_xlabel("Hadith number inside Musnad al-Rabīʿ (no_inbook)", fontsize=10)
    ax2.set_ylabel("Word similarity (Dice) / Overlap share", fontsize=10)
    ax2.set_title("B. Chromosome Painting of Musnad al-Rabīʿ (#1–#900)", fontsize=11.5, fontweight="bold")
    ax2.set_xlim(0, 920)
    ax2.set_ylim(0.05, 0.96)
    ax2.legend(loc="lower left", fontsize=7.8, frameon=True, framealpha=0.92)

    fig.suptitle("Find 1: Core Parts I–II of Ibāḍī Musnad al-Rabīʿ Carry Mālik's Muwaṭṭaʾ Behind Basran Chains",
                 fontsize=13, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIG_DIR / "fig1_ibadi_firewall.png"
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print(f"Wrote {out}")


def make_fig2_seismic_freeze() -> None:
    with open(LOCAL_DIR / "vault_results.json") as f:
        vr = json.load(f)["claim3_tomography_glass_liar"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))

    # Panel A: Seismic Tomography Cooling Curve (Open FE Equal-Len + Open FE Cont + Vault FE Cont)
    x_open = [80, 110, 130, 150, 170, 190, 210, 230, 250, 280, 330, 420]
    y_open_dice = [13.91, 11.98, 10.60, 8.12, 5.88, 3.15, 1.95, 0.95, -0.16, 0.18, -0.01, 0.68]
    se_open_dice = [0.18, 0.19, 0.16, 0.15, 0.16, 0.17, 0.18, 0.18, 0.19, 0.17, 0.18, 0.15]
    y_open_cont = [10.62, 11.24, 9.55, 7.55, 5.18, 3.28, 2.01, 1.02, 0.09, 0.39, 0.43, 0.89]
    y_nosix = [11.95, 11.10, 10.44, 8.45, 6.20, 3.81, 2.28, 1.19, 0.81, 0.81, -0.17, -0.23]

    x_vault = [90, 130, 160, 190, 220, 300, 430]
    tl = vr["tomography_losses"]
    y_vault = [tl["60-120"], tl["120-140"], tl["140-180"], tl["180-200"], tl["200-240"], tl["240-360"], tl["360-500"]]

    ax1.axhline(0, color="black", lw=1.0, alpha=0.6)
    ax1.axvline(240, color="#dc2626", linestyle="--", lw=1.5)
    ax1.axvspan(240, 460, color="#eff6ff", alpha=0.65, label="Post-240 AH Frozen Regime (~0%/hop)")

    ax1.errorbar(x_open, y_open_dice, yerr=1.96 * np.array(se_open_dice), fmt="o-", color="#1d4ed8", lw=2.3,
                 capsize=3, label="Open split: Equal-len −ln(Dice) FE (n=124k)")
    ax1.plot(x_open, y_open_cont, "s--", color="#0f766e", lw=1.8, markersize=5.5,
             label="Open split: All oral −ln(Cont.) FE (n=338k)")
    ax1.plot(x_open, y_nosix, ":", color="#6b7280", lw=1.8, label="Saying-weighted, No Six Books (n=61k)")
    ax1.plot(x_vault, y_vault, "D-", color="#dc2626", lw=2.2, markersize=7, zorder=5,
             label="LOCKED VAULT: All oral −ln(Cont.) FE (n=80k)")

    ax1.annotate("Freeze hits 0% at ~240 AH\n(still +1–2%/hop in 200–240 AH)",
                 xy=(240, 0.05), xytext=(255, 5.5), fontsize=8.5, fontweight="bold", color="#991b1b",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#dc2626", lw=0.9),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.2))

    ax1.set_xlabel("Edge teacher's death year (AH)", fontsize=10)
    ax1.set_ylabel("Word loss per human hand-over (%)", fontsize=10)
    ax1.set_title("A. Seismic Tomography: 140-Year Linear Cooling Ramp", fontsize=11.5, fontweight="bold")
    ax1.set_xlim(65, 455)
    ax1.set_ylim(-1.2, 15.8)
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True, framealpha=0.92)

    # Panel B: External Validation on 24 Unseen Papyri & Booklets + Lexicon Glass inset
    hops_ext = [2.07, 3.09, 3.61, 5.08, 5.81]
    dice_ext = [0.383, 0.362, 0.359, 0.376, 0.375]
    cont_ext = [0.523, 0.499, 0.493, 0.515, 0.503]
    # Simulated no-freeze baseline anchored at hop 2.07 (exp(-0.10 * (h - 2.07)))
    no_freeze_cont = [0.523 * np.exp(-0.10 * (h - 2.07)) for h in hops_ext]
    no_freeze_dice = [0.383 * np.exp(-0.10 * (h - 2.07)) for h in hops_ext]

    ax2.plot(hops_ext, cont_ext, "o-", color="#0f766e", lw=2.6, markersize=8,
             label="REAL: 24 Unseen Papyri/Booklets Containment (n=12,001)")
    ax2.plot(hops_ext, dice_ext, "s-", color="#1d4ed8", lw=2.3, markersize=7,
             label="REAL: 24 Unseen Papyri/Booklets Dice (n=12,001)")
    ax2.plot(hops_ext, no_freeze_cont, "--", color="#dc2626", lw=2.0,
             label="If no freeze (10%/hop decay from 261 AH)")
    ax2.plot(hops_ext, no_freeze_dice, ":", color="#dc2626", lw=1.8, alpha=0.8)

    era_lbls = ["≤261", "262–310", "311–370", "371–460", "461–800"]
    for h, c, lbl in zip(hops_ext, cont_ext, era_lbls):
        ax2.annotate(lbl, (h, c), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=7.8, color="#0f766e")

    # Small inset bar chart for Lexicon Glass Transition (cleanly below the Dice line!)
    ins = ax2.inset_axes([0.07, 0.08, 0.44, 0.29])
    ins.patch.set_facecolor("white")
    ins.patch.set_alpha(0.96)
    cats = ["Rare\n(<50)", "Common\n(5k+)", "Legal", "Quran"]
    jumps = [27.6, 18.2, 11.3, 13.4]
    colors = ["#dc2626", "#f59e0b", "#3b82f6", "#10b981"]
    ix = np.arange(len(cats))
    ins.bar(ix, jumps, color=colors, edgecolor="black", linewidth=0.5)
    ins.set_xticks(ix)
    ins.set_xticklabels(cats, fontsize=6.8)
    ins.set_title("Lexicon Freeze Jump (+pts, Oral → Frozen)", fontsize=7.3, fontweight="bold", pad=4)
    ins.set_ylim(0, 35)
    ins.tick_params(axis="y", labelsize=6.8)
    for i_b, v_b in enumerate(jumps):
        ins.text(i_b, v_b + 0.9, f"+{v_b:.0f}", ha="center", fontsize=6.8, fontweight="bold")

    ax2.set_xlabel("Mean hand-overs below teacher in strictly oral corpus books", fontsize=10)
    ax2.set_ylabel("Similarity to unseen ~200 AH papyrus / booklet", fontsize=10)
    ax2.set_title("B. External Check: 24 Untouched Papyri & Booklets", fontsize=11.5, fontweight="bold")
    ax2.set_xlim(1.6, 6.2)
    ax2.set_ylim(0.04, 0.63)
    ax2.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.92)

    fig.suptitle("Find 2: Edge-by-Edge Seismic Tomography of the 60–240 AH Freeze & Lexicon Glass Transition",
                 fontsize=13, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIG_DIR / "fig2_seismic_freeze.png"
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print(f"Wrote {out}")


def make_fig3_scoreboard_and_liars() -> None:
    with open(LOCAL_DIR / "vault_results.json") as f:
        vr = json.load(f)["claim3_tomography_glass_liar"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))

    # Panel A: Lossless Scoreboard v3 (Open 11.86M words + Vault 2.77M words, 100% decode verified!)
    modes = ["No ref\n(Causal LM)", "Typical\nTheme", "Shuffled\nChains", "Real Chain\n(1-ref)", "Real Chain\nPhylo-v3", "Chain-Blind\nOracle (+ptr)"]
    bpw_open = [9.841, 8.948, 8.394, 6.448, 5.996, 6.103]
    bpw_vault = [9.572, 8.835, 8.339, 6.656, 6.253, 6.349]
    x = np.arange(len(modes))
    w = 0.36
    b1 = ax1.bar(x - w / 2, bpw_open, w, label="Open split (11.86M words, verified PASS)", color="#2563eb", edgecolor="black", lw=0.6)
    b2 = ax1.bar(x + w / 2, bpw_vault, w, label="LOCKED VAULT (2.77M words, verified PASS)", color="#f97316", edgecolor="black", lw=0.6)
    # Highlight the winning phylo bar!
    b1[4].set_color("#059669")
    b2[4].set_color("#10b981")

    for i_m in range(len(modes)):
        ax1.text(x[i_m] - w / 2, bpw_open[i_m] + 0.12, f"{bpw_open[i_m]:.2f}", ha="center", fontsize=7.6, fontweight="bold")
        ax1.text(x[i_m] + w / 2, bpw_vault[i_m] + 0.12, f"{bpw_vault[i_m]:.2f}", ha="center", fontsize=7.6)

    ax1.annotate("Phylogenetic chains\nBEAT the chain-blind\noracle on BOTH splits!\n(−2.40 bpw vs shuffled)",
                 xy=(4, 6.00), xytext=(2.5, 4.1), fontsize=8.3, fontweight="bold", color="#065f46",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#ecfdf5", ec="#059669", lw=1.0),
                 arrowprops=dict(arrowstyle="->", color="#059669", lw=1.3))

    ax1.set_xticks(x)
    ax1.set_xticklabels(modes, fontsize=8.6)
    ax1.set_ylabel("Exact lossless bits per word (decode verified)", fontsize=10)
    ax1.set_title("A. Exact Lossless Scoreboard v3 (14.63M Words Total)", fontsize=11.5, fontweight="bold")
    ax1.set_ylim(0, 11.2)
    ax1.legend(loc="upper right", fontsize=8, frameon=True)

    # Panel B: Chain-Blind Compression Surprise (oracle_bpw residual inside exact Theme x BookEra x Len cells!)
    cats = ["All Trusted\n(rank 1–4)", "Bad Memory\n(ikhtilāṭ)", "Unknown\n(rank 6–7)", "Abandoned\n(rank 11)", "Accused Liar\n(rank 12)"]
    open_vals = [-0.2567, -0.0369, -0.0295, +0.4447, +0.8042]
    open_ci = [0.0325, 0.0436, 0.0573, 0.1006, 0.1053]
    y_pos = np.arange(len(cats))
    bar_cols = ["#059669", "#64748b", "#64748b", "#f59e0b", "#dc2626"]
    ax2.axvline(0, color="black", lw=1.0, alpha=0.6)
    ax2.barh(y_pos, open_vals, xerr=open_ci, height=0.52, color=bar_cols, edgecolor="black", lw=0.7, capsize=4, alpha=0.9,
             label="Open split (n=60,812 matched cells)")
    # Overlay Locked Vault pre-registered endpoints (Trusted & Accused Liar)!
    ax2.errorbar([-0.3011, +0.8283], [0, 4], xerr=[0.04, 0.13], fmt="D", color="#111827", markersize=8,
                 markerfacecolor="#fde047", capsize=4, zorder=6, label="LOCKED VAULT (Z = +16.38!)")

    for i_c, v_c in enumerate(open_vals):
        off = 0.13 if v_c >= 0 else -0.13
        ha = "left" if v_c >= 0 else "right"
        ax2.text(v_c + off, i_c + 0.18, f"{v_c:+.2f} bpw", ha=ha, fontsize=8.2, fontweight="bold")

    ax2.annotate("Chain-blind surprise gap:\nOpen: +1.06 bpw (Z=+19.5)\nVault: +1.13 bpw (Z=+16.4)\n(0 narrator names read!)",
                 xy=(0.86, 3.85), xytext=(0.32, 1.35), fontsize=8.2, fontweight="bold", color="#991b1b",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#dc2626", lw=0.9),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.2, connectionstyle="arc3,rad=0.28"))

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cats, fontsize=9)
    ax2.set_xlabel("Chain-blind compression surprise residual (bits/word)\nwithin exact (Theme × 50y Book Era × Text Length) cell", fontsize=9.5)
    ax2.set_title("B. Accused Fabricators Leave High-Entropy Outlier Texts", fontsize=11.5, fontweight="bold")
    ax2.set_xlim(-0.62, 1.28)
    ax2.legend(loc="lower right", fontsize=8, frameon=True)

    fig.suptitle("Find 3: Lossless Phylogenetic Compression Beats the Oracle & Exposes Accused Fabricators Chain-Blind",
                 fontsize=12.8, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIG_DIR / "fig3_scoreboard_and_liars.png"
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print(f"Wrote {out}")


def main() -> None:
    make_fig1_ibadi_firewall()
    make_fig2_seismic_freeze()
    make_fig3_scoreboard_and_liars()


if __name__ == "__main__":
    main()
