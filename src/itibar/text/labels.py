"""Meaning labels for variant readings: one file format, any producer (D141-D144), like translations/ (D102, D122).

The question each label answers: in this context, does reading B say something different from reading A?
`changed` (a different or extra fact, person, number, action, order, negation, scope, or missing information),
`same` (the same sense: spelling, synonyms, word order, particles, titles, blessings), or `unsure`.

Items. A site's reading 0 (the most common reading among the members that cover it) is reading A; every other
reading of that site is a reading B, so one item per (site, reading id >= 1). Each side is shown in its own
version, CTX words either side, the reading marked ⟦…⟧ (an empty reading as ⟦—⟧). The key is a hash of the
cluster, both readings and both contexts in the comparison layer, so a label stays attached to the same words
when the alignment is rebuilt, and an item whose words changed is a new item. The labeller never sees the class.

Files in labels/:

  meaning.items.jsonl   the stratified sample (`sample`): key, source, source_sha, the class, size, edge, stratum
                        and where it is; rebuilt from the current outputs, deterministic (hash order)
  meaning.meta.json     the population per stratum and the sample per stratum (for population weights)
  meaning.jsonl         the labels, one row per item x producer: key, source_sha, label, note, producer, model,
                        prompt_sha, created, and the item's cluster and readings (so a rebuilt sample finds it)

Producers write through `import`, which checks every row against the current items (unknown key, changed source,
a label outside LABELS, a duplicate are rejected). A producer is "subagent:<model>:<date>:<batch>" for a Claude
subagent, "session:<date>:check" for the session's own checks, "codex:<date>:<label>" or anything else that
follows the format (docs/prompts/labels-codex.md). Inside one model family (Claude: subagents and the session's
checks) a check overrides the subagent's label; across families (Claude, Codex) the final label is the one they
share, and `unsure` when they disagree. Nothing in 3a's computation reads the labels: the report uses them to say how
well each deterministic class predicts a change of sense."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from itibar import paths

DIR = paths.ROOT / "labels"
ITEMS = DIR / "meaning.items.jsonl"
META = DIR / "meaning.meta.json"
LABELS_FILE = DIR / "meaning.jsonl"
LABELS = ("same", "changed", "unsure")
CTX = 12
TARGET = 3000
SEED = 20261205
BATCH = 150
SIZE_BINS = ((1, 1, "1"), (2, 3, "2-3"), (4, 10 ** 6, "4+"))
NON_SAME = ("spelling", "order", "addition", "omission", "prophet_title", "function_word", "segment", "same_root",
            "substitution")

PROMPT = """You compare two readings of the same passage of a hadith text. Both come from versions of one
narration that two compilers recorded. Each item shows reading A and reading B, each inside its own version's
words, with the passage that differs marked ⟦…⟧. ⟦—⟧ means that version has nothing at that place.

Question: in this context, does B say something different from A?

  "changed"  B changes what the text says: a different or an extra fact, person, place, time, number, object,
             action, speaker or addressee; a different order of events or a different command; a negation; a
             change of scope (all/some, always/once); words that add information A does not give or leave out
             information A gives (an added clause, a missing condition, a missing detail).
  "same"     B says the same thing in other words: spelling or letter variants, vowelling, synonyms with the
             same sense, a word order that does not change who did what, particles or conjunctions that do not
             change the sense (و/ف/ثم between clauses, إن/أن, قال/فقال), "the Prophet" for "the Messenger of
             Allah" and other titles of the same person, blessings and honorifics, a narrator's "he said" or
             "I think he said".
  "unsure"   the context is not enough to decide, or the text is garbled.

Judge only the marked passage, against the other version's marked passage, in its sentence. Do not judge
which reading is better or older, and do not use outside knowledge of the hadith. A small difference that
changes the sense is "changed" (يوم for ليلة, لا added, ثلاثا for سبعا); a large difference that keeps the
sense is "same".

Points that need care:
- When one side is ⟦—⟧, ask whether the words the other side has add or remove information. An added name,
  place, object, clause or detail is "changed"; an added particle, blessing, title or "he said" is "same".
