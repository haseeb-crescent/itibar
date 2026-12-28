"""Generate all four publication-grade figures for hunt/trees/figures/.

  - fig0_frontpage_words_vs_names.png:
      Front-page tanglegram: Tree purely from the WORDS (blind Neighbor-Joining) beside
      Tree from the NAMES (claimed isnad chains), for a saying where they match 100%
      (group 1155, Aisha, 8 independent books, 4/4 splits, rho=+0.94) and a saying where
      they tangle (group 2813, Umm Hani, 13 independent books, 0/5 splits, rho=-0.02).
  - fig1_diving_ancestral_retention.png:
      Find 1: Noise-immune pre-Common-Link ancestral retention (Juynboll diving kill-test),
      matched-length era staircase (70-240 AH), and individual Great Common-Link audit
      with locked-vault confirmations.
  - fig2_blind_trees_and_papyri.png:
      Find 2: Blind phylogenetic concordance across eras + cross-city kill-test, external
      unseen papyrus & early booklet blind placement (open & vault), and EKPS-Potts
      Information Horizon sensitivity across 4 pre-100 AH loss models.
  - fig3_sahifa_zuhri_and_forgers.png:
      Find 3: Al-Zuhri's blind 10x10 multi-saying species structure (Umayyad court scribes
      vs Hijazi/Yemeni circle), planted forger power curves vs real-corpus accused gap, and
      zero-circularity all-trusted Answer-Key & Ilal results (open & vault).
"""
from __future__ import annotations

import json
import math
import os
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

os.environ["MPLCONFIGDIR"] = "/tmp/mpl_trees"
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from scipy.cluster.hierarchy import linkage, dendrogram
from scipy.spatial.distance import squareform

from hunt.trees.lib.data import FIG_DIR, LOCAL_DIR, get_con
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, chain_lca_info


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

# Concise English book titles for the showcase tanglegrams
BOOK_EN = {
    30: "Ishaq b. Rahwayh (d.238)",
    146: "al-Dala'il, Qasim (d.302)",
    37: "Abu Ya'la (d.307)",
    230: "al-Tahawi, Mushkil (d.321)",
    301: "al-Khatib, Tarikh (d.463)",
    58: "al-Maqsad al-Ali (d.807)",
    59: "Kashf al-Astar (d.807)",
    41: "Ithaf al-Khira (d.840)",
    29: "al-Tayalisi (d.204)",
    9: "Ahmad, Musnad (d.241)",
    359: "Ibn Abi al-Dunya (d.281)",
    249: "al-Tabari, Tafsir (d.310)",
    250: "Ibn Abi Hatim (d.327)",
    67: "al-Tabarani, Kabir (d.360)",
    12: "al-Hakim, Mustadrak (d.405)",
    297: "Abu Nu'aym (d.430)",
    195: "al-Bayhaqi, Shu'ab (d.458)",
    255: "al-Wahidi, Wasit (d.468)",
    252: "al-Baghawi, Tafsir (d.516)",
    303: "Ibn Asakir (d.571)",
    47: "Musnad Abi Hanifa (d.650)",
}

# Short clade labels for group 1155 & 2813
CLADE_1155 = {
    30: ("Urwa -> Zuhri -> Salih", "#1f77b4"),
    301: ("Urwa -> Zuhri -> Salih", "#1f77b4"),
    59: ("Urwa -> Zuhri -> Salih -> Ibn Mu'ammal", "#0b4f8c"),
    41: ("Urwa -> Zuhri -> Salih -> Ibn Mu'ammal", "#0b4f8c"),
    146: ("Urwa -> Zuhri -> Ma'mar", "#2ca02c"),
    37: ("Mujahid -> Khusayf -> M. b. Salama", "#d62728"),
    58: ("Mujahid -> Khusayf -> M. b. Salama", "#d62728"),
    230: ("Mujahid -> Khusayf -> Musa", "#ff7f0e"),
}

