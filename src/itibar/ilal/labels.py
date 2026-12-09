"""The ʿilal labels: pending exports, the gate, imports and agreement (step 2; DECISIONS D194-D196).

The contract is labels/ilal/contract.md. Label files:

- labels/ilal/<family>/<work>.jsonl: one accepted row per case, sorted by case id; `family` is `claude`, `codex` or
  `final` (the adjudicated set). Each row is the labeller's object, with its quotes replaced by the case's own
  slices, plus provenance (`producer`, `model`, `created`) and, in each verdict, `confidence_words` (the class read
  from the quoted words, config/ilal.yaml) and `class_source` (`words` or `label`).

Commands:

    python -m itibar.ilal.labels pending --role A --out labels/pending/ilal/A [--batch 25] [--max-chars 24000] [--work dq]
    python -m itibar.ilal.labels check FILE...            # the gate, read only: prints every rejected row's errors
    python -m itibar.ilal.labels import FILE... --family claude --producer claude:2026-12-09:A --model …
    python -m itibar.ilal.labels status [--family claude]
    python -m itibar.ilal.labels agree --a claude --b codex [--out reports/ilal/agreement.json]
    python -m itibar.ilal.labels gold [--write]          # the gold cases (labels/ilal/gold.json), fixed before labels
    python -m itibar.ilal.labels adjudicate-pending [--out labels/pending/ilal/adjudicate]
    python -m itibar.ilal.labels spotcheck [--family final]   # labels/ilal/gold_haseeb.md
    python -m itibar.ilal.labels audit [--family claude] [--ids FILE]
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from itibar import paths
from itibar.ilal import segment, sources, words
from itibar.ilal.text import Snapper, skel

LABELS_DIR = paths.ROOT / "labels" / "ilal"
CONTRACT = LABELS_DIR / "contract.md"
PENDING_DIR = paths.ROOT / "labels" / "pending" / "ilal"
BATCH = 25
MAX_CHARS = 24000
CONTRACT_VERSION = 1

TOP_KEYS = {"case_id", "source_sha", "kind", "asker", "answerers", "hadith", "disputes", "verdicts", "unsure", "note"}
PROVENANCE = {"producer", "model", "created", "contract"}
_DID = re.compile(r"^d[1-9][0-9]*$")
_VID = re.compile(r"^v[1-9][0-9]*$")
_WITHIN = re.compile(r"^(d[1-9][0-9]*)/(v[1-9][0-9]*)$")


def enums() -> dict[str, set[str]]:
    return {k: set(v) for k, v in segment.config()["enums"].items()}


def load_cases() -> dict[str, dict]:
    return {c["case_id"]: c for c in segment.read_cases()}


# ------------------------------------------------------------------------------------------------ the gate

class Gate:
    """Check one labeller row against its case; return the stored row (quotes snapped) and the errors."""

    def __init__(self, case: dict, en: dict[str, set[str]]):
        self.case = case
        self.en = en
        self.snapper = Snapper(case["text"])
        self.errors: list[str] = []
        self.snapped = 0

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def span(self, v, where: str, nullable: bool = True):
        if v is None:
            if not nullable:
                self.err(f"{where}: a quote is required")
            return None
        if not isinstance(v, str):
            self.err(f"{where}: a quote must be a string")
            return None
        got = self.snapper.snap(v)
        if got is None:
            self.err(f"{where}: «{v}» is not in the case")
            return None
        if got[2] != "exact":
            self.snapped += 1
        return got[0]

    def spans(self, v, where: str) -> list[str]:
        if not isinstance(v, list):
            self.err(f"{where}: must be a list")
            return []
        out = []
        for k, x in enumerate(v):
            s = self.span(x, f"{where}[{k}]", nullable=False)
            if s is not None:
                out.append(s)
        return out

    def enum(self, v, name: str, where: str, nullable: bool = False):
        if v is None and nullable:
            return None
        if v not in self.en[name]:
            self.err(f"{where}: {v!r} is not one of {name}")
            return None
        return v

    def enum_list(self, v, name: str, where: str, nonempty: bool = False) -> list[str]:
        if not isinstance(v, list):
            self.err(f"{where}: must be a list")
            return []
        if nonempty and not v:
            self.err(f"{where}: must not be empty")
        out = []
        for x in v:
            if self.enum(x, name, where) is not None:
                out.append(x)
        return out

    def person(self, v, where: str, quote_required: bool = False):
        if not isinstance(v, dict) or set(v) != {"who", "quote"}:
            self.err(f"{where}: must be {{who, quote}}")
            return None
        return {"who": self.enum(v["who"], "who", where + ".who"),
                "quote": self.span(v["quote"], where + ".quote", nullable=not quote_required)}

    def run(self, row: dict) -> dict | None:
        keys = set(row) - PROVENANCE
        if keys != TOP_KEYS:
            missing, extra = TOP_KEYS - keys, keys - TOP_KEYS
            self.err(f"keys: missing {sorted(missing)}, not allowed {sorted(extra)}")
            return None
        if row["source_sha"] != self.case["sha"]:
            self.err(f"source_sha {row['source_sha']!r} is not the case's {self.case['sha']!r}")
        out: dict = {"case_id": row["case_id"], "source_sha": row["source_sha"]}
        kind = out["kind"] = self.enum(row["kind"], "kind", "kind")
        out["asker"] = self.person(row["asker"], "asker")
        if not isinstance(row["answerers"], list):
            self.err("answerers: must be a list")
            out["answerers"] = []
        else:
            out["answerers"] = [self.person(a, f"answerers[{k}]") for k, a in enumerate(row["answerers"])]
        h = row["hadith"]
        if h is None:
            if kind in ("case", "listing"):
                self.err(f"hadith: required for kind {kind}")
            out["hadith"] = None
        elif not isinstance(h, dict) or set(h) != {"companion", "opening", "gloss", "topic"}:
            self.err("hadith: must be {companion, opening, gloss, topic}")
            out["hadith"] = None
        else:
            if h["gloss"] is not None and (not isinstance(h["gloss"], str) or len(h["gloss"]) > 160):
                self.err("hadith.gloss: a string of at most 160 characters")
            out["hadith"] = {"companion": self.span(h["companion"], "hadith.companion"),
                             "opening": self.span(h["opening"], "hadith.opening"),
                             "gloss": h["gloss"], "topic": self.enum(h["topic"], "topic", "hadith.topic")}
        out["disputes"], vids = self.disputes(row["disputes"])
        out["verdicts"] = self.verdicts(row["verdicts"], vids)
        if kind in ("listing", "rijal", "other") and (out["disputes"] or out["verdicts"]):
            self.err(f"kind {kind}: disputes and verdicts must be empty")
        if kind == "case" and not out["disputes"] and not any(v.get("dispute") is None for v in out["verdicts"]):
            self.err("kind case: needs a dispute or a verdict on the whole hadith (whole, or none)")
        u = row["unsure"]
        if not isinstance(u, list) or not all(isinstance(x, str) for x in u):
            self.err("unsure: a list of strings")
        out["unsure"] = u if isinstance(u, list) else []
        n = row["note"]
        if n is not None and (not isinstance(n, str) or len(n) > 400):
            self.err("note: a string of at most 400 characters, or null")
        out["note"] = n
        return out

    def disputes(self, ds) -> tuple[list[dict], dict[str, set[str]]]:
        out: list[dict] = []
        vids: dict[str, set[str]] = {}
        if not isinstance(ds, list):
            self.err("disputes: must be a list")
            return out, vids
        keys = {"id", "pivot", "pivot_basis", "within", "versions"}
        vkeys = {"id", "carriers", "route", "form", "wording", "asked", "in_sahih"}
        for k, d in enumerate(ds):
            w = f"disputes[{k}]"
            if not isinstance(d, dict) or set(d) != keys:
                self.err(f"{w}: must have exactly {sorted(keys)}")
                continue
            if not isinstance(d["id"], str) or not _DID.match(d["id"]) or d["id"] in vids:
                self.err(f"{w}.id: {d['id']!r} must be a new d1, d2, …")
                continue
            pivot = self.span(d["pivot"], f"{w}.pivot")
            basis = self.enum(d["pivot_basis"], "pivot_basis", f"{w}.pivot_basis", nullable=True)
            if d["pivot"] is not None and basis is None:
                self.err(f"{w}.pivot_basis: required when a pivot is given")
            vs, seen = [], set()
            if not isinstance(d["versions"], list) or not d["versions"]:
                self.err(f"{w}.versions: a non-empty list")
            for j, v in enumerate(d["versions"] or []):
                vw = f"{w}.versions[{j}]"
                if not isinstance(v, dict) or set(v) != vkeys:
                    self.err(f"{vw}: must have exactly {sorted(vkeys)}")
                    continue
                if not isinstance(v["id"], str) or not _VID.match(v["id"]) or v["id"] in seen:
                    self.err(f"{vw}.id: {v['id']!r} must be a new v1, v2, …")
                    continue
                seen.add(v["id"])
                for b in ("asked", "in_sahih"):
                    if not isinstance(v[b], bool):
                        self.err(f"{vw}.{b}: true or false")
                vs.append({"id": v["id"], "carriers": self.spans(v["carriers"], f"{vw}.carriers"),
                           "route": self.spans(v["route"], f"{vw}.route"),
                           "form": self.enum_list(v["form"], "form", f"{vw}.form", nonempty=True),
                           "wording": self.span(v["wording"], f"{vw}.wording"),
                           "asked": v["asked"], "in_sahih": v["in_sahih"]})
            vids[d["id"]] = seen
            out.append({"id": d["id"], "pivot": pivot, "pivot_basis": basis, "within": d["within"], "versions": vs})
        for d in out:  # `within` must name a version of an earlier dispute
            if d["within"] is None:
                continue
            m = _WITHIN.match(str(d["within"]))
            if not m or m.group(1) not in vids or m.group(2) not in vids[m.group(1)] or m.group(1) == d["id"]:
                self.err(f"dispute {d['id']}.within: {d['within']!r} is not another dispute's version")
        return out, vids

    def verdicts(self, vs, vids: dict[str, set[str]]) -> list[dict]:
        out: list[dict] = []
        if not isinstance(vs, list):
            self.err("verdicts: must be a list")
            return out
        keys = {"by", "dispute", "outcome", "preferred", "rejected", "words", "confidence", "reasons", "blamed",
                "defects", "wording"}
        for k, v in enumerate(vs):
            w = f"verdicts[{k}]"
            if not isinstance(v, dict) or set(v) != keys:
                self.err(f"{w}: must have exactly {sorted(keys)}")
                continue
            by = self.enum(v["by"], "who", f"{w}.by")
            outcome = self.enum(v["outcome"], "outcome", f"{w}.outcome")
            did = v["dispute"]
            if did is not None and did not in vids:
                self.err(f"{w}.dispute: {did!r} is not a dispute of this case")
            if outcome == "whole" and did is not None:
                self.err(f"{w}: a verdict on the whole hadith has dispute null")
            if outcome not in (None, "whole", "none") and did is None:
                self.err(f"{w}: outcome {outcome} needs a dispute")
            allowed = vids.get(did, set())
            pref, rej = v["preferred"], v["rejected"]
            if not isinstance(pref, list) or not isinstance(rej, list):
                self.err(f"{w}: preferred and rejected are lists")
                pref, rej = [], []
            for x in pref + rej:
                if x not in allowed:
                    self.err(f"{w}: version {x!r} is not in dispute {did!r}")
            if set(pref) & set(rej):
                self.err(f"{w}: a version is both preferred and rejected")
            if outcome == "prefer" and not pref:
                self.err(f"{w}: prefer needs at least one preferred version")
            if outcome == "reject" and (pref or not rej):
                self.err(f"{w}: reject has rejected versions and no preferred")
            if outcome in ("whole", "none") and (pref or rej):
                self.err(f"{w}: {outcome} has no preferred or rejected versions")
            wq = self.spans(v["words"], f"{w}.words")
            conf = self.enum(v["confidence"], "confidence", f"{w}.confidence", nullable=True)
            if outcome == "none":
                if conf is not None:
                    self.err(f"{w}: outcome none has confidence null")
            else:
                if not v["words"]:
                    self.err(f"{w}: words are required unless the outcome is none")
                if conf is None:
                    self.err(f"{w}: confidence is required unless the outcome is none")
            reasons = []
            if not isinstance(v["reasons"], list):
                self.err(f"{w}.reasons: must be a list")
            else:
                for j, r in enumerate(v["reasons"]):
                    if not isinstance(r, dict) or set(r) != {"class", "quote"}:
                        self.err(f"{w}.reasons[{j}]: must be {{class, quote}}")
                        continue
                    reasons.append({"class": self.enum(r["class"], "reason", f"{w}.reasons[{j}].class"),
                                    "quote": self.span(r["quote"], f"{w}.reasons[{j}].quote", nullable=False)})
            wd = v["wording"]
            wording = None
            if not isinstance(wd, dict) or set(wd) != {"concerns_words", "kind", "words"}:
                self.err(f"{w}.wording: must be {{concerns_words, kind, words}}")
            elif not isinstance(wd["concerns_words"], bool):
                self.err(f"{w}.wording.concerns_words: true or false")
            else:
                if wd["concerns_words"]:
                    kind = self.enum(wd["kind"], "wording_kind", f"{w}.wording.kind")
                    ws = self.spans(wd["words"], f"{w}.wording.words")
                    if not wd["words"]:
                        self.err(f"{w}.wording.words: quote the words at issue")
                else:
                    kind, ws = None, []
                    if wd["kind"] is not None or wd["words"]:
                        self.err(f"{w}.wording: kind null and words empty when concerns_words is false")
                wording = {"concerns_words": wd["concerns_words"], "kind": kind, "words": ws}
            cls, forms = words.classify(wq)
            out.append({"by": by, "dispute": did, "outcome": outcome, "preferred": pref, "rejected": rej,
                        "words": wq, "confidence": conf, "reasons": reasons,
                        "blamed": self.spans(v["blamed"], f"{w}.blamed"),
                        "defects": self.enum_list(v["defects"], "defect", f"{w}.defects"),
                        "wording": wording,
                        "confidence_words": cls, "class_source": "words" if cls else "label"})
        return out


DERIVED_VERDICT = {"confidence_words", "class_source"}


def strip_derived(row: dict) -> dict:
    """A stored row back to the labeller's object (no provenance, no derived verdict fields)."""
    out = {k: v for k, v in row.items() if k in TOP_KEYS}
    out["verdicts"] = [{k: v for k, v in x.items() if k not in DERIVED_VERDICT} for x in row.get("verdicts", [])]
    return out


