"""The split (ground rule 2; DECISIONS D192): every case goes to the development half or the held-out half by a keyed
hash of its hadith key, with the seed committed in config/ilal.yaml before any case was read or linked.

The hadith key is the meaning group the case is linked to (step 4), written "g<id>", so every case about one report,
in any work, falls in one half; a case that links to nothing keys on its own id ("c<case_id>"). The hash is
blake2b of the config's prefix ("ilal:") + key, keyed with the seed; the parity of its first eight bytes decides.
The prefix keeps these halves independent of 3b round 2's, which hash the bare group id with the same seed.
"""
from __future__ import annotations

import hashlib

import yaml

from itibar import paths

DEV, HELD = "development", "held_out"


def key_for(case_id: str, group_id: int | None) -> str:
    return f"g{int(group_id)}" if group_id is not None else f"c{case_id}"


def half_of(key: str, seed: int | None = None, prefix: str | None = None) -> str:
    with open(paths.CONFIG_DIR / "ilal.yaml", encoding="utf-8") as f:
        c = yaml.safe_load(f)
    seed = int(c["split_seed"]) if seed is None else int(seed)
    prefix = c["split_prefix"] if prefix is None else prefix
    h = hashlib.blake2b((prefix + key).encode(), key=str(seed).encode(), digest_size=8).digest()
    return DEV if int.from_bytes(h, "big") % 2 == 0 else HELD
