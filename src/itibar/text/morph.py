"""Roots and lemmas for every word type of the texts (D131): CAMeL Tools' morphological analyzer with its open MSA
database (calima-msa-r13, GPL v2), pinned by version and sha256. The database is downloaded on first use into
`data/camel/` (never committed, never redistributed) and checked byte for byte, so CI on the fixture and a full run
on any machine give the same analyses. Nothing else is read: camel_tools' own data catalogue (`~/.camel_tools`,
which it would otherwise read or download on import) is replaced by an empty one of ours (`offline_catalogue`).

One row per analyzer form (`Tok.ana`: marks stripped, letters not unified) in `out/morph.parquet`:

  ana, cmp      the form and its comparison form
  n_tok         tokens of that form across all versions
  n_analyses    analyses the database gives (0: not covered)
  root, lex, pos   the analysis with the highest pos_lex_logprob (ties: the smaller lex, so the choice is fixed)
  roots, lexes  every root and lemma the database allows; `classify` calls two words the same root when these meet
  lex_cmp       the chosen lemma in the comparison layer (no marks, letters unified)

The analyzer sees each form out of context, so `root`/`lex` is the likeliest reading, not the one the sentence
needs; `roots` keeps the others. Coverage (tokens and types with at least one analysis) goes to reports/text.md."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import data, paths
from itibar.text import normalize as N

VERSION = 1
CAMEL_TOOLS = "1.6.0"
DB = {
    "name": "morphology-db-msa-r13",
    "version": "0.4.0",
    "url": "https://github.com/CAMeL-Lab/camel-tools-data/releases/download/2022.03.21/"
           "morphology_db_calima-msa-r13-0.4.0.zip",
    # the release asset itself (CAMeL's catalogue lists 566ad5f6…, a digest of the contents, not of the zip)
    "zip_sha256": "fe6531250c5529307627cc63ed56447cbb9968020d6ea3ab867e6ad9af94c738",
    "db_sha256": "195bc25a333237a2126470da888d7936b59ed3729f9210e0a4194ba43497dd70",   # as in the catalogue
    "license": "GPL v2",
}


def db_dir() -> Path:
    return Path(os.environ.get("ITIBAR_CAMEL_DIR", paths.DATA_DIR / "camel")) / "calima-msa-r13"


def morph_path() -> Path:
    return paths.OUT_DIR / "morph.parquet"


def ensure_db() -> Path:
    """The pinned database file, downloaded and checked if it is not there yet."""
    d = db_dir()
    db = d / "morphology.db"
    if db.exists():
        got = data.sha256(db)
        if got == DB["db_sha256"]:
            return db
        raise RuntimeError(f"{db}: sha256 {got} is not the pinned {DB['db_sha256']}; delete it to download again")
    d.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        z = Path(tmp) / "db.zip"
        print(f"downloading {DB['name']} {DB['version']} ({DB['license']}) …")
        with urllib.request.urlopen(DB["url"], timeout=120) as r, open(z, "wb") as f:
            shutil.copyfileobj(r, f)
        got = data.sha256(z)
        if got != DB["zip_sha256"]:
            raise RuntimeError(f"{DB['url']}: sha256 {got} is not the pinned {DB['zip_sha256']}")
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                base = name.rsplit("/", 1)[-1]
                if base in ("morphology.db", "LICENSE"):
                    with zf.open(name) as src, open(Path(tmp) / base, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        got = data.sha256(Path(tmp) / "morphology.db")
        if got != DB["db_sha256"]:
            raise RuntimeError(f"morphology.db: sha256 {got} is not the pinned {DB['db_sha256']}")
        for base in ("LICENSE", "morphology.db"):
            if (Path(tmp) / base).exists():
                os.replace(Path(tmp) / base, d / base)
    return db


def offline_catalogue() -> Path:
    """Point camel_tools at an empty data catalogue of ours before it is imported.

    Importing camel_tools.morphology loads `$CAMELTOOLS_DATA/catalogue.json` (default `~/.camel_tools`) and downloads
    one if it is missing, though the analyzer here opens the pinned database by path and never consults it. On a
    clean machine (CI) that download fails. The catalogue written here lists no packages, so the analyzer runs from
    the pinned database alone: no network, nothing in the home directory."""
    d = db_dir().parent / "camel_tools_data"
    cat = d / "catalogue.json"
    if not cat.exists():
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / f"catalogue.{os.getpid()}.tmp"
        tmp.write_text(json.dumps({"version": CAMEL_TOOLS.rsplit(".", 1)[0], "packages": {}, "components": {}}),
                       encoding="utf-8")
        os.replace(tmp, cat)
    os.environ["CAMELTOOLS_DATA"] = str(d)
    return cat


_AN = None


def _analyzer():
    global _AN
    if _AN is None:
        import warnings
        warnings.filterwarnings("ignore")
        offline_catalogue()
        from camel_tools.morphology.analyzer import Analyzer
        from camel_tools.morphology.database import MorphologyDB
        _AN = Analyzer(MorphologyDB(str(ensure_db()), "a"), backoff="NONE", cache_size=0)
    return _AN


def analyze(form: str) -> dict:
    """The analyses of one form, reduced to the chosen root/lemma and the sets of all of them."""
    an = _analyzer().analyze(form) if form else []
    if not an:
        return {"n_analyses": 0, "root": None, "lex": None, "pos": None, "roots": [], "lexes": [], "lex_cmp": None}
    best = max(an, key=lambda a: (float(a.get("pos_lex_logprob", -99.0)), [-ord(c) for c in a.get("lex", "")]))
    roots = sorted({a["root"] for a in an if a.get("root")})
    lexes = sorted({a["lex"] for a in an if a.get("lex")})
    lex = best.get("lex")
    return {"n_analyses": len(an), "root": best.get("root"), "lex": lex, "pos": best.get("pos"), "roots": roots,
            "lexes": lexes, "lex_cmp": N.unify(N.strip_marks(lex)) if lex else None}


def _batch(forms: list[str]) -> list[dict]:
    return [analyze(f) for f in forms]


SCHEMA = pa.schema([
    ("ana", pa.string()), ("cmp", pa.string()), ("n_tok", pa.int64()), ("n_analyses", pa.int32()),
    ("root", pa.string()), ("lex", pa.string()), ("pos", pa.string()), ("roots", pa.list_(pa.string())),
    ("lexes", pa.list_(pa.string())), ("lex_cmp", pa.string()),
])


def build(workers: int | None = None) -> dict:
    t0 = time.time()
    ensure_db()
    offline_catalogue()
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["tok_ana", "tok_cmp"]).to_pydict()
    count: dict[str, int] = {}
    cmp_of: dict[str, str] = {}
    for ana, cmp in zip(t["tok_ana"], t["tok_cmp"]):
        for a, c in zip(ana or [], cmp or []):
            count[a] = count.get(a, 0) + 1
            cmp_of.setdefault(a, c)
    forms = sorted(count)
    chunk = 5000
    parts = [forms[i:i + chunk] for i in range(0, len(forms), chunk)]
    workers = workers or min(8, os.cpu_count() or 2)
    res: list[dict] = []
    if len(parts) <= 1 or workers <= 1:
        for p in parts:
            res.extend(_batch(p))
    else:
        with ProcessPoolExecutor(workers) as ex:
            for r in ex.map(_batch, parts):
                res.extend(r)
    rows = {k: [] for k in SCHEMA.names}
    for f, r in zip(forms, res):
        rows["ana"].append(f)
        rows["cmp"].append(cmp_of[f])
        rows["n_tok"].append(count[f])
        for k in ("n_analyses", "root", "lex", "pos", "roots", "lexes", "lex_cmp"):
            rows[k].append(r[k])
    tbl = pa.table(rows, schema=SCHEMA)
    morph_path().parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tbl, morph_path(), compression="zstd")
    stats = coverage(tbl)
    stats["seconds"] = round(time.time() - t0, 1)
    print(stats)
    return stats


def coverage(tbl: pa.Table | None = None) -> dict:
    if tbl is None:
        tbl = pq.read_table(morph_path())
    d = tbl.select(["n_tok", "n_analyses"]).to_pydict()
    types = len(d["n_tok"])
    toks = sum(d["n_tok"])
    t_cov = sum(1 for n in d["n_analyses"] if n > 0)
    k_cov = sum(k for k, n in zip(d["n_tok"], d["n_analyses"]) if n > 0)
    return {"types": types, "types_covered": t_cov, "type_coverage": round(t_cov / types, 4) if types else None,
            "tokens": toks, "tokens_covered": k_cov, "token_coverage": round(k_cov / toks, 4) if toks else None,
            "analyzer": f"camel-tools {CAMEL_TOOLS}, {DB['name']} {DB['version']}", "version": VERSION}


def load() -> dict[str, dict]:
    """ana form -> {root, lex, roots, lex_cmp} for classify and units."""
    p = morph_path()
    if not p.exists():
        return {}
    d = pq.read_table(p, columns=["ana", "root", "lex_cmp", "roots"]).to_pydict()
    return {a: {"root": r, "lex_cmp": lx, "roots": frozenset(rs or ())}
            for a, r, lx, rs in zip(d["ana"], d["root"], d["lex_cmp"], d["roots"])}


if __name__ == "__main__":
    build()