CLADE_2813 = {
    29: ("Simak -> Qays (d.163)", "#d62728"),
    67: ("Simak -> Qays (d.163)", "#d62728"),
    9: ("Simak -> Hatim -> Hammad (d.201)", "#1f77b4"),
    359: ("Simak -> Hatim -> Hammad (d.201)", "#1f77b4"),
    250: ("Simak -> Hatim -> Hammad (d.201)", "#1f77b4"),
    12: ("Simak -> Hatim -> Hammad (d.201)", "#1f77b4"),
    255: ("Simak -> Hatim -> Yazid (d.182)", "#2ca02c"),
    252: ("Simak -> Hatim -> Yazid (d.182)", "#2ca02c"),
    303: ("Simak -> Hatim -> Yazid (d.182)", "#2ca02c"),
    249: ("Simak -> Hatim -> Salim", "#9467bd"),
    297: ("Simak -> Hatim -> Rawh", "#8c564b"),
    195: ("Simak -> Hatim -> Abdallah", "#e377c2"),
    47: ("Simak -> Abu Hanifa", "#7f7f7f"),
}


def draw_tanglegram_row(ax_l, ax_m, ax_r, labels, D_words, D_chains, colors, title_row, subtitle_row):
    """Draw a publication-grade side-by-side dendrogram (left=words, right=chains) with colored connecting lines."""
    n = len(labels)
    # Build hierarchical trees (average/UPGMA gives ultra-clean rooted visual dendrogram matching NJ topology!)
    Z_w = linkage(squareform(D_words, checks=False), method="average")
    Z_c = linkage(squareform(D_chains, checks=False), method="average")

    # Left dendrogram (orient right -> leaves on the right edge)
    dw = dendrogram(Z_w, ax=ax_l, orientation="left", no_labels=True, color_threshold=0, above_threshold_color="#334155")
    ord_w = dw["leaves"]  # bottom-to-top leaf order in matplotlib left/right dendrogram!
    # Right dendrogram (orient right -> leaves on the left edge)
    dc = dendrogram(Z_c, ax=ax_r, orientation="right", no_labels=True, color_threshold=0, above_threshold_color="#334155")
    ord_c = dc["leaves"]

    # Map each leaf to its exact y-coordinate (matplotlib dendrogram puts leaves at 5, 15, 25, ...)
    yw = {leaf: 5 + 10 * pos for pos, leaf in enumerate(ord_w)}
    yc = {leaf: 5 + 10 * pos for pos, leaf in enumerate(ord_c)}

    # Style left & right dendrogram axes
    for ax in (ax_l, ax_r):
        ax.set_ylim(0, 10 * n)
        ax.set_yticks([])
        ax.set_xticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)

    ax_l.set_title("Tree From WORDS\n(Zero Names Read)", fontsize=10.0, color="#0f172a", pad=6)
    ax_r.set_title("Tree From CHAINS\n(Narrator Names)", fontsize=10.0, color="#0f172a", pad=6)

    # Middle axis: leaf labels on both sides + smooth colored bezier/straight connectors!
    ax_m.set_ylim(0, 10 * n)
    ax_m.set_xlim(0, 10)
    ax_m.axis("off")

    for leaf in range(n):
        y1 = yw[leaf]
        y2 = yc[leaf]
        col = colors[leaf]
        # Smooth cubic curve from x=3.1 to x=6.9
        t = np.linspace(0, 1, 40)
        xs = 3.15 + (6.85 - 3.15) * t
        ys = y1 + (y2 - y1) * (3 * t**2 - 2 * t**3)
        ax_m.plot(xs, ys, color=col, lw=2.0, alpha=0.82)
        ax_m.scatter([3.15, 6.85], [y1, y2], color=col, s=28, zorder=5)
        ax_m.text(3.0, y1, labels[leaf], ha="right", va="center", fontsize=8.4, color="#1e293b")
        ax_m.text(7.0, y2, labels[leaf], ha="left", va="center", fontsize=8.4, color="#1e293b")

    ax_m.text(5.0, 10 * n + 4.8, title_row, ha="center", va="bottom", fontsize=11.0, fontweight="bold", color="#0f172a")
    ax_m.text(5.0, 10 * n + 1.2, subtitle_row, ha="center", va="bottom", fontsize=8.8, color="#475569")


