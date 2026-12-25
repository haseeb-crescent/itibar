"""python -m itibar.answer_key run --half A|B [--only cite words dating borrow marks strands reach] [--workers N]
| combine | report"""

from __future__ import annotations

import argparse
import json
import time

import pandas as pd

from itibar.answer_key import base, booklet, borrowing, citations, dating, links, marks, reach, strands, words
from itibar.cases import borrow

PARTS = ("cite", "words", "dating", "borrow", "marks", "strands", "reach")


def save(half: str, name: str, frame: pd.DataFrame) -> None:
    d = base.out_dir(half)
    d.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(d / f"{name}.parquet", index=False)


def stored(half: str, name: str) -> pd.DataFrame:
    """A table an earlier part wrote for this half."""
    return pd.read_parquet(base.out_dir(half) / f"{name}.parquet")


def write(half: str, name: str, r: dict) -> None:
    d = base.out_dir(half)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")


def run(half: str, only=PARTS, workers: int = 2, fixture: bool = False) -> None:
    t = time.time()

    def say(x):
        print(f"[{half}] {x} ({time.time() - t:.0f} s)", flush=True)
    if {"borrow", "reach"} & set(only):
        borrowing.load()
    w = base.world(half)
    chains = links.chains_of(w) if {"cite", "dating"} & set(only) else {}
    V = words.versions(w) if {"cite", "words", "borrow"} & set(only) else \
        words.versions(w, {"asked": reach.settings()["asked"]}) if "reach" in only else {}
    say("loaded")
    if "cite" in only:
        d = citations.table(w, chains, dating.his_books())
        b, why = citations.baseline(w), citations.reasons(w, d, fixture)
        save(half, "citations", d)
        save(half, "fellow_pupils", b)
        save(half, "failures", why)
        write(half, "citations", citations.results(w, d, b, why))
        r, R = booklet.run(w, d, V)
        save(half, "booklet_words", R)
        write(half, "booklet", r)
        say("question 1 and the booklet")
    if "words" in only:
        R, one, sep = words.rebuilt(w, V), words.one_book(w, V), words.separate_books(w, V)
        save(half, "rebuilt", R)
        save(half, "same_author_pairs", one)
        save(half, "fellow_pupil_pairs", sep)
        write(half, "words", words.results(R, one, sep))
        say("question 2")
    if "dating" in only:
        r, d, a = dating.run(w, chains, workers)
        save(half, "dating", d)
        save(half, "dating_not_early", a)
        write(half, "dating", r)
        say("question 3")
    if "borrow" in only:
        d = borrowing.run(w, words.separate_books(w, V), workers)
        save(half, "borrowing", d)
        write(half, "borrowing", borrowing.results(d))
        say("question 4")
    # part 2 (D284): these read the tables above
    if "marks" in only:
        d = marks.table(w)
        save(half, "marks", d)
        write(half, "marks", marks.results(w, d, stored(half, "citations")))
        say("full marks")
    if "strands" in only:
        d = strands.run(w, stored(half, "citations"))
        save(half, "strands", d)
        write(half, "strands", strands.results(d))
        say("question 7")
    if "reach" in only:
        f = reach.frames(w, V, workers, fixture)
        for name, d in f.items():
            save(half, f"reach_{name}", d)
        write(half, "reach", reach.results(f, stored(half, "same_author_pairs"), stored(half, "fellow_pupil_pairs"),
                                           borrow.m3()))
        say("question 6")


def combine() -> None:
    """Both halves together, from their stored tables: the odds a case study reads."""
    def both(name):
        return pd.concat([stored(h, name) for h in "AB"], ignore_index=True)
    w = base.world()
    d, b, why = both("citations"), both("fellow_pupils"), both("failures")
    write("both", "citations", citations.results(w, d, b, why))
    write("both", "per_book", {a: citations.per_book(d, a, base.cfg()["six_books"]) for a in base.authors("whole")})
    write("both", "booklet", booklet.run(w, d, words.versions(w, base.authors("hammam")))[0])
    write("both", "words", words.results(both("rebuilt"), both("same_author_pairs"), both("fellow_pupil_pairs")))
    x = both("dating")
    write("both", "dating", dating.results({int(c): y for c, y in x.groupby("cutoff")}, both("dating_not_early")))
    write("both", "borrowing", borrowing.results(both("borrowing")))
    write("both", "marks", marks.results(w, both("marks"), d))
    write("both", "strands", strands.results(both("strands")))
    write("both", "reach", reach.results({k: both(f"reach_{k}") for k in reach.FRAMES}, both("same_author_pairs"),
                                         both("fellow_pupil_pairs"), borrow.m3()))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.answer_key", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--half", choices=("A", "B"), required=True)
    p.add_argument("--only", nargs="+", choices=PARTS, default=list(PARTS))
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--fixture", action="store_true", help="the CI fixture: go without the critics' list")
    sub.add_parser("combine")
    q = sub.add_parser("report")
    q.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        run(a.half, tuple(a.only), a.workers, a.fixture)
    elif a.cmd == "combine":
        combine()
    else:
        from itibar.answer_key import report
        report.main(check=a.check)


if __name__ == "__main__":
    main()
