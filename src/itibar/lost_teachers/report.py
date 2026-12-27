"""reports/lost_teachers.md and reports/lost_teachers/answer_sheets.md, from the committed results. `page.md` holds the
words, with `{half:path|format}` where a number goes and `[[name]]` for a table."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from itibar import paths
from itibar.answer_key.report import FORMATS, pct, share, table
from itibar.answer_key.score import figure, score
from itibar.lost_teachers import tally

PAGE = Path(__file__).with_name("page.md")
OUT, HOME = paths.REPORTS_DIR / "lost_teachers.md", paths.REPORTS_DIR / "lost_teachers"
RESULTS, SHEETS = HOME / "data" / "results.json", HOME / "answer_sheets.md"
SMALL = 0.02        # below this a figure is printed with three places
KINDS = {"papyrus": "Papyri", "booklet": "Booklets by these teachers", "collection": "Collections made by others"}
PERIODS = ("died by 130", "died 131 to 170", "died 171 to 215")
LEVEL = {"later": "a later man", "companion": "a companion", "prophet, broken": "the Prophet, broken", "prophet": "the Prophet, whole"}
READING = {"completed": "the missing man is there", "raised": "the words are the Prophet's", "another road": "like words by another road",
           "same place": "stands at the same place", "cannot tell": "cannot be told", "lower": "stands lower"}


TYPED = "../labels/lost_teachers/sheets"


def typed(sheet: str, no: str, line: int, label: str | None = None) -> str:
    """A link that opens the transcription at this report."""
    return f"[{label or no}]({TYPED}/{sheet}.yaml#L{line})"


def anchor(heading: str) -> str:
    """The name GitHub gives a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def get(r, path: str):
    for k in path.split(">"):
        r = r[int(k)] if isinstance(r, list) else r[k]
    return r


def num(x, places: int = 2) -> str:
    return "–" if x is None else f"{x:.{places}f}".replace("-", "−")


def signed(x, places: int = 2) -> str:
    if x is None:
        return "–"
    t = f"{x:+.{places}f}".replace("-", "−")
    return t[1:] if not float(t.replace("−", "-")) else t


def span(x: dict, f=num) -> str:
    """0.72 (0.66 to 0.78)."""
    v, lo, hi = figure(x)
    k = 3 if v is not None and abs(v) < SMALL else 2
    return "–" if v is None else f(v, k) if lo is None else f"{f(v, k)} ({f(lo, k)} to {f(hi, k)})"


def of(x: dict) -> str:
    """4 of 14 (29%)."""
    return "–" if x["rate"] is None else f"{round(x['rate'] * x['n']):,} of {x['n']:,} ({pct(x['rate'])})"


FORMATS = FORMATS | {"span": span, "gap": lambda x: span(x, signed), "of": of, "abs3": lambda x: num(abs(x), 3), "num": num, "signed": lambda x: signed(x, 3 if abs(x) < SMALL else 2), "out": lambda x: f"{100 * x:.0f}", "out1": lambda x: f"{100 * x:.1f}"}


def _scores(rows, half_a=None) -> str:
    body = []
    for i, x in enumerate(rows):
        k = 3 if abs(x["figure"]) < SMALL else 2
        a = [num(half_a[i]["figure"], k)] if half_a else [f"{x['n']:,}"]
        body.append([x["id"], x["what"], f"{num(x['figure'], k)} ({num(x['low'], k)} to {num(x['high'], k)})", *a, *(x.get(k, "") for k in ("S", "R", "C", "method"))])
    return table(["", "what", "half B, scored" if half_a else "result", "half A" if half_a else "reports", "S", "R", "C", "the method"], body, 2)


def _climb(r: dict, kind: str) -> str:
    rows = []
    for k in r["B"]["climb"][f"{kind}_saying"]["checks"]:
        cells = [k[0].upper() + k[1:] if k != "all three" else "Different cities, neither passes on from the other, measure silent"]
        cells[0] = "**Every pair**" if k == "all" else cells[0]
        for h in "BA":
            x = r[h]["climb"][f"{kind}_saying"]["checks"][k]
            cells += [x["sayings"], share(x["nearer"]), span(x["gap"], signed)] if x.get("nearer") else ["–"] * 3
        rows.append(cells)
    for label, unit in (("**By theme**", "theme"),):
        cells = [label]
        for h in "BA":
            x = r[h]["climb"][f"{kind}_{unit}"]["checks"]["all"]
            cells += [x["sayings"], share(x["nearer"]), span(x["gap"], signed)]
        rows.append(cells)
    cells = ["**Length, links and number of students held fixed**"]
    for h in "BA":
        x = r[h]["climb"][f"{kind}_saying"]["evened"]
        cells += [x["sayings"], "–", span(x, signed)]
    rows.append(cells)
    return table(["", "sayings, half B", "same teacher nearer", "gap", "sayings, half A", "same teacher nearer", "gap"], rows)