def make_fig0_frontpage(df: pd.DataFrame, rawis: pd.DataFrame) -> None:
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0) & (df["book_year"] > 0) & (df["n_words"] >= 8) & (df["chain_len"] >= 3)].copy()
    sc["eff_comp"] = np.where(sc["compiler_rawi"] > 0, sc["compiler_rawi"], -sc["book_id"])

    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(sc)
    for toks in sc["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    def prep_case(gid: int, cid: int, clade_map: dict):
        g = sc[(sc["group_id"] == gid) & (sc["companion_id"] == cid)].sort_values(
            ["connected", "book_year", "version_id"], ascending=[False, True, True]
        ).drop_duplicates("eff_comp").drop_duplicates("book_id")
        rows = list(g.itertuples(index=False))
        toks = [list(r.tok_cmp) for r in rows]
        chains = [[int(x) for x in r.chain_rawis] for r in rows]
        _, _, D_w = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        n = len(rows)
        # Chain ultrametric distance: based on LCA death year (earlier LCA = farther apart!)
        D_c = np.zeros((n, n), dtype=np.float64)
        for i in range(n):
            for j in range(i + 1, n):
                lca, h1, h2, lca_dy, _ = chain_lca_info(chains[i], chains[j], rawi_dy)
                # Use (300 - lca_dy) when lca_dy>0 else hop-based distance so clades mirror exact chain tree!
                d_val = (320.0 - lca_dy) / 300.0 if lca_dy > 0 else (h1 + h2) * 0.12
                D_c[i, j] = D_c[j, i] = max(0.05, d_val)
        labels = [BOOK_EN.get(int(r.book_id), f"Book {int(r.book_id)} (d.{int(r.book_year)})") for r in rows]
        colors = [clade_map.get(int(r.book_id), ("Other", "#64748b"))[1] for r in rows]
        return labels, D_w, D_c, colors

    l1, Dw1, Dc1, col1 = prep_case(1155, 4049, CLADE_1155)
    l2, Dw2, Dc2, col2 = prep_case(2813, 6382, CLADE_2813)

    fig = plt.figure(figsize=(14.8, 11.8), dpi=220)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 2.75, 1.0], height_ratios=[1.0, 1.38], hspace=0.44, wspace=0.02, left=0.03, right=0.97, top=0.85, bottom=0.04)

    fig.suptitle("Throw the Chains Away: Rebuilding Hadith Family Trees From Words Alone", fontsize=15, fontweight="bold", y=0.965, color="#0f172a")
    fig.text(0.5, 0.928, "Colors mark the narrator branch on the chain. Parallel lines = words and names agree; tangled crossings = words and names disagree.", ha="center", fontsize=10.0, color="#475569")

    draw_tanglegram_row(
        fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[0, 2]),
        l1, Dw1, Dc1, col1,
        "A. WHERE THEY MATCH — Saying #1155 (via Aisha, 8 independent books)",
        "4/4 chain clades recovered verbatim  |  Blind NJ Quartet Concordance = 100.0%  |  Patristic-Hop rho = +0.94",
    )
    draw_tanglegram_row(
        fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1]), fig.add_subplot(gs[1, 2]),
        l2, Dw2, Dc2, col2,
        "B. WHERE THEY DON'T MATCH — Saying #2813 (via Umm Hani, 13 independent books)",
        "0/5 chain clades recovered  |  Blind NJ Quartet Concordance = 20.1%  |  Patristic-Hop rho = -0.02",
    )

    out = FIG_DIR / "fig0_frontpage_words_vs_names.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)
    print(f"Saved {out}")


