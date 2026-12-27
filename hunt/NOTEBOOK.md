# Open Hunt — Lab Notebook

Chronological log of every idea, test, measurement, flop, and vault check.
Vault rule: themes with `zlib.crc32(str(group_id).encode()) % 5 == 0` are strictly locked until a pre-committed test is logged and executed once.

## Setup
- Worktree created off `origin/main` (commit `0146ffc`) on branch `open-hunt`.
- Prompt saved to `hunt/PROMPT.md`.
- Local data read-only from `~/dev/itibar`; all scratch/outputs written to `hunt/local/` (gitignored).