def tables(r: dict) -> dict[str, str]:
    b, out = r["both"], {}
    out["scores_1"] = _scores(score(r["B"], tally.PART_1), score(r["A"], tally.PART_1))
    out["scores_3"] = _scores(score(r["B"], tally.PART_3), score(r["A"], tally.PART_3))
    for k in KINDS:
        out[f"scores_2_{k}"] = _scores([x for x in b["scores"] if x["kind"] == k])

    t = r["B"]["trial"]
    names = {"died by 130": "died by 130", "died 131 to 170": "131 to 170", "died 171 to 215": "171 to 215"}
    out["periods"] = table(["teachers who", "sayings", "rebuilt", "answer key's vote", "one other student, on average", "rebuilt from fellow pupils", "beats that average"],
                           [[names[p], f"{x['likeness']['n']:,}", *(num(x[c]["median"]) for c in ("likeness", "old", "single", "fellows")), pct(x["beats"]["rate"])]
                            for p in PERIODS for x in [t["by_period"][p]]] +
                           [["*al-Zuhrī alone (124)*", f"{t['zuhri']['likeness']['n']:,}", *(num(t["zuhri"][c]["median"]) for c in ("likeness", "old", "single", "fellows")), ""]])
    out["differences"] = table(["out of 100 words of the hidden student", "the same", "a stock swap", "another word in its place", "only he has it"],
                               [[names[p], *(f"{100 * t['kinds_of_difference'][p][c]:.0f}" for c in ("same", "swap", "other", "only_hidden"))] for p in PERIODS])
    ways = [w for w in b["ways"] if "forgiven" not in w["way"] and w["way"] != "sayings"]
    out["ways"] = table(["way of rebuilding (half A)", "surviving books", "died by 130", "131 to 170", "171 to 215"],
                        [[w["way"][0].upper() + w["way"][1:], *(num(w[f"{c}: median"]) for c in ("authors, against the book", *PERIODS))] for w in ways])

    rows = []
    for k, label in KINDS.items():
        g = b["sheets"][k]
        rows.append([label, f"{g['n']:,}", share(g["found"]), pct(g["found_by_eye"]["rate"]), pct(g["found_anywhere"]["rate"])])
    out["found"] = table(["", "reports", "later books have it from him", "with near matches read by eye", "have it from anybody"], rows)
    out["levels"] = table(["later books have it from him, when the sheet's chain reaches", *(LEVEL[z] for z in ("prophet", "prophet, broken", "companion", "later"))],
                          [[label, *(of(b["sheets"][k]["found_by_level"][z]) for z in ("prophet", "prophet, broken", "companion", "later"))] for k, label in KINDS.items()])
    rows = []
    for k, label in KINDS.items():
        g = b["sheets"][k]
        rows.append([label, f"{g['likeness']['n']:,}", num(g["likeness"]["rate"]), num(g["single"]["rate"]),
                     f"{num(g['with_fellows']['rate'])} / {num(g['fellows']['rate'])} ({g['fellows']['n']})", num(g["other_sayings"]["rate"]), pct(g["inside"]["rate"]),
                     f"{pct(g['same_name']['rate'])} / {pct(g['name_chance']['rate'])} ({g['name_chance']['n']})"])
    out["closeness"] = table(["", "found", "rebuilt text", "one student, on average", "rebuilt / from fellow pupils (reports)", "his other sayings",
                              "in the printed range", "same source / by chance (reports)"], rows)

    rows = []
    for s in b["by_sheet"]:
        rows.append([f"{s['title'].split(':')[0] if s['kind'] in ('papyrus', 'yardstick') else s['title']}", s["teacher"], s["written"], of(s["found"]),
                     num(s["likeness"]["rate"]), num(s["single"]["rate"]), of(s["inside"]) if s["inside"]["n"] else "–"])
    order = ["papyrus", "booklet", "collection", "yardstick"]
    rows = [x for _, x in sorted(zip([(order.index(s["kind"]), i) for i, s in enumerate(b["by_sheet"])], rows), key=lambda z: z[0])]
    out["by_sheet"] = table(["sheet", "teacher", "written by (AH)", "later books have it from him", "rebuilt text", "one student, on average", "in the range"], rows, 2)

    def line(x):
        return [typed(x["sheet"], x["no"], x["line"], f"{x['sheet']} {x['no']}") + (" *(yardstick)*" if x["kind"] == "yardstick" else ""), " ← ".join([x["teacher"], *x["behind"]]) + (" ← the Prophet" if x["level"].startswith("prophet") else ""),
                ("every later version" if x["all"] else "some") if x["direction"] == "higher" else "every later version",
                f"[{x['later']}](https://haseeb-crescent.github.io/itibar/reports/{x['saying'][1:].replace('-', '/', 1)}/)" if x["saying"] else x["later"],
                x["note"][:1].upper() + x["note"][1:]]
    head = ["report", "chain on the sheet", "found in", "for example", "what differs"]
    for k in ("completed", "raised"):
        out[k] = table(head, [line(x) for x in b["changed"] if x["direction"] == "higher" and x["reading"] == k], 9)
    out["lowered"] = table(head, [line(x) for x in b["changed"] if x["reading"] == "lower"], 9)
    e = b["by_eye"]
    out["read_chains"] = table(["what reading them showed", "every later chain is better", "some are"],
                               [[READING[k][0].upper() + READING[k][1:], e["higher"]["all"].get(k, 0), e["higher"]["some"].get(k, 0)]
                                for k in ("completed", "raised", "another road", "same place", "cannot tell")] +
                               [["**All**", e["higher"]["all"]["all"], e["higher"]["some"]["all"]]])

    out["climb_after"], out["climb_companion"] = _climb(r, "after"), _climb(r, "companion")
    rows = []
    for t_, label in (("7863", "Nāfiʿ (d. 117), against other students of Ibn ʿUmar"), ("4903", "Abū Salama (d. 94)"), ("5594", "ʿUrwa (d. 94)"),
                      ("4396", "Abū Hurayra, against other companions")):
        kind = "companion" if t_ == "4396" else "after"
        cells = [label]
        for h in "BA":
            x = r[h]["climb"][f"{kind}_saying"]["teachers"][t_]
            cells += [x["sayings"], share(x["nearer"]), span(x["gap"], signed)]
        x = [r[h]["climb"][f"{kind}_theme"]["teachers"][t_] for h in "BA"]
        rows.append([*cells, " / ".join(f"{pct(z['nearer']['rate'])} ({z['sayings']})" for z in x)])
    out["climb_men"] = table(["", "sayings, half B", "nearer", "gap", "sayings, half A", "nearer", "gap", "by theme, B / A (themes)"], rows)
    rows = []
    for kind, key, label in (("companion", "1-94", "the companions"), ("after", "1-94", "after the companions, died by 94"), ("after", "95-109", "95 to 109"),
                             ("after", "110-123", "110 to 123"), ("later", "124-150", "*control: 124 to 150*"), ("later", "151-180", "*control: 151 to 180*")):
        cells = [label]
        for h in "BA":
            c = r[h]["climb"][f"{kind}_saying"]
            x = c["checks"]["all"] if kind == "companion" else c["by_death"][key]
            cells += [f"{x['sayings']:,}", share(x["nearer"]), span(x["gap"], signed)]
        rows.append(cells)
    out["climb_steps"] = table(["the shared teacher", "sayings, half B", "nearer", "gap", "sayings, half A", "nearer", "gap"], rows)
    rows = []
    kinds = (("after", "after the companions"), ("companion", "the companions"), ("later", "control, 124 to 180"))
    rows.append(["none"] + [z for k, _ in kinds for x in [r["B"]["climb"][f"{k}_saying"]["checks"]["all"]] for z in (pct(x["nearer"]["rate"]), signed(x["gap"]["rate"]))])
    for i, f in enumerate((.1, .25, .5, 1.0)):
        rows.append([pct(f)] + [z for k, _ in kinds for x in [r["B"]["climb"][f"{k}_saying"]["false_names"][i]] for z in (pct(x["nearer"]), signed(x["gap"]))])
    rows.append(["*one pupil's text copied to the other*"] + [z for k, _ in kinds for x in [r["B"]["climb"][f"{k}_saying"]["copies"]]
                                                         for z in (pct(x["nearer"]["rate"]), signed(x["gap"]["rate"]))])
    out["false_names"] = table(["false teachers put in"] + [z for _, label in kinds for z in (f"{label}: nearer", "gap")], rows)

    out["kufa"] = table(["the real version closest to the others", "told by", "teacher (death)", "students", "how it is known", "he taught it",
                         "the words most students share"],
                        [[x["text"], f"[{x['told_by']}](https://haseeb-crescent.github.io/itibar/reports/{x['saying'][1:].replace('-', '/', 1)}/)"
                          + (f" (much {x['length']} than most)" if x["length"] else ""), f"{x['teacher']} ({x['died']})",
                          x["students"], x["line"], pct(x["odds"]), x["shared"]] for x in b["kufa"]], 9)
    rows = []
    for label, x in [(f"teachers who died {names[p].removeprefix('died ')}" if p == PERIODS[0] else f"those who died {names[p]}", b["harder"]["B"][p]) for p in PERIODS] + \
                    [("**all of half B**", b["harder"]["B"]["all"])] + [(KINDS[k].lower(), b["harder"]["sheets"][k]) for k in KINDS]:
        rows.append([label, f"{x['gap']['n']:,}", num(x["likeness"]["rate"]), num(x["closest"]["rate"]), span(x["gap"], signed),
                     *(pct(x[c]["rate"]) for c in ("voted", "real", "same"))])
    out["harder"] = table(["", "sayings or reports", "rebuilt text", "closest real version", "gap", "rebuilt text nearer", "real version nearer", "the same"], rows)
    f = b["further"]
    out["keepers"] = table(["closest to the others", "", "versions", "furthest from the others", "", "versions"],
                           [[p["man_name"], signed(p["kept"]), p["n"], q["man_name"], signed(q["kept"]), q["n"]]
                            for p, q in zip(f["keepers"]["steady"][:8], f["keepers"]["loose"][:8])], 9)
    out["shared"] = table(["", "", "sayings of the smaller collection that the other has", "commonest source of both"],
                          [[x["a_name"], x["b_name"], f"{x['sayings']} of {x['of']} ({pct(x['share'])})", f"{x.get('through_name', '–')} ({x['through_n']})"]
                           for x in f["shared"][:8]], 9)
    out["quiet"] = table(["teacher", "students", "how it begins"],
                         [[x["man_name"], x["students"], f"[{x['text']}](https://haseeb-crescent.github.io/itibar/reports/{x['saying'][1:].replace('-', '/', 1)}/)"]
                          for x in f["unmentioned"]["most"]], 9)
    title = {s["id"]: s for s in b["by_sheet"]}
    for k in ("chain", "elsewhere"):
        got: dict[str, list[str]] = {}
        for sheet, no, at in b["check"][f"{k}_rows"]:
            got.setdefault(sheet, []).append(typed(sheet, no, at))
        out["check_chains" if k == "chain" else "check_elsewhere"] = "\n".join(f"   - {title[s]['title']}: {', '.join(xs)}" for s, xs in got.items())
    out["check_papyri"] = "\n".join(
        f"   - {s['title']}: [as typed in]({TYPED}/{s['id']}.yaml), [beside the later versions](lost_teachers/answer_sheets.md#{anchor(s['title'])}). {s['edition']}"
        for s in b["by_sheet"] if s["kind"] == "papyrus")
    for k in ("papyri", "booklets"):
        out[f"not_used_{k}"] = "\n".join(f"- {x['what']}: {x['why']}." for x in b["not_used"][k])
    return out