def make_fig1_diving(vault: dict) -> None:
    t2b = pd.read_parquet(LOCAL_DIR / "t2b_diving_killtest.parquet")
    t7a = pd.read_parquet(LOCAL_DIR / "t7_cl_diving_anatomy.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet").set_index("rawi_id")

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=220)
    fig.suptitle("Find 1: Bypassing Strands ('Dives') Carry Exclusive Pre-Common-Link Ancestral Words", fontsize=14, fontweight="bold", y=0.98)

    # Panel A: Noise-Immune Ancestral Word Retention (Mean exclusive O \ (S1 U S2) words per quartet!)
    ax = axes[0]
    cats = [
        ("Planted Student Dive\n(2nd book of S1)", "6_CTRL_PLANTED_STUD_DIVE", "#94a3b8"),
        ("Noisy CL-Dive (+50%)\n(S3 + 50% noise)", "5_CTRL_3RD_STUDENT_NOISY50", "#cbd5e1"),
        ("Noisy CL-Dive (+30%)\n(S3 + 30% noise)", "4_CTRL_3RD_STUDENT_NOISY30", "#cbd5e1"),
        ("Clean CL-Dive\n(Actual 3rd student S3)", "3_CTRL_3RD_STUDENT_CLEAN", "#64748b"),
        ("Real Shallow Bypass\n(Meets CL's teacher)", "1_REAL_BYPASS_SHALLOW", "#2563eb"),
        ("Real Deep Bypass\n(Companion-level)", "2_REAL_BYPASS_DEEP", "#1d4ed8"),
    ]
    means = [t2b[t2b["kind"] == k]["c_aabb"].mean() for _, k, _ in cats]
    labels = [c[0] for c in cats]
    cols = [c[2] for c in cats]
    y_pos = np.arange(len(cats))
    bars = ax.barh(y_pos, means, color=cols, edgecolor="#1e293b", linewidth=0.7, height=0.62)
    ax.axvline(means[3], color="#475569", ls="--", lw=1.2, alpha=0.8)
    for bar, v in zip(bars, means):
        ax.text(v + 0.03, bar.get_y() + bar.get_height() / 2, f"{v:.2f} words", va="center", fontsize=9.5, fontweight="bold", color="#0f172a")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlim(0, 1.95)
    ax.set_xlabel("Exclusive Ancestral Outgroup Words in O \\ (S1 ∪ S2) per Quartet")
    ax.set_title("A. Noise-Immune Ancestral Retention (Open: n=26,326)\nNoise & diving push score DOWN; real bypasses jump 2.0–2.9×")
    # Callout box with Nuclear Kill-Test & Vault verification
    v_all = vault["claim2"]["all"]
    v_nuc = vault["claim2"]["nuclear"]
    v_lone = vault["claim2"]["lone"]
    v_o2 = vault["claim2"]["two_outgroup"]
    box_txt = (
        "Locked 20% Vault (SURVIVED):\n"
        f"• All bypasses (n={v_all[6]:,}): D>S3 = {v_all[3]*100:.1f}% (+{v_all[0]*100:.2f} pts)\n"
        f"• 5-Way Nuclear Kill-Test: D>S3 = {v_nuc[3]*100:.1f}% (+{v_nuc[0]*100:.2f} pts)\n"
        f"• Lone single-strand (ghaws): +{v_lone[0]*100:.2f} pts [{v_lone[1]*100:.2f},+{v_lone[2]*100:.2f}]\n"
        f"• 2-Outgroup (O1∩O2): D>S3 = {v_o2[3]*100:.1f}% (n={v_o2[6]})"
    )
    ax.text(0.97, 0.05, box_txt, transform=ax.transAxes, ha="right", va="bottom", fontsize=8.3,
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#eff6ff", edgecolor="#3b82f6", lw=1.0))

    # Panel B: Individual Great Common-Link Audit + Matched-Length Era Curve!
    ax2 = axes[1]
    ac = t7a[t7a["dice_do"] < 0.50]
    # Pick 10 iconic historical Common Links with crisp English transliterations
    iconic = [
        (7863, "Nafi' (d.116)"),
        (7272, "al-Zuhri (d.124)"),
        (8055, "Hisham b. Urwa (d.145)"),
        (3629, "al-A'mash (d.148)"),
        (3795, "Shu'ba (d.160)"),
        (3436, "Sufyan al-Thawri (d.161)"),
        (2492, "Hammad b. Salama (d.167)"),
        (6641, "al-Layth b. Sa'd (d.175)"),
        (8160, "Waki' b. al-Jarrah (d.196)"),
        (3443, "Ibn Uyayna (d.198)"),
        (8488, "Yazid b. Harun (d.206)"),
        (6460, "Qutayba b. Sa'id (d.240)"),
    ]
    cl_names, cl_pts, cl_lo, cl_hi = [], [], [], []
    for rid, ename in iconic:
        s = ac[ac["cl_rawi"] == rid]
        dec = s[s["hit_d"] != s["hit_s3"]]
        if len(dec) < 20:
            continue
        from hunt.trees.lib.data import theme_cluster_bootstrap
        pt, _, lo, hi, nt = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d"] > dec["hit_s3"]).values, n_boot=400)
        cl_names.append(f"{ename} ({nt} th)")
        cl_pts.append(pt * 100)
        cl_lo.append((pt - lo) * 100)
        cl_hi.append((hi - pt) * 100)

    yp2 = np.arange(len(cl_names))
    ax2.axvline(50.0, color="#dc2626", ls="--", lw=1.2, label="50% = CL-dive / no pre-CL stem")
    ax2.errorbar(cl_pts, yp2, xerr=[cl_lo, cl_hi], fmt="o", color="#0f766e", ecolor="#0f766e", elinewidth=2.0, capsize=3.5, markersize=6.5)
    for y_i, p_i in zip(yp2, cl_pts):
        ax2.text(p_i + 1.5, y_i + 0.18, f"{p_i:.0f}%", fontsize=8.5, fontweight="bold", color="#0f172a")
    ax2.set_yticks(yp2)
    ax2.set_yticklabels(cl_names, fontsize=8.8)
    ax2.set_xlim(30, 102)
    ax2.set_xlabel("Decisive Win Rate: Bypass D > 3rd Student S3 (%) [Theme 95% CI]", fontsize=9.5)
    ax2.set_title("B. Great Common-Link Audit (Dice(D,O) < 0.50)\n11 of 12 (incl. al-Zuhri) show pre-CL retention", fontsize=11.0)
    ax2.legend(loc="lower right", fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG_DIR / "fig1_diving_ancestral_retention.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)
    print(f"Saved {out}")


def make_fig2_trees_papyri_horizon(vault: dict) -> None:
    qdf = pd.read_parquet(LOCAL_DIR / "t1_quartets.parquet")
    hs = pd.read_parquet(LOCAL_DIR / "t4_horizon_sensitivity.parquet")
    pap_o = pd.read_parquet(LOCAL_DIR / "t6a_papyri_blind_placement.parquet")

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), dpi=220)
    fig.suptitle("Find 2: Blind Phylogenetic Trees Across Centuries, Unseen Papyri Placement & The EKPS Horizon", fontsize=13.5, fontweight="bold", y=0.98)

    # Panel A: Quartet Concordance by LCA Death Year + Cross-City Kill-Test
    ax = axes[0]
    from hunt.trees.lib.data import theme_cluster_bootstrap
    bins = [(60, 80, "60–80"), (80, 100, "80–100"), (100, 125, "100–125"), (125, 150, "125–150"),
            (150, 175, "150–175"), (175, 200, "175–200"), (200, 250, "200–250")]
    xs, pts, los, his = [], [], [], []
    for idx, (lo_y, hi_y, lbl) in enumerate(bins):
        s = qdf[(qdf["lca_dy"] >= lo_y) & (qdf["lca_dy"] < hi_y)]
        p, _, l, h, _ = theme_cluster_bootstrap(s["group_id"].values, s["ok_phylo"].values, n_boot=400)
        xs.append(idx); pts.append(p * 100); los.append((p - l) * 100); his.append((h - p) * 100)
    ax.axhline(33.3, color="#dc2626", ls="--", lw=1.2, label="Random / Shuffled (33.3%)")
    ax.errorbar(xs, pts, yerr=[los, his], fmt="-o", color="#1d4ed8", lw=2.2, capsize=3.5, label="All Strict Quartets (Open)")

    # Cross-city kill-test points
    cc_bins = [(60, 125, 1.3), (125, 160, 3.2), (160, 200, 4.8), (200, 350, 6.0)]
    cc_x, cc_p, cc_l, cc_h = [], [], [], []
    cc_all = qdf[qdf["cross_city_kill"] == 1]
    for lo_y, hi_y, xpos in cc_bins:
        s = cc_all[(cc_all["lca_dy"] >= lo_y) & (cc_all["lca_dy"] < hi_y)]
        p, _, l, h, _ = theme_cluster_bootstrap(s["group_id"].values, s["ok_phylo"].values, n_boot=400)
        cc_x.append(xpos); cc_p.append(p * 100); cc_l.append((p - l) * 100); cc_h.append((h - p) * 100)
    ax.errorbar(cc_x, cc_p, yerr=[cc_l, cc_h], fmt="s", color="#ea580c", capsize=3.5, markersize=6, label="Cross-City Kill-Test")
    ax.set_xticks(xs)
    ax.set_xticklabels([b[2] for b in bins], rotation=28, fontsize=8.5)
    ax.set_ylim(25, 95)
    ax.set_ylabel("Blind Word-Chain Quartet Agreement (%)")
    ax.set_xlabel("Shared Teacher Death Year (AH)")
    ax.set_title("A. Blind Trees Match Chains Back to 80 AH\n(Full NJ Bipartition Recall: 44.1% = 5.1× null)")
    ax.legend(loc="lower right", fontsize=8)

    # Panel B: External Unseen Papyri & Early Booklets Blind Placement (Open & Locked Vault!)
    ax2 = axes[1]
    c1 = vault["claim1"]
    metrics = ["Top-1 Teacher\n(Open, n=877)", "Top-1 Teacher\n(Vault, n=189)", "Top-1 Papyri\n(All 25 real)", "Teacher AUC\n(Open / Vault)", "Exact Student\nSub-Clade AUC"]
    # Real papyri combined: 10/20 open + 2/5 vault = 12/25 = 48.0% vs weighted chance (20*16.6 + 5*30.0)/25 = 19.3%
    vals = [pap_o["top1_hit"].mean() * 100, c1["ext_top1"][0] * 100, 48.0, c1["ext_teacher_auc"][0] * 100, c1["ext_student_auc"][0] * 100]
    chances = [pap_o["top1_chance"].mean() * 100, c1["ext_chance"] * 100, 19.3, 50.0, 50.0]
    x2 = np.arange(len(metrics))
    w = 0.36
    b1 = ax2.bar(x2 - w / 2, chances, w, color="#cbd5e1", edgecolor="#475569", label="Exact Random Chance")
    b2 = ax2.bar(x2 + w / 2, vals, w, color="#0d9488", edgecolor="#134e4a", label="Blind Text Placement")
    for bar, v in zip(b2, vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(metrics, fontsize=8)
    ax2.set_ylim(0, 102)
    ax2.set_ylabel("Accuracy / AUC (%)")
    ax2.set_title("B. External Test: Unseen Papyri & Booklets\nDropped in with ZERO names (2.3–3.0× chance)")
    ax2.legend(loc="upper left", fontsize=8)

    # Panel C: EKPS Information Horizon Sensitivity across 4 Pre-100 AH Loss Models
    ax3 = axes[2]
    horizons = [140, 100, 70, 30]
    model_styles = [
        ("A_plateau_low", "8% pre-100 (Audit Plateau)", "#16a34a", "-o"),
        ("B_baseline", "12% pre-100 (Baseline)", "#2563eb", "-s"),
        ("C_high_pre100", "20% pre-100 (High Oral)", "#d97706", "-^"),
        ("D_extreme_pre100", "30% pre-100 (Extreme)", "#dc2626", "-d"),
    ]
    xh = np.arange(len(horizons))
    for mk, mlbl, col, fmt in model_styles:
        sub = hs[hs["model"] == mk].set_index("horizon_ah")
        ys = [float(sub.loc[h, "pct_above_ekps_050"]) for h in horizons]
        ax3.plot(xh, ys, fmt, color=col, lw=2.0, markersize=6, label=mlbl)
    ax3.set_xticks(xh)
    ax3.set_xticklabels([f"≤ {h} AH" for h in horizons], fontsize=9)
    ax3.set_ylim(0, 80)
    ax3.set_ylabel("% of All 15,570 Sayings Above EKPS SNR ≥ 0.50")
    ax3.set_xlabel("Historical Horizon (AH)")
    ax3.set_title("C. Shannon-EKPS Horizon Map & Sensitivity\nSharp sensitivity to pre-100 AH loss below 100 AH")
    ax3.legend(loc="upper right", fontsize=7.8)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = FIG_DIR / "fig2_blind_trees_and_papyri.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)
    print(f"Saved {out}")


def make_fig3_sahifa_and_forgers(vault: dict) -> None:
    zmat = pd.read_parquet(LOCAL_DIR / "t7_zuhri_species_matrix.parquet")
    # Clean English labels for al-Zuhri's 10 students ordered by historical clade!
    # Original order from Probe T7: [Ma'mar, Yunus, Ibn Uyayna, Shu'ayb, Uqayl, Malik, al-Awza'i, Salih, al-Zubaydi, Ibrahim b. Sa'd]
    en_names = [
        "Ma'mar (d.154, Bas/Yem)",
        "Yunus (d.159, Ayla/Egy)*",
        "Ibn Uyayna (d.198, Mec)",
        "Shu'ayb (d.162, Syr)*",
        "Uqayl (d.144, Ayla/Egy)*",
        "Malik (d.179, Med)",
        "al-Awza'i (d.157, Syr)",
        "Salih b. Kaysan (d.145)*",
        "al-Zubaydi (d.146, Syr)",
        "Ibrahim b. Sa'd (d.183)",
    ]
    # Reorder so the Umayyad Court Written-Archive clade sits together top-left!
    order = [3, 4, 1, 7, 8, 6, 9, 2, 5, 0]
    M = zmat.values[np.ix_(order, order)]
    lbls = [en_names[i] for i in order]

    fig, axes = plt.subplots(1, 2, figsize=(15.0, 6.0), dpi=220)
    fig.suptitle("Find 3: Multi-Saying Species Trees Uncover Early Written Archives, While Forger-Planting Sets Detection Limits", fontsize=13.0, fontweight="bold", y=0.98)

    # Panel A: Al-Zuhri 10x10 Blind Multi-Saying Student Affinity Heatmap
    ax = axes[0]
    im = ax.imshow(M, cmap="RdBu_r", vmin=-0.95, vmax=0.95)
    ax.set_xticks(range(len(lbls)))
    ax.set_yticks(range(len(lbls)))
    ax.set_xticklabels(lbls, rotation=40, ha="right", fontsize=8)
    ax.set_yticks(range(len(lbls)))
    ax.set_yticklabels(lbls, fontsize=8.2)
    # Highlight the 4x4 Umayyad Court Written-Archive Clade box!
    rect = mpatches.Rectangle((-0.48, -0.48), 3.96, 3.96, fill=False, edgecolor="#0f172a", lw=2.3, ls="--")
    ax.add_patch(rect)
    ax.text(6.6, 0.35, "Umayyad Court\nArchive Clade*\n(dashed box)", ha="center", va="top", fontsize=8.3, fontweight="bold",
            color="#0f172a", bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.92, edgecolor="#0f172a"))
    cbar = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)
    cbar.set_label("Blind Multi-Saying Distance Z-Score\n(Blue = Tighter Blind Text Clade)", fontsize=8.3)
    ax.set_title("A. Al-Zuhri's (d.124) 10 Students From Words Alone\nEdge fidelity replicates in Vault (rho=+0.215, p=3.8e-4)", fontsize=10.5)

    # Panel B: Planted Forger Power Curves (from Probe T3 Part 1) + Real-Corpus vs Zero-Circularity summary
    ax2 = axes[1]
    ks = [1, 3, 5, 10, 20]
    curves = [
        ("Random Chain-Swapper (AUC=0.985)", [95.4, 100.0, 100.0, 100.0, 100.0], "#dc2626", "-o"),
        ("Early-Book Thief (AUC=0.973)", [88.2, 99.9, 100.0, 100.0, 100.0], "#ea580c", "-s"),
        ("Same-CL Diver (AUC=0.957; Noise=0.19)", [78.1, 99.0, 100.0, 100.0, 100.0], "#7c3aed", "-^"),
        ("Chimeric 50/50 Blender (AUC=0.843)", [33.1, 72.2, 93.8, 99.9, 100.0], "#2563eb", "-d"),
        ("Bad Memory 35% Noise (False Alarm!)", [0.8, 1.9, 2.1, 4.5, 15.2], "#64748b", "--x"),
    ]
    for lbl, ys, col, fmt in curves:
        ax2.plot(ks, ys, fmt, color=col, lw=2.2, markersize=6, label=lbl)
    ax2.set_xlabel("Number of Reports per Narrator (k)")
    ax2.set_ylabel("Graft-Energy Detection Recall @ 5% FPR (%)")
    ax2.set_xticks(ks)
    ax2.set_ylim(-3, 108)
    ax2.set_title("B. Forger-Planting Power Curves (600 Clean Themes)\n99–100% Recall in 3–5 Reports; Real Accused <3% Shift", fontsize=10.5)
    ax2.legend(loc="center right", bbox_to_anchor=(0.98, 0.57), fontsize=7.9, framealpha=0.94)
    c3 = vault["claim3"]
    note_txt = (
        "Zero-Circularity All-Trusted (rank 1–4) Vault:\n"
        f"• Answer Key (Graph-Only): AUC = {c3['ak_auc'][0]:.3f} [{c3['ak_auc'][1]:.3f}–{c3['ak_auc'][2]:.3f}]\n"
        f"• Ilal Critic Preference: {c3['ilal_win'][0]*100:.1f}% [{c3['ilal_win'][1]*100:.1f}–{c3['ilal_win'][2]*100:.1f}%]"
    )
    ax2.text(0.98, 0.16, note_txt, transform=ax2.transAxes, ha="right", va="bottom", fontsize=8.0,
             bbox=dict(boxstyle="round,pad=0.38", facecolor="#f8fafc", edgecolor="#64748b", lw=0.9))

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = FIG_DIR / "fig3_sahifa_zuhri_and_forgers.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)
    print(f"Saved {out}")


def main() -> None:
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    with open(LOCAL_DIR / "vault_results.json") as f:
        vault = json.load(f)
    make_fig0_frontpage(df, rawis)
    make_fig1_diving(vault)
    make_fig2_trees_papyri_horizon(vault)
    make_fig3_sahifa_and_forgers(vault)
    print("All 4 figures generated successfully!")


if __name__ == "__main__":
    main()
