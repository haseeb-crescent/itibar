"""reports/answer_key.md, its odds table and its data, from the stored results. Every number on the page is filled in
from them: `page.md` holds the words, with `{half:file>path|format}` where a number goes and `[[name]]` for a table."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from itibar import paths
from itibar.answer_key import base, odds, reach, score

PAGE = Path(__file__).with_name("page.md")
OUT = paths.REPORTS_DIR / "answer_key.md"
DATA = paths.REPORTS_DIR / "answer_key"
FILES = ("citations", "words", "dating", "borrowing", "booklet", "reach", "marks", "strands")
NAMES = {"malik": "Mālik (179)", "ismail_b_jafar": "Ismāʿīl b. Jaʿfar (180)", "shafii": "al-Shāfiʿī (204)",
         "tayalisi": "al-Ṭayālisī (204)", "abd_al_razzaq": "ʿAbd al-Razzāq (211)", "humaydi": "al-Ḥumaydī (219)",
         "ibn_abi_shayba": "Ibn Abī Shayba (235)", "ahmad": "Aḥmad b. Ḥanbal (241)", "ibn_wahb": "Ibn Wahb (197)",
         "mamar": "Maʿmar (154)", "ishaq_b_rahawayh": "Isḥāq b. Rāhawayh (238)", "said_b_mansur": "Saʿīd b. Manṣūr (227)",
         "ibn_al_mubarak": "Ibn al-Mubārak (180)"}


def collect() -> dict:
    """Everything the page reads, from the runs' output folder."""
    d = base.out_dir()
    r = {h: {f: json.loads((d / h / f"{f}.json").read_text(encoding="utf-8")) for f in FILES} for h in ("A", "B", "both")}
    r["both"]["per_book"] = json.loads((d / "both" / "per_book.json").read_text(encoding="utf-8"))
    return r


def pct(x, k=0) -> str:
    if x is None:
        return "–"
    v = round(100 * x, k)
    return f"{v:.{k}f}%" if k or v or not x else "<1%"


def share(x: dict, k=0) -> str:
    """A rate with its interval: 69% (67–70)."""
    v, lo, hi = score.figure(x)
    if v is None:
        return "–"
    if abs(lo) == score.INF or abs(hi) == score.INF:
        return pct(v, k)
    return f"{pct(v, k)} ({100 * lo:.{k}f}–{100 * hi:.{k}f})"


def points(x: dict) -> str:
    v, lo, hi = score.figure(x)
    f = lambda z: f"{100 * z:+.0f}".replace("-", "−")  # noqa: E731
    return "–" if v is None else f"{f(v)} ({f(lo)} to {f(hi)})"


def times(x: dict) -> str:
    v, lo, hi = score.figure(x)
    return "–" if v is None else f"{v:.1f} ({lo:.1f} to {'no limit' if hi == score.INF else f'{hi:.1f}'})"


FORMATS = {"pct": pct, "pct1": lambda x: pct(x, 1), "n": lambda x: f"{x:,}", "ci": share, "pts": points, "times": times,
           "x": lambda x: f"{x:.1f}", "num": lambda x: f"{x:.2f}", "int": lambda x: f"{x:.0f}",
           "abs": lambda x: f"{abs(100 * x):.0f}", "less": lambda x: pct(1 - x)}


def table(head: list[str], rows: list[list], right: int = 1) -> str:
    """A markdown table; columns from `right` on are set to the right."""
    rule = ["---" if i < right else "---:" for i in range(len(head))]
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in [head, rule, *rows])


