"""python -m itibar.traces names --half seen|untouched | sayings --half A|B | together | lists | report [--check]"""

from __future__ import annotations

import argparse
import time

import pandas as pd

from itibar import data
from itibar.traces import base


def say(x, t=time.time()) -> None:
    print(f"{x} ({time.time() - t:.0f} s)", flush=True)


def names(half: str, draws: int | None = None) -> None:
    from itibar.traces import invented, names_test
    S = names_test.Sample(half)
    names_test.run(S, draws)
    if half == "seen":
        invented.run(S)
    say(f"names, {half}")


def sayings(half: str) -> None:
    from itibar.traces import critics, further, lone
    from itibar.traces import sayings as s
    con = data.views()
    r = s.record(half, con)
    b = {"bands": s.by_band(r.e), "by_report": s.by_band(r.e, unit="report"), "chains": r.e["band"].value_counts().to_dict(),
         "sayings": int(r.e["saying"].nunique())}
    say(f"the forecast and the count, {half}")
    b["variants"], b["lean"] = s.variants(r, con), s.lean(r)
    b["planted"] = s.planted(r.e, "trusted") + s.planted(r.e, "weak")
    say("without this or that, the lean, planted inventions")
    b["lone"] = lone.run(r)
    b["lone_by_report"] = lone.run(s.Record(half, r.e.assign(saying=r.e["report"]), r.men, r.level))
    say("lone sayings")
    b["critics"] = critics.run(r, con)
    say("early critics")
    # the late sayings of this half, looked for in this half while settling and in the whole record at the end
    b["bayhaqi"] = s.bayhaqi(r, s.record(None, con) if half == "B" else None, con)
    base.write(half, "sayings", b)
    if half == "A":
        base.write(half, "further", further.run(r, con))
    say("al-Bayhaqī and the rest")


def both() -> None:
    from itibar.traces import sayings as s
    from itibar.traces import together
    con = data.views()
    for half, part in (("seen", "A"), ("untouched", None)):
        if (base.out_dir(half) / "late_names.parquet").exists():
            base.write(half, "together", together.run(base.stored(half, "late_names"), s.record(part, con), con))
            say(f"read together, {half}")


def lists() -> None:
    from itibar.traces import lists as x
    from itibar.traces import sayings as s
    con = data.views()
    r = s.record(None, con)
    men = pd.concat([base.stored(h, "late_names").assign(half=h) for h in ("seen", "untouched")], ignore_index=True)
    m, n = x.late_men(men, r, con), x.new_sayings(r, con)
    x.out("late_names", m)
    x.out("new_sayings", n)
    at = n["saying"].map(base.half_of)
    t = x.new_themes(r, con)
    base.write("lists", "lists", {"late_men": len(m), "unknown_men": len(men), "new": x.summary(n),
                                  "bayhaqi": x.summary(t), "bayhaqi_by_band": x.late_by_band(r, con), "who": x.who(men, con),
                                  **{h: x.summary(n[at == h]) for h in "AB"}})
    say("the two lists")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.traces", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("names")
    p.add_argument("--half", choices=("seen", "untouched"), required=True)
    p.add_argument("--draws", type=int)
    p = sub.add_parser("sayings")
    p.add_argument("--half", choices=("A", "B"), required=True)
    sub.add_parser("together")
    sub.add_parser("lists")
    p = sub.add_parser("report")
    p.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "names":
        names(a.half, a.draws)
    elif a.cmd == "sayings":
        sayings(a.half)
    elif a.cmd == "together":
        both()
    elif a.cmd == "lists":
        lists()
    else:
        from itibar.traces import report
        report.main(check=a.check)


if __name__ == "__main__":
    main()
