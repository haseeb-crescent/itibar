"""reports/audit.md, section 13: trust thresholds keep whole chains (structure version 6, DECISIONS D123).

Before is the node rule of structure version 5, which every record still carries as `kappa_node_θ`; after is
`kappa_θ`, whole chains. The published numbers that moved are listed in reports/threshold_rule_moves.csv, written
once when the rule changed (a record of that change, not recomputed). Called by itibar.audit."""

from __future__ import annotations

import csv

import pandas as pd

from itibar import paths

TRUST = ("above_matruk", "saduq_up", "thiqa_up")
SIZES = ((1, 1, "1 chain"), (2, 5, "2–5 chains"), (6, 20, "6–20"), (21, 50, "21–50"), (51, 200, "51–200"),
         (201, None, "over 200"))
MOVES = "threshold_rule_moves.csv"


def _md(df, floatfmt="{:,.3f}"):
    from itibar.audit import md_table
    return md_table(df, floatfmt)


def _size(n: int) -> str:
    for lo, hi, label in SIZES:
        if n >= lo and (hi is None or n <= hi):
            return label
    return "none"


def _pct(a: int, b: int) -> str:
    return f"{a / b:.1%}" if b else "–"


def moves_path():
    return paths.REPORTS_DIR / MOVES


def section(r: pd.DataFrame) -> str:
    """`r`: the records with status ok."""
    if any(f"kappa_node_{t}" not in r for t in TRUST):
        return "_(run `make bundles` first: the records lack version 5's counts)_\n"
    r = r.copy()
    r["size"] = [_size(int(n)) for n in r["n_chains"]]
    n = len(r)
    out = []
    w = out.append
    w("Until structure version 5 a threshold removed the narrators who fail it from the merged graph and kept every "
      "link between the rest, including links that only a removed narrator testified to; the merged graph then "
      "joined those links to other chains and drew lines no source records (report 319 at `thiqa_up`: κ 2 for 1). "
      "Since version 6 a trust threshold keeps only the chains in which every narrator passes, and builds its graph "
      "from them alone (`structure.threshold_rule: attested`, D123; the network's `attested` variant). Who passes is "
      "decided as before, and `all` is unchanged, so κ_all and the number class do not move. *Before* below is "
      f"version 5's count, which every record keeps as `kappa_node_θ`; *after* is `kappa_θ`. {n:,} reports with "
      "chains. The two rejected alternatives, dropping only the links above a failing narrator and also dropping "
      "chains with a link that fails the continuity rule, are in D123.\n")
    rises = sum(int((r[f"kappa_{t}"] > r[f"kappa_node_{t}"]).sum()) for t in TRUST)
    w(f"κ never rises under the new rule (reports where it does, any threshold: {rises}), because each threshold's "
      "graph is now a subgraph of the old one.\n")

    # ------------------------------------------------------------ 13.1
    w("### 13.1 How many reports' κ falls, and by how much\n")
    rows = []
    for t in TRUST:
        b, a = r[f"kappa_node_{t}"], r[f"kappa_{t}"]
        d = b - a
        f = d > 0
        rows.append({"threshold": t, "reports with κ ≥ 1 before": int((b >= 1).sum()),
                     "κ falls": int(f.sum()), "share of those": _pct(int(f.sum()), int((b >= 1).sum())),
                     "by 1": int((d == 1).sum()), "by 2": int((d == 2).sum()), "by 3–5": int(d.between(3, 5).sum()),
                     "by 6 or more": int((d >= 6).sum()), "largest fall": int(d.max()),
                     "κ summed before": int(b.sum()), "after": int(a.sum())})
    w(_md(pd.DataFrame(rows)))
    w("\n**By report size** (chains in the report): reports whose κ falls, of the reports of that size with κ ≥ 1 "
      "before.\n")
    rows = []
    for lo, hi, label in SIZES:
        g = r[r["size"] == label]
        row = {"size": label, "reports": len(g)}
        for t in TRUST:
            b, a = g[f"kappa_node_{t}"], g[f"kappa_{t}"]
            f = int((b > a).sum())
            mean = f", mean fall {(b - a)[b > a].mean():.1f}" if f else ""
            row[t] = f"{f:,} of {int((b >= 1).sum()):,} ({_pct(f, int((b >= 1).sum()))}{mean})"
        rows.append(row)
    w(_md(pd.DataFrame(rows)))
    w("\nThe falls concentrate in the large reports: the more chains a report has, the more orphaned links its merged "
      "graph can join.\n")

    # ------------------------------------------------------------ 13.2
    w("### 13.2 Reports that drop to a single trusted line, or to none\n")
    rows = []
    for t in TRUST:
        b, a = r[f"kappa_node_{t}"], r[f"kappa_{t}"]
        rows.append({"threshold": t, "κ ≥ 2 → 1": int(((b >= 2) & (a == 1)).sum()),
                     "of which 2 → 1": int(((b == 2) & (a == 1)).sum()),
                     "κ ≥ 1 → 0": int(((b >= 1) & (a == 0)).sum()),
                     **{f"reports with κ {label}, before → after": f"{int(m(b).sum()):,} → {int(m(a).sum()):,}"
                        for label, m in (("= 0", lambda k: k == 0), ("= 1", lambda k: k == 1),
                                         ("≥ 2", lambda k: k >= 2))}})
    w(_md(pd.DataFrame(rows)))
    w("\nOnly chains in which nobody fails are left, so κ ≥ 1 exactly when some companion-ending chain is trusted "
      "throughout. A report that falls to 0 has none: its former trusted line was assembled from pieces of "
      "different chains.\n")

    # ------------------------------------------------------------ 13.3
    w("### 13.3 The largest drops\n")
    t = "thiqa_up"
    r["drop"] = r[f"kappa_node_{t}"] - r[f"kappa_{t}"]
    top = r[r["drop"] > 0].sort_values(["drop", "n_chains", "group_id"], ascending=[False, False, True]).head(15)
    tb = pd.DataFrame({
        "group_id": top["group_id"].astype(int), "chains": top["n_chains"].astype(int),
        "κ_all": top["kappa_all"].astype(int),
        **{f"{x} before → after": [f"{int(p)} → {int(q)}" for p, q in zip(top[f"kappa_node_{x}"], top[f"kappa_{x}"])]
           for x in TRUST},
        "opening": [str(s or "")[:40] for s in top["nass"]]})
    w("At `thiqa_up`, the fifteen largest falls (the order is by fall, then by size):\n")
    w(_md(tb))
    r["share"] = r["drop"] / r[f"kappa_node_{t}"].where(r[f"kappa_node_{t}"] > 0)
    big = r[(r["drop"] > 0) & (r[f"kappa_node_{t}"] >= 5)].sort_values(["share", "drop", "group_id"],
                                                                      ascending=[False, False, True]).head(10)
    w("\nThe largest relative falls among reports with κ_thiqa_up ≥ 5 before:\n")
    w(_md(pd.DataFrame({"group_id": big["group_id"].astype(int), "chains": big["n_chains"].astype(int),
                        "κ_thiqa_up before → after": [f"{int(p)} → {int(q)}" for p, q in
                                                      zip(big[f"kappa_node_{t}"], big[f"kappa_{t}"])],
                        "share lost": [f"{s:.0%}" for s in big["share"]],
                        "opening": [str(s or "")[:40] for s in big["nass"]]})))
    x = r[r["group_id"] == 319]
    if len(x):
        x = x.iloc[0]
        w("\nReport 319 (إنما الأعمال بالنيات, D110): "
          + ", ".join(f"`{t}` {int(x[f'kappa_node_{t}'])} → {int(x[f'kappa_{t}'])}" for t in TRUST)
          + ". Its one trusted line is ʿUmar → ʿAlqama → al-Taymī → Yaḥyā b. Saʿīd, the classical account; the "
          "second was Abū Saʿīd → ʿAṭāʾ → Zayd b. Aslam → Mālik, known only from ʿAbd al-Majīd b. Abī Rawwād "
          "(level 5).\n")

    # ------------------------------------------------------------ 13.4
    w("### 13.4 Published numbers that moved\n")
    p = moves_path()
    if not p.exists():
        w(f"_(reports/{MOVES} is missing)_\n")
        return "\n".join(out) + "\n"
    with p.open(encoding="utf-8") as f:
        moves = pd.DataFrame(list(csv.DictReader(f)))
    w(f"`reports/{MOVES}` lists every number in the README and its screenshots (`docs/site/`), the reports and the "
      "figures' data that the rule moved (of this audit, §8–§12; §1–§7 describe the source and read no κ), "
      "under structure version 5 and after it, one row per number (written once when the rule changed; the reports "
      "themselves are regenerated). *Before* is version 5's code with its reports regenerated, so that nothing stale "
      "in the committed reports counts as a move. The site's text is generated from these: each report page restates "
      "its record (§13.1–13.3 count those), the Method page was then the README's definitions (since moved to docs/METHODS.md), the residue page was "
      "reports/residue.md, and the figures page shows the figures. Numbers at `all`, the derived grades and the "
      "network report (whose definitions were committed before its corpus run) do not move. By file:\n")
    by = moves.groupby("file").agg(numbers=("after", "size"), quantities=("quantity", lambda q: ", ".join(
        sorted(set(q))[:6]) + (" …" if len(set(q)) > 6 else ""))).reset_index()
    w(_md(by))
    readme = moves[(moves["file"] == "README.md") | moves["file"].str.startswith("docs/site/")]
    if len(readme):
        w("\nThe README's and its screenshots', in full:\n")
        w(_md(readme[["file", "section", "row", "quantity", "before", "after"]]))
    return "\n".join(out) + "\n"