def fill(text: str, r: dict) -> str:
    t = tables(r)
    text = re.sub(r"\{(A|B|both):([^}|]+)\|(\w+)\}", lambda m: FORMATS[m.group(3)](get(r[m.group(1)], m.group(2))), text)
    text = re.sub(r"^\[\[(\w+)\]\]$", lambda m: t[m.group(1)], text, flags=re.M)
    left = re.findall(r"\{\w+:[^}]*\}|\[\[\w+\]\]", text)
    if left:
        raise ValueError(f"not filled in: {left}")
    return text


def answer_sheets(r: dict) -> str:
    """Every sheet with its edition, what was left out of it, and every papyrus report beside the rebuilt text."""
    b, papyri = r["both"], {}
    for x in b["side_by_side"]:
        papyri.setdefault(x["sheet"], []).append(x)
    out = ["# The answer sheets", "",
           "Pages, booklets and collections that our data has never held, each with its edition. [The report](../lost_teachers.md) says what they show. "
           "The transcriptions are in [labels/lost_teachers/sheets](../../labels/lost_teachers/sheets), and one row for each report is in "
           "[data/sheets.csv](data/sheets.csv).", "",
           "*Hidden* are the men the sheet came by after the teacher. Every version of ours that passes through one of them was taken out before the sheet was "
           "marked. For the papyri, each report is followed by the real version closest to the other students' versions, with the words that all of them have in bold, "
           "and then by the words most of them share, in order. The second text is the one that was scored. […] is a hole in the papyrus.", ""]
    for kind, label in [*KINDS.items(), ("yardstick", "A yardstick")]:
        out += [f"## {label}", ""]
        if kind == "yardstick":
            out += ["A leaf of a book that survives, Mālik's *Muwaṭṭaʾ*. It is not counted with the others: it shows what the marks look like when the answer is known.", ""]
        for s in b["by_sheet"]:
            if s["kind"] != kind:
                continue
            out += [f"### {s['title']}", "", f"`{s['id']}` · {s['edition']}.", "",
                    f"Written down by {s['written']} AH." + (f" Hidden: {', '.join(s['road'])}." if s["road"] else " Hidden: the road of each report by itself.")
                    + f" Transcribed: {s['copied']}. Long enough to be marked: {s['n']}. Found in later books from the same teacher: {round(s['found']['rate'] * s['n'])}.", ""]
            out += [s["note"], ""] if s["note"] else []
            if s["skipped"]:
                out += ["Left out: " + "; ".join(f"no. {x['no']} ({x['why']})" for x in s["skipped"]) + ".", ""]
            for x in papyri.get(s["id"], []):
                state = (f"{x['students']} other student{'s' if x['students'] != 1 else ''}, likeness of the shared words {num(x['likeness'])}, printed range {num(x['low'])} to {num(x['high'])}"
                         if x["students"] is not None else "not found from him"
                         + (", though a near match read by eye is the same report" if x["reading"] == "same report" else ", but others have it" if x["elsewhere"] else ""))
                out += [f"**{x['no']}** (p. {x['page']}; {x['teacher']}; reaches {LEVEL[x['level']]}) · {state}" + (f" · {x['note']}" if x["note"] else ""), "",
                        f"> {x['text']}", ""]
                if x["real"]:
                    y = x["real"]
                    out += [f"> *Told by {y['told_by']}:* {y['text']}", "", f"Likeness of this version to the papyrus: {num(y['likeness'])}. {y['length']}".rstrip(), "",
                            f"> *The words most students share:* {x['rebuilt']}", ""]
    out += ["## Chains that look better or worse in later books, and are not", "",
            "The report lists every chain that is fuller or shorter in later books. These are the rest of the ones our program flagged, as read by eye.", ""]
    rows = [[f"{x['sheet']} {x['no']}", "higher" if x["direction"] == "higher" else "lower", "every one" if x["all"] else "some", READING[x["reading"]],
             x["later"], x["note"]] for x in b["changed"] if x["reading"] in ("another road", "same place", "cannot tell")]
    out += [table(["report", "flagged as", "later versions", "what reading showed", "for example", "note"], rows, 9)]
    return "\n".join(out).rstrip() + "\n"


def stored() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def pages(r: dict) -> dict[Path, str]:
    return {OUT: fill(PAGE.read_text(encoding="utf-8"), r), SHEETS: answer_sheets(r)}


def main(check: bool = False) -> None:
    """Gather the committed data into results.json and write the pages; --check rewrites nothing and compares them."""
    if check:
        for p, x in pages(stored()).items():
            if p.read_text(encoding="utf-8") != x:
                sys.exit(f"{p} is not what the committed results and {PAGE.name} give")
        return
    r = tally.collect()
    RESULTS.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for p, x in pages(r).items():
        p.write_text(x, encoding="utf-8")
        print(f"wrote {p}")
