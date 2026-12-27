"""One-command reproducible rebuild of the exact lossless compressor scoreboard, all finds, and all figures.

Usage (from worktree root):
    PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/rebuild.py
    PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/rebuild.py --include-vault   # requires HUNT_ALLOW_VAULT=1
"""
from __future__ import annotations

import argparse
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def telemetry_bin_to_parquet(bin_path: Path, meta_path: Path, out_parquet: Path) -> None:
    meta = pd.read_parquet(meta_path)
    with open(bin_path, "rb") as f:
        nt, _nm = struct.unpack("<2Q", f.read(16))
        modes = ["lm", "theme_typical", "shuf_chain", "real_chain", "real_chain_phylo", "oracle_best", "hybrid_chain_ghost"]
        for m in modes:
            meta[f"bits_{m}"] = np.frombuffer(f.read(nt * 4), dtype=np.float32)
        meta["chain_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_lca_rawi"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_lca_dy"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_hop_dist"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_is_copy"] = np.frombuffer(f.read(nt), dtype=np.int8)
        meta["n_earlier"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["oracle_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
    meta.to_parquet(out_parquet, index=False)
    print(f"Wrote {out_parquet} ({len(meta):,} rows)", flush=True)


def run_step(desc: str, cmd: list[str], env: dict[str, str] | None = None) -> None:
    print(f"\n>>> [{desc}] {' '.join(cmd)}", flush=True)
    t0 = time.time()
    e = os.environ.copy()
    e["PYTHONPATH"] = str(ROOT)
    e.setdefault("MPLCONFIGDIR", str(ROOT / "hunt/local/.mpl"))
    if env:
        e.update(env)
    subprocess.run(cmd, cwd=ROOT, env=e, check=True)
    print(f"<<< [{desc}] done in {time.time() - t0:.1f}s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-vault", action="store_true", help="Also run pre-registered vault verification (requires HUNT_ALLOW_VAULT=1)")
    args = ap.parse_args()

    # 1. Extract unseen 24 papyri/booklets from origin/lost-teachers into hunt/local/papyri/
    papyri_dir = ROOT / "hunt/local/papyri/labels/lost_teachers/sheets"
    if not papyri_dir.exists():
        papyri_dir.parent.parent.parent.mkdir(parents=True, exist_ok=True)
        run_step("Extract 24 unseen papyri/booklets", [
            "sh", "-c", "git archive origin/lost-teachers labels/lost_teachers/sheets/ | tar -x -C hunt/local/papyri"
        ])

    # 2. Export open split binary stream and compile + run Scoreboard v3 (100% lossless verified!)
    run_step("Export open split binary stream", [PY, "hunt/compressor/prepare_data.py", "--split", "open"])
    run_step("Compile Scoreboard v3 C++20 compressor", [
        "clang++", "-O3", "-std=c++20", "hunt/compressor/scoreboard_v3.cpp", "-o", "hunt/local/scoreboard_v3"
    ])
    run_step("Run Scoreboard v3 (all 7 modes + 100% lossless decode verify)", [
        str(ROOT / "hunt/local/scoreboard_v3"),
        str(ROOT / "hunt/local/open_stream.bin"),
        str(ROOT / "hunt/local/scoreboard_v3_open.bin"),
        "42",
    ])
    telemetry_bin_to_parquet(
        ROOT / "hunt/local/scoreboard_v3_open.bin",
        ROOT / "hunt/local/open_stream_meta.parquet",
        ROOT / "hunt/local/scoreboard_v3_open.parquet",
    )

    # 3. Rebuild core probes for Finds 1, 2, 3 (strictly on 80% open split)
    run_step("Find 1: Ibadi Firewall DNA & Chromosome Painting", [PY, "hunt/probes/probe_j_ibadi_forensics.py"])
    run_step("Find 1: Zero-Malik-Chain Control", [PY, "hunt/probes/probe_j2_rabi_zeromalik.py"])
    run_step("Find 2: Within-Theme FE Seismic Tomography", [PY, "hunt/probes/probe_h_narrator_tomography.py"])
    run_step("Find 2: Glass Layers, 24 Papyri & Liar Confounder Check", [PY, "hunt/probes/probe_k_glass_papyri.py"])
    run_step("Find 2: Memory & Lexicon Survival Laws", [PY, "hunt/probes/probe_f_memory.py"])
    run_step("Find 1-3: Learned Reteller & Planted Forger Worlds", [PY, "hunt/probes/probe_m_learned_reteller.py"])
    run_step("Find 1-3: Red-Team Controls & 425-Book Scan", [PY, "hunt/probes/probe_n_redteam_all.py"])

    # 4. Optional one-shot pre-registered Vault verification
    if args.include_vault:
        run_step("Pre-registered Vault Opening #1 Verification", [PY, "hunt/vault_verify.py"])

    # 5. Generate all publication figures
    run_step("Generate publication figures", [PY, "hunt/make_figures.py"])
    print("\n=== ALL REBUILDS COMPLETE ===")


if __name__ == "__main__":
    main()
