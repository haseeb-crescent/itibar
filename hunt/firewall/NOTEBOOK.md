# Firewall Map — Lab Notebook

Chronological log of every idea, experiment, calibration test, flop, kill-test, and holdout/vault opening.

## Vault & External Holdout Rules (Pre-Committed Before Reading External Texts)
1. **`itibar` Vault (20% locked):** Themes with `zlib.crc32(str(group_id).encode()) % 5 == 0` (4,078 themes; 109,459 chains) remain strictly shut until a pre-committed claim and falsification criterion are logged in `hunt/firewall/VAULT_LOG.md` and run once.
2. **External Books Holdout (50% locked):** Every downloaded external book (except *Kitāb al-Īḍāḥ*'s tiny surviving *Ṣalāt* fragment, used strictly as the positive-control calibration benchmark for Rajani 2021) is split deterministically into an **Open Half** and a **Locked Half** by **structural section / chapter (`bāb` or `kitāb-bāb` header)**:
   - Rule: `zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0` → **LOCKED HOLDOUT**; `== 1` → **OPEN EXPLORATION**.
   - Splitting by section/chapter (rather than individual report index) prevents adjacent variants of the same hadith inside a single legal chapter from leaking across the train/test boundary.
   - All exploratory probes operate strictly on the Open Half (`section_hash % 2 == 1`) AND open `itibar` themes (`group_hash % 5 != 0`). The Locked Half is opened **once** at the end after pre-committing claims and falsification rules.

## Setup Log
- Worktree created at `/Users/hasee/.gemini/antigravity/worktrees/itibar/firewall-map` on branch `firewall-map` off `open-hunt` (`93fb375`).
- Read `hunt/PROMPT.md`, `hunt/FINDS.md`, `hunt/NOTEBOOK.md`, `hunt/NEXT.md`, `hunt/lib/vault.py`, `hunt/lib/data.py`, and key probes from `open-hunt`.
- Verified Python 3.12 venv (`/Users/hasee/dev/itibar/.venv/bin/python`) with `duckdb`, `pyarrow`, `numpy`, `pandas`, `scipy`, `sklearn`, `matplotlib`, `networkx`.
- All downloaded external texts go in `hunt/local/external/` (git-ignored), with full provenance and licence recorded in `hunt/firewall/SOURCES.md`.