def check_row(row: dict, cases: dict[str, dict], en: dict[str, set[str]] | None = None) -> tuple[dict | None, list[str], int]:
    """(the stored row or None, errors, quotes snapped by skeleton)."""
    en = en or enums()
    if not isinstance(row, dict) or "case_id" not in row:
        return None, ["not an object with a case_id"], 0
    case = cases.get(row["case_id"])
    if case is None:
        return None, [f"{row.get('case_id')!r} is not a case"], 0
    g = Gate(case, en)
    out = g.run(row)
    if g.errors:
        return None, g.errors, g.snapped
    return out, [], g.snapped


def read_jsonl(path: str | Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for k, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                rows.append({"_parse_error": f"{path}:{k}: {e}"})
    return rows


# ------------------------------------------------------------------------------------------------ files

def family_path(family: str, work: str) -> Path:
    return LABELS_DIR / family / f"{work}.jsonl"


def read_family(family: str) -> dict[str, dict]:
    out = {}
    for w in sources.WORKS:
        p = family_path(family, w)
        if p.exists():
            for r in read_jsonl(p):
                out[r["case_id"]] = r
    return out


def write_family(family: str, rows: dict[str, dict]) -> None:
    by_work: dict[str, list[dict]] = defaultdict(list)
    prefix = {segment.config()["segment"][w]["prefix"]: w for w in sources.WORKS}
    for cid, r in rows.items():
        by_work[prefix[cid.split(":")[0]]].append(r)
    for w, rs in by_work.items():
        p = family_path(family, w)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            for r in sorted(rs, key=lambda r: r["case_id"]):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


def labelled_cases() -> list[dict]:
    """The cases that are labelled: every segmented case (the Ilzāmāt are not segmented; D193)."""
    return segment.read_cases()


def pending(role: str, out: Path, family: str = "claude", batch: int = BATCH, work: str | None = None,
            ids: list[str] | None = None, max_chars: int = MAX_CHARS) -> dict:
    """Write the cases `family` has not labelled to batch files `out/ilal-NNNN.jsonl`, with a copy of the contract.

    A batch closes at `batch` cases or when its texts reach `max_chars` characters (al-Dāraquṭnī's answers run long).
    """
    done = set(read_family(family))
    todo = [c for c in labelled_cases() if c["case_id"] not in done and (work is None or c["case_id"].startswith(work + ":"))]
    if ids is not None:
        keep = set(ids)
        todo = [c for c in todo if c["case_id"] in keep]
    out.mkdir(parents=True, exist_ok=True)
    groups: list[list[dict]] = []
    size = 0
    for c in todo:
        if not groups or len(groups[-1]) >= batch or (groups[-1] and size + len(c["text"]) > max_chars):
            groups.append([])
            size = 0
        groups[-1].append(c)
        size += len(c["text"])
    n = 0
    for g in groups:
        n += 1
        with open(out / f"ilal-{n:04d}.jsonl", "w", encoding="utf-8") as f:
            for c in g:
                f.write(json.dumps({"case_id": c["case_id"], "source_sha": c["sha"], "work": c["work"],
                                    "number": c["number"], "chapter": c["chapter"], "text": c["text"]},
                                   ensure_ascii=False) + "\n")
    (out / "CONTRACT.md").write_text(CONTRACT.read_text(encoding="utf-8"), encoding="utf-8")
    return {"role": role, "cases": len(todo), "batches": n, "out": str(out)}


def check_files(files: list[str], cases: dict[str, dict] | None = None) -> dict:
    cases = cases or load_cases()
    en = enums()
    ok, bad, snapped = 0, [], 0
    for f in files:
        for r in read_jsonl(f):
            if "_parse_error" in r:
                bad.append({"case_id": None, "errors": [r["_parse_error"]]})
                continue
            out, errs, s = check_row(r, cases, en)
            snapped += s
            if out is None:
                bad.append({"case_id": r.get("case_id"), "errors": errs})
            else:
                ok += 1
    return {"accepted": ok, "rejected": len(bad), "snapped_quotes": snapped, "errors": bad}


def import_files(files: list[str], family: str, producer: str, model: str | None, created: str | None = None) -> dict:
    cases = load_cases()
    en = enums()
    rows = read_family(family)
    created = created or dt.date.today().isoformat()
    acc, rej, replaced, seen = 0, [], 0, set()
    for f in files:
        for r in read_jsonl(f):
            if "_parse_error" in r:
                rej.append({"case_id": None, "errors": [r["_parse_error"]]})
                continue
            if r.get("case_id") in seen:
                rej.append({"case_id": r.get("case_id"), "errors": ["the case appears twice in this import"]})
                continue
            out, errs, _ = check_row(r, cases, en)
            if out is None:
                rej.append({"case_id": r.get("case_id"), "errors": errs})
                continue
            seen.add(out["case_id"])
            out.update({"producer": producer, "model": model, "created": created, "contract": CONTRACT_VERSION})
            replaced += out["case_id"] in rows
            rows[out["case_id"]] = out
            acc += 1
    write_family(family, rows)
    return {"accepted": acc, "rejected": len(rej), "replaced": replaced, "rejects": rej}


def status(family: str) -> dict:
    rows = read_family(family)
    cases = labelled_cases()
    by_work = Counter(c["work"] for c in cases)
    have = Counter(c["work"] for c in cases if c["case_id"] in rows)
    stale = [cid for cid, r in rows.items() if cid in {c["case_id"] for c in cases} and
             r["source_sha"] != next(c["sha"] for c in cases if c["case_id"] == cid)]
    return {"family": family, "cases": dict(by_work), "labelled": dict(have), "stale": stale}


# ------------------------------------------------------------------------------------------------ agreement

def _kappa(pairs: list[tuple]) -> float | None:
    if len(pairs) < 2:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe >= 1 else round((po - pe) / (1 - pe), 3)


def _names(xs: list[str] | None) -> frozenset[str]:
    return frozenset(skel(x) for x in (xs or []))


def _jacc(a: frozenset, b: frozenset) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def _match_versions(da: dict, db: dict) -> dict[str, str]:
    """Pair the versions of two labels of one dispute by their carriers and route (greedy on Jaccard)."""
    def sig(v):
        return _names(v["carriers"]) | {"^" + x for x in _names(v["route"])}
    pairs = sorted(((_jacc(sig(va), sig(vb)), va["id"], vb["id"]) for va in da["versions"] for vb in db["versions"]),
                   reverse=True)
    out, ua, ub = {}, set(), set()
    for s, a, b in pairs:
        if s > 0 and a not in ua and b not in ub:
            out[a] = b
            ua.add(a)
            ub.add(b)
    return out


def agree(fa: str, fb: str) -> dict:
    A, B = read_family(fa), read_family(fb)
    both = sorted(set(A) & set(B))
    res: dict = {"a": fa, "b": fb, "cases": len(both), "fields": {}}
    f = res["fields"]

    def add(name, pairs, kappa=True):
        if not pairs:
            return
        f[name] = {"n": len(pairs), "agree": round(sum(a == b for a, b in pairs) / len(pairs), 3)}
        if kappa:
            f[name]["kappa"] = _kappa(pairs)

    kind, topic, comp, pivot, ndisp, outcome, conf, conc, answ = [], [], [], [], [], [], [], [], []
    pref_ok, form_pairs, defects, reasons, blamed, carriers = [], [], [], [], [], []
    for cid in both:
        a, b = A[cid], B[cid]
        kind.append((a["kind"], b["kind"]))
        if a["kind"] != "case" or b["kind"] != "case":
            continue
        answ.append((frozenset(x["who"] for x in a["answerers"]), frozenset(x["who"] for x in b["answerers"])))
        ha, hb = a["hadith"] or {}, b["hadith"] or {}
        topic.append((ha.get("topic"), hb.get("topic")))
        comp.append((skel(ha.get("companion") or ""), skel(hb.get("companion") or "")))
        ndisp.append((min(len(a["disputes"]), 3), min(len(b["disputes"]), 3)))
        if a["disputes"] and b["disputes"]:
            d1a, d1b = a["disputes"][0], b["disputes"][0]
            pivot.append((skel(d1a["pivot"] or ""), skel(d1b["pivot"] or "")))
            vm = _match_versions(d1a, d1b)
            for va in d1a["versions"]:
                vb = next((x for x in d1b["versions"] if x["id"] == vm.get(va["id"])), None)
                if vb:
                    form_pairs.append((frozenset(va["form"]), frozenset(vb["form"])))
                    carriers.append(_jacc(_names(va["carriers"]), _names(vb["carriers"])))
            # the first verdict on d1 by each critic both labels have
            for va_ in a["verdicts"]:
                if va_["dispute"] != d1a["id"]:
                    continue
                vb_ = next((x for x in b["verdicts"] if x["dispute"] == d1b["id"] and x["by"] == va_["by"]), None)
                if vb_ is None:
                    continue
                outcome.append((va_["outcome"], vb_["outcome"]))
                conf.append((va_.get("confidence_words") or va_["confidence"],
                             vb_.get("confidence_words") or vb_["confidence"]))
                if va_["outcome"] == "prefer" and vb_["outcome"] == "prefer":
                    pref_ok.append(frozenset(vm.get(x, "?") for x in va_["preferred"]) == frozenset(vb_["preferred"]))
                defects.append(_jacc(frozenset(va_["defects"]), frozenset(vb_["defects"])))
                reasons.append(_jacc(frozenset(r["class"] for r in va_["reasons"]),
                                     frozenset(r["class"] for r in vb_["reasons"])))
                blamed.append(_jacc(_names(va_["blamed"]), _names(vb_["blamed"])))
                conc.append((va_["wording"]["concerns_words"], vb_["wording"]["concerns_words"]))
                break
    add("kind", kind)
    add("answerers (set)", answ, kappa=False)
    add("topic", topic)
    add("companion (skeleton)", comp, kappa=False)
    add("disputes (1, 2, 3+)", ndisp)
    add("pivot of d1 (skeleton)", pivot, kappa=False)
    add("form of matched versions (set)", form_pairs, kappa=False)
    add("outcome of the first verdict on d1", outcome)
    add("confidence class", conf)
    add("concerns the words", conc)
    if pref_ok:
        f["preferred version (both prefer)"] = {"n": len(pref_ok), "agree": round(sum(pref_ok) / len(pref_ok), 3)}
    for name, xs in (("carriers (mean Jaccard)", carriers), ("defects (mean Jaccard)", defects),
                     ("reasons (mean Jaccard)", reasons), ("blamed (mean Jaccard)", blamed)):
        if xs:
            f[name] = {"n": len(xs), "mean": round(sum(xs) / len(xs), 3)}
    return res


# ------------------------------------------------------------------------------------------------ gold and adjudication

GOLD = LABELS_DIR / "gold.json"
GOLD_PER_WORK = 15
HASEEB_PER_WORK = (4, 4, 4, 3)      # the 15 the maintainer spot-checks, in sources.WORKS order


def gold(per_work: int = GOLD_PER_WORK) -> list[dict]:
    """The gold cases, fixed before any label exists: in each work, the `per_work` cases with the smallest keyed hash
    (blake2b of "ilal-gold:" + case id, keyed with the split seed). The first few of each work, by the same order,
    are the maintainer's spot-check."""
    import hashlib
    seed = str(segment.config()["split_seed"]).encode()
    out = []
    for w, k_h in zip(sources.WORKS, HASEEB_PER_WORK):
        cs = segment.read_cases(w)
        ranked = sorted(cs, key=lambda c: hashlib.blake2b(("ilal-gold:" + c["case_id"]).encode(), key=seed,
                                                          digest_size=16).hexdigest())
        for r, c in enumerate(ranked[:per_work]):
            out.append({"case_id": c["case_id"], "work": w, "rank": r + 1, "haseeb": r < k_h})
    return out


def gold_ids(haseeb: bool = False) -> list[str]:
    rows = json.loads(GOLD.read_text(encoding="utf-8")) if GOLD.exists() else gold()
    return [r["case_id"] for r in rows if r["haseeb"] or not haseeb]


_SKIP = {"gloss", "note", "unsure", "producer", "model", "created", "contract", "confidence_words", "class_source",
         "source_sha", "case_id"}


def _norm(x):
    """A label value with every quote reduced to its skeleton, for comparison."""
    if isinstance(x, str):
        return skel(x)
    if isinstance(x, list):
        return [_norm(v) for v in x]
    if isinstance(x, dict):
        return {k: _norm(v) for k, v in x.items() if k not in _SKIP}
    return x


def differences(a: dict, b: dict) -> list[str]:
    """The paths at which two labels of one case differ (quotes compared by skeleton; gloss, note and unsure left out;
    lists of objects compared position by position, so a shifted version shows as several differences)."""
    out: list[str] = []

    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                walk(x.get(k), y.get(k), f"{path}.{k}" if path else k)
        elif isinstance(x, list) and isinstance(y, list) and any(isinstance(v, dict) for v in x + y):
            if len(x) != len(y):
                out.append(f"{path} (count {len(x)} vs {len(y)})")
            for i, (u, v) in enumerate(zip(x, y)):
                key = u.get("id", i) if isinstance(u, dict) else i
                walk(u, v, f"{path}.{key}")
        elif isinstance(x, list) and isinstance(y, list):
            if sorted(map(json.dumps, x)) != sorted(map(json.dumps, y)):
                out.append(path)
        elif x != y:
            out.append(path)

    walk(_norm(strip_derived(a)), _norm(strip_derived(b)), "")
    return out


def adjudication_pending(out: Path, fa: str = "claude", fb: str = "codex", batch: int = 20,
                         max_chars: int = MAX_CHARS) -> dict:
    """Batches for the adjudicator: each line has the case, both labels (as their labellers' objects) and the paths
    at which they differ. Cases already in `final` are left out."""
    A, B, F = read_family(fa), read_family(fb), read_family("final")
    gold_set = set(gold_ids())
    cases = [c for c in labelled_cases() if c["case_id"] in A and c["case_id"] in B and c["case_id"] not in F]
    out.mkdir(parents=True, exist_ok=True)
    groups: list[list[dict]] = []
    size = 0
    same = 0
    for c in cases:
        a, b = A[c["case_id"]], B[c["case_id"]]
        diff = differences(a, b)
        same += not diff
        row = {"case_id": c["case_id"], "source_sha": c["sha"], "work": c["work"], "number": c["number"],
               "chapter": c["chapter"], "gold": c["case_id"] in gold_set, "text": c["text"],
               "differ": diff, fa: strip_derived(a), fb: strip_derived(b)}
        n = len(json.dumps(row, ensure_ascii=False))
        if not groups or len(groups[-1]) >= batch or (groups[-1] and size + n > max_chars * 3):
            groups.append([])
            size = 0
        groups[-1].append(row)
        size += n
    for k, g in enumerate(groups, 1):
        with open(out / f"adj-{k:04d}.jsonl", "w", encoding="utf-8") as f:
            for row in g:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (out / "CONTRACT.md").write_text(CONTRACT.read_text(encoding="utf-8"), encoding="utf-8")
    return {"cases": len(cases), "identical": same, "batches": len(groups), "out": str(out),
            "missing": {fa: len([c for c in labelled_cases() if c["case_id"] not in A]),
                        fb: len([c for c in labelled_cases() if c["case_id"] not in B])}}


def explain(case: dict, row: dict) -> str:
    """One label in plain words, for a person checking it against the case (the maintainer's spot-check)."""
    where = (f"vol. {case['volume']} " if case.get("volume") else "") + f"p. {case['page']}"
    L = [f"### {case['case_id']} ({case['work']}, no. {case['number']}, {where})", ""]
    if case.get("citation"):
        L += [f"Source: {case['citation']}", ""]
    L += ["<details><summary>Case text</summary>", "", case["text"], "", "</details>", ""]
    L.append(f"- **Kind:** {row['kind']}")
    if row.get("asker"):
        q = row["asker"].get("quote")
        L.append(f"- **Asker:** {row['asker']['who']}" + (f" «{q}»" if q else ""))
    L.append("- **Answerers:** " + (", ".join(a["who"] + (f" «{a['quote']}»" if a.get("quote") else "")
                                           for a in row["answerers"]) or "-"))
    h = row.get("hadith")
    if h:
        L.append(f"- **Hadith:** companion «{h.get('companion') or '-'}», opening «{h.get('opening') or '-'}», "
                 f"topic {h.get('topic')}; {h.get('gloss') or ''}")
    for d in row["disputes"]:
        within = f", inside {d['within']}" if d.get("within") else ""
        L.append(f"- **Dispute {d['id']}** at «{d.get('pivot') or '-'}» ({d['pivot_basis']}{within}):")
        for v in d["versions"]:
            flags = [x for x, on in (("asked", v["asked"]), ("in the Ṣaḥīḥ", v["in_sahih"])) if on]
            L.append(f"  - {v['id']}: carriers " + ("، ".join(f"«{c}»" for c in v["carriers"]) or "-") +
                     "; route upward " + (", ".join(f"«{c}»" for c in v["route"]) or "-") +
                     f"; form {', '.join(v['form'])}" + (f"; wording «{v['wording']}»" if v.get("wording") else "") +
                     (f" ({', '.join(flags)})" if flags else ""))
    for k, v in enumerate(row["verdicts"]):
        pr = (f" preferred {', '.join(v['preferred'])}" if v["preferred"] else "") + \
             (f" rejected {', '.join(v['rejected'])}" if v["rejected"] else "")
        L.append(f"- **Verdict {k}** by {v['by']} on {v['dispute'] or 'the whole hadith'}: {v['outcome']}{pr}, "
                 f"{v['confidence']}; words " + ("، ".join(f"«{w}»" for w in v["words"]) or "-"))
        if v["reasons"]:
            L.append("  - reasons: " + "; ".join(f"{r['class']} «{r['quote']}»" for r in v["reasons"]))
        if v["blamed"] or v["defects"]:
            L.append("  - blamed: " + ("، ".join(f"«{b}»" for b in v["blamed"]) or "-") +
                     f"; defects {', '.join(v['defects']) or '-'}")
        if v["wording"]["concerns_words"]:
            L.append(f"  - wording at issue ({v['wording']['kind']}): " +
                     "، ".join(f"«{w}»" for w in v["wording"]["words"]))
    if row.get("note"):
        L.append(f"- **Note:** {row['note']}")
    return "\n".join(L) + "\n"


def spotcheck(family: str = "final") -> str:
    """The maintainer's spot-check sheet: the gold cases marked `haseeb`, each label in plain words, with a line to
    mark."""
    cases, rows = load_cases(), read_family(family)
    out = ["# ʿIlal gold: the maintainer's spot-check", "",
           f"The {len(gold_ids(haseeb=True))} gold cases marked for the maintainer (labels/ilal/gold.json), as labelled "
           f"in `{family}`. For each, read the case and mark the label: `ok`, or `wrong:` and the field and the fix.", ""]
    for cid in gold_ids(haseeb=True):
        if cid not in rows:
            out += [f"### {cid}", "", "(not labelled)", ""]
            continue
        out += [explain(cases[cid], rows[cid]), "**Check:** ok / wrong: …", ""]
    return "\n".join(out)


def audit(family: str, ids: list[str] | None = None) -> dict:
    """Counts and flags over one label set, for reading a batch or a family (descriptive; nothing is changed):
    the kinds, outcomes and classes; verdicts whose quoted words read as another class; cases whose text holds a
    verdict word but whose label has no verdict; cases labelled `case` with neither dispute nor verdict."""
    rows = read_family(family) if ids is None else {k: v for k, v in read_family(family).items() if k in set(ids)}
    cases = load_cases()
    kinds, outcomes, conf, mism = Counter(), Counter(), Counter(), []
    silent, empty = [], []
    for cid, r in rows.items():
        kinds[r["kind"]] += 1
        for v in r["verdicts"]:
            outcomes[v["outcome"]] += 1
            conf[v["confidence"]] += 1
            if v.get("confidence_words") and v["confidence_words"] != v["confidence"]:
                mism.append(cid)
        if r["kind"] == "case" and not r["verdicts"] and words.find(cases[cid]["text"]):
            silent.append(cid)
        if r["kind"] == "case" and not r["disputes"] and not r["verdicts"]:
            empty.append(cid)
    return {"family": family, "rows": len(rows), "kind": dict(kinds), "outcome": dict(outcomes),
            "confidence": dict(conf), "class_mismatch": mism, "verdict_words_but_no_verdict": silent,
            "case_without_dispute_or_verdict": empty}


# ------------------------------------------------------------------------------------------------ CLI

def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m itibar.ilal.labels")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pending")
    p.add_argument("--role", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--family", default="claude")
    p.add_argument("--batch", type=int, default=BATCH)
    p.add_argument("--max-chars", type=int, default=MAX_CHARS)
    p.add_argument("--work")
    p.add_argument("--ids", type=Path)
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    c.add_argument("--max", type=int, default=50)
    i = sub.add_parser("import")
    i.add_argument("files", nargs="+")
    i.add_argument("--family", required=True, choices=["claude", "codex", "final"])
    i.add_argument("--producer", required=True)
    i.add_argument("--model")
    s = sub.add_parser("status")
    s.add_argument("--family", default="claude")
    g = sub.add_parser("gold")
    g.add_argument("--write", action="store_true")
    j = sub.add_parser("adjudicate-pending")
    j.add_argument("--out", type=Path, default=PENDING_DIR / "adjudicate")
    j.add_argument("--a", default="claude")
    j.add_argument("--b", default="codex")
    j.add_argument("--batch", type=int, default=20)
    u = sub.add_parser("audit")
    u.add_argument("--family", default="claude")
    u.add_argument("--ids", type=Path)
    x = sub.add_parser("spotcheck")
    x.add_argument("--family", default="final")
    x.add_argument("--out", type=Path, default=LABELS_DIR / "gold_haseeb.md")
    a = sub.add_parser("agree")
    a.add_argument("--a", default="claude")
    a.add_argument("--b", default="codex")
    a.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "pending":
        ids = args.ids.read_text().split() if args.ids else None
        print(json.dumps(pending(args.role, args.out, args.family, args.batch, args.work, ids, args.max_chars),
                         ensure_ascii=False))
    elif args.cmd == "check":
        files = [g for f in args.files for g in sorted(glob.glob(f))] or args.files
        res = check_files(files)
        print(f"accepted {res['accepted']}, rejected {res['rejected']} (quotes matched on the skeleton: "
              f"{res['snapped_quotes']})")
        for e in res["errors"][:args.max]:
            print(f"- {e['case_id']}: " + "; ".join(e["errors"][:8]))
        if res["rejected"]:
            sys.exit(1)
    elif args.cmd == "import":
        files = [g for f in args.files for g in sorted(glob.glob(f))] or args.files
        res = import_files(files, args.family, args.producer, args.model)
        print(f"accepted {res['accepted']} (replacing {res['replaced']} earlier rows), rejected {res['rejected']}")
        for e in res["rejects"][:30]:
            print(f"- {e['case_id']}: " + "; ".join(e["errors"][:6]))
    elif args.cmd == "status":
        print(json.dumps(status(args.family), ensure_ascii=False, indent=1))
    elif args.cmd == "gold":
        rows = gold()
        if args.write:
            GOLD.parent.mkdir(parents=True, exist_ok=True)
            GOLD.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n",
                            encoding="utf-8")
        print(json.dumps({"cases": len(rows), "haseeb": sum(r["haseeb"] for r in rows),
                          "by_work": dict(Counter(r["work"] for r in rows))}, ensure_ascii=False))
    elif args.cmd == "adjudicate-pending":
        print(json.dumps(adjudication_pending(args.out, args.a, args.b, args.batch), ensure_ascii=False))
    elif args.cmd == "audit":
        ids = args.ids.read_text().split() if args.ids else None
        print(json.dumps(audit(args.family, ids), ensure_ascii=False, indent=1))
    elif args.cmd == "spotcheck":
        args.out.write_text(spotcheck(args.family), encoding="utf-8")
        print(args.out)
    elif args.cmd == "agree":
        res = agree(args.a, args.b)
        txt = json.dumps(res, ensure_ascii=False, indent=1)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(txt + "\n", encoding="utf-8")
        print(txt)


if __name__ == "__main__":
    main()
