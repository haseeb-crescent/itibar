"""The text layer's gold set (DECISIONS D146): about forty reports collated by hand, written down in
tests/gold/text_gold.yaml, and checked against the outputs (out/texts.parquet, out/units.parquet, out/sites.parquet)
by `check`. tests/test_text_gold.py asserts every check; reports/text.md lists them.

An entry names a meaning group and states what the text layer must reproduce:

- `versions`: per version id, columns of texts.parquet and their values (kind, attrib_basis, attrib_chains,
  meeting_rawi, designated_rawi, ref_target, copy_of, copy_identical, cut_end, companions …);
- `text_has` / `text_lacks`: per version, a phrase its comparison tokens must (not) hold (normalised, contiguous);
- `segments`: per version, {label: phrase}: the words of that segment label must hold the phrase;
- `notes`: per version, a list of stated differences, each a subset of a parsed note ({type, who_text, text});
- `same_cluster` / `other_cluster`: lists of version ids that must share one text cluster / each sit in another
  cluster than the first; `same_report` / `other_report` likewise for reports; `cluster_min` {version: n}: the
  version's cluster holds at least n versions;
- `sites`: each with an `anchor` {version, has}: the sites where that version's covered reading overlaps the
  phrase's tokens. Over all of them: `same` versions hold the anchor's reading, `differ` versions hold another
  covered reading, `coverage` {version: value}, `cls` {version: class}. `level` (default `family`) picks the
  alignment: `family`, inside the anchor's text family, or `cluster`, across the families of its cluster (D157).

An entry may list `known`: {check-name prefix: reason} for checks the layer is known to fail; they are reported
with the reason and not asserted (tests/test_text_gold.py asserts every other check, and that each known failure
still fails, so a fix is noticed).

Version ids are hadith_id * 100 + block, the same on the corpus and on the CI fixture (which carries the gold groups
whole). An entry or check marked `corpus_only: true` depends on groups outside the fixture and is skipped there;
`clusters_corpus_only: true` skips only an entry's cluster and report checks there (word weights are idf over the
run's grouped versions, so a borderline pair can fall on the other side of θ on the small fixture); a site marked
`corpus_only: true` is skipped there for the same reason (families come from the same weights, and a cluster-level
site needs one of its families to be the anchor)."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import yaml

from itibar import paths
from itibar.text import normalize as N

GOLD = paths.ROOT / "tests" / "gold" / "text_gold.yaml"


def entries(path: Path = GOLD) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def _phrase(p: str) -> list[str]:
    return N.normalize_text(p).split()


def _find(toks: list[str], ph: list[str]) -> tuple[int, int] | None:
    n = len(ph)
    for i in range(len(toks) - n + 1):
        if toks[i:i + n] == ph:
            return i, i + n - 1
    return None


class Outputs:
    """The three tables, read for the gold groups only."""

    def __init__(self, groups: list[int], out_dir: Path | None = None):
        out = out_dir or paths.OUT_DIR
        con = duckdb.connect()
        gl = ",".join(str(int(g)) for g in groups) or "-1"
        t = con.sql(f"SELECT * EXCLUDE (raw, tok_start, tok_end, tok_ana, tok_quran) FROM "
                    f"read_parquet('{out / 'texts.parquet'}') WHERE group_id IN ({gl})").to_arrow_table().to_pylist()
        self.texts = {r["version_id"]: r for r in t}
        raw = con.sql(f"SELECT version_id, raw, seg_start FROM read_parquet('{out / 'texts.parquet'}') "
                      f"WHERE group_id IN ({gl})").fetchall()
        self.raw = {v: (r, s) for v, r, s in raw}
        u = con.sql(f"SELECT * FROM read_parquet('{out / 'units.parquet'}') WHERE group_id IN ({gl})"
                    ).to_arrow_table().to_pylist()
        self.units = {}
        for r in u:
            self.units.setdefault(r["version_id"], []).append(r)
        clusters = sorted({r["cluster_id"] for r in u})
        cl = ",".join("'" + c + "'" for c in clusters) or "''"
        s = con.sql(f"SELECT site_id, cluster_id, site_no, version_id, coverage, reading_id, reading_cmp, cls, "
                    f"tok_from, tok_to, level FROM read_parquet('{out / 'sites.parquet'}') WHERE cluster_id IN ({cl})"
                    ).to_arrow_table().to_pylist()
        self.sites: dict[str, dict[int, dict]] = {}
        for r in s:
            self.sites.setdefault(r["site_id"], {})[r["version_id"]] = r

    def cluster(self, vid: int) -> str | None:
        rs = self.units.get(vid)
        return rs[0]["cluster_id"] if rs else None

    def reports(self, vid: int) -> set[str]:
        return {r["report_id"] for r in self.units.get(vid, [])}

    def segment_words(self, vid: int, label: str) -> list[str]:
        raw, base = self.raw[vid]
        words = []
        for lab, a, b in json.loads(self.texts[vid]["segments"] or "[]"):
            if lab == label:
                words += N.normalize_text(raw[a - base:b - base]).split()
        return words


def check(entry: dict, o: Outputs, fixture: bool = False) -> list[tuple[str, bool, str]]:
    """[(check, passed, detail)] for one entry."""
    out: list[tuple[str, bool, str]] = []

    def put(name, ok, detail=""):
        out.append((name, bool(ok), detail))

    def have(vid) -> bool:
        if vid not in o.texts:
            put(f"{vid} exists", False, "version not in texts.parquet")
            return False
        return True
    for vid, want in (entry.get("versions") or {}).items():
        if not have(vid):
            continue
        for col, val in want.items():
            if col == "corpus_only":
                continue
            if fixture and want.get("corpus_only"):
                continue
            got = o.texts[vid].get(col)
            if isinstance(val, list) and got is not None:
                got = list(got)
            put(f"{vid}.{col} = {val}", got == val, f"got {got}")
    for key, must in (("text_has", True), ("text_lacks", False)):
        for vid, ph in (entry.get(key) or {}).items():
            if not have(vid):
                continue
            for p in ([ph] if isinstance(ph, str) else ph):
                hit = _find(list(o.texts[vid]["tok_cmp"]), _phrase(p)) is not None
                put(f"{vid} {'has' if must else 'lacks'} «{p}»", hit == must,
                    " ".join(o.texts[vid]["tok_cmp"])[:160])
    for vid, segs in (entry.get("segments") or {}).items():
        if not have(vid):
            continue
        for lab, ph in segs.items():
            w = o.segment_words(vid, lab)
            put(f"{vid} {lab} holds «{ph}»", _find(w, _phrase(ph)) is not None, " ".join(w)[:160])
    for vid, notes in (entry.get("notes") or {}).items():
        if not have(vid):
            continue
        got = json.loads(o.texts[vid]["notes"] or "[]")
        for want in notes:
            ok = any(all((g.get(k) == (N.normalize_text(v) if isinstance(v, str) and k != "type" else v))
                         for k, v in want.items()) for g in got)
            put(f"{vid} note {want}", ok, json.dumps(got, ensure_ascii=False)[:200])
    if not (fixture and entry.get("clusters_corpus_only")):
        for grp in entry.get("same_cluster") or []:
            cs = {v: o.cluster(v) for v in grp}
            put(f"one cluster {grp}", len(set(cs.values())) == 1 and None not in cs.values(), str(cs))
        for grp in entry.get("other_cluster") or []:
            c0 = o.cluster(grp[0])
            others = {v: o.cluster(v) for v in grp[1:]}
            put(f"{grp[0]} in another cluster than {grp[1:]}", c0 is not None and all(
                c is not None and c != c0 for c in others.values()), f"{c0} vs {others}")
        for grp in entry.get("same_report") or []:
            rs = [o.reports(v) for v in grp]
            put(f"one report {grp}", bool(set.intersection(*rs)), str(rs))
        for grp in entry.get("other_report") or []:
            r0 = o.reports(grp[0])
            others = {v: o.reports(v) for v in grp[1:]}
            put(f"{grp[0]} in another report than {grp[1:]}", bool(r0) and all(
                rs and not (rs & r0) for rs in others.values()), f"{r0} vs {others}")
        for vid, n in (entry.get("cluster_min") or {}).items():
            c = o.cluster(vid)
            size = sum(1 for rows in o.units.values() if rows[0]["cluster_id"] == c) if c else 0
            put(f"{vid}'s cluster holds at least {n} versions", size >= n, f"{c}: {size}")
    for k, st in enumerate(entry.get("sites") or []):
        a = st["anchor"]
        av, ph = a["version"], _phrase(a["has"])
        if not have(av):
            continue
        span = _find(list(o.texts[av]["tok_cmp"]), ph)
        if span is None:
            put(f"site {k}: «{a['has']}» in {av}", False, "phrase not in the anchor's tokens")
            continue
        cid = o.cluster(av)
        level = st.get("level", "family")
        if fixture and st.get("corpus_only"):
            continue
        rel = [rows for rows in o.sites.values()
               if av in rows and rows[av]["level"] == level and rows[av]["coverage"] == "covered" and rows[av]["reading_cmp"]
               and rows[av]["tok_from"] <= span[1] and rows[av]["tok_to"] >= span[0]
               and rows[av]["cluster_id"] == cid]
        put(f"site {k}: «{a['has']}» is a site in {cid}", bool(rel), f"{len(rel)} sites")
        if not rel:
            continue
        for v in st.get("same") or []:
            ok = all(v in r and r[v]["coverage"] == "covered" and r[v]["reading_id"] == r[av]["reading_id"]
                     for r in rel)
            put(f"site {k}: {v} reads as {av}", ok, str([(r.get(v) or {}).get("reading_cmp") for r in rel])[:160])
        for v in st.get("differ") or []:
            ok = any(v in r and r[v]["coverage"] == "covered" and r[v]["reading_id"] != r[av]["reading_id"]
                     for r in rel)
            put(f"site {k}: {v} reads otherwise than {av}", ok,
                str([((r.get(v) or {}).get("coverage"), (r.get(v) or {}).get("reading_cmp")) for r in rel])[:160])
        for v, cov in (st.get("coverage") or {}).items():
            got = [(r.get(v) or {}).get("coverage") for r in rel]
            put(f"site {k}: {v} is {cov}", all(g == cov for g in got), str(got))
        for v, cls in (st.get("cls") or {}).items():
            got = [(r.get(v) or {}).get("cls") for r in rel if (r.get(v) or {}).get("coverage") == "covered"
                   and r[v]["reading_id"] != r[av]["reading_id"]] or [(r.get(v) or {}).get("cls") for r in rel]
            put(f"site {k}: {v} is {cls}", bool(got) and all(g == cls for g in got), str(got))
    return out


def run(path: Path = GOLD, out_dir: Path | None = None, fixture: bool | None = None) -> list[dict]:
    """Every entry's checks: [{id, group, why, checks: [(name, ok, detail, known_reason or None)]}]."""
    es = entries(path)
    if fixture is None:
        fixture = "fixture" in str(paths.PARQUET_DIR)
    o = Outputs(sorted({int(e["group"]) for e in es}), out_dir)
    res = []
    for e in es:
        if fixture and e.get("corpus_only"):
            continue
        known = e.get("known") or {}
        checks = [(n, ok, d, next((r for p, r in known.items() if n.startswith(p)), None))
                  for n, ok, d in check(e, o, fixture)]
        res.append({"id": e["id"], "group": e["group"], "why": e.get("why", ""), "checks": checks})
    return res


def groups(path: Path = GOLD) -> list[int]:
    return sorted({int(e["group"]) for e in entries(path)})


def summary(res: list[dict]) -> dict:
    """Counts for reports/text.md: checks, passed, known failures, unexpected failures."""
    allc = [c for r in res for c in r["checks"]]
    return {"entries": len(res), "checks": len(allc), "passed": sum(1 for c in allc if c[1]),
            "known_failures": sum(1 for c in allc if not c[1] and c[3]),
            "unexpected_failures": sum(1 for c in allc if not c[1] and not c[3]),
            "known_now_passing": sum(1 for c in allc if c[1] and c[3])}
