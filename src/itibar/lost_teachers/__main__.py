"""python -m itibar.lost_teachers trial --half A|B | build | rehearse | sheets | climb --half A|B | harder | further |
pages | fixture | report [--check] | show <teacher> | shelf <place> <year> [--legal]

Reads the built data (ITIBAR_OUT_DIR, ITIBAR_PARQUET_DIR) and writes only to ITIBAR_LOST_TEACHERS_DIR and reports/lost_teachers."""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key import words
from itibar.lost_teachers import base, climb, closest, collection, further, names, pages, report, shelves, sheets, trial

DATA = paths.REPORTS_DIR / "lost_teachers" / "data"
FEW = 0             # on the fixture: only so many teachers
REHEARSED = (7272, 3443, 6641, 3795, 3629, 6458, 5223, 2492)     # al-Zuhrī, Ibn ʿUyayna, al-Layth, Shuʿba, al-Aʿmash, Qatāda, Ibn Jurayj, Ḥammād b. Salama


def out(half: str | None = None):
    d = base.out_dir() / (half or "both")
    d.mkdir(parents=True, exist_ok=True)
    return d


def write(path, x) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def ready(half: str | None):
    w = base.world(half)
    V = words.versions(w)
    lines = base.Lines(w, V)
    told = lines.told(base.roster(w))
    if FEW:
        told = {m: told[m] for m in sorted(told, key=lambda m: (-len(told[m].by), m))[:FEW]}
    return w, lines, told


def middle(d: pd.DataFrame, col: str, mean: bool = False, draws: int = 1000) -> dict:
    """The median (or mean) of one figure per teacher and saying. The interval resamples sayings, whoever taught them."""
    d = d.dropna(subset=[col])
    if not len(d):
        return {"n": 0, "median": None, "low": None, "high": None}
    d = d.sort_values([col, "saying"], kind="stable")
    v, codes = d[col].to_numpy(float), pd.factorize(d["saying"], sort=True)[0]
    k, rng = codes.max() + 1, np.random.default_rng(3)

    def at(times) -> float:
        if mean:
            return float((v * times).sum() / times.sum())
        c = np.cumsum(times)
        return float((v[np.searchsorted(c, c[-1] / 2)] + v[np.searchsorted(c, c[-1] / 2, side="right")]) / 2)
    r = [at(np.bincount(rng.integers(0, k, k), minlength=k)[codes]) for _ in range(draws)]
    return {"n": len(d), "median": round(at(np.ones(len(v))), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4)}


def trial_results(w, h: pd.DataFrame, n: pd.DataFrame, expected: trial.Expected) -> dict:
    """The figures behind predictions 1a to 1e, and the table by period."""
    three = h[h["left"].ge(3)]
    cols = ["likeness", "old", "single", "fellows"]
    g = trial.by_saying(three, cols, ("period", "man", "saying"))
    g["gain"], g["beats"] = g["likeness"] - g["old"], (g["likeness"] > g["single"]) + 0.5 * (g["likeness"] == g["single"])
    r = {"by_period": {p: {c: middle(x, c, draws=300) for c in cols} | {"beats": T.rate(x, "beats")} for p, x in g.groupby("period")},
         "zuhri": {c: middle(g[g["man"].eq(7272)], c, draws=300) for c in cols},
         "gain": middle(g, "gain"), "beats_early": T.rate(g[g["period"].eq("died by 130")], "beats")}
    c = trial.covered(h, expected, w.corpus.narrators)
    c = trial.by_saying(c.assign(inside=c["inside"].astype(float)), ["inside"], ("period", "man", "saying"))
    r["covered"] = {"all": T.rate(c, "inside"), **{p: T.rate(x, "inside") for p, x in c.groupby("period")}}
    m = n.groupby(["man", "saying"])[["same", "chance", "above"]].mean().reset_index()
    o = n[n["open"]].groupby(["man", "saying"])[["same", "chance", "above"]].mean().reset_index()
    per = m["man"].map(lambda x: base.period(int(w.corpus.narrators.death[x])))
    r["names"] = {"all": {k: T.rate(m, k) for k in ("same", "chance", "above")},
                  "open": {k: T.rate(o, k) for k in ("same", "chance", "above")},
                  **{p: {k: T.rate(m[per.eq(p)], k) for k in ("same", "chance", "above")} for p in sorted(set(per))}}
    s = base.cfg()
    k = h[h["left"].ge(2) & h["hidden"].gt(0)]
    k = k.assign(kept=k["likeness"] - k.groupby(["man", "saying"])["likeness"].transform("mean"))
    good, bad = k[k["level"].between(*s["trusted"])], k[k["level"].between(*s["weak"])]
    r["ratings"] = {"trusted_less_weak": T.difference(good, bad, "kept"), "plain": T.difference(good, bad, "likeness"),
                    "by_level": {int(a): {"n": len(x), "kept": round(float(x["kept"].mean()), 4)} for a, x in k.groupby("level")}}
    e = h[h["left"].ge(3)]
    e = e.assign(w=1 / e.groupby(["man", "saying"])["likeness"].transform("size"))
    kinds = {}
    for p, x in e.groupby("period"):
        t = {c: float((x[c] * x["w"]).sum()) for c in ("same", "swap", "other", "only_hidden", "only_rebuilt")}
        his = t["same"] + t["swap"] + t["other"] + t["only_hidden"]
        kinds[p] = {c: round(v / his, 4) for c, v in t.items()}
    r["kinds_of_difference"] = kinds
    return r


