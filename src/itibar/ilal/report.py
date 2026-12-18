"""reports/ilal.md and figures 22-27: the critics' case files, part 2 (docs/prompts/ilal.md step 9).

Reads the committed results (reports/ilal/tests/{held_out,development,replication}.json), the per-test tables under
out/ilal/tests/, and the step 3-6 outputs under out/ilal/. Scores come from the held-out run; nothing here recomputes
a scored statistic. The post hoc section is labelled as such.

    python -m itibar.ilal.report      # -> reports/ilal.md, figures/fig22-27_*
"""
from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from itibar import figures as F, paths  # noqa: E402
from itibar.ilal import cases as C  # noqa: E402
from itibar.ilal import tests as T  # noqa: E402

RES = paths.ROOT / "reports" / "ilal" / "tests"
OUT = paths.ROOT / "reports" / "ilal.md"
SETS = ["final", "claude", "codex"]
POST_HOC = True     # the post hoc section (§17) and the lines pointing to it; False gives the results as committed
BLUE, ORANGE, AQUA, GREY = F.BLUE[450], "#eb6834", "#1baf7a", "#b9b7b0"
SET_COL = {"final": BLUE, "claude": ORANGE, "codex": AQUA}
KIND = {"idraj": "idrāj", "raf_waqf": "raised or stopped", "other_teacher": "other teacher", "ziyada": "ziyāda",
        "tashif": "taṣḥīf", "other": "other"}
NOTE = "Source: hadith-kg (CC-BY-4.0), the ʿilal labels, itibar. Held-out half unless marked."
WORK = {"daraqutni_ilal": "al-Dāraquṭnī, al-ʿIlal", "daraqutni_tatabbu": "al-Dāraquṭnī, al-Tatabbuʿ",
        "ibn_abi_hatim": "Ibn Abī Ḥātim, ʿIlal", "tirmidhi_kabir": "al-Tirmidhī, al-ʿIlal al-kabīr"}
CRITIC = {"daraqutni": "al-Dāraquṭnī", "abu_hatim": "Abū Ḥātim", "abu_zura": "Abū Zurʿa", "bukhari": "al-Bukhārī",
          "tirmidhi": "al-Tirmidhī", "ibn_abi_hatim": "Ibn Abī Ḥātim", "ahmad": "Aḥmad",
          "ali_ibn_al_madini": "ʿAlī b. al-Madīnī", "darimi": "al-Dārimī"}


# ------------------------------------------------------------------------------------------------ formatting

def load(name: str) -> dict:
    return json.loads((RES / f"{name}.json").read_text(encoding="utf-8"))


def pct(x, d=1) -> str:
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100 * x:.{d}f}%"


def pts(x, d=1) -> str:
    return "–" if x is None else f"{100 * x:+.{d}f}"


def est(e: dict | None, kind="share") -> str:
    """A share as `58.3% [54.0, 62.1]`, a difference as `+1.2 [-2.0, 4.1] points`."""
    if not e or e.get("point") is None:
        return "–"
    if e.get("lo") is None:
        return (pct(e["point"]) if kind == "share" else pts(e["point"])) + " (no interval)"
    if kind == "share":
        return f"{100 * e['point']:.1f}% [{100 * e['lo']:.1f}, {100 * e['hi']:.1f}]"
    return f"{100 * e['point']:+.1f} [{100 * e['lo']:+.1f}, {100 * e['hi']:+.1f}]"


def n(x) -> str:
    return f"{int(x):,}"


def num(k: int, word: str) -> str:
    return f"{int(k):,} {word}" + ("" if int(k) == 1 else "s")


def pair_name(key: str) -> str:
    """'daraqutni_ilal/daraqutni vs ibn_abi_hatim/abu_hatim' -> 'al-Dāraquṭnī (ʿIlal) and Abū Ḥātim'."""
    short = {"daraqutni_ilal": "ʿIlal", "daraqutni_tatabbu": "Tatabbuʿ"}
    out = []
    for side in key.split(" vs "):
        w, c = side.split("/")
        out.append(CRITIC.get(c, c) + (f" ({short[w]})" if w in short else ""))
    return " and ".join(out) + ":"


def stopped(t: pd.DataFrame) -> np.ndarray:
    """Rows of a T3 table whose preferred version is stopped at a companion or a successor (final labels)."""
    if t.empty:
        return np.zeros(0, bool)
    v = C.read("versions", "final")
    form = {(a, b, c): set(f) for a, b, c, f in zip(v["case_id"], v["dispute"], v["version"], v["form"])}
    return np.array([bool(form.get((a, b, c), set()) & {"stopped_companion", "stopped_successor"})
                     for a, b, c in zip(t["case_id"], t["dispute"], t["preferred"])], bool)


def table(head: list[str], rows: list[list]) -> str:
    """A markdown table; a column is right-aligned when every cell in it starts like a number."""
    def numeric(i):
        cells = [str(r[i]).strip() for r in rows if i < len(r)]
        return bool(cells) and all(c[:1] in set("0123456789+-−–") for c in cells)
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---:" if i and numeric(i) else "---" for i in range(len(head))) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def save(fig, name: str, df: pd.DataFrame) -> str:
    paths.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.005, NOTE, fontsize=7, color=F.MUTED)
    for ext in ("png", "svg"):
        fig.savefig(paths.FIGURES_DIR / f"{name}.{ext}", dpi=170)
    plt.close(fig)
    df.to_csv(paths.FIGURES_DIR / f"{name}.csv", index=False)
    return f"../figures/{name}.png"


def tab(half: str, test: str, labelset: str = "final") -> pd.DataFrame:
    p = C.out_dir() / "tests" / half / f"{test}_{labelset}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


# ------------------------------------------------------------------------------------------------ figures

