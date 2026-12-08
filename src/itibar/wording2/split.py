"""The split of round 2 (the brief's rule 3; DECISIONS D174): every meaning group goes to the development half or the
held-out half, at random by a keyed hash of its id with the seed committed in config/wording2.yaml, before anything
else. The groups of the gold cases go to the held-out half by rule.

The assignment depends only on the seed and the group id, so it does not move when the text layer is rebuilt or a
group is added. Chain-aware work may touch the development half while the instrument is built and tuned; the
held-out half is touched by chain-aware code once, in the confirmation run.

    python -m itibar.wording2.split      -> out/wording2/split.parquet (group_id, half, forced)
"""
from __future__ import annotations

import hashlib
import json

import pandas as pd
import pyarrow.parquet as pq
import yaml

from itibar import paths

CONFIG = paths.ROOT / "config" / "wording2.yaml"
DEV, HELD = "development", "held_out"


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def half_of(group_id: int, seed: int, forced: frozenset = frozenset()) -> str:
    """The half of one meaning group: held out if forced, else by the parity of its keyed hash."""
    if int(group_id) in forced:
        return HELD
    h = hashlib.blake2b(str(int(group_id)).encode(), key=str(int(seed)).encode(), digest_size=8).digest()
    return DEV if int.from_bytes(h, "big") % 2 == 0 else HELD


def assignment(group_ids=None) -> pd.DataFrame:
    c = cfg()
    seed = int(c["split_seed"])
    forced = frozenset(int(g) for g in c["split_forced_held_out"])
    if group_ids is None:
        group_ids = pq.read_table(paths.PARQUET_DIR / "meaning_groups.parquet", columns=["id"]).column("id").to_pylist()
    gs = sorted({int(g) for g in group_ids})
    return pd.DataFrame({"group_id": gs, "half": [half_of(g, seed, forced) for g in gs],
                         "forced": [g in forced for g in gs]})


def held_out_groups() -> set[int]:
    a = assignment()
    return set(a.loc[a["half"] == HELD, "group_id"].astype(int))


def dev_groups() -> set[int]:
    a = assignment()
    return set(a.loc[a["half"] == DEV, "group_id"].astype(int))


def main() -> None:
    a = assignment()
    d = paths.OUT_DIR / "wording2"
    d.mkdir(parents=True, exist_ok=True)
    a.to_parquet(d / "split.parquet", index=False)
    print(json.dumps({"groups": len(a), **a["half"].value_counts().to_dict(), "forced": int(a["forced"].sum())}))


if __name__ == "__main__":
    main()
