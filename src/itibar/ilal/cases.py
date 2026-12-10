"""The label sets as tables (steps 3-9; DECISIONS D208): out/ilal/cases, versions and verdicts.

One row per case, per version and per verdict, for each label set in config/ilal.yaml `labelsets` (the final
labels, Claude's and Codex's), with a `labelset` column. Nothing here reads the corpus: these are the labels as the
readers left them, flattened, with each critic's death year (config `critics`) and the case's page.

    python -m itibar.ilal.cases            # -> out/ilal/{cases,versions,verdicts}.parquet
"""

from __future__ import annotations

import sys
from functools import lru_cache

import pandas as pd

from itibar import paths
from itibar.ilal import labels, segment, sources


def out_dir():
    return paths.OUT_DIR / "ilal"


@lru_cache(maxsize=None)
def cfg() -> dict:
    return segment.config()


def labelsets() -> list[str]:
    return list(cfg()["labelsets"])


def critics() -> dict[str, dict]:
    return cfg()["critics"]


def work_of(case_id: str) -> str:
    prefix = case_id.split(":")[0]
    for w in sources.WORKS:
        if cfg()["segment"][w]["prefix"] == prefix:
            return w
    raise KeyError(case_id)


def critic_of(by: str | None, work: str) -> str | None:
    """The named critic a verdict belongs to: its `by` when that is one of config `critics`, else None (a verdict by
    `other`, `unnamed` or `none` is kept, but no test reads it as a critic's)."""
    return by if by in critics() else None


def flatten(labelset: str, rows: dict[str, dict] | None = None, cases: dict[str, dict] | None = None):
    rows = labels.read_family(labelset) if rows is None else rows
    cases = labels.load_cases() if cases is None else cases
    crit = critics()
    C, V, D = [], [], []
    for cid in sorted(rows):
        r = rows[cid]
        case = cases.get(cid, {})
        work = work_of(cid)
        h = r.get("hadith") or {}
        answerers = [a["who"] for a in r.get("answerers") or []]
        C.append({
            "labelset": labelset, "case_id": cid, "work": work, "kind": r["kind"],
            "number": case.get("number"), "chapter": case.get("chapter"), "volume": case.get("volume"),
            "page": case.get("page"), "citation": case.get("citation"),
            "asker": (r.get("asker") or {}).get("who"), "answerers": answerers,
            "companion": h.get("companion"), "opening": h.get("opening"), "gloss": h.get("gloss"),
            "topic": h.get("topic"), "n_disputes": len(r["disputes"]), "n_verdicts": len(r["verdicts"]),
            "text": case.get("text"),
        })
        for d in r["disputes"]:
            for v in d["versions"]:
                V.append({
                    "labelset": labelset, "case_id": cid, "work": work, "dispute": d["id"], "within": d["within"],
                    "pivot": d["pivot"], "pivot_basis": d["pivot_basis"], "version": v["id"],
                    "carriers": list(v["carriers"]), "route": list(v["route"]), "form": list(v["form"]),
                    "wording": v["wording"], "asked": bool(v["asked"]), "in_sahih": bool(v["in_sahih"]),
                })
        for i, x in enumerate(r["verdicts"]):
            critic = critic_of(x["by"], work)
            D.append({
                "labelset": labelset, "case_id": cid, "work": work, "verdict_no": i, "by": x["by"],
                "critic": critic, "critic_death": crit[critic]["death"] if critic else None,
                "dispute": x["dispute"], "outcome": x["outcome"], "preferred": list(x["preferred"]),
                "rejected": list(x["rejected"]), "words": list(x["words"]), "confidence": x["confidence"],
                "reasons": [rr["class"] for rr in x["reasons"]], "reason_quotes": [rr["quote"] for rr in x["reasons"]],
                "blamed": list(x["blamed"]), "defects": list(x["defects"]),
                "concerns_words": bool(x["wording"]["concerns_words"]), "wording_kind": x["wording"]["kind"],
                "wording_words": list(x["wording"]["words"]),
            })
    return pd.DataFrame(C), pd.DataFrame(V), pd.DataFrame(D)


def build(sets: list[str] | None = None) -> dict[str, pd.DataFrame]:
    cases = labels.load_cases()
    parts = {"cases": [], "versions": [], "verdicts": []}
    for s in sets or labelsets():
        c, v, d = flatten(s, cases=cases)
        parts["cases"].append(c)
        parts["versions"].append(v)
        parts["verdicts"].append(d)
    out = {k: pd.concat(x, ignore_index=True) for k, x in parts.items()}
    out_dir().mkdir(parents=True, exist_ok=True)
    for k, df in out.items():
        df.to_parquet(out_dir() / f"{k}.parquet", index=False)
    return out


def read(name: str, labelset: str | None = None) -> pd.DataFrame:
    df = pd.read_parquet(out_dir() / f"{name}.parquet")
    return df[df["labelset"] == labelset].reset_index(drop=True) if labelset else df


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    out = build()
    for k, df in out.items():
        print(f"{k}: {len(df):,} rows ({', '.join(f'{s} {n:,}' for s, n in df['labelset'].value_counts().items())})")


if __name__ == "__main__":
    main()