def tables(r: dict) -> dict[str, str]:
    c, w, d, b = (r["both"][k] for k in ("citations", "words", "dating", "borrowing"))
    out = {}

    def fig(v):
        return "–" if v is None else f"{v:.2f}"
    rows = []
    for x, a in zip(score.score(r["B"]), score.score(r["A"])):
        rows.append([x["id"], x["what"], fig(x["figure"]) + f" ({fig(x['low'])} to {fig(x['high'])})", fig(a["figure"]),
                     *(x.get(k, "") for k in ("S", "R", "C"))])
    rows[-1][-3:] = [f"measure: {score.score(r['B'])[-1]['measure']}", "", ""]
    x, a = (score.score(r[h], [score.MATCHED])[0] for h in "BA")
    rows.insert(1, [f"*{x['id']}*", f"*{x['what']} (added later, not scored)*",
                    fig(x["figure"]) + f" ({fig(x['low'])} to {fig(x['high'])})", fig(a["figure"]),
                    *(f"*{x[k]}*" for k in ("S", "R", "C"))])
    out["scores"] = table(["", "what", "half B, scored", "half A", "S", "R", "C"], rows, 2)

    rows = [[x["id"], x["what"], fig(x["figure"]) + f" ({fig(x['low'])} to {fig(x['high'])})", fig(a["figure"]), x["S"], x["R"]]
            for x, a in zip(*(score.score(r[h], score.LINES_2) for h in "BA"))]
    out["scores_2"] = table(["", "what", "half B, scored", "half A", "S", "R"], rows, 2)

    fp, marks = c["fellow_pupils"], r["both"]["marks"]
    full = lambda a: pct(marks[a]["as_cited"]["rate"]) if marks[a]["full"] else "–"  # noqa: E731
    rows = []
    for a in base.authors("whole"):
        x = c["authors"][a]
        s = x["sayings_by_students"]
        rows.append([NAMES[a], f"{x['all']['n']:,}", pct(x["all"]["rate"]), full(a), pct(x["theme"]["rate"]),
                     pct(x["without_transmitters"]["rate"]), pct(fp["matched_without_transmitters"][a]),
                     *(pct(s[k]["rate"]) for k in ("1", "2", "3+"))])
    x = c
    rows.append(["**all eight**", f"{x['pooled']['n']:,}", share(x["pooled"]), "", pct(x["theme_same_teacher"]["rate"]),
                 share(x["without_transmitters"]), pct(fp["matched_without_transmitters"]["pooled"]), "", "", ""])
    out["authors"] = table(["author (death, AH)", "citations", "check out", "full marks", "theme and teacher",
                            "without his transmitters",
                            "fellow pupils of the same teachers", "sayings with 1 student", "2", "3 or more"], rows)
    out["partial"] = table(["author (death, AH)", "citations", "check out", "full marks", "theme and teacher"],
                           [[NAMES[a], f"{x['all']['n']:,}", share(x["all"]), full(a), pct(x["theme"]["rate"])]
                            for a in base.authors("partial") for x in [c["authors"][a]]])
    rows = []
    for a, x in marks.items():
        note = ("one book, so it cannot be done" if not x["full"] else
                "versions of one book" if a == "malik" else "different works, so no ceiling")
        rows.append([NAMES[a], x["books"], pct(x["score"]["rate"]), full(a), pct(x["score_by_saying"]["rate"]),
                     pct(x["full"]["rate"]) if x["full"] else "–", note])
    out["full_marks"] = table(["author (death, AH)", "his books here", "score, by chain", "full marks, by chain",
                               "score, by saying", "full marks, by saying", ""], rows)

    h, by = c["held_fixed"]["all"], c["by"]
    rows = []
    for label, col, k, eff in (
            ("**Students of the author:** 3 or more", "students", "3+", None), ("2", "students", "2", "two_students"),
            ("1", "students", "1", "one_student"), ("**Weakest man between:** trusted", "band", "trusted", None),
            ("ṣadūq", "band", "saduq", "saduq"), ("weak or unknown", "band", "weak", "weak"),
            ("abandoned or accused", "band", "abandoned", "abandoned"),
            ("**Later book:** up to 261 AH", "age", "to 261", None), ("262–360", "age", "262-360", "from_262_to_360"),
            ("after 360", "age", "after 360", "after_360"),
            ("**Juynboll's common link:** through him", "place", "through", None), ("around him", "place", "around", "around")):
        rows.append([label, f"{by[col][k]['n']:,}", share(by[col][k]), "the rest are set against this" if eff is None
                     else points(h[eff])])
    out["predictors"] = table(["", "citations", "check out", "points, the rest held fixed"], rows)

    f = c["failures"]
    words = {"other_teacher": "his book has the saying, but from another teacher",
             "same_theme": "his book has the theme from that teacher, in another saying",
             "other_recension": "al-Jawharī's collection from twelve other recensions has it",
             "critic": "a critic rejected the chain", "oddity_book": "it is in a list of odd reports",
             "unexplained": "nothing here explains it"}
    out["reasons"] = table(["the first that holds", "all eight", "Mālik"],
                           [[words[k], pct(f["reasons"][k], 1), pct(f["malik"][k], 1)] for k in words])

    ww, rows = c["well_worn"], []
    for k, label in (("trusted", "trusted"), ("saduq", "ṣadūq"), ("weak", "weak or unknown"), ("abandoned", "abandoned or accused")):
        rows.append([label, share(ww["all"]["top_by_band_fail"][k]), share(ww["where_it_checks_out"][k])])
    out["well_worn"] = table(["weakest man between", "told by one student, not in his book", "in his book"], rows)

    rows = []
    for k, label in (("1", "1"), ("2", "2"), ("3-4", "3 or 4"), ("5-9", "5 to 9"), ("10+", "10 or more")):
        x, y = w["rebuilt"]["all"]["by_students"][k], w["rebuilt"]["fellow_pupils"]["by_students"][k]
        rows.append([label, f"{x['n']:,}", f"{x['median']:.2f} ({x['low']:.2f}–{x['high']:.2f})",
                     f"{w['rebuilt']['without_transmitters']['by_students'][k]['median']:.2f}",
                     f"{y['median']:.2f}"])
    out["rebuilt"] = table(["students", "sayings", "likeness to the book", "without his transmitters",
                            "rebuilt from fellow pupils instead"], rows)

    out["curve"] = table(["at least this much of the wording differs", "two versions of one book",
                          "two fellow pupils' own books", "times likelier"],
                         [[pct(x["difference"]), pct(x["same_book"]), pct(x["separate"]), f"{x['ratio']:.1f}"]
                          for x in w["curve"] if x["difference"] in (.05, .1, .2, .3, .4, .5, .6, .7, .8)])

    rows = []
    for books, lab in (("juynboll_sources", "his books"), ("all", "every later book")):
        for rule, name in odds.RULES.items():
            x = d["180"][f"{books}/{rule}/in_six"]
            rows.append([name[0].upper() + name[1:], lab, share(x["silent"]), pct(x["right"]["rate"]), pct(x["late"]["rate"], 1),
                         share(x["right_where_named"]), pct(x["companion_where_named"]["rate"]),
                         pct(x["right_where_below_companion"]["rate"])])
    out["dating"] = table(["rule", "books", "names nobody", "right", "too late", "right where it names a man",
                           "of those, a companion", "right below the companion"], rows, 2)

    x, rows = d["silence_as_evidence"], []
    for size in ("1", "2", "3-4", "5-9", "10-19", "20+"):
        a, s = x["juynboll"]["by_chains"][size], x["strands"]["by_chains"][size]
        rows.append([size.replace("-", " to ").replace("20+", "20 or more"), f"{a['in_an_early_book']['n']:,}",
                     *(pct(z[k]["rate"]) for z in (a, s) for k in ("in_an_early_book", "in_none"))])
    out["silence"] = table(["chains in his books", "sayings from early books", "Juynboll silent: in an early book", "in none",
                            "the earlier link silent: in an early book", "in none"], rows)

    rows = []
    for k, label in (("juynboll_sources", "the books Juynboll used"), ("all", "every later book")):
        x = r["both"]["strands"][k]
        rows.append([label, *(share(x[y]) for y in ("in_the_book", "not_in_the_book")),
                     *(pct(x[y]["rate"]) for y in ("checks_if_lone", "checks_if_not"))])
    out["strands"] = table(["books opened", "saying in the early book: lone strands", "not in it: lone strands",
                            "lone strands that check out", "other lines that do"], rows)

    rows = []
    for t, name in odds.TAUGHT.items():
        x = r["both"]["reach"][t]
        rows.append([f"**From {name}**", *(f"{x[k]:,} {k.split('_')[-1]}" for k in ("sayings", "baseline_sayings", "themes",
                                                                                 "baseline_themes"))])
        for scope in reach.SCOPES[t]:
            y = x[scope]
            rows.append([odds.WHERE[scope], *(z for lv in ("saying", "theme")
                                              for z in (share(y[lv]["his"]), pct(y[lv]["baseline"]["rate"])))])
    out["reach"] = table(["who else has it from him", "Mālik's sayings from him", "his other sayings",
                          "Mālik's themes from him", "his other themes"], rows)

    x = r["both"]["reach"]["informant"]["by_companion"]["any_book"]
    out["informant"] = table(["", "comparisons", "sayings", "they name the same man", "by chance"],
                             [[label, x[k]["same"]["n"], x[k]["same"]["sayings"], share(x[k]["same"]), share(x[k]["chance"])]
                              for k, label in (("all", "every shared saying"),
                                               ("open", "only companions for whom al-Zuhrī had several sources"))])

    v, rows = b["by_hub_versions"], []
    for k, label in (("1-2", "1 or 2"), ("3-9", "3 to 9"), ("10+", "10 or more")):
        rows.append([label, share(v[k]["real_borrowings"], 1), share(v[k]["fellow_pupils"], 1)])
    rows.append(["**all**", share(b["flagged"]["real_borrowings"], 1), share(b["flagged"]["fellow_pupils"], 1)])
    out["borrowing"] = table(["other versions told from the man", "did come through him: flagged",
                              "fellow pupil's own book: flagged"], rows)

    keep = ("cite.all", "cite.all_by_saying", "cite.no_transmitters", "cite.band.trusted", "cite.band.weak", "cite.band.abandoned",
            "cite.students.1", "cite.students.3+", "cite.students.1.abandoned", "cite.students.3+.abandoned",
            "lone.malik.all", "lone.malik.trusted_only", "lone.the_other_seven.all", "lone.the_other_seven.trusted_only",
            "cite.common_link.through", "cite.common_link.around", "cite.age.to_261", "cite.age.after_360",
            "cite.critic.checks_if_rejected", "cite.critic.checks_if_not", "well_worn.trusted", "well_worn.weak",
            "well_worn.abandoned", "words.rebuilt.1", "words.rebuilt.3+", "words.differ.0.2", "words.differ.0.5",
            "dating.juynboll.juynboll_sources.silent", "dating.juynboll.juynboll_sources.right",
            "dating.juynboll.all.silent", "dating.juynboll.all.right", "dating.juynboll_strict.juynboll_sources.silent",
            "dating.juynboll_strict.juynboll_sources.right", "dating.itibar.all.right_below", "dating.strands.juynboll_sources.silent",
            "dating.strands.juynboll_sources.right", "dating.strands.juynboll_sources.right_below",
            "silence.juynboll", "silence.juynboll.10-19", "silence.strands", "silence.strands.3-4",
            "strands.juynboll_sources.lone", "strands.all.lone", "borrow.flag",
            "borrow.flag.10+")
    o = {x["id"]: x for x in odds.rows(r)}
    rows, last = [], None
    for k in keep:
        x = o[k]
        rate = share(x) if x["low"] is not None else pct(x["rate"])
        rows.append([x["rule"][0].upper() + x["rule"][1:] if x["rule"] != last else "", x["condition"], x["meaning"], rate,
                     f"{pct(x['against'])}: {x['against_meaning']}" if x["against"] is not None else "",
                     "" if x["ratio"] is None else f"{x['ratio']:.{2 if x['ratio'] < 1 else 1}f}"])
        last = x["rule"]
    out["odds"] = table(["rule", "condition", "what is counted", "how often", "compared with", "times likelier"], rows, 3)

    hand = {"1": ("al-Bukhārī", 416, 29), "2": ("Muslim", 352, 19)}
    rows = []
    for k, (name, n, gone) in hand.items():
        x = r["both"]["per_book"]["malik"][k]
        rows.append([name, f"{n - gone} of {n}: {pct(1 - gone / n)}", pct(x["checks"]["rate"]), pct(x["saying_held"]["rate"]),
                     pct(x["theme_held"]["rate"])])
    out["hand_count"] = table(["sayings told from Mālik in", "in a printed *Muwaṭṭaʾ*, counted by hand", "check out here",
                               "saying from any teacher", "theme"], rows)
    return out


