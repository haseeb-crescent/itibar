"""The instrument check (reports/wording_predictions.md §7; DECISIONS D170): do the compilers' own notes on how a line
differs («زاد», «غير أنه قال», «لم يذكر») agree with what the words of that line's versions in other books say?

For each `reading`, `addition` and `omission` note with quoted words, the **described line** is the note's chains'
student below the narrator where they part from the text they are compared with (a reference's target, else the
record's attributed text); the **other line** is that text's. Over the report's versions from other compilers on each
line (their own words: `full` or `partial`), the share whose comparison text holds the quoted words (at least two
thirds of their kept words, in order). A note **agrees** if, for an addition or a reading, the described line's share
is at least 0.5 and above the other line's; for an omission the reverse. Testable: both lines have a version from
another compiler. **Pass:** agreement on at least 70% of testable notes, and at least 30 points above the agreement
with the two lines swapped.

    python -m itibar.wording.notes      -> out/wording/notes.parquet, out/wording/notes.json
"""
from __future__ import annotations

import json
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import paths
from itibar.wording import core

TYPES = ("reading", "addition", "omission")
OWN_WORDS = ("full", "partial")
LEAD = frozenset(("النبي", "ﷺ", "رسول"))            # a quoted stretch that starts with a chain («عن نافع عن ابن عمر
                                                     # عن النبي ...») is kept from after the Prophet's name
OUT = paths.OUT_DIR / "wording"


def kept_words(text: str) -> list[str]:
    w = text.split()
    if w and w[0] == "عن":
        for k, x in enumerate(w[:10]):
            if x in LEAD:
                j = k + 1
                while j < len(w) and w[j] in ("الله", "ﷺ", "صلي", "عليه", "وسلم"):
                    j += 1
                w = w[j:]
                break
    return [x for x in w if len(x) > 1]


def lcs(a: list[str], pos: dict[str, list[int]]) -> int:
    """Longest common subsequence of a (the quoted words) with a text given as word -> positions (Hunt-Szymanski)."""
    th: list[int] = []
    for x in a:
        for p in reversed(pos.get(x, ())):
            k = bisect_left(th, p)
            if k == len(th):
                th.append(p)
            else:
                th[k] = p
    return len(th)


def holds(words: list[str], pos: dict[str, list[int]]) -> bool:
    return bool(words) and lcs(words, pos) * 3 >= 2 * len(words)