def fig22(H: dict) -> str:
    """T1: where the critic's pivot sits against the network's common link."""
    classes = T.T1_CLASSES
    lab = {"exact": "the common link", "partial": "a partial common link", "one_off_student": "a student of it",
           "one_off_teacher": "its teacher", "above": "above it", "below": "below it", "elsewhere": "elsewhere"}
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw={"width_ratios": [1.3, 1]})
    rows = []
    y = np.arange(len(classes))
    for k, s in enumerate(SETS):
        sh = H["sets"][s]["T1"]["base"]["shares"]
        for i, c in enumerate(classes):
            e = sh[c]
            rows.append({"labelset": s, "class": c, "share": e["point"], "lo": e["lo"], "hi": e["hi"], "n": e["n"]})
            a1.plot([e["lo"], e["hi"]], [i + (k - 1) * 0.22] * 2, color=SET_COL[s], lw=2)
            a1.plot([e["point"]], [i + (k - 1) * 0.22], "o", color=SET_COL[s], ms=4, label=s if i == 0 else None)
    a1.set_yticks(y, [f"pivot is {lab[c]}" for c in classes])
    a1.invert_yaxis()
    a1.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a1.set_title("The critic's pivot against the common link (T1)", fontsize=10, loc="left")
    a1.legend(frameon=False, fontsize=8, loc="center right")
    pp = H["sets"]["final"]["T1"]["base"]["partial_position"]
    keys = [k for k in ["below", "one_off_student", "elsewhere", "one_off_teacher", "above"] if k in pp]
    vals = [pp[k] for k in keys]
    a2.barh(range(len(keys)), vals, color=BLUE)
    a2.set_yticks(range(len(keys)), [lab.get(k, k) for k in keys])
    a2.invert_yaxis()
    a2.set_title("Partial-link pivots against the\nnearest common link (final labels)", fontsize=10, loc="left")
    for i, v in enumerate(vals):
        a2.text(v, i, f" {v:,}", va="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    return save(fig, "fig22_ilal_pivot_cl", pd.DataFrame(rows))


def fig23(H: dict) -> str:
    """T2: how often the verdict picks the version each ground favours."""
    names = {"more_lines": "more lines at his horizon", "better_grade": "better-graded carriers",
             "special_student": "the pivot's special student", "unfamiliar_route": "the unfamiliar route",
             "townsman": "the pivot's townsman"}
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    rows = []
    for k, s in enumerate(SETS):
        pk = H["sets"][s]["T2"]["picks"]
        for i, key in enumerate(names):
            e = pk[key]
            rows.append({"labelset": s, "ground": key, **{x: e[x] for x in ("point", "lo", "hi", "n")}})
            yy = i + (k - 1) * 0.22
            ax.plot([e["lo"], e["hi"]], [yy, yy], color=SET_COL[s], lw=2)
            ax.plot([e["point"]], [yy], "o", color=SET_COL[s], ms=4, label=s if i == 0 else None)
    ax.axvline(0.5, color=GREY, lw=1, ls="--")
    ax.set_yticks(range(len(names)), [f"picks {v}" for v in names.values()])
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_title("Decision grounds (T2): the share of verdicts picking\nthe version the ground favours", fontsize=10,
                 loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return save(fig, "fig23_ilal_grounds", pd.DataFrame(rows))


def fig24(H: dict, D: dict) -> str:
    """T3: the against-majority shift beside its placebo, both halves and every label set."""
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    rows, labels = [], []
    i = 0
    for half, R in (("held-out", H), ("development", D)):
        for s in SETS:
            h = R["sets"][s]["T3"]["headline"]
            for j, (key, col, name) in enumerate((("shift_against", SET_COL[s], "observed shift"),
                                                  ("placebo_against", GREY, "placebo shift"))):
                e = h[key]
                rows.append({"half": half, "labelset": s, "what": name, **{x: e[x] for x in ("point", "lo", "hi", "n")}})
                yy = i + j * 0.3
                ax.plot([e["lo"], e["hi"]], [yy, yy], color=col, lw=2)
                ax.plot([e["point"]], [yy], "o" if j == 0 else "s", color=col, ms=4)
            labels.append(f"{half}, {s}")
            i += 1
    ax.axvline(0, color=F.MUTED, lw=1)
    ax.set_yticks(np.arange(i) + 0.15, labels)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_title("Against the majority (T3): the later shift toward the preferred version (dot)\n"
                 "and the random-label placebo's (grey square), beyond persistence", fontsize=10, loc="left")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return save(fig, "fig24_ilal_against_majority", pd.DataFrame(rows))


def fig25(H: dict) -> str:
    """T3: calibration, the shift beyond the placebo by stated confidence."""
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    rows = []
    for k, s in enumerate(SETS):
        cal = H["sets"][s]["T3"]["calibration"]
        for i, c in enumerate(("firm", "leaning")):
            e = cal[c]["beyond_placebo"]
            rows.append({"labelset": s, "confidence": c, **{x: e[x] for x in ("point", "lo", "hi", "n")}})
            xx = i + (k - 1) * 0.15
            ax.plot([xx, xx], [e["lo"], e["hi"]], color=SET_COL[s], lw=2)
            ax.plot([xx], [e["point"]], "o", color=SET_COL[s], ms=5, label=s if i == 0 else None)
    ax.axhline(0, color=F.MUTED, lw=1)
    ax.set_xticks([0, 1], [f"firm (n = {H['sets']['final']['T3']['calibration']['firm']['n']:,})",
                           f"leaning (n = {H['sets']['final']['T3']['calibration']['leaning']['n']:,})"])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("later agreement beyond the placebo")
    ax.set_title("Calibration: stated confidence against later agreement (T3)", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return save(fig, "fig25_ilal_calibration", pd.DataFrame(rows))


def fig26(t4: pd.DataFrame) -> str:
    """T4: detector hit rates by the defect named, against the placebo phrases (final labels)."""
    t = t4[t4["found"]].copy() if len(t4) else t4
    rows = []
    if len(t):
        x = t.explode("kinds")
        for kind, g in x.groupby("kinds"):
            for q in ("b", "c"):
                s = g[g[q].notna()]
                if len(s) >= 5:
                    rows.append({"kind": kind, "check": q, "n": len(s), "hit": float(s[q].astype(bool).mean()),
                                 "placebo": float(s[f"{q}_placebo"].mean())})
    df = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=False)
    for ax, q, title in ((axes[0], "b", "(b) enters on a line the critic names"),
                         (axes[1], "c", "(c) quoted in one text, frame in another")):
        s = df[df["check"] == q] if len(df) else df
        if len(s):
            yy = np.arange(len(s))
            ax.barh(yy - 0.18, s["hit"], height=0.35, color=BLUE, label="named words")
            ax.barh(yy + 0.18, s["placebo"], height=0.35, color=GREY, label="placebo phrases")
            ax.set_yticks(yy, [f"{KIND.get(k, k)} (n = {m})" for k, m in zip(s["kind"], s["n"])])
            ax.invert_yaxis()
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.set_title(title, fontsize=9, loc="left")
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Detector hit rates by the defect named (T4, final labels)", fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    return save(fig, "fig26_ilal_detectors", df)


# ------------------------------------------------------------------------------------------------ sections

def scorecard(H: dict) -> str:
    rows = []

    def add(test, getter):
        per = {s: getter(H["sets"][s]) for s in SETS}
        for i, p in enumerate(per["final"]):
            cells = [per[s][i]["score"] if i < len(per[s]) else "–" for s in SETS]
            rows.append([test, p["account"], p["claim"], f"{p['n']:,}", *cells, "**yes**" if len(set(cells)) > 1 else "no"])

    add("T1", lambda S: S["T1"]["predictions"])
    add("T2", lambda S: S["T2"]["scored"]["predictions"])
    add("T3", lambda S: S["T3"]["predictions"])
    add("T4", lambda S: S["T4"].get("predictions", []))
    add("T5(c)", lambda S: S["T5"]["c"]["predictions"] if "c" in S["T5"] else [])
    for p in H["T6"]["predictions"]:
        rows.append(["T6 (exploratory)", p["account"], p["claim"], f"{p['n']:,}", p["score"], "–", "–", "–"])
    return table(["test", "account", "prediction", "n (final)", "final", "Claude", "Codex", "moves"], rows) + (
        "\n\nThe accounts (the plan's §1): **S**, the skeptic: the verdicts are coherent among themselves but carry "
        "no information about transmission beyond what the critics could count. **R**: careful counters whose "
        "verdicts track the visible majority of good lines, and nothing beyond it. **C**, the critics' own account: "
        "the verdicts carry knowledge beyond counting, and the critics' stated confidence is calibrated. T6 reads "
        "3b's nodes and the narrator grades, not the ʿilal labels, so it has one score.")


def inventory() -> str:
    c = C.read("cases", "final")
    v = C.read("verdicts", "final")
    rows = []
    for w, g in c.groupby("work"):
        vv = v[v["work"] == w]
        rows.append([WORK.get(w, w), n((g["kind"] == "case").sum()), n(len(g) - (g["kind"] == "case").sum()),
                     n(len(vv)), pct((vv["confidence"] == "firm").mean()), pct((vv["outcome"] == "prefer").mean())])
    ag = json.loads((paths.ROOT / "reports" / "ilal" / "agreement_claude_codex.json").read_text())["fields"]
    keep = ["outcome of the first verdict on d1", "confidence class", "preferred version (both prefer)",
            "pivot of d1 (skeleton)", "concerns the words"]
    agr = [[k, n(ag[k]["n"]), pct(ag[k].get("agree")), f"{ag[k]['kappa']:.2f}" if "kappa" in ag[k] else "–"]
           for k in keep if k in ag]
    return ("\n".join([
        table(["work", "cases", "other entries", "verdicts", "firm", "prefer a version"], rows), "",
        "The two model families read every case independently (part 1, D192-D207). Their agreement before "
        "adjudication, on the fields the tests use ([reports/ilal/agreement.md](ilal/agreement.md) has all of them):",
        "", table(["field", "cases", "agree", "κ"], agr), "",
        "The hand-checked gold for the labels (`labels/ilal/gold_haseeb.md`) is deferred: it was not waited for. "
        "Its absence means the label sets are compared with each other, not with a hand reading. That is why every "
        "test is run on all three."]))


def names_links() -> str:
    from itibar.ilal import link as L
    from itibar.ilal import names as Nm
    nm = Nm.read("final")
    rows = []
    for role in ("pivot", "carrier", "route", "companion", "blamed"):
        g = nm[nm["role"] == role]
        rows.append([role, n(len(g)), pct((g["confidence"] == "high").mean()),
                     pct(g["confidence"].isin(["high", "medium"]).mean())])
    by_w = []
    for w, g in nm.groupby("work"):
        by_w.append([WORK.get(w, w), n(len(g)), pct(g["confidence"].isin(["high", "medium"]).mean())])
    lk = L.read("final")
    lk = lk[lk["reason"].fillna("") != "not_a_case"]
    lw = []
    for w, g in lk.groupby(lk["case_id"].map(lambda c: C.work_of(c) if hasattr(C, "work_of") else c.split(":")[0])):
        lw.append([WORK.get(w, w), n(len(g)), pct((g["confidence"] == "high").mean()),
                   pct(g["confidence"].isin(["high", "medium"]).mean())])
    fail = lk[~lk["confidence"].isin(["high", "medium"])]["reason"].fillna("ambiguous").value_counts()
    gold = [json.loads(x) for x in (paths.ROOT / "labels" / "ilal" / "link_gold.jsonl").read_text().splitlines() if x]
    g_ok = sum(bool(x.get("group_ok")) for x in gold)
    gc_ok = sum(bool(x.get("group_ok")) and bool(x.get("companion_ok")) for x in gold)
    return "\n".join([
        "**Names** (step 3, D209). Every quoted narrator is resolved against the narrator table, jointly within "
        "a dispute, constrained by the case's companion, the pivot's teachers and students, generation and "
        "death years. Unresolved names are kept as text with the reason. Final labels, by role:", "",
        table(["role", "names", "high", "high or medium"], rows), "", "By work:", "",
        table(["work", "names", "high or medium"], by_w), "",
        "**Links** (step 4, D210). Each case is linked to a meaning group and companion from its companion, "
        "pivot, carriers and opening words. Final labels, cases of kind `case`:", "",
        table(["work", "cases", "high", "high or medium"], lw), "",
        "Not linked (" + ", ".join(f"{k} {n(v)}" for k, v in fail.items()) + "). `ambiguous` means two reports "
        "score within the margin; those cases are kept and not used.", "",
        f"**Gold.** 50 links drawn by a keyed hash were read once by Claude in this session: the group is right in "
        f"{g_ok} of 50, group and companion in {gc_ok} of 50, and every `high` link was right "
        "(`labels/ilal/link_gold.jsonl`)."])


def mapping_section(H: dict, D: dict) -> str:
    from itibar.ilal import mapping as M
    rows = []
    for s in SETS:
        vc = pd.read_parquet(M.out_path(), columns=["labelset", "case_id", "dispute", "version", "source"],
                             filters=[("labelset", "=", s)])
        k = vc["version"].map(lambda x: x if x in ("other", "tie", "unsettled") else "version")
        cnt = k.value_counts(normalize=True)
        rows.append([s, n(vc[["case_id", "dispute"]].drop_duplicates().shape[0]), n(len(vc)),
                     pct(cnt.get("version", 0)), pct(cnt.get("tie", 0)), pct(cnt.get("other", 0)),
                     pct(cnt.get("unsettled", 0)), n((vc["source"] == "extra").sum())])
    g = [[s, pct(D["sets"][s]["G3"]["share"]), pct(D["sets"][s]["G3"]["strict"]), n(D["sets"][s]["G3"]["placed"]),
          n(D["sets"][s]["G3"]["disputes"]), "pass" if D["sets"][s]["G3"]["pass"] else "fail"] for s in SETS]
    return "\n".join([
        "Every chain of a linked report that passes through the pivot is placed in the version whose route it "
        "follows, in a tie, or in `other` (step 5, D211). Supplemental chains count only at positions decoded at "
        "high confidence, and only with words that match the report (D212). Lines are the network's "
        "vertex-disjoint lines from the pivot's student to the book point. Book copies never count. Each chain is "
        "dated, and four exclusions decide what each critic could see (D213).", "",
        table(["labels", "disputes with chains", "chains", "in a version", "tied", "other", "unsettled", "supplemental"], rows),
        "", "**Gate G3.** Chains through a carrier the critic names for one version, placed in his version "
        "(alone or in a tie), development half:", "",
        table(["labels", "placed in his version", "his version alone", "chains", "disputes", "bar 70%"], g)])


def gates(D: dict) -> str:
    rows = []
    for s in SETS:
        S = D["sets"][s]
        rows.append([s, f"{S['G1']['flagged']} of {S['G1']['runs']} ({pct(S['G1']['share'])})",
                     pct(S["G2"]["placebo_b"]), pct(S["G3"]["share"]),
                     "all pass" if S["G1"]["pass"] and S["G2"]["pass"] and S["G3"]["pass"] else "a gate fails"])
    return "\n".join([
        "Shown on the development half before the held-out run (step 8; the plan's §9):", "",
        table(["labels", "G1: random-label runs counted as insight (bar ≤ 10%)", "G2: placebo (b) hit rate "
               "(bar ≤ 20%)", "G3: named chains placed (bar ≥ 70%)", "result"], rows), "",
        "Every gate passes on every label set, so every test the plan scores is scored."])


def t1_section(H: dict) -> str:
    S = H["sets"]["final"]["T1"]
    b = S["base"]
    sh = b["shares"]
    pp = b["partial_position"]
    tot = sum(pp.values())
    rows = [[k.replace("_", " "), *[est(H["sets"][s]["T1"]["base"]["shares"][k]) for s in SETS]] for k in T.T1_CLASSES]
    full = S["full"]["shares"]
    return "\n".join([
        f"**Unit.** {n(b['n'])} top-level disputes with a resolved pivot, in reports that have a common link "
        f"({n(b['no_common_link'])} more have none). Common links are the companion report's (unit K) on oral "
        "chains, the network's `base` variant.", "",
        table(["the pivot is", "final", "Claude", "Codex"], rows), "",
        f"- **Juynboll** (the common link is the classical madār): the pivot is the common link in "
        f"{est(sh['exact'])} of disputes: a minority, so **not met**. Counting partial common links as well, "
        f"{est(b['exact_or_partial'])} (the variant is met).",
        juynboll_rule(),
        f"- **Özkan** (they differ, systematically): the pivot is rarely the common link, and where it sits on a "
        f"chain near one, it is below it (or its student) in {est(b['below_among_near'])}: **met**.",
        f"- With the whole bundle's common links (`full`): the common link {pct(full['exact']['point'])}, a partial "
        f"one {pct(full['partial']['point'])}.", "",
        f"**How they differ.** The critic's pivot is almost always a branching point (a partial common link, "
        f"{pct(sh['partial']['point'])}), and almost never the topmost one. Of the {n(tot)} partial-link pivots, "
        f"{pct(pp.get('below', 0) / tot)} sit below the nearest common link and {pct(pp.get('one_off_student', 0) / tot)} "
        f"are its students; {pct(pp.get('above', 0) / tot)} sit above it. The madār is where the versions part, and "
        "that is usually a man some generations after the common link: a disagreement among a well-known "
        "transmitter's students, about a report that had already branched above him. The network's common link is "
        "where the whole bundle first branches. The critics' pivot is where the dispute is.", "",
        f"![T1]({fig22(H)})"])


def juynboll_rule() -> str:
    """T1 under his own common-link rule (D266), from the committed table. Development half only: nothing new was run on
    the held-out half."""
    from itibar import common_link_report as C
    his, ours = C.pivot("juynboll", "exact"), C.pivot("default", "exact")
    return (f"- **The common link here is this project's, not his** (added later, D266). His own rule is stricter. On the "
            f"development half the pivot is his common link in {C.pct(his.point)} of disputes, against "
            f"{C.pct(ours.point)} for ours: more often, and still a minority "
            "([common_link_rules.md](common_link_rules.md), result 6).")


def t2_section(H: dict) -> str:
    S = H["sets"]["final"]["T2"]
    pk, sc = S["picks"], S["scored"]
    rows = [[k.replace("_", " "), *[est(H["sets"][s]["T2"]["picks"][k]) for s in SETS]] for k in pk]
    m = S["model"]
    return "\n".join([
        f"**Unit.** {n(S['n_verdicts'])} verdicts between versions ({n(S['n_pairs'])} preferred-against-rejected "
        "pairs), each version measured at the critic's horizon. The share of pairs, among those that differ on the "
        "ground, in which the verdict picks the version the ground favours:", "",
        table(["the verdict picks", "final", "Claude", "Codex"], rows), "",
        "Grades are Ibn Ḥajar's Taqrīb levels. He drew on these critics, so the grade column is partly the "
        "critics agreeing with themselves. The special student is the student who carries the largest share of the "
        "pivot's reports; al-Ḥāzimī's and Ibn Rajab's tiers are not encoded in the repository.", "",
        f"A logistic model on the paired differences predicts the verdict in {pct(m.get('cv_accuracy'))} of "
        f"held-out folds (50% by chance; folds by hadith). In {est(S['residual'])} of pairs no counted ground "
        "favours the preferred version: these are the cases no rule here explains. Something else decided them: "
        "the critics' other indicators (qarāʾin), or grounds the labels and the corpus do not record."
        + (" The frozen code counts the *familiar* route as a ground in the residual, the opposite of the pick "
           "above; §17 gives the residual with the unfamiliar route, post hoc." if POST_HOC else ""), "",
        f"![T2]({fig23(H)})", "",
        f"**Scored: the early critics against the later rules.** {n(sc['n'])} disputes in which a trustworthy "
        f"narrator's version adds (raises {sc['by_kind'].get('raises', 0)}, connects {sc['by_kind'].get('connects', 0)}, "
        f"adds a narrator {sc['by_kind'].get('adds_narrator', 0)}) and the other does not.",
        f"- The adding version is accepted in {est(sc['acceptance'])}: a minority. The later rule "
        "(ziyādat al-thiqa maqbūla) predicted a majority: **not met**.",
        f"- The early critics' account predicted a minority that depends on number and on special students. "
        f"Acceptance with at least as many lines minus with fewer: {est(sc['by_number'], 'diff')} points. With the "
        f"special student minus without: {est(sc['by_special'], 'diff')} points. The special student matters; "
        "number is unclear, so the prediction as a whole is **unclear**."])


def t3_section(H: dict, D: dict) -> str:
    S = H["sets"]["final"]["T3"]
    h = S["headline"]
    rows = []
    for s in SETS:
        x = H["sets"][s]["T3"]["headline"]
        rows.append([s, n(x["n"]), n(x["n_against"]), est(x["shift_against"], "diff"), est(x["placebo_against"], "diff"),
                     est(x["excess"], "diff"), est(x["agree_majority"])])
    cal = [[c, *[f"{est(H['sets'][s]['T3']['calibration'][c]['beyond_placebo'], 'diff')} (n {H['sets'][s]['T3']['calibration'][c]['n']})"
                 for s in SETS]] for c in ("firm", "leaning")]
    cal.append(["firm − leaning", *[est(H["sets"][s]["T3"]["gradient_firm_minus_leaning"], "diff") for s in SETS]])
    bd = [[k.replace("_", " "), n(v["n"]), est(v.get("beyond_placebo"), "diff"), n(v.get("n_against", 0)),
           est(v.get("excess"), "diff")] for k, v in S["by_defect"].items() if v["n"] >= 20]
    rw = S["by_defect"].get("raf_waqf", {})
    t3h = tab("held_out", "t3")
    stop = stopped(t3h)
    no_line = int((stop & (t3h["h_p"] == 0)).sum()) if len(t3h) else 0
    ch = []
    for key, name in (("chapter_law", "law chapters"), ("chapter_law_narrow", "narrow law chapters")):
        for part in ("law", "rest"):
            v = S[key][part]
            ch.append([name if part == "law" else f"the rest (against {name})", n(v["n"]),
                       est(v["beyond_placebo"], "diff"), est(v["excess"], "diff")])
    return "\n".join([
        f"**Unit.** Verdicts between versions with at least one new later line: {n(h['n'])} on the held-out half "
        f"(final labels), {n(h['n_against'])} of them against the majority at the critic's horizon. Shares are of "
        "new independent lines in books written after the critic died, excluding copies, records that name him, "
        "chains with him on them, and routes the case itself names.", "",
        table(["labels", "verdicts", "against the majority", "shift (points)", "placebo shift", "excess",
               "agreement where he followed the majority"], rows), "",
        f"- **Against the majority**, the later record's shift toward the preferred version beyond persistence is "
        f"{est(h['shift_against'], 'diff')} points. The random-label placebo, on the same cases and evidence, gives "
        f"{est(h['placebo_against'], 'diff')}. The excess is {est(h['excess'], 'diff')} points: no material "
        "excess. Where a critic preferred the version that was the minority when he died, the later written "
        "record does not lean toward his choice any more than toward a version picked at random.",
        f"- **Where he followed the majority**, the later record agrees: {est(h['agree_majority'])} of new lines "
        f"carry his version. Over all verdicts, agreement {est(h['A'])} against persistence {est(h['E'])}.",
        "- **Scores** (final labels): S unclear (no excess, but the calibration difference is not inside the "
        "margin), R **met**, C **not met**. The same on all three label sets.", "",
        f"![T3]({fig24(H, D)})", "",
        "**Calibration.** Agreement beyond the placebo, by stated confidence (points). Declining verdicts almost "
        "never name a preferred version, so `declines` has no row:", "",
        table(["confidence", "final", "Claude", "Codex"], cal), "",
        f"Firm verdicts are followed by slightly more later agreement than leaning ones "
        f"({est(S['gradient_firm_minus_leaning'], 'diff')} points), but the interval spans zero and is too wide to "
        "rule out a material difference either way. That is why S scores unclear: there are only "
        f"{n(S['calibration']['leaning']['n'])} leaning verdicts with later evidence.", "",
        f"![calibration]({fig25(H)})", "",
        "**By defect type** (final labels; described, not scored; types with at least 20 verdicts):", "",
        table(["defect", "verdicts", "beyond the placebo", "against the majority", "excess"], bd), "",
        f"Raised against stopped (`raf_waqf`) stands apart: {est(rw.get('beyond_placebo'), 'diff')} points beyond "
        "the placebo. That is the corpus, not the critics. The grouped reports are raised to the Prophet, and the "
        "mapping gives a stopped version only chains of its own form (D211), so a version stopped at a companion "
        "draws on the supplemental chains alone: "
        + (f"none of the {n(stop.sum())} held-out verdicts preferring a stopped version has a line at the critic's "
           "horizon. " if no_line == stop.sum() else
           f"of the {n(stop.sum())} held-out verdicts preferring a stopped version, {n(no_line)} have no line at the "
           "critic's horizon. ")
        + "The excess, which compares like with like, is near zero there." + (" §17 drops these verdicts."
                                                                               if POST_HOC else ""),
        "", "**By chapter** (the user's ruling 3; law against the rest, by the report's level-1 chapter):", "",
        table(["chapters", "verdicts", "beyond the placebo", "excess against the majority"], ch), "",
        "Law and the rest look alike: neither shows an excess."])


def t4_section(H: dict) -> str:
    S = H["sets"]["final"]["T4"]
    rows = []
    for s in SETS:
        x = H["sets"][s]["T4"]
        for q, name in (("a", "(a) in some full texts, not others"), ("b", "(b) enters on a named line"),
                        ("c", "(c) quoted in one text, frame in another")):
            y = x.get(q, {})
            if y.get("n"):
                rows.append([s, name, n(y["n"]), est(y["hit"]), est(y["placebo"]), est(y["above_placebo"], "diff")])
    t4 = tab("held_out", "t4")
    idr = t4[t4["found"] & t4["kinds"].map(lambda k: "idraj" in list(k))] if len(t4) else t4
    tas = t4[t4["kinds"].map(lambda k: "tashif" in list(k))] if len(t4) else t4
    return "\n".join([
        f"**Unit.** {n(S['n_phrases'])} named phrases of two or more words in {n(S['verdicts'])} verdicts about the "
        f"words; {n(S['found'])} phrases ({n(S['verdicts_found'])} verdicts) occur in a text of the linked report. "
        "Each phrase has 10 placebo phrases of the same length and rarity from the same report's texts.", "",
        table(["labels", "check", "phrases", "hit", "placebo", "above placebo (points)"], rows), "",
        f"- **(a)** cannot separate anything: in every tested report some full text lacks any given phrase, named "
        "or not. It is reported as the plan defined it (D215).",
        f"- **(b)**, the instrument check: the named words enter at a man the critic names in "
        f"{est(S['b']['hit'])} of phrases, against {est(S['b']['placebo'])} for placebo phrases: "
        f"{est(S['b']['above_placebo'], 'diff')} points above. That is above the placebo, but below the committed "
        f"pass bar (30%, and 10 points above): the pass bar is **{S.get('pass_bar')}**. So C's prediction is "
        "**not met**, and S's (no difference) is **not met** either. The detectors see the critics' wording "
        "defects more often than chance, but too rarely to serve as the check that replaces the compilers' notes. "
        "On the Claude labels, with half as many phrases, (b) is no better than the placebo, and S's score is unclear: "
        "this answer moves between label sets.",
        f"- **(c) and (d)** are described, not scored. Over all found phrases, (c) is {est(S['c']['hit'])} against "
        f"{est(S['c']['placebo'])} for the placebo. Restricted to the idrāj verdicts it was built for, there are "
        f"only {n(len(idr))} phrases: {pct(idr['c'].astype(bool).mean()) if len(idr) else '–'} against "
        f"{pct(idr['c_placebo'].mean()) if len(idr) else '–'}. Taṣḥīf (d): {n(len(tas))} phrases are named in "
        f"taṣḥīf verdicts, {n(S.get('d', {}).get('n', 0))} could be tested, and "
        f"{n(round(S.get('d', {}).get('n', 0) * (S.get('d', {}).get('hit') or 0)))} has a second named form or a "
        "same-skeleton variant in the report.",
        "- **The alternative text attribution** (`alt_chains`, D132) could not be run: (b) reads 3b's entry nodes, "
        "which 3b computed under D132 only. Rerunning 3b under the other rule is outside this bucket.", "",
        f"![T4]({fig26(tab('held_out', 't4'))})", "", by_kind_sentence()])


def by_kind_sentence() -> str:
    df = pd.read_csv(paths.FIGURES_DIR / "fig26_ilal_detectors.csv")
    b = df[df["check"] == "b"].set_index("kind")
    if b.empty:
        return ""
    part = lambda k: (f"{KIND.get(k, k)} {pct(b.at[k, 'hit'], 0)} against {pct(b.at[k, 'placebo'], 0)} "
                      f"(n {int(b.at[k, 'n'])})") if k in b.index else None
    named = [x for x in (part("idraj"), part("raf_waqf")) if x]
    return ("By the defect named (figure 26; described, phrases counted once per kind): (b) does best on the "
            "defects it was built to see, " + " and ".join(named) + ", both small samples. It is near the placebo "
            f"for additions, {part('ziyada')}, and between the two for the rest, {part('other')}.")


def t5_section(H: dict) -> str:
    rows = []
    for s in SETS:
        x = H["sets"][s]["T5"]
        a, b, d = x.get("a", {}), x.get("b", {}), x.get("d", {})
        rows.append([s, f"{pct(a.get('agreement'))}, κ {a.get('kappa', 0):.2f} (n {a.get('n', 0)})",
                     f"{pct(b.get('agreement'))} (n {b.get('n', 0)})",
                     f"ρ {d.get('rho', 0):.2f} [{d.get('lo', 0):.2f}, {d.get('hi', 0):.2f}] ({n(d.get('narrators', 0))} narrators)"])
    S = H["sets"]["final"]["T5"]
    bp = S.get("b", {}).get("by_pair", {})
    big = sorted(bp.items(), key=lambda kv: -kv[1]["n"])[:5]
    c = S.get("c", {})
    return "\n".join([
        table(["labels", "(a) Abū Ḥātim and Abū Zurʿa", "(b) the same report in two works",
               "(d) blamed against Taqrīb level"], rows), "",
        "- **(a)** Abū Ḥātim and Abū Zurʿa, contemporaries who answered the same questions, agree on the outcome "
        "and preferred version in about three disputes of four, with moderate κ."
        + (" About half the pairs are one joint answer recorded for each man; §17 splits them." if POST_HOC else ""),
        "- **(b)** Where two works judge the same report and pivot, they agree about three times in four. The pairs "
        "with most cases: " + "; ".join(f"{pair_name(k)} {pct(v['agreement'])} (n {v['n']})" for k, v in big)
        + ". Later critics read earlier ones (al-Dāraquṭnī knew Ibn Abī Ḥātim's book), so this is not independent "
        "agreement.",
        f"- **(c), scored:** al-Dāraquṭnī's Tatabbuʿ against the version in the Ṣaḥīḥ. Only "
        f"{c.get('stats', {}).get('n', 0)} of its verdicts have any new line written after 385, so every account's "
        f"prediction is **too few**. On the evidence there is, the versions he preferred gained "
        f"{c.get('new_lines_preferred', 0)} new lines and the versions in the Ṣaḥīḥ {c.get('new_lines_sahih_version', 0)}.",
        "- **(d)** The more often a narrator is blamed in the ʿilal, the weaker his Taqrīb level, but only slightly: "
        "two instruments of one tradition, which cohere weakly."])


def t6_section(H: dict) -> str:
    x = H["T6"]
    r = x["reproduced_3b"]
    b, h = x["both_halves"], x["held_out"]
    iv = lambda e: f"{100 * e['point']:+.1f} [{100 * e['interval'][0]:+.1f}, {100 * e['interval'][1]:+.1f}]"
    return "\n".join([
        f"3b round 2 found that companion nodes whose branches are all trusted pass the wording test more often "
        f"than nodes with a distrusted branch: {est(r['trusted'])} against {est(r['distrusted'])} on its held-out "
        f"half ({est(r['distrusted_minus_trusted'], 'diff')} points, reproduced here). Compared only within strata "
        "of the same number of branches, versions, testable depth and compilers:", "",
        table(["", "nodes", "unstratified", "within strata"],
              [["both halves", n(b["nodes"]), iv(b["unstratified"]), iv(b["stratified"])],
               ["3b's held-out half", n(h["nodes"]), iv(h["unstratified"]), iv(h["stratified"])]]), "",
        "**The gap survives the shape controls** (exploratory: both halves were already used by 3b). C's "
        "prediction is met and R's is not, as exploratory scores. A distrusted line sorts less cleanly than a "
        "trusted one in trees of the same shape."])


def t7_section() -> str:
    r = load("replication")["studies"]
    out = []
    for s in r:
        cl = s["common_links"]
        a = cl["agree"]
        out += [f"**{s['study']}** (Little 2022, ʿĀʾisha's marital age; encoded from the author's open summary "
                f"before this run, `labels/ilal/replication/little_2022.yaml`). Our reports: "
                f"{', '.join(f'group {g} ({k} texts)' for g, k in s['groups'].items())}; {n(s['chains'])} chains.", "",
                table(["kind of conclusion", "the study", "our network", "agree"], [
                    ["hub", "Hishām b. ʿUrwa (super common link)",
                     "ʿĀʾisha is the common link; Hishām is a partial common link" if cl["hub_is_partial"]
                     else "ʿĀʾisha is the common link", f"{a['hub'][0]} of {a['hub'][1]}"],
                    ["other common links", "Isrāʾīl, al-Aʿmash, Ismāʿīl b. Abī Khālid, Muḥammad b. ʿAmr, Abū ʿAwāna, ʿAbthar",
                     "common or partial common links", f"{a['cl'][0]} of {a['cl'][1]}"],
                    ["partial common links", "Wuhayb, Jarīr, Ḥammād b. Zayd, al-Thawrī, Ibn Abī al-Zinād, Abū Muʿāwiya",
                     "partial common links", f"{a['pcl'][0]} of {a['pcl'][1]}"],
                    ["not a common source", "Sharīk, Abū Isḥāq, al-Zuhrī, Abū Salama, Jābir b. Zayd, ʿUrwa, al-Aswad, ʿĀʾisha",
                     "not common links", f"{a['not_cl'][0]} of {a['not_cl'][1]}"],
                    ["independent branches", "none before the common links",
                     "independent lines from ʿĀʾisha, by report: "
                     + ", ".join(f"{v}" for v in s["independent_branches"]["our_kappa_by_group"].values()),
                     f"in {sum(v <= 1 for v in s['independent_branches']['our_kappa_by_group'].values())} of "
                     f"{len(s['independent_branches']['our_kappa_by_group'])} reports"],
                    ["where the wording changed", "Hishām's “six or seven … nine”, specified downstream",
                     f"{s['wording']['entries']} 3b entries on the number readings; "
                     f"{pct(s['wording'].get('share_at_named'))} of them at the men the study names", "weakly"],
                    ["dating", "not before the common links (d. 144-162), in Iraq",
                     f"first written {int(min(s['dating']['our_first_written'].values()))} AH; Hishām d. "
                     f"{', '.join(map(str, s['dating']['hub_death']))}", "yes"]]), "",
                "The disagreement is one of method, and it is the instructive one. Our common link takes every chain "
                "at face value, so ʿĀʾisha, with several students, is where the bundle first branches. Little's "
                "isnād-cum-matn analysis compares the texts as well, and finds the routes that bypass Hishām to be "
                "borrowed from his version (the “not a common source” row), so his hub is Hishām. Below the hub the two "
                "largely agree on who branched and who did not. Page references to the thesis are pending; the other studies wait "
                "for their PDFs ([labels/ilal/replication/README.md](../labels/ilal/replication/README.md))."]
    return "\n".join(out)


def robustness(H: dict) -> str:
    S = H["sets"]["final"]["T3"]["variants"]
    order = ["firm_only", "extra", "exclusions_off", "raw_chains", "without_five"]
    lab = {"firm_only": "firm verdicts only", "extra": "with the supplemental chains",
           "exclusions_off": "citation and named-route exclusions off", "raw_chains": "raw chains, not lines",
           "without_five": "without the five cases read while mapping"}
    rows = [["headline", n(H["sets"]["final"]["T3"]["headline"]["n"]),
             est(H["sets"]["final"]["T3"]["headline"]["excess"], "diff"),
             est(H["sets"]["final"]["T3"]["headline"]["beyond_placebo"], "diff")]]
    rows += [[lab[k], n(S[k]["n"]), est(S[k]["excess"], "diff"), est(S[k]["beyond_placebo"], "diff")]
             for k in order if k in S]
    for k in sorted(S):
        if k.startswith("work:") or k.startswith("critic:"):
            v = S[k]
            if v.get("n", 0) >= 20:
                name = WORK.get(k[5:], k[5:]) if k.startswith("work:") else CRITIC.get(k[7:], k[7:])
                rows.append([name, n(v["n"]), est(v.get("excess"), "diff"), est(v.get("beyond_placebo"), "diff")])
    t2 = H["sets"]["final"]["T2"]["variants"]
    t1 = H["sets"]["final"]["T1"]["full"]["shares"]
    return "\n".join([
        "T3 on the held-out half, final labels (each work and critic with at least 20 verdicts):", "",
        table(["variant", "verdicts", "excess against the majority", "beyond the placebo, all"], rows), "",
        "No variant gives a material positive excess. Turning the exclusions off (counting later chains through "
        "the routes the case itself names, which include the routes the critic rejected, and records that cite "
        "him) tilts the later record slightly away from his against-majority picks (the interval excludes zero, "
        "the point is inside the margin).", "",
        "- **Only T2 and T3 read the supplemental chains** (T1 uses the network's links; T5 (c) and T6 do not "
        "count lines from them), and both are shown with and without them.",
        f"- **T2 scored part.** Acceptance does not depend on the chains. Its dependence on number (at least as many "
        f"lines minus fewer) is {est(H['sets']['final']['T2']['scored']['by_number'], 'diff')} points in the "
        f"headline, {est(t2['extra']['by_number'], 'diff')} with the supplemental chains and "
        f"{est(t2['raw_chains']['by_number'], 'diff')} on raw chains; on special students "
        f"{est(H['sets']['final']['T2']['scored']['by_special'], 'diff')}, {est(t2['extra']['by_special'], 'diff')} "
        f"and {est(t2['raw_chains']['by_special'], 'diff')}.",
        "- **Without the five cases read while mapping** the numbers are identical: none of the five has a held-out "
        "verdict with a new later line." if S.get("without_five", {}).get("n") == H["sets"]["final"]["T3"]["headline"]["n"]
        else "- **Without the five cases read while mapping**: see the table.",
        "- **The alternative text attribution** (`alt_chains`) could not be run (§8).",
        f"- **T1** with the whole bundle's common links: exact {est(t1['exact'])}, partial {est(t1['partial'])}.",
        "- **The three label sets** are side by side in every table above. Only T4's S score moves (Claude's "
        "labels name half as many phrases).", "",
        "**What does not change across variants or label sets:** the pivot is rarely the common link; verdicts "
        "prefer the better-graded and special student; acceptance of a trustworthy narrator's addition is a "
        "minority; and no against-majority excess."])


def development(D: dict) -> str:
    rows = []
    for s in SETS:
        S = D["sets"][s]
        rows.append([s, n(S["T3"]["headline"]["n"]), est(S["T3"]["headline"]["excess"], "diff"),
                     est(S["T1"]["base"]["shares"]["exact"]), est(S["T2"]["scored"]["acceptance"]),
                     est(S["T4"].get("b", {}).get("hit"))])
    return "\n".join([
        "Exploratory: the code was built and checked here, and nothing is scored from it "
        "([reports/ilal/tests/development.json](ilal/tests/development.json)).", "",
        table(["labels", "T3 verdicts", "T3 excess", "T1 pivot = common link", "T2 acceptance", "T4 (b) hit"], rows),
        "", "The two halves agree on every direction."])


def chain_counts(case: str, dispute: str, critic: str) -> pd.DataFrame:
    from itibar.ilal import mapping as M
    vc = pd.read_parquet(M.out_path(), filters=[("labelset", "=", "final"), ("case_id", "=", case)])
    vc = vc[vc["dispute"] == dispute]
    vc = vc.assign(when=M.when(vc, critic).to_numpy())
    vc = vc[(vc["source"] == "corpus") & ~vc["copy"]]
    return vc


def case_block(cid: str, dispute: str, critic: str, title: str, t3: pd.DataFrame) -> str:
    c = C.read("cases", "final").set_index("case_id")
    v = C.read("versions", "final")
    v = v[(v["case_id"] == cid) & (v["dispute"] == dispute)]
    vd = C.read("verdicts", "final")
    vd = vd[(vd["case_id"] == cid) & (vd["dispute"] == dispute) & (vd["critic"] == critic)]
    text = str(c.at[cid, "text"])
    short = text if len(text) < 700 else text[:700] + " …"
    vc = chain_counts(cid, dispute, critic)
    rows = []
    row = t3[(t3["case_id"] == cid) & (t3["dispute"] == dispute) & (t3["critic"] == critic)]
    hb = json.loads(row["h_by"].iloc[0]) if len(row) else {}
    db = json.loads(row["d_by"].iloc[0]) if len(row) else {}
    for r in v.itertuples():
        mine = vc[vc["version"] == r.version]
        books_h = sorted(set(mine.loc[mine["when"] == "horizon", "book_id"]))
        books_l = sorted(set(mine.loc[mine["when"] == "later", "book_id"]))
        rows.append([r.version, "، ".join(r.carriers), " ← ".join(r.route), ", ".join(r.form),
                     f"{num(len(mine[mine['when'] == 'horizon']), 'chain')}, {num(hb.get(r.version, 0), 'line')} "
                     f"({num(len(books_h), 'book')})",
                     f"{num(len(mine[mine['when'] == 'later']), 'chain')}, {num(db.get(r.version, 0), 'new line')} "
                     f"({num(len(books_l), 'book')})"])
    vr = vd.iloc[0] if len(vd) else None
    from itibar.ilal import link as L
    lk = L.read("final").set_index("case_id")
    g = int(lk.at[cid, "group_id"])
    sample, which = "", ""
    for ver in ([*vr["preferred"], *vr["rejected"]] if vr is not None else []):
        ch = vc[vc["version"] == ver].sort_values("written")
        if len(ch):
            import pyarrow.parquet as pq
            tx = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["hadith_id", "kind", "raw"],
                               filters=[("hadith_id", "=", int(ch["hadith_id"].iloc[0]))]).to_pandas()
            tx = tx[tx["kind"] == "full"]
            if len(tx):
                sample = str(tx["raw"].iloc[0]).strip(" ،,.:")[:260]
                which = f"{ver}, in a book written by {int(ch['written'].iloc[0])} AH"
                break
    return "\n".join([
        f"### {title}", "",
        f"**{cid}**, {WORK.get(c.at[cid, 'work'], c.at[cid, 'work'])}; linked to meaning group {g} "
        f"({lk.at[cid, 'confidence']}); {lk.at[cid, 'half'].replace('_', '-')} half.", "",
        f"> {short}", "",
        (f"**The verdict** ({CRITIC.get(critic, critic)}, {vr['confidence']}): prefers "
         f"{', '.join(vr['preferred'])} over {', '.join(vr['rejected'])}, in the words «{vr['words'][0] if len(vr['words']) else ''}»; "
         f"defects named: {', '.join(vr['defects'])}." if vr is not None else ""), "",
        table(["version", "carriers", "route above the pivot", "form", f"by {CRITIC.get(critic, critic)}'s death",
               "written later"], rows), "",
        (f"The earliest corpus text on a chain of {which}: «{sample} …»" if sample else ""), ""])


def cases_section() -> str:
    t3 = tab("held_out", "t3")
    out = [
        case_block("iah:2071", "d1", "abu_hatim", "The later record leans with an against-majority verdict", t3),
        "At Abū Ḥātim's death the version through Thābit had 2 of 5 independent lines. Of the 6 new lines written "
        "after him, 5 carry it. Abū Zurʿa gave the same verdict, and the counts at his death are the same.", "",
        case_block("tk:0081", "d1", "bukhari", "Later evidence leans the other way", t3),
        "al-Bukhārī leaned toward Wuhayb's version, with an unnamed man between ʿUrwa and Ibn al-Arqam; at his "
        "death it had 1 line against 7. All 16 new lines written later carry the version without the man: later "
        "evidence leans the other way. It shows which version spread in writing; whether that was because it was "
        "the original, or because the shorter chain was the easier one to pass on, this test cannot say.", "",
        case_block("tk:0221", "d1", "bukhari", "A verdict with the majority, and the record agrees", t3),
        "al-Bukhārī called the version with Thābit an error. Every line at his horizon and all 17 later new lines "
        "carry Ḥumayd from Anas directly. Compare iah:2071, where the version with Thābit was preferred: the "
        "critics judged Ḥumayd's habit of dropping Thābit case by case, not by a rule.", "",
        case_block("dq:2416", "d1", "daraqutni", "A wording defect the detectors see (idrāj)", t3),
        "al-Dāraquṭnī says the last sentence is Anas's own words, which Mālik and al-Darāwardī carried as the "
        "Prophet's. Detector (b) finds it: in the report's tree the phrase enters on a line through a man the case "
        "names. Detector (c) does not: no corpus text puts the sentence outside the quoted speech. The case also "
        "shows T3's limit. The version he preferred ends as Anas's words, a stopped form, and the mapping gives a "
        "stopped version only chains of its own form, which here are none, so it has no line at any date.", ""]
    return "\n".join(out)


def plain_words() -> str:
    return "\n".join([
        "An ʿilal book is a critic's casebook. A student asks about a report that reached him in two forms, and the "
        "critic says which form is the sound one and, often, why. Here is one, from Ibn Abī Ḥātim's book (case "
        "2071). Five men transmitted a report from Ḥumayd, from Anas, about the Prophet visiting a sick man. "
        "Ibn Abī Ḥātim asked his father, Abū Ḥātim, and Abū Zurʿa about it. Both answered: «the sound version is "
        "from Ḥumayd, from Thābit, from Anas». So Ḥumayd heard it from Thābit, and those who dropped Thābit fell "
        "short, because Ḥumayd often left his source out.", "",
        "We asked three questions of about 8,000 such cases.",
        "1. **Where is the disagreement?** The critic's pivot, the man whose students disagree (here, Ḥumayd), is "
        "almost never the point where the whole family of chains first branches, the network's common link. It "
        "is usually lower down: a famous transmitter whose students split. Juynboll thought the pivot and his "
        "common link came very close. By his own, stricter rule they are the same man more often, but still in a minority.",
        "2. **What did they weigh?** Mostly, the critics chose the version carried by better-graded students, by "
        "the student closest to the teacher, and by more independent lines. These are things they could count. "
        "But in more than a quarter of choices, none of those favoured the version they picked.",
        "3. **Does the later record side with them?** Look at the books written after a critic died: do their new, "
        "independent lines carry the version he preferred? Abū Ḥātim's choice was the minority when he died: "
        "two lines for the Thābit version, three for the other. Afterwards, five of six new lines carried his "
        "version. Across all such against-the-crowd verdicts, though, this is no more than what happens when the "
        "'preferred' version is picked by coin toss. The later record mostly continued whatever split existed at "
        "the critic's death. It agrees with him where he went with the majority, and not beyond.", "",
        *(plain_direction() if POST_HOC else []),
        "What this cannot show. A critic who memorised vast numbers of routes may have known chains that were "
        "only written down later, so this is not a test of foresight. The later books are a sample of what "
        "survived, and they leave out versions stopped at a companion. And a match between the critics and Ibn "
        "Ḥajar's grades is the tradition agreeing with itself. What the tests do show is that the critics were "
        "careful, consistent counters who knew where disagreements sat. Whether their firm verdicts fared better "
        "than their hesitant ones, the data are too thin to say."])


def post_hoc(H: dict) -> str:
    """§17, labelled post hoc (D217): added after the held-out scores were read, from the stored outputs; nothing here
    is scored or changes a scored number, and no model read anything for it."""
    P = load("post_hoc")
    return "\n".join([
        "Everything in this section was added after the held-out run, and none of it is scored. It uses the outputs "
        "already built (`python -m itibar.ilal.posthoc` writes [reports/ilal/tests/post_hoc.json]"
        "(ilal/tests/post_hoc.json)), changes no scored result, and needed no model readings.", "",
        "### 17.1 T3 without the verdicts that prefer a stopped version", "", stopped_post_hoc(), "",
        "### 17.2 T2's residual with the route ground turned round", "", residual_post_hoc(H), "",
        "### 17.3 T5 (a): joint and separate answers", "", t5a_post(P), "",
        "### 17.4 Which way the critics lean", "", direction_post(P), "",
        "### 17.5 T3 by defect and direction", "", t3_direction_post(P), "",
        "### 17.6 T3 on T2's residual", "", t3_residual_post(P)])


def stopped_post_hoc() -> str:
    rows = []
    for half in ("held_out", "development"):
        t = tab(half, "t3")
        if t.empty:
            continue
        s = T.t3_stats(t, None, ~stopped(t))
        rows.append([half.replace("_", "-"), n(s["n"]), n(s["n_against"]), est(s["excess"], "diff"),
                     est(s["beyond_placebo"], "diff")])
    return "\n".join([
        "T3 without the verdicts whose preferred version is stopped at a companion or successor, because the grouped "
        "corpus cannot carry such a version (final labels):", "",
        table(["half", "verdicts", "against the majority", "excess", "beyond the placebo, all"], rows), "",
        "The excess stays near zero, and neither interval excludes zero. The conclusion does not change."])


DIM_LABEL = {"raising": ("raised against stopped", "the stopped", "the raised"),
             "connection": ("connected against broken", "the broken", "the connected"),
             "length": ("shorter against longer", "the longer", "the shorter")}
DEFECT_DIM = {"raf_waqf": "raising", "wasl_irsal": "connection", "extra_narrator": "length"}


def kap(e: dict) -> str:
    return "–" if e.get("kappa") is None else f"κ {e['kappa']:.2f}"


def t5a_post(P: dict) -> str:
    rows = []
    for s in SETS:
        for h, name in (("held_out", "held-out"), ("both", "both halves")):
            x = P["t5a"][f"{s}:{h}"]
            rows.append([s, name, n(x["pooled"]["n"]), pct(x["share_joint"]),
                         f"{est(x['pooled'])}, {kap(x['pooled'])}", f"{est(x['joint'])}, {kap(x['joint'])}",
                         f"{est(x['separate'])}, {kap(x['separate'])}"])
    f = P["t5a"]["final:held_out"]
    return "\n".join([
        "Ibn Abī Ḥātim often asked his father and Abū Zurʿa together and recorded one answer for both («فقالا»), "
        "which the labels record as a verdict for each man. Pairs whose two verdicts quote the same words are joint "
        "answers; the rest are separate:", "",
        table(["labels", "half", "pairs", "joint", "pooled (§9)", "joint answers", "separate answers"], rows), "",
        f"The pooled figure counts joint answers as agreement by construction: one answer recorded twice cannot "
        f"disagree with itself. Separate answers were likely recorded more often when the two men differed, since "
        f"a disagreement is worth writing down twice and an agreement is not. So the separate rate, "
        f"{pct(f['separate']['point'])} on the held-out half, understates how often they agreed, and the pooled "
        f"{pct(f['pooled']['point'])} overstates it. The true rate lies between."])


def dcell(e: dict, minimum: int = 10) -> str:
    return "–" if not e or e.get("n", 0) < minimum else f"{pct(e['point'])} (n {n(e['n'])})"


def fig27(P: dict) -> str:
    """The critics' direction: the share of verdicts preferring the stopped, broken or longer version."""
    dims = list(DIM_LABEL)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.9), gridspec_kw={"width_ratios": [1, 1.25]})
    rows = []
    for k, s in enumerate(SETS):
        for i, d in enumerate(dims):
            e = P["direction"][s]["pooled"][d]
            rows.append({"panel": "label sets", "group": s, "dimension": d,
                         **{x: e.get(x) for x in ("point", "lo", "hi", "n")}})
            y = i + (k - 1) * 0.22
            a1.plot([e["lo"], e["hi"]], [y, y], color=SET_COL[s], lw=2)
            a1.plot([e["point"]], [y], "o", color=SET_COL[s], ms=4, label=s if i == 0 else None)
    a1.set_yticks(range(len(dims)), [f"{DIM_LABEL[d][0]}:\nprefers {DIM_LABEL[d][1]}" for d in dims])
    a1.set_title("All verdicts, both halves", fontsize=10, loc="left")
    # one neutral colour and a marker per critic, so the critics are not read as the label sets of the left panel
    critics = [("abu_hatim", "o"), ("abu_zura", "s"), ("bukhari", "^"), ("daraqutni", "D")]
    col = F.INK2
    for k, (c, mk) in enumerate(critics):
        for i, d in enumerate(dims):
            e = P["direction"]["final"]["by"][f"critic:{c}"][d]
            rows.append({"panel": "critics (final)", "group": c, "dimension": d,
                         **{x: e.get(x) for x in ("point", "lo", "hi", "n")}})
            if e.get("n", 0) < 10:
                continue
            y = i + (k - 1.5) * 0.18
            a2.plot([e["lo"], e["hi"]], [y, y], color=col, lw=2)
            a2.plot([e["point"]], [y], mk, color=col, ms=4.5, label=CRITIC[c] if i == 0 else None)
    a2.set_yticks(range(len(dims)), ["" for _ in dims])
    a2.set_title("By critic, final labels", fontsize=10, loc="left")
    for ax in (a1, a2):
        ax.axvline(0.5, color=GREY, lw=1, ls="--")
        ax.set_xlim(0, 1)
        ax.invert_yaxis()
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle("Which way the critics lean: the share of verdicts preferring the unimproved form (post hoc)",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    return save(fig, "fig27_ilal_direction", pd.DataFrame(rows))


def direction_post(P: dict) -> str:
    dims = list(DIM_LABEL)
    D = P["direction"]
    head = ["labels", "verdicts", *[f"{DIM_LABEL[d][0]}: prefers {DIM_LABEL[d][1]}" for d in dims]]
    rows = [[s, n(D[s]["n_verdicts"]), *[f"{est(D[s]['pooled'][d])} (n {n(D[s]['pooled'][d]['n'])})" for d in dims]]
            for s in SETS]
    by = D["final"]["by"]
    br = []
    for k in by:
        kind, val = k.split(":", 1)
        if kind == "critic" and max(by[k][d].get("n", 0) for d in dims) < 20:
            continue
        name = {"critic": lambda v: CRITIC.get(v, v), "work": lambda v: WORK.get(v, v),
                "confidence": lambda v: v, "half": lambda v: f"{v.replace('_', '-')} half",
                "chapter": lambda v: {"law": "law chapters", "rest": "other chapters",
                                      "unlinked": "case not linked (no chapter)"}[v]}[kind](val)
        br.append([kind, name, *[dcell(by[k][d]) for d in dims]])
    f = D["final"]["pooled"]
    moved = [d for d in dims if len({D[s]["pooled"][d]["point"] > 0.5 for s in SETS}) > 1]
    bk = by.get("critic:bukhari", {}).get("length", {})
    fl, ll = by["confidence:firm"], by["confidence:leaning"]
    return "\n".join([
        "Between two versions that differ by raising, by a connected or broken chain, or by an extra narrator, how "
        "often the critic preferred the stopped, the broken or the longer one. A verdict counts on a dimension when "
        "its preferred and rejected versions differ on it (a version partly stopped counts as neither raised nor "
        "stopped), so one verdict can count on more than one. Both halves; intervals by hadith:", "",
        table(head, rows), "",
        f"The critics prefer the stopped version {pct(f['raising']['point'], 0)} of the time and the broken one "
        f"{pct(f['connection']['point'], 0)}. Between a shorter and a longer chain they are close to even "
        f"({pct(f['length']['point'], 0)} for the longer)"
        + (f", and that answer moves between label sets: on the Claude labels the shorter is preferred slightly "
           f"more often ({pct(D['claude']['pooled']['length']['point'])})." if "length" in moved else ".")
        + " This fits the critics' own doctrine: a careless transmitter raises what was stopped and connects what "
        "was broken (he takes the well-trodden path), so the fuller form is the one to suspect.", "",
        f"![direction]({fig27(P)})", "",
        "By critic (at least 20 verdicts on some dimension), work, stated confidence, chapter and half, final "
        "labels; cells with fewer than 10 verdicts are left out:", "",
        table(["by", "", *[f"prefers {DIM_LABEL[d][1]}" for d in dims]], br), "",
        f"al-Bukhārī is the exception on length: he preferred the longer chain in {pct(bk.get('point'), 0)} of "
        f"{n(bk.get('n', 0))} verdicts. Leaning verdicts go further toward the broken and the longer version than "
        f"firm ones ({pct(ll['connection']['point'], 0)} against {pct(fl['connection']['point'], 0)}, and "
        f"{pct(ll['length']['point'], 0)} against {pct(fl['length']['point'], 0)}). Law and the other chapters "
        f"are alike, except that law verdicts prefer the stopped version somewhat more often "
        f"({pct(by['chapter:law']['raising']['point'], 0)} against {pct(by['chapter:rest']['raising']['point'], 0)})."])


def t3_direction_post(P: dict) -> str:
    X = P["t3_direction"]
    counts, tabs = [], {}
    for half in ("held_out", "development"):
        rows = []
        for defect, dim in DEFECT_DIM.items():
            x = X[half][defect]
            counts.append([half.replace("_", "-"), defect.replace("_", " "), n(x["verdicts"]),
                           n(x["no_horizon_line"]), n(x["cannot_hold"]), n(x["no_chain_other_form"])])
            for key, lab in (("all", "all"), ("unimproved", DIM_LABEL[dim][1]), ("improved", DIM_LABEL[dim][2])):
                a, h = x[key], x[f"{key}_holdable"]
                rows.append([defect.replace("_", " "), lab, n(a.get("n", 0)), est(a.get("beyond_placebo"), "diff"),
                             n(a.get("n_against", 0)), est(a.get("excess"), "diff"), n(h.get("n", 0)),
                             est(h.get("beyond_placebo"), "diff")])
        tabs[half] = rows
    hd = ["defect", "the critic preferred", "verdicts", "beyond the placebo", "against the majority", "excess",
          "holdable: verdicts", "holdable: beyond the placebo"]
    w = X["held_out"]["wasl_irsal"]["unimproved"]["excess"]
    wd = X["development"]["wasl_irsal"]["unimproved"]["excess"]
    r = X["held_out"]["raf_waqf"]
    e = X["held_out"]["extra_narrator"]
    return "\n".join([
        "The verdicts naming each defect, split by whether the critic preferred the unimproved form (stopped, broken, "
        "longer) or the improved one (raised, connected, shorter); `all` includes the few where the versions do "
        "not differ that way. *Holdable* leaves out the preferred versions the grouped corpus "
        "cannot hold. Verdicts with at least one new later line, final labels. Held-out half:", "",
        table(hd, tabs["held_out"]), "", "Development half:", "", table(hd, tabs["development"]), "",
        "Preferred versions with no line at the critic's horizon, all verdicts naming the defect. A stopped version "
        "never has a grouped chain: D211 gives it only chains of its own form, and grouped reports are raised. "
        "Broken and longer versions can be held (49% and 63% of the linked ones have a corpus chain), so when they "
        "have none, the record lacks them; their form does not exclude them:", "",
        table(["half", "defect", "verdicts", "no line at the horizon", "stopped: the corpus cannot hold it",
               "other forms with no chain at any date"], counts), "",
        "**What T3 can and cannot distinguish here.** T3 asks whether the lines written after a critic carry the "
        "version he preferred more often than chance would. It cannot say why. When the rejected version is the "
        "one transmission would favour (raised, connected, shorter), a later record that moves away from the "
        "critic fits two readings. Either he was wrong, or he was right and later transmitters raised, connected "
        "and shortened as they passed reports on, which is the change the critics themselves expected of careless "
        "men. The placebo does not separate these: it picks versions at random, so on average it carries none of "
        "the drift toward the improved form, and a critic who prefers the unimproved form falls below it under "
        "either reading. Three things follow:",
        f"- **Raised against stopped:** T3 is silent. Every held-out verdict preferring the stopped version has a "
        f"version the grouped corpus cannot hold, so none is left once those are set aside "
        f"({n(r['unimproved_holdable'].get('n', 0))} holdable). The −18 points of §7 measure the corpus, not "
        "the critics.",
        f"- **Connected against broken:** where the critic preferred the broken version, the later record moves "
        f"away from it beyond the placebo, and beyond it against the majority too (excess {est(w, 'diff')} points "
        f"held-out, {est(wd, 'diff')} development). This is the drift both readings predict; T3 cannot say whether "
        "the critics or the later record had it right.",
        f"- **Shorter against longer:** no drift either way (longer preferred: beyond the placebo "
        f"{est(e['unimproved'].get('beyond_placebo'), 'diff')}; shorter: {est(e['improved'].get('beyond_placebo'), 'diff')}). "
        "Here the later record neither punishes nor rewards the critics' choice."])


def t3_residual_post(P: dict) -> str:
    X = P["t3_residual"]
    rows = []
    for key, name in (("final:held_out", "final, held-out"), ("final:development", "final, development"),
                      ("claude:held_out", "Claude, held-out"), ("codex:held_out", "Codex, held-out")):
        if key not in X:
            continue
        x = X[key]["fixed"]
        for g, lab in (("residual", "no counted ground"), ("explained", "some ground")):
            a, h = x[g], x[f"{g}_holdable"]
            share = x[f"against_share_{g}"]
            rows.append([name, lab, n(a.get("n", 0)), pct(share, 0), est(a.get("beyond_placebo"), "diff"),
                         est(a.get("excess"), "diff"), n(h.get("n", 0)), est(h.get("beyond_placebo"), "diff")])
    fz = X["final:held_out"]["frozen"]
    fx = X["final:held_out"]["fixed"]
    return "\n".join([
        "The verdicts whose preferred version no counted ground favours (T2's residual: not more lines, a better "
        "grade, the special student, the townsman or the unfamiliar route, flags read as booleans), against those "
        "some ground explains. Verdicts with at least one new later line; *holdable* leaves out preferred versions "
        "the grouped corpus cannot hold, which no ground can favour because they have no lines:", "",
        table(["labels, half", "the preferred version has", "verdicts", "against the majority", "beyond the placebo",
               "excess", "holdable: verdicts", "holdable: beyond the placebo"], rows), "",
        "This is the closest the data come to asking whether the critics knew something beyond counting. If they "
        "did, the verdicts our counts cannot explain should be followed by more later agreement than chance. They "
        f"are not, or not measurably: beyond the placebo {est(fx['residual_holdable']['beyond_placebo'], 'diff')} "
        f"points against {est(fx['explained_holdable']['beyond_placebo'], 'diff')} for the explained verdicts "
        "(holdable, final, held-out). The intervals overlap, and the residual one includes zero. With the frozen "
        f"residual's definition the holdable residual verdicts are "
        f"{est(fz['residual_holdable']['beyond_placebo'], 'diff')}. The "
        "excess column has little room to move here: more than half the residual verdicts go against the "
        "majority, so within them the placebo's minority picks are mostly the critics' own. Beyond the placebo is "
        "the informative figure."])


def plain_direction() -> list[str]:
    """The post hoc direction finding and the T3 split, worked through tk:0081, for the plain-words section."""
    P = load("post_hoc")
    f = P["direction"]["final"]["pooled"]
    X = P["t3_direction"]["held_out"]
    w = X["wasl_irsal"]["unimproved"]
    e = X["extra_narrator"]["unimproved"]
    return [
        "*Added after the scored run (§17).* **Which way did they lean?** When two versions differed only in "
        f"whether the report was raised to the Prophet or stopped at a companion, the critics chose the stopped "
        f"one {pct(f['raising']['point'], 0)} of the time. When one chain was connected and the other broken, they "
        f"chose the broken one {pct(f['connection']['point'], 0)} of the time. They suspected the fuller, "
        "neater version, because a careless transmitter tends to tidy a report up. Take al-Tirmidhī's case 81. "
        "Wuhayb transmitted a report with an unnamed man in the chain; Mālik and others had it without him. "
        "al-Bukhārī leaned toward Wuhayb's longer chain. When he died, one independent line carried it against "
        "seven. All sixteen lines written later carry the shorter chain. So the later record moved away from him. "
        "But that is what we would see if he was wrong, and also what we would see if he was right and later "
        "transmitters dropped the unnamed man as they went. The later record cannot tell those apart.", "",
        "Splitting T3 by direction shows where this matters. Where a critic preferred a broken chain over a "
        f"connected one, later lines moved away from his choice by more than chance would ("
        f"{abs(100 * w['beyond_placebo']['point']):.0f} points). That is the tidying both readings expect. Where he preferred a longer chain, as al-Bukhārī did "
        "here, there is no pattern across cases ("
        + ("within a point of chance" if abs(e['beyond_placebo']['point']) < 0.01
           else f"{pts(e['beyond_placebo']['point'], 0)} points against chance") + "), so case 81 is one "
        "case, not a trend. For stopped versions the corpus is silent: it only records reports raised to the "
        "Prophet.", ""]


def residual_post_hoc(H: dict) -> str:
    """T2's residual with the route ground pointing the same way as its pick (the unfamiliar route)."""
    t = tab("held_out", "t2")
    if t.empty:
        return ""
    f = lambda c: t[c].to_numpy(float)
    tp = t["p_trodden"].map(T.flag).to_numpy(bool)
    tr = t["r_trodden"].map(T.flag).to_numpy(bool)
    cp = t["p_city"].map(T.flag).to_numpy(bool)
    cr = t["r_city"].map(T.flag).to_numpy(bool)
    base = (f("p_h") > f("r_h")) | (np.nan_to_num(f("p_grade"), nan=99) < np.nan_to_num(f("r_grade"), nan=99)) | \
           (np.nan_to_num(f("p_special"), nan=-1) > np.nan_to_num(f("r_special"), nan=-1)) | (cp & ~cr)
    b = T.Boot(t["key"])
    frozen = t["favoured"].to_numpy(bool)
    odd = int((frozen != (base | (tp & ~tr))).sum())
    e = {k: T.ed(T.share_est(b, ~x)) for k, x in (("frozen", frozen), ("unfamiliar", base | (~tp & tr)),
                                                    ("none", base))}
    gap = 100 * abs(e["frozen"]["point"] - e["unfamiliar"]["point"])
    return "\n".join([
        "**T2's residual, post hoc.** The frozen code's residual counts the familiar route as a ground for the "
        "preferred version; the pick it sits beside counts the unfamiliar one. Held-out half, final labels:", "",
        table(["the route ground in the residual", "pairs no ground explains"],
              [["the familiar route (frozen, §6)", est(e["frozen"])], ["the unfamiliar route", est(e["unfamiliar"])],
               ["left out", est(e["none"])]]), "",
        f"The direction moves the residual by {gap:.1f} points; about a quarter of choices stay unexplained either "
        "way. The frozen row is the stored one"
        + (f": in {odd} pairs the frozen code read a route or townsman flag held as a numpy boolean as unflagged "
           "(it tested `x is True`), which the stored table no longer shows. `tests.py` now reads both kinds "
           "(D217); the held-out results stay as stored." if odd else ".")])


def build() -> str:
    H, D = load("held_out"), load("development")
    parts = [
        "# The critics' case files: do the verdicts track the record?", "",
        "The books of ʿilal are the early hadith critics' casebooks. This bucket reads four of them as an answer "
        "key: al-Dāraquṭnī's ʿIlal and Tatabbuʿ, Ibn Abī Ḥātim's ʿIlal (his father Abū Ḥātim and Abū Zurʿa), and "
        "al-Tirmidhī's al-ʿIlal al-kabīr (largely al-Bukhārī). Part 1 segmented and labelled them in two model "
        "families and adjudicated the labels. This part resolves the names, links each case to its report, maps the "
        "corpus chains onto the critic's versions, and runs the tests. The plan, predictions and gates were "
        "committed first ([reports/ilal_predictions.md](ilal_predictions.md)); the brief is "
        "[docs/prompts/ilal.md](../docs/prompts/ilal.md). Scores come from the held-out half, run once with frozen "
        "code ([reports/ilal/tests/frozen.json](ilal/tests/frozen.json)). The final labels are the headline; the "
        "Claude and Codex labels are run beside them. When later evidence leans away from a verdict, it is said "
        "so, and never that the critic was wrong.", "",
        "## Scorecard (held-out half)", "", scorecard(H), "",
        "## In plain words", "", plain_words(), "",
        "## 1. Sources and labels", "", inventory(), "",
        "## 2. Names and links", "", names_links(), "",
        "## 3. The chains under each version", "", mapping_section(H, D), "",
        "## 4. Gates", "", gates(D), "",
        "## 5. T1: is the critic's pivot the network's common link?", "", t1_section(H), "",
        "## 6. T2: how did they decide?", "", t2_section(H), "",
        "## 7. T3: does the later record side with the verdicts?", "", t3_section(H, D), "",
        "## 8. T4: do our tools see the wording defects the critics named?", "", t4_section(H), "",
        "## 9. T5: the critics against each other", "", t5_section(H), "",
        "## 10. T6: trusted against distrusted lines in trees of the same shape", "", t6_section(H), "",
        "## 11. T7: the replication set", "", t7_section(), "",
        "## 12. Robustness", "", robustness(H), "",
        "## 13. The development half", "", development(D), "",
        "## 14. Cases end to end", "", cases_section(), "",
        "## 15. What these tests cannot show", "",
        "- \"Later\" means written down after the critic died, in books sampled independently of his. It does not "
        "mean unknown to him. T3 asks whether the written record lines up with his verdict, not whether he "
        "foresaw it.",
        "- The grouped corpus records reports raised to the Prophet. Versions stopped at a companion live in the "
        "supplemental chains, at settled positions only (D200), so raised-against-stopped disputes are seen through "
        "a narrow window.",
        "- Grades, the special-student fallback and the blame counts come from one tradition. Agreement among them "
        "is coherence, not independent proof.",
        "- The label sets were not checked against a hand reading (the gold is deferred). Three sets agreeing is "
        "agreement between readers, not with the text.",
        "- T7 rests on one encoded study, from its author's summary.", "",
        "## 16. Model readings and reproducibility", "",
        "Steps 3-9 are code. One step needed a model to read Arabic: the 50-link gold (step 4), read once by Claude "
        "(claude-opus-5-5) in this session, 50 readings, recorded in `labels/ilal/link_gold.jsonl`. No subagent "
        "was used, and nothing was re-read. T7's encoding was read from an English summary, not from Arabic.", "",
        "    make ilal          # names, links, mapping, the development tests, the replication set, this report",
        "", "Outputs: `out/ilal/` (`cases`, `versions`, `verdicts`, `names`, `links`, `version_chains`, `tests/`); "
        f"DECISIONS D208-{'D217' if POST_HOC else 'D216'}.", ""]
    if POST_HOC:
        parts += ["## 17. Post hoc", "", post_hoc(H), ""]
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> None:
    from itibar.ilal.sayings import TITLE
    existing = OUT.read_text() if OUT.exists() else ""
    appendix = TITLE + existing.split(TITLE, 1)[1] if TITLE in existing else ""
    OUT.write_text(build() + ("\n" + appendix if appendix else ""), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