def fill(text: str, r: dict) -> str:
    t = tables(r)

    def number(m):
        half, path, fmt = m.group(1), m.group(2), m.group(3)
        return FORMATS[fmt](score.get(r[half], path))
    text = re.sub(r"\{(A|B|both):([^}]+)\|(\w+)\}", number, text)
    text = re.sub(r"^\[\[(\w+)\]\]$", lambda m: t[m.group(1)], text, flags=re.M)
    left = re.findall(r"\{(?:A|B|both):[^}]*\}|\[\[\w+\]\]", text)
    if left:
        raise ValueError(f"not filled in: {left}")
    return text


def stored() -> dict:
    return json.loads((DATA / "results.json").read_text(encoding="utf-8"))


def main(check: bool = False) -> None:
    """Take the runs' results into the repository and write the page; --check rewrites nothing and compares the page
    with the committed results."""
    if check:
        if OUT.read_text(encoding="utf-8") != fill(PAGE.read_text(encoding="utf-8"), stored()):
            sys.exit(f"{OUT} is not what the committed results and {PAGE.name} give")
        return
    DATA.mkdir(parents=True, exist_ok=True)
    r = collect()
    (DATA / "results.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    odds.write(odds.rows(r), DATA / "odds.csv")
    OUT.write_text(fill(PAGE.read_text(encoding="utf-8"), r), encoding="utf-8")
    print(f"wrote {OUT}, {DATA / 'odds.csv'}, {DATA / 'results.json'}")