def build(reports: set | None = None, out_dir: Path | None = None) -> dict:
    """`reports`: only notes on versions of these reports (round 2 runs the check on one half; D175); `out_dir`: where
    to write (round 1's folder by default)."""
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=[
        "version_id", "kind", "notes", "chains", "attrib_chains", "ref_target", "ref_resolved", "compiler",
        "book_id", "tok_cmp"]).to_pandas()
    u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "report_id"]).to_pandas()
    rep_of = dict(zip(u["version_id"], u["report_id"]))
    members = defaultdict(list)
    for v, r in zip(u["version_id"], u["report_id"]):
        members[r].append(v)
    path = core._paths(paths.PARQUET_DIR, paths.OUT_DIR)
    kind = dict(zip(t["version_id"], t["kind"]))
    comp = {v: (c if isinstance(c, str) and c else f"book:{b}") for v, c, b in zip(t["version_id"], t["compiler"],
                                                                                   t["book_id"])}
    book = dict(zip(t["version_id"], t["book_id"]))

    def chains_of(row_ac, row_c):
        ac = list(row_ac) if row_ac is not None and len(row_ac) else []
        return ac or (list(row_c) if row_c is not None else [])
    attrib = {v: chains_of(ac, c) for v, ac, c in zip(t["version_id"], t["attrib_chains"], t["chains"])}
    tok = dict(zip(t["version_id"], t["tok_cmp"]))
    pos_cache: dict[int, dict] = {}

    def pos_of(v):
        if v not in pos_cache:
            d = defaultdict(list)
            for i, w in enumerate(tok.get(v, ()) if tok.get(v) is not None else ()):
                d[w].append(i)
            pos_cache[v] = d
        return pos_cache[v]
    rows, why, considered = [], Counter(), 0
    nt = t[t["notes"].notna()]
    for v, notes, chs, tgt, res in zip(nt["version_id"], nt["notes"], nt["chains"], nt["ref_target"],
                                       nt["ref_resolved"]):
        rep = rep_of.get(v)
        if reports is not None and rep not in reports:
            continue
        for k, note in enumerate(json.loads(notes)):
            if note["type"] not in TYPES:
                continue
            considered += 1
            base = {"version_id": int(v), "note": k, "type": note["type"], "phrase": note["phrase"],
                    "book_id": int(book[v]), "report_id": rep}
            words = kept_words(note.get("text") or "")
            if not words:
                why["no quoted words"] += 1
                continue
            if rep is None:
                why["version in no report"] += 1
                continue
            if bool(res) and tgt == tgt and tgt is not None:
                other_chs = attrib.get(int(tgt), [])
                desc = list(note.get("chains") or []) or (list(chs) if chs is not None else [])
            else:
                other_chs = attrib.get(v, [])
                desc = [c for c in (note.get("chains") or []) if c not in set(other_chs)]
            if not desc or not other_chs:
                why["no described or compared chain"] += 1
                continue
            best = None
            for d in desc:
                pd_ = path.get(int(d))
                for c in other_chs:
                    pc = path.get(int(c))
                    if not pd_ or not pc:
                        continue
                    m = 0
                    while m < len(pd_) and m < len(pc) and pd_[m] == pc[m]:
                        m += 1
                    if m == 0 or m >= len(pd_) or m >= len(pc):
                        continue                    # different companions, or one line inside the other
                    if best is None or m > best[0]:
                        best = (m, pd_[:m + 1], pc[:m + 1])
            if best is None:
                why["lines do not part below the companion"] += 1
                continue
            m, dl, ol = best
            me = comp.get(v)

            def on(line):
                out = []
                for x in members.get(rep, ()):
                    if kind.get(x) not in OWN_WORDS or comp.get(x) == me or x == v:
                        continue
                    if any(path.get(int(c), ())[:len(line)] == line for c in attrib.get(x, [])):
                        out.append(x)
                return out
            dv, ov = on(dl), on(ol)
            row = {**base, "words": len(words), "parting_narrator": int(dl[m - 1]), "depth": m - 1,
                   "described_student": int(dl[m]), "other_student": int(ol[m]), "n_described": len(dv),
                   "n_other": len(ov)}
            if not dv or not ov:
                why["a line without a version from another compiler"] += 1
                rows.append({**row, "testable": False})
                continue
            sd = float(np.mean([holds(words, pos_of(x)) for x in dv]))
            so = float(np.mean([holds(words, pos_of(x)) for x in ov]))
            if note["type"] == "omission":
                agree, swapped = (so >= 0.5 and so > sd), (sd >= 0.5 and sd > so)
            else:
                agree, swapped = (sd >= 0.5 and sd > so), (so >= 0.5 and so > sd)
            rows.append({**row, "testable": True, "share_described": sd, "share_other": so, "agree": bool(agree),
                         "agree_swapped": bool(swapped)})
    df = pd.DataFrame(rows)
    out = Path(out_dir) if out_dir is not None else OUT
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "notes.parquet", index=False)
    te = df[df["testable"]] if len(df) else df
    from itibar.wording import stats
    summary = {"notes": considered, "left_out": dict(why), "testable": int(len(te))}
    if len(te):
        x, n = int(te["agree"].sum()), len(te)
        xs = int(te["agree_swapped"].sum())
        summary.update(agreement=x / n, agreement_ci=list(stats.wilson(x, n)), swapped=xs / n,
                       margin=(x - xs) / n, passed=bool(x / n >= 0.70 and (x - xs) / n >= 0.30))
        summary["by_type"] = {k: {"testable": int(len(g)), "agreement": float(g["agree"].mean()),
                                  "swapped": float(g["agree_swapped"].mean())} for k, g in te.groupby("type")}
        bk = te.groupby("book_id").agg(n=("agree", "size"), agreement=("agree", "mean"),
                                       swapped=("agree_swapped", "mean"))
        summary["by_book"] = {int(b): {"testable": int(r.n), "agreement": float(r.agreement),
                                       "swapped": float(r.swapped)} for b, r in bk[bk["n"] >= 30].iterrows()}
    (out / "notes.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=1))