def run_trial(half: str, workers: int) -> None:
    t = time.time()
    w, lines, told = ready(half)
    sw = base.swaps()
    h = trial.hidden(lines, told, sw, workers)
    h.to_parquet(out(half) / "hidden.parquet", index=False)
    n = names.pairs(w, told, lines)
    n.to_parquet(out(half) / "names.parquet", index=False)
    if half == "A":
        d = trial.ways(w, lines, told, sw, h, sample=20 if FEW else 700, workers=workers)
        d.to_parquet(out("A") / "ways.parquet", index=False)
        DATA.mkdir(parents=True, exist_ok=True)
        trial.ways_table(d).reset_index(names="way").to_csv(DATA / "ways.csv", index=False)
    expected = trial.Expected(pd.read_parquet(out("A") / "hidden.parquet"))
    r = trial_results(w, h, n, expected)
    write(out(half) / "trial.json", r)
    write(DATA / f"trial_{half}.json", r)
    print(f"[{half}] trial done ({time.time() - t:.0f} s)", flush=True)


def run_build(workers: int) -> None:
    """Every saying, both halves. The printed ranges come from half A."""
    t = time.time()
    w, lines, told = ready(None)
    ha = pd.read_parquet(out("A") / "hidden.parquet")
    h = pd.concat([ha, pd.read_parquet(out("B") / "hidden.parquet")], ignore_index=True)
    expected = trial.Expected(ha)
    men = collection.listed(w, told, h)
    d = collection.build(w, lines, told, men["teacher"], expected, base.swaps(), workers)
    DATA.mkdir(parents=True, exist_ok=True)
    men.to_csv(DATA / "teachers.csv", index=False)
    expected.table().to_csv(DATA / "expected.csv", index=False)
    shelves.save(d, DATA / "texts.parquet")
    s = shelves.table(w, lines, told)
    shelves.save(s, DATA / "shelves.parquet")
    pd.concat([shelves.by_city(s).assign(chapters="all"), shelves.by_city(s, legal=True).assign(chapters="legal")]).to_csv(
        DATA / "by_city.csv", index=False)
    print(f"built {len(men)} collections, {len(d)} texts, {len(s)} rows on the shelves ({time.time() - t:.0f} s)", flush=True)


def run_climb(half: str, workers: int, only=climb.KINDS) -> None:
    """Each kind of teacher writes its own files, so the kinds can run side by side."""
    t = time.time()
    w = base.world(half)
    V = words.versions(w)
    lines = base.Lines(w, V)
    for kind in only:
        for theme in (False, True):
            unit = "theme" if theme else "saying"
            d, r = climb.run(w, V, lines, kind, theme, workers)
            d.to_parquet(out(half) / f"climb_{kind}_{unit}.parquet", index=False)
            write(out(half) / f"climb_{kind}_{unit}.json", r)
            print(f"[{half}] climb, {kind} by {unit}: {len(d)} pairs ({time.time() - t:.0f} s)", flush=True)
    gather(half)


def gather(half: str) -> None:
    """The climb's results so far, in one file for the repository."""
    r = {f"{k}_{u}": out(half) / f"climb_{k}_{u}.json" for k in climb.KINDS for u in ("saying", "theme")}
    write(DATA / f"climb_{half}.json", {k: json.loads(p.read_text(encoding="utf-8")) for k, p in r.items() if p.exists()})


def run_further(workers: int) -> None:
    """The questions nobody asked, on every saying. Looked at after the rest was known."""
    t = time.time()
    w, lines, told = ready(None)
    men = [int(m) for m in pd.read_csv(DATA / "teachers.csv")["teacher"]]
    d = further.splits(w, lines, told, men, workers)
    d.to_parquet(out() / "splits.parquet", index=False)
    h = pd.concat([pd.read_parquet(out(x) / "hidden.parquet") for x in ("A", "B")], ignore_index=True)
    r = {"splits": further.split_results(d), "keepers": further.keepers(h), "shared": further.shared(w, told, men),
         "unmentioned": further.unmentioned(pd.read_parquet(DATA / "texts.parquet"))}
    write(DATA / "further.json", r)
    print(f"looked further ({time.time() - t:.0f} s)", flush=True)


