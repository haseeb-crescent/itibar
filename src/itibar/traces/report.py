"""reports/invisible_traces.md, its two figures and its data, from the stored results. `page.md` holds the words, with
`{part:path|format}` where a number goes and `[[name]]` for a table."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

from itibar import paths
from itibar.answer_key.report import FORMATS, pct, points, share, table
from itibar.traces import base, score

PAGE = Path(__file__).with_name("page.md")
OUT = paths.REPORTS_DIR / "invisible_traces.md"
DATA = paths.REPORTS_DIR / "invisible_traces"
FILES = {"seen": ("names", "invented", "together"), "untouched": ("names", "together"), "A": ("sayings", "further"),
         "B": ("sayings",), "lists": ("lists",)}
BAND = {"trusted": "every man trusted", "accepted": "weakest man accepted", "weak": "weakest man weak or unknown",
        "broken": "a gap or an unnamed man", "rejected": "a rejected man"}
MANY = {"signed": lambda x: f"{100 * x:+.1f}".replace("-", "−"), "ptsn": lambda x: f"{100 * x['value']:.0f} ({100 * x['low']:.0f} to {100 * x['high']:.0f})".replace("-", "−"),
        "ratio": lambda x: f"{x['value']:.2f} ({x['low']:.2f} to {x['high']:.2f})", "year": lambda x: f"{x:.0f}",
        "yrs": lambda x: f"{x['value']:+.0f} years ({x['low']:+.0f} to {x['high']:+.0f})".replace("-", "−")}


def collect() -> dict:
    d = base.out_dir()
    r = {h: {f: json.loads((d / h / f"{f}.json").read_text(encoding="utf-8")) for f in fs} for h, fs in FILES.items()}
    men = base.stored("seen", "invented_men")
    r["seen"]["invented"]["tested"] = [
        {"set": x.set, "name": x.name, "claimed": int(x.claimed_year), "later": int(x.made_year), "times": round(x.times, 2)}
        for x in men[men["set"].ne("slip") & men["times"].notna() & (men["apart"] >= 60)].itertuples(index=False)]
    return r


def difference(x: dict) -> str:
    return re.sub(r"[+−]0\b", "0", points(x))


def keyed(r: dict) -> dict:
    """The same results with lists of rows turned into tables by their key, so that a path can name one."""
    out = {h: dict(v) for h, v in r.items()}
    for h in ("seen", "untouched"):
        n = dict(r[h]["names"])
        n["dating"] = {f"{x['kind']} {x['from']}": x for x in n["dating"]}
        n["power"] = {f"{x['from']}-{x['to']} {x['inventor_year']}": x for x in n["power"]}
        n["resolution"] = {**n["resolution"], "groups": {f"{x['from']} {x['men']}": x for x in n["resolution"]["groups"]}}
        out[h]["names"] = n
    for h in "AB":
        s = dict(r[h]["sayings"])
        by = lambda v: {str(x["after"]): x for x in v}  # noqa: E731
        s["bands"], s["by_report"] = ({b: by(v) for b, v in s[k].items()} for k in ("bands", "by_report"))
        s["variants"] = {k: {b: by(v) for b, v in x.items()} for k, x in s["variants"].items()}
        s["planted"] = {f"{x['band']} {x['how']} {x['after']}": x for x in s["planted"]}
        s["lean"] = {**s["lean"], "whole": s["lean"]["whole"][0], "without_top": s["lean"]["without_top"][0]}
        out[h]["sayings"] = s
    return out


def read_by_hand() -> dict:
    d = pd.read_csv(paths.ROOT / "labels" / "traces" / "new_sayings_read.csv")
    n = d["verdict"].value_counts()
    return {"read": len(d), "known": int(n["known"]), "other": int(n["other companion"]), "new": int(n["new"])}


def scores(r: dict) -> str:
    def of(n, h):
        return score.score(r[n]["names"], r["seen"]["invented"], r[h]["sayings"], r[n]["together"])

    def figure(x):
        f = x["figure"]
        if "count" in f:
            return f"{f['count']}" + (f" of {f['of']}" if "of" in f else "")
        if "with" in f:
            return f"{pct(f['with'])} of shuffles are higher; without the three, {pct(f['without'])}"
        if "261" in f:
            return "; ".join(difference(f[k]) for k in ("261", "303"))
        if x["id"] == "L1":
            return MANY["ratio"](f)
        return share(f) if x["id"] in ("N5", "G4", "B1") else difference(f)
    rows = []
    for x, a in zip(of("untouched", "B"), of("seen", "A")):
        v = x["verdicts"]
        cells = [v.get(k, "") for k in "SRC"] if set(v) & set("SRC") else [next(iter(v.values())), "", ""]
        rows.append([x["id"], x["what"], figure(x), "not split" if x["id"] == "N6" else figure(a), *cells])
    return table(["", "what", "untouched half, scored", "seen half", "S", "R", "C"], rows, 2)


def tables(r: dict) -> dict[str, str]:
    n, s, a, k = r["untouched"]["names"], r["B"]["sayings"], r["A"]["sayings"], keyed(r)
    out = {"scores": scores(r)}
    t, u = n["tests"], r["seen"]["names"]["tests"]
    names = (("early_150", "placed 60 to 115, names from about 150"), ("early_200", "placed 60 to 115, names from about 200"),
             ("middle_240", "placed 90 to 165, names from about 240"), ("middle_200", "placed 90 to 165, names from about 200"),
             ("middle_200_own", "… own name alone"), ("middle_200_father", "… father's name alone"),
             ("middle_200_grandfather", "… grandfather's name alone"), ("middle_200_common", "… common names only"),
             ("no_region", "… without holding the region fixed"), ("with_tribe", "… men with a tribe's surname"),
             ("without_tribe", "… men without one"), ("student_trusted", "… student trusted"),
             ("student_weak", "… student weak or unknown"), ("student_rejected", "… student rejected"))
    out["names"] = table(["", "known men", "unknown men", "unknown above known, untouched half", "seen half"],
                         [[lab, pct(t[x]["known"]), pct(t[x]["unknown"]), points(t[x]["excess"]), points(u[x]["excess"])]
                          for x, lab in names])
    few = r["seen"]["invented"]["few"]
    out["invented"] = table(["", "men", "names fit the later time", "honest men", "men who really lived then", "above honest men"], [
        [lab, x["men"], f"{x['later']} ({pct(x['share'])})", pct(x["honest_men"]["value"]), pct(x["men_of_that_time"]["value"]), points(x["excess"])]
        for x, lab in ((few["invented"], "made up by somebody"), (few["long_lived"], "lied about their age"),
                       (few["both"], "both together (N6, the scored row)"))])
    p = k["untouched"]["names"]["power"]
    rows = []
    for g, lab in (("60-115", "60 to 115"), ("90-165", "90 to 165"), ("115-165", "115 to 165")):
        cell = lambda h: "–" if f"{g} {h}" not in p else pct(p[f"{g} {h}"]["nine_in_ten"])  # noqa: E731
        rows.append([lab, f"{next(x for y, x in p.items() if y.startswith(g))['unknown_men']:,}",
                     *(cell(h) for h in (135, 150, 165, 200, 240))])
    out["power"] = table(["placed", "unknown men", "made up about 135", "150", "165", "200", "240"], rows)
    q = n["resolution"]
    pairs = ("3-4", "3-5", "4-6", "3-7", "5-7", "3-9", "3-11")
    out["one_man"] = table(["generations", *pairs], [[lab, *(pct(q[f][x]) for x in pairs)] for f, lab in (
        ("own", "own name"), ("own_father", "with the father's"), ("all_three", "with the grandfather's too"),
        ("with_kunya", "with the kunya"), ("with_tribe", "with the tribe"), ("with_foreign", "with freed slaves' and foreign names"))])
    g = k["untouched"]["names"]["resolution"]["groups"]
    out["groups"] = table(["men in the group", "25", "50", "100", "200", "400"],
                          [[f"died {lo} to {hi}", *(f"{g[f'{lo} {m}']['off']:.0f} years" for m in (25, 50, 100, 200, 400))]
                           for lo, hi in base.cfg("names")["place_groups"]])
    rows = []
    for b, lab in BAND.items():
        x, y = s["bands"][b], a["bands"][b]
        rows.append([f"**{lab}**", *[""] * 6])
        rows.append(["forecast / count, half B", *(f"{100 * z['forecast']:.0f} / {100 * z['count']:.0f}" for z in x)])
        rows.append(["shuffles with a higher count", *(pct(z["below"], 1 if z["below"] > .95 else 0) for z in x)])
        rows.append(["forecast / count, half A", *(f"{100 * z['forecast']:.0f} / {100 * z['count']:.0f}" for z in y)])
    out["bands"] = table(["books of the 60 years after", *(str(x) for x in base.cfg("sayings")["after"])], rows)
    rows = []
    for v, lab in (("by_theme", "counted by theme"), ("no_oddities", "without the books that collect oddities"),
                   ("no_regional", "without collections of a region's or a man's teachers"), ("law", "law"), ("virtues", "virtues"),
                   ("stories", "stories"), ("end_times", "end times")):
        for b in ("trusted", "weak"):
            rows.append([lab if b == "trusted" else "", BAND[b], *(
                f"{100 * z['forecast']:.0f} / {100 * z['count']:.0f}{'*' if z['below'] >= .975 else ''}" for z in s["variants"][v][b])])
    for b, lab in (("unknown", "weakest man only unknown"), ("faulty", "a man known to be weak")):
        rows.append(["the weak chains split" if b == "unknown" else "", lab, *(
            f"{100 * z['forecast']:.0f} / {100 * z['count']:.0f}{'*' if z['below'] >= .975 else ''}" for z in s["variants"]["weak_by_kind"][b])])
    out["variants"] = table(["", "chains", *(str(x) for x in base.cfg("sayings")["after"])], rows, 2)
    P = k["B"]["sayings"]["planted"]
    least = lambda b, h, y: pct(P[f"{b} {h} {y}"]["least"]) if P[f"{b} {h} {y}"]["least"] else "never"  # noqa: E731
    out["planted"] = table(["chains", "the inventor works", "241", "261", "303", "360", "405"], [
        [BAND[b] if h == "steady" else "", lab, *(least(b, h, y) for y in (241, 261, 303, 360, 405))]
        for b in ("trusted", "weak") for h, lab in (("steady", "at a steady rate"), ("rising", "more and more from 150 on"),
                                                    ("burst", "only in the 60 years after"))], 2)
    rows = []
    for u_, lab in (("lone", "by wording"), ("lone_by_report", "by theme and companion")):
        for y in ("211", "241", "261", "303", "360"):
            z = s[u_][y]["rates"]
            rows.append([lab if y == "211" else "", y, *(pct(z[b]["found"]["value"]) for b in ("trusted", "accepted", "weak", "rejected")),
                         MANY["ratio"](z["ratio"]), MANY["ratio"](a[u_][y]["rates"]["ratio"]), pct(z["least_noticed"])])
    out["lone"] = table(["counted", "one compiler alone had it by", "trusted", "accepted", "weak or unknown", "rejected",
                         "weak and rejected over trusted", "the same, half A", "smallest share of inventions it would notice"], rows, 2)
    rows = []
    for y in ("241", "261", "303", "360"):
        z, w = s["critics"]["after"][y]["without_odd"], s["critics"]["after"][y]["forecast"]
        rows.append([y, pct(z["praised"]["known"]["value"]), pct(z["faulted"]["known"]["value"]), points(z["praised_less_faulted"]),
                     points(a["critics"]["after"][y]["without_odd"]["praised_less_faulted"]),
                     *(f"{100 * w[c]['forecast']:.0f} / {100 * w[c]['count']:.0f}" for c in ("praised", "faulted"))])
    out["critics"] = table(["after", "praised: in an earlier book", "faulted", "difference", "half A",
                            "praised: forecast / count", "faulted: forecast / count"], rows)
    x = r["lists"]["lists"]
    out["bayhaqi"] = table(["chains", "themes in books after 458", "new to the record", "share"], [
        [BAND[b], f"{v['entries']:,}", f"{v['new']:,}", pct(v["rate"], 1)] for b, v in x["bayhaqi_by_band"].items()])
    w = x["new"]
    out["second_look"] = table(["what an earlier book has", "sayings", ""], [
        [lab, f"{w[key]:,}", pct(w[key] / w["new"])] for key, lab in (
            ("same companion, same words", "the same report from the same companion, in much the same words"),
            ("same companion and theme", "the same theme from the same companion, in other words"),
            ("other companion, same words", "the same words from another companion"), ("theme only", "only the theme"),
            ("nothing earlier", "nothing"))])
    f = r["A"]["further"]
    out["years"] = table(["student", "he died before", "0–15 years after", "15–30", "30–45", "45–60", "60–75"], [
        [{"trusted": "trusted", "accepted": "accepted", "weak": "weak or unknown", "rejected": "rejected"}[b],
         *(f"{v:.1f}" for v in f["years"][b]["mean_sayings"])] for b in ("trusted", "accepted", "weak", "rejected")])
    return out


def fill(text: str, r: dict) -> str:
    t, k = tables(r), {**keyed(r), "hand": read_by_hand()}

    def number(m):
        x = k[m.group(1)]
        for step in m.group(2).split(">"):
            x = x[int(step)] if isinstance(x, list) else x[step]
        return (MANY.get(m.group(3)) or FORMATS[m.group(3)])(x)
    text = re.sub(r"\{(seen|untouched|A|B|lists|hand):([^}|]+)\|(\w+)\}", number, text)
    text = re.sub(r"^\[\[(\w+)\]\]$", lambda m: t[m.group(1)], text, flags=re.M)
    left = re.findall(r"\{[^}]*\}|\[\[\w+\]\]", text)
    if left:
        raise ValueError(f"not filled in: {left}")
    return text


def stored() -> dict:
    return json.loads((DATA / "results.json").read_text(encoding="utf-8"))


def main(check: bool = False) -> None:
    """Take the runs' results into the repository and write the page; --check rewrites nothing and compares the page with the
    committed results."""
    if check:
        if OUT.read_text(encoding="utf-8") != fill(PAGE.read_text(encoding="utf-8"), stored()):
            sys.exit(f"{OUT} is not what the committed results and {PAGE.name} give")
        return
    from itibar.traces import figures
    DATA.mkdir(parents=True, exist_ok=True)
    r = collect()
    (DATA / "results.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for f in ("late_names.csv", "new_sayings.csv"):
        shutil.copyfile(base.out_dir("lists") / f, DATA / f)
    figures.names(r["untouched"]["names"]["dating"])
    figures.sayings(r["B"]["sayings"]["bands"])
    OUT.write_text(fill(PAGE.read_text(encoding="utf-8"), r), encoding="utf-8")
    print(f"wrote {OUT}, {DATA} and two figures")