- The two versions may be worded differently around the marked passage; judge only the marked passages, as
  alternatives at that place.
- If the two marked passages are clearly not the same place in the text (the alignment paired unrelated words),
  use "unsure".

Return JSONL only, one object per input item, in the input order:
{"key": "...", "source_sha": "...", "label": "same" | "changed" | "unsure", "note": "<at most 12 English words>"}"""


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def prompt_sha() -> str:
    return sha(PROMPT)


def size_bin(size: int | None) -> str:
    s = size or 0
    for lo, hi, name in SIZE_BINS:
        if lo <= s <= hi:
            return name
    return "0"


# ---------------------------------------------------------------- items from the current outputs

def _population(clusters: list[str] | None = None):
    """One row per (site, reading id >= 1) with its representative members: the smallest version id with the
    reading and the smallest with reading 0."""
    con = duckdb.connect()
    sites = str(paths.OUT_DIR / "sites.parquet")
    where = ""
    if clusters is not None:
        con.execute("CREATE TEMP TABLE want(cluster_id VARCHAR)")
        con.executemany("INSERT INTO want VALUES (?)", [(c,) for c in clusters])
        where = "AND cluster_id IN (SELECT cluster_id FROM want)"
    q = f"""
    WITH cov AS (
      SELECT site_id, cluster_id, site_no, reading_id, reading_cmp, cls, size, edge, version_id, tok_from, tok_to
      FROM read_parquet('{sites}') WHERE coverage = 'covered' AND level = 'family' {where}
    ), rep AS (
      SELECT site_id, cluster_id, site_no, reading_id, any_value(reading_cmp) AS reading_cmp,
             any_value(cls) AS cls, any_value(size) AS size, bool_or(edge) AS any_edge,
             count(*) AS n_members, min(version_id) AS vid
      FROM cov GROUP BY ALL
    )
    SELECT b.site_id, b.cluster_id, b.site_no, b.reading_id, b.reading_cmp AS b_cmp, b.cls, b.size, b.any_edge AS edge,
           b.n_members AS b_members, b.vid AS b_vid, cb.tok_from AS b_from, cb.tok_to AS b_to,
           a.reading_cmp AS a_cmp, a.n_members AS a_members, a.vid AS a_vid, ca.tok_from AS a_from, ca.tok_to AS a_to
    FROM rep b
    JOIN rep a ON a.site_id = b.site_id AND a.reading_id = 0
    JOIN cov cb ON cb.site_id = b.site_id AND cb.version_id = b.vid
    JOIN cov ca ON ca.site_id = a.site_id AND ca.version_id = a.vid
    WHERE b.reading_id >= 1
    ORDER BY b.cluster_id, b.site_no, b.reading_id
    """
    return con.sql(q).to_arrow_table().to_pylist()


def _texts(vids: set[int]) -> dict[int, dict]:
    t = pq.read_table(paths.OUT_DIR / "texts.parquet",
                      columns=["version_id", "raw", "seg_start", "tok_start", "tok_end", "tok_cmp"],
                      filters=[("version_id", "in", sorted(vids))]).to_pylist()
    return {r["version_id"]: r for r in t}


def _side(tx: dict, t_from: int, t_to: int) -> tuple[str, str]:
    """(shown text, comparison context) of one side: CTX words either side, the reading marked."""
    raw, base = tx["raw"], tx["seg_start"]
    st, en, cmp = tx["tok_start"], tx["tok_end"], tx["tok_cmp"]
    n = len(cmp)
    lo, hi = max(0, t_from - CTX), min(n, t_to + 1 + CTX)

    def span(i, j):                   # raw text of tokens i..j-1
        return raw[st[i] - base:en[j - 1] - base] if j > i else ""
    before, after = span(lo, t_from), span(t_to + 1, hi)
    mid = span(t_from, t_to + 1) if t_to >= t_from else "—"
    shown = (("… " if lo > 0 else "") + before + f" ⟦{mid}⟧ " + after + (" …" if hi < n else "")).strip()
    ctx = " ".join(cmp[lo:t_from]) + " | " + " ".join(cmp[t_from:t_to + 1]) + " | " + " ".join(cmp[t_to + 1:hi])
    return " ".join(shown.split()), ctx


def build_items(pop: list[dict]) -> list[dict]:
    texts = _texts({r["a_vid"] for r in pop} | {r["b_vid"] for r in pop})
    out = []
    for r in pop:
        a_show, a_ctx = _side(texts[r["a_vid"]], r["a_from"], r["a_to"])
        b_show, b_ctx = _side(texts[r["b_vid"]], r["b_from"], r["b_to"])
        key = "m" + sha("\x1f".join((r["cluster_id"], r["a_cmp"] or "", r["b_cmp"] or "", a_ctx, b_ctx)))
        source = f"A: {a_show}\nB: {b_show}"
        out.append({"key": key, "source": source, "source_sha": sha(source), "cluster_id": r["cluster_id"],
                    "site_no": r["site_no"], "reading_id": r["reading_id"], "cls": r["cls"], "size": r["size"],
                    "edge": bool(r["edge"]), "a": r["a_cmp"] or "", "b": r["b_cmp"] or "", "a_vid": r["a_vid"],
                    "b_vid": r["b_vid"], "a_members": r["a_members"], "b_members": r["b_members"],
                    "stratum": stratum(r)})
    return out


def stratum(r: dict) -> str:
    return f"{r['cls']}|{size_bin(r['size'])}|{'edge' if r['edge'] else 'inner'}"


def sample(target: int = TARGET, seed: int = SEED) -> dict:
    """The stratified sample: equal shares per class (all items of a rarer class), split inside a class across
    size bin x edge in proportion to the population with at least 5 per non-empty cell; inside a cell, items that
    are already labelled and still exist first, then hash order of (seed, cluster, site, reading), so the sample
    is the same on every run, changes little when the outputs do, and keeps the labels already made."""
    pop = _population()
    # items already labelled keep their place when they still exist (same cluster, readings and contexts)
    lab_rows = read_labels()
    labelled = {r["key"] for r in lab_rows}
    sig = {(r["cluster_id"], r["a"], r["b"]) for r in lab_rows if "cluster_id" in r}
    cand = [r for r in pop if (r["cluster_id"], r["a_cmp"] or "", r["b_cmp"] or "") in sig]
    kept = {(r["cluster_id"], r["site_no"], r["reading_id"]) for r, it in zip(cand, build_items(cand))
            if it["key"] in labelled}
    cells: dict[str, list[dict]] = defaultdict(list)
    for r in pop:
        cells[stratum(r)].append(r)
    by_cls: dict[str, list[str]] = defaultdict(list)
    for c in cells:
        by_cls[c.split("|")[0]].append(c)
    classes = [c for c in NON_SAME if c in by_cls]
    quota = {c: 0 for c in classes}
    left, open_ = target, list(classes)
    while open_ and left > 0:          # equal shares; a class smaller than its share gives the rest away
        share = left // len(open_)
        nxt = []
        for c in open_:
            have = sum(len(cells[s]) for s in by_cls[c]) - quota[c]
            take = min(share, have)
            quota[c] += take
            left -= take
            if have > share:
                nxt.append(c)
        if not nxt or share == 0:
            break
        open_ = nxt
    picked: list[dict] = []
    alloc: dict[str, int] = {}
    for c in classes:
        cs = sorted(by_cls[c])
        tot = sum(len(cells[s]) for s in cs)
        want = {s: max(min(5, len(cells[s])), round(quota[c] * len(cells[s]) / tot)) for s in cs}
        while sum(want.values()) > quota[c]:       # trim the largest cells to the class quota
            s = max(cs, key=lambda x: (want[x] - min(5, len(cells[x])), x))
            if want[s] <= min(5, len(cells[s])):
                break
            want[s] -= 1
        for s in cs:
            order = sorted(cells[s], key=lambda r: ((r["cluster_id"], r["site_no"], r["reading_id"]) not in kept,
                                                    sha(f"{seed}|{r['cluster_id']}|{r['site_no']}|{r['reading_id']}")))
            picked.extend(order[:want[s]])
            alloc[s] = min(want[s], len(cells[s]))
    items = build_items(picked)
    items.sort(key=lambda x: (x["cls"], x["key"]))
    DIR.mkdir(parents=True, exist_ok=True)
    with ITEMS.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    meta = {"target": target, "seed": seed, "ctx": CTX, "items": len(items), "population": len(pop),
            "population_by_stratum": {s: len(v) for s, v in sorted(cells.items())}, "sample_by_stratum": alloc,
            "prompt_sha": prompt_sha(),
            "note": "one item per (site, reading id >= 1) against reading 0; population = every such item in "
                    "out/sites.parquet; weights for population figures = population / sample per stratum"}
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {k: meta[k] for k in ("items", "population")}


def read_items() -> dict[str, dict]:
    if not ITEMS.exists():
        return {}
    return {it["key"]: it for it in map(json.loads, ITEMS.read_text(encoding="utf-8").splitlines()) if it}


def current_items(keys: set[str]) -> dict[str, dict]:
    """The listed sample items rebuilt from the current outputs (what import checks against)."""
    old = read_items()
    clusters = sorted({old[k]["cluster_id"] for k in keys if k in old})
    if not clusters:
        return {}
    return {it["key"]: it for it in build_items(_population(clusters)) if it["key"] in keys}


# ---------------------------------------------------------------- labels

def read_labels() -> list[dict]:
    if not LABELS_FILE.exists():
        return []
    return [json.loads(x) for x in LABELS_FILE.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_labels(rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["key"], r["producer"]))
    DIR.mkdir(parents=True, exist_ok=True)
    with LABELS_FILE.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def pending(dest: Path, role_: str | None = None, batch: int = BATCH, shuffle_seed: int | None = None) -> dict:
    """Sample items without a label (from that role, if given: see `role`; else from anyone) as JSONL batches,
    in hash order (classes mixed in every batch; another shuffle seed gives a second pass other batches), and
    the prompt."""
    items = read_items()
    done = defaultdict(set)
    for r in read_labels():
        done[r["key"]].add(role(r["producer"]))
    todo = [it for k, it in items.items() if (not done[k] if role_ is None else role_ not in done[k])]
    todo.sort(key=lambda it: sha(f"{shuffle_seed or 0}|{it['key']}"))
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for n, start in enumerate(range(0, len(todo), batch), 1):
        with (dest / f"meaning-{n:04d}.jsonl").open("w", encoding="utf-8") as f:
            for it in todo[start:start + batch]:
                f.write(json.dumps({"key": it["key"], "source_sha": it["source_sha"], "source": it["source"]},
                                   ensure_ascii=False) + "\n")
    (dest / "PROMPT.md").write_text(f"prompt_sha {prompt_sha()}\n\n```\n{PROMPT}\n```\n", encoding="utf-8")
    return {"items": len(items), "pending": len(todo), "batches": n}


def import_files(files: list[str], producer: str, model: str | None = None, created: str | None = None,
                 replace: bool = False) -> dict:
    """Validate rows against the current items and merge them (one row per key x producer)."""
    if not producer or ":" not in producer:
        raise SystemExit("--producer must look like kind:...: subagent:<model>:<date>:<batch>, session:<date>:check")
    incoming = []
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if line.strip():
                incoming.append(json.loads(line))
    cur = current_items({str(r.get("key")) for r in incoming})
    rows = {(r["key"], r["producer"]): r for r in read_labels()}
    created = created or date.today().isoformat()
    accepted, rejected, seen = 0, [], set()
    for r in incoming:
        key = str(r.get("key"))
        label = (r.get("label") or "").strip().lower()
        if key not in cur:
            rejected.append((key, "unknown key or the item's words changed"))
        elif r.get("source_sha") != cur[key]["source_sha"]:
            rejected.append((key, "source changed or source_sha missing"))
        elif label not in LABELS:
            rejected.append((key, f"label {label!r} not in {LABELS}"))
        elif key in seen:
            rejected.append((key, "twice in this import"))
        elif (key, producer) in rows and not replace:
            rejected.append((key, "already labelled by this producer"))
        else:
            seen.add(key)
            rows[(key, producer)] = {"key": key, "source_sha": cur[key]["source_sha"], "label": label,
                                     "note": (r.get("note") or "").strip()[:200], "producer": producer,
                                     "model": model, "prompt_sha": prompt_sha(), "created": created,
                                     "cluster_id": cur[key]["cluster_id"], "a": cur[key]["a"], "b": cur[key]["b"]}
            accepted += 1
    write_labels(list(rows.values()))
    return {"accepted": accepted, "rejected": len(rejected), "rejected_examples": rejected[:10]}


def family(producer: str, model: str | None = None) -> str:
    """The model family a producer belongs to: Claude subagents and the session's checks are "claude", Codex runs
    are "codex"; anything else is its first field."""
    kind = producer.split(":")[0]
    if kind == "session" or (kind == "subagent" and (model or producer.split(":")[1]).startswith("claude")):
        return "claude"
    return kind


def final_labels() -> dict[str, dict]:
    """key -> {label, families {family: label}, labels {producer: label}}.

    Inside a family, the session's check overrides its subagents' labels (and subagents that disagree with each
    other give unsure). Across families, the final label is the label every family gave; when they disagree it
    is unsure."""
    items = read_items()
    by: dict[str, dict[str, tuple[str, str | None]]] = defaultdict(dict)
    for r in read_labels():
        if r["key"] in items and r["source_sha"] == items[r["key"]]["source_sha"]:
            by[r["key"]][r["producer"]] = (r["label"], r.get("model"))
    out = {}
    for k, labs in by.items():
        fam: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
        for p, (lab, model) in labs.items():
            fam[family(p, model)][role(p) == "check"].add(lab)
        families = {}
        for f, d in fam.items():
            vals = d[True] or d[False]
            families[f] = next(iter(vals)) if len(vals) == 1 else "unsure"
        vals = set(families.values())
        out[k] = {"label": next(iter(vals)) if len(vals) == 1 else "unsure", "families": families,
                  "labels": {p: lab for p, (lab, _) in labs.items()}}
    return out


def _kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[x] * cb[x] for x in set(ca) | set(cb)) / (n * n)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def role(producer: str) -> str:
    """The pass a producer belongs to: subagent:<model>:<date>:<pass>-<batch> -> <pass>; session:…:check -> check."""
    parts = producer.split(":")
    if parts[0] == "session":
        return "check"
    last = parts[-1]
    return last.split("-")[0] if "-" in last else parts[0]


def report() -> dict:
    """Agreement between passes and how well each class predicts `changed` (sample and population-weighted)."""
    items = read_items()
    meta = json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}
    fin = final_labels()
    by_role: dict[str, dict[str, str]] = defaultdict(dict)
    by_fam: dict[str, dict[str, str]] = defaultdict(dict)
    for k, f in fin.items():
        for p, lab in f["labels"].items():
            by_role[role(p)][k] = lab
        for fa, lab in f["families"].items():
            by_fam[fa][k] = lab

    def agree(x: dict[str, str], y: dict[str, str]) -> dict | None:
        common = sorted(set(x) & set(y))
        pairs = [(x[k], y[k]) for k in common]
        if not pairs:
            return None
        return {"items": len(pairs), "agree": round(sum(a == b for a, b in pairs) / len(pairs), 3),
                "kappa": _kappa(pairs), "confusion": dict(Counter(f"{a}/{b}" for a, b in pairs))}
    roles, fams = sorted(by_role), sorted(by_fam)
    agreement = {}
    for i, a in enumerate(roles):
        for b in roles[i + 1:]:
            r = agree(by_role[a], by_role[b])
            if r:
                agreement[f"{a} vs {b}"] = r
    family_agreement = {}
    for i, a in enumerate(fams):
        for b in fams[i + 1:]:
            r = agree(by_fam[a], by_fam[b])
            if r:
                family_agreement[f"{a} vs {b}"] = r
    pop = meta.get("population_by_stratum", {})
    samp = Counter(items[k]["stratum"] for k in fin if k in items)
    w = {s: pop.get(s, 0) / samp[s] for s in samp if samp[s]}
    per_cls: dict[str, Counter] = defaultdict(Counter)
    per_cls_w: dict[str, Counter] = defaultdict(Counter)
    for k, f in fin.items():
        it = items[k]
        per_cls[it["cls"]][f["label"]] += 1
        per_cls_w[it["cls"]][f["label"]] += w.get(it["stratum"], 0.0)
    classes = {}
    for c in NON_SAME:
        cnt, cw = per_cls.get(c, Counter()), per_cls_w.get(c, Counter())
        decided = cnt["same"] + cnt["changed"]
        dw = cw["same"] + cw["changed"]
        classes[c] = {"labelled": sum(cnt.values()), "same": cnt["same"], "changed": cnt["changed"],
                      "unsure": cnt["unsure"],
                      "p_changed": round(cnt["changed"] / decided, 3) if decided else None,
                      "p_changed_population": round(cw["changed"] / dw, 3) if dw else None,
                      "ci95": _wilson(cnt["changed"], decided)}
    # a two-way rule: classes that keep the sense vs the rest
    keep = {"spelling", "function_word", "prophet_title", "order", "segment", "same_root"}
    tp = fp = fn = tn = 0.0
    for k, f in fin.items():
        if f["label"] == "unsure":
            continue
        it = items[k]
        wt = w.get(it["stratum"], 0.0)
        pred = it["cls"] not in keep
        act = f["label"] == "changed"
        tp += wt * (pred and act)
        fp += wt * (pred and not act)
        fn += wt * (not pred and act)
        tn += wt * (not pred and not act)
    rule = {"keeps_sense": sorted(keep),
            "precision_changed": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall_changed": round(tp / (tp + fn), 3) if tp + fn else None,
            "accuracy": round((tp + tn) / (tp + fp + fn + tn), 3) if tp + fp + fn + tn else None}
    labels = Counter(f["label"] for f in fin.values())
    return {"items": len(items), "labelled": len(fin), "final": dict(labels),
            "producers": dict(Counter(p for f in fin.values() for p in f["labels"])), "roles": roles,
            "families": fams, "agreement": agreement, "family_agreement": family_agreement, "classes": classes,
            "rule": rule, "prompt_sha": prompt_sha()}


def _wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def check_sample(batch_file: Path, n: int, seed: int = SEED) -> list[dict]:
    """n items of a labelled batch file for the session's own check (hash order, so reproducible)."""
    rows = [json.loads(x) for x in batch_file.read_text(encoding="utf-8").splitlines() if x.strip()]
    rows.sort(key=lambda r: sha(f"{seed}|check|{r['key']}"))
    return rows[:n]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.text.labels")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--target", type=int, default=TARGET)
    p = sub.add_parser("pending")
    p.add_argument("--out", default=str(DIR / "pending"))
    p.add_argument("--role", help="items this role has not labelled (a pass name such as A, B, codex; check)")
    p.add_argument("--batch", type=int, default=BATCH)
    p.add_argument("--shuffle", type=int)
    p.add_argument("--resample", action="store_true", help="rebuild meaning.items.jsonl from the outputs first")
    i = sub.add_parser("import")
    i.add_argument("files", nargs="+")
    i.add_argument("--producer", required=True)
    i.add_argument("--model")
    i.add_argument("--replace", action="store_true")
    sub.add_parser("report")
    a = ap.parse_args(argv)
    if a.cmd == "sample":
        print(sample(a.target))
    elif a.cmd == "pending":
        if a.resample or not ITEMS.exists():
            print(sample())
        print(pending(Path(a.out), a.role, a.batch, a.shuffle))
    elif a.cmd == "import":
        print(json.dumps(import_files(a.files, a.producer, a.model, replace=a.replace), ensure_ascii=False))
    elif a.cmd == "report":
        json.dump(report(), sys.stdout, ensure_ascii=False, indent=1)
        print()


if __name__ == "__main__":
    main()