def run_rehearse() -> None:
    """The search tried on our own students, on half A, with well-known teachers. No answer sheet is used."""
    w, lines, told = ready("A")
    write(DATA / "rehearsal.json", sheets.rehearsal(w, lines, told, REHEARSED))


def run_sheets() -> None:
    w = base.world(None)
    V = words.versions(w)
    expected = trial.Expected(pd.read_parquet(out("A") / "hidden.parquet"))
    d = sheets.run(w, V, expected, [s for s in sheets.load() if not FEW or s.kind == "papyrus"])
    d.to_parquet(out() / "sheets.parquet", index=False)
    d.drop(columns="rebuilt").to_csv(DATA / "sheets.csv", index=False)
    shelves.save(d.loc[d["rebuilt"].notna(), ["sheet", "no", "rebuilt"]], DATA / "sheets_rebuilt.parquet")
    print(d.groupby("sheet")[["found", "likeness", "single", "fellows", "middle", "inside"]].mean(numeric_only=False))


def run_harder(workers: int) -> None:
    """The voted text beside the closest real version, on the hidden students and the sheets already run. Added after the review: it
    reads the scored results and changes none of them."""
    t = time.time()
    w = base.world(None)
    V = words.versions(w)
    lines = base.Lines(w, V)
    run = {h: pd.read_parquet(out(h) / "hidden.parquet") for h in "AB"}
    told = lines.told({int(m) for d in run.values() for m in d["man"]})
    for h, d in sorted(run.items()):
        run[h] = closest.hidden(lines, told, d, workers)
        run[h].to_parquet(out(h) / "closest.parquet", index=False)
        print(f"[{h}] the closest real version on {len(d):,} hidden students ({time.time() - t:.0f} s)", flush=True)
    scored = pd.read_parquet(out() / "sheets.parquet")
    ss = [s for s in sheets.load() if s.id in set(scored["sheet"])]
    marker = sheets.Marker(w, V, None, sheets.men_of(ss))
    d = closest.on_sheets(marker, ss, scored, base.swaps())
    d.to_csv(DATA / "sheets_closest.csv", index=False)
    write(DATA / "harder.json", closest.results(run, d))
    print(f"the harder comparison is done ({time.time() - t:.0f} s)", flush=True)


def run_fixture() -> None:
    """Every step on the small built data the tests use. It takes a few teachers,
    the papyri and one kind of climb. Nothing under reports/ is touched, and the figures mean nothing."""
    global DATA, FEW
    DATA, FEW = out() / "data", 12
    DATA.mkdir(parents=True, exist_ok=True)
    for half in ("A", "B"):
        run_trial(half, 1)
    run_build(1)
    run_sheets()
    run_climb("A", 1, ("after",))
    run_harder(1)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.lost_teachers", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("trial",):
        p = sub.add_parser(name)
        p.add_argument("--half", choices=("A", "B"), required=True)
        p.add_argument("--workers", type=int, default=4)
    p = sub.add_parser("build")
    p.add_argument("--workers", type=int, default=4)
    p = sub.add_parser("climb")
    p.add_argument("--half", choices=("A", "B"), required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--only", choices=climb.KINDS, nargs="+", default=climb.KINDS)
    for name in ("harder", "further"):
        p = sub.add_parser(name)
        p.add_argument("--workers", type=int, default=3)
    sub.add_parser("rehearse")
    sub.add_parser("sheets")
    sub.add_parser("pages")
    sub.add_parser("fixture")
    p = sub.add_parser("report")
    p.add_argument("--check", action="store_true")
    p = sub.add_parser("show")
    p.add_argument("teacher", type=int)
    p = sub.add_parser("shelf")
    p.add_argument("place")
    p.add_argument("year", type=int)
    p.add_argument("--legal", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "trial":
        run_trial(a.half, a.workers)
    elif a.cmd == "build":
        run_build(a.workers)
    elif a.cmd == "climb":
        run_climb(a.half, a.workers, a.only)
    elif a.cmd == "harder":
        run_harder(a.workers)
    elif a.cmd == "further":
        run_further(a.workers)
    elif a.cmd == "rehearse":
        run_rehearse()
    elif a.cmd == "sheets":
        run_sheets()
    elif a.cmd == "fixture":
        run_fixture()
    elif a.cmd == "pages":
        print(f"wrote {pages.write()} pages")
        from itibar.lost_teachers import figure     # the drawing library loads slowly, and only this needs it
        figure.shelves()
    elif a.cmd == "report":
        report.main(a.check)
    elif a.cmd == "shelf":
        print(pages.shelf(a.place, a.year, a.legal).to_csv(index=False), end="")
    else:
        print(pages.show(a.teacher))


if __name__ == "__main__":
    main()
