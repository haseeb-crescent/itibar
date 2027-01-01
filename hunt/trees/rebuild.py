"""One-command rebuild script for the entire `hunt/trees/` blind-trees study.

Runs all open-split probes (T1-T10) and regenerates all four publication figures.
Pass `--include-vault` with `TREES_ALLOW_VAULT=1` to also re-run the locked 20% vault check.

Usage:
    PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/trees/rebuild.py
    TREES_ALLOW_VAULT=1 PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/trees/rebuild.py --include-vault
"""
from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import time


STEPS_OPEN = [
    ("Prep Open Cache", "hunt/trees/lib/prep_open.py"),
    ("Probe T1: Blind NJ Trees & Cross-City Quartets", "hunt/trees/probes/probe_t1_blind_trees.py"),
    ("Probe T2: Diving Strands & 4-Gamete LD", "hunt/trees/probes/probe_t2_diving_and_reticulation.py"),
    ("Probe T2B: Noise-Immune AABB Diving Kill-Test", "hunt/trees/probes/probe_t2b_diving_killtest.py"),
    ("Probe T2C: Nuclear Paired Pre-CL Kill-Test", "hunt/trees/probes/probe_t2c_paired_killtest.py"),
    ("Probe T3: Forger Planting Lab & Graft Energy", "hunt/trees/probes/probe_t3_forgers_and_integrity.py"),
    ("Probe T4: EKPS-Potts Horizon Map & Companion Post-Mortem", "hunt/trees/probes/probe_t4_horizon_map.py"),
    ("Probe T5: Zero-Circularity Ilal & Answer Key", "hunt/trees/probes/probe_t5_zero_circularity.py"),
    ("Probe T6A: Zero-Leakage Unseen Papyri Placement", "hunt/trees/probes/probe_t6a_papyri_blind.py"),
    ("Probe T6B: Multi-Saying Species Trees & Dark-Matter Scan", "hunt/trees/probes/probe_t6_papyri_and_supertree.py"),
    ("Probe T7: CL Diving Anatomy, 2-Outgroup & Zuhri Tree", "hunt/trees/probes/probe_t7_diving_anatomy_and_sahifa_killtest.py"),
    ("Probe T8: Ilal Clades & Tajima Molecular Clock", "hunt/trees/probes/probe_t8_ilal_clades_ak_full_and_tajima.py"),
    ("Probe T9: ASR on Papyri, Sites, Autopsy & Tomography Boot", "hunt/trees/probes/probe_t9_asr_sites_autopsy_and_global_tree.py"),
    ("Probe T10: Leakage-Free Answer Key & Global Book Tree", "hunt/trees/probes/probe_t10_clean_ak_and_global_supertree.py"),
    ("Probe T11: C++20 Abridgment-Aware Bayesian Hadith-PAM & SPR", "hunt/trees/probes/probe_t11_bayesian_hadith_pam.py"),
    ("Probe T12: Shallow-Dive Hunter (Word Synapomorphies)", "hunt/trees/probes/probe_t12_shallow_dive_hunter.py"),
    ("Probe T12B: Abridgment-Free Substitutional Dive Hunter", "hunt/trees/probes/probe_t12b_substitutional_dives.py"),
    ("Probe T13: Blind 800x800 Early Islamic Social Graph", "hunt/trees/probes/probe_t13_blind_social_graph.py"),
    ("Probe T14: 1st-Century Indirect Particle-Physics Thermometer", "hunt/trees/probes/probe_t14_first_century_thermometer.py"),
    ("Probe T15: C++20 128-dim Contrastive Neural & CAMeL-Root Encoder", "hunt/trees/probes/probe_t15_contrastive_root_encoder.py"),
    ("Probe T16: High-Graft Trusted Autopsy & 425x425 Book Radar", "hunt/trees/probes/probe_t16_trusted_graft_autopsy_and_425_radar.py"),
    ("Probe T17: C++20 Blind Multi-State ML-NNI + aBayes + ARG", "hunt/trees/probes/probe_t17_blind_ml_tree_arg.py"),
    ("Probe T17B: C++20 FastME (BME-SPR) vs Neighbor-Joining", "hunt/trees/probes/probe_t17b_fastme_vs_nj.py"),
    ("Probe T18: C++20 279k Sparse-Bilinear + Hadith-BLOSUM + LCS", "hunt/trees/probes/probe_t18_sparse_bilinear_metric.py"),
    ("Probe T19: Blind Arrow-of-Time & Top-20 Teacher Supertrees", "hunt/trees/probes/probe_t19_blind_arrow_of_time_and_supertrees.py"),
    ("Probe T20: Linguistic Carbon-Dating of Lone (Gharib) Hadiths", "hunt/trees/probes/probe_t20_linguistic_carbon_dating.py"),
    ("Probe T20B: Zero-Topic Nuclear Kill-Test on Carbon-Dating", "hunt/trees/probes/probe_t20b_carbon_dating_nuclear_killtest.py"),
    ("Probe T21: Musnad al-Rabi Internal Seam & Muwatta Stemmatics", "hunt/trees/probes/probe_t21_rabi_muwatta_stemmatics.py"),
    ("Probe T22: Outgroup-Polarized Aligned-Site ABBA-BABA on Ilal", "hunt/trees/probes/probe_t22_ilal_site_abba_baba.py"),
]


def run_step(root: pathlib.Path, label: str, rel_script: str, env: dict[str, str]) -> None:
    t0 = time.time()
    print(f"\n{'=' * 88}\n[RUN] {label} ({rel_script})\n{'=' * 88}", flush=True)
    proc = subprocess.run([sys.executable, str(root / rel_script)], cwd=str(root), env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"Step failed ({proc.returncode}): {rel_script}")
    print(f"[OK] {label} finished in {time.time() - t0:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild all hunt/trees/ results and figures.")
    parser.add_argument("--include-vault", action="store_true", help="Also run hunt/trees/vault_verify.py (requires TREES_ALLOW_VAULT=1).")
    parser.add_argument("--figures-only", action="store_true", help="Only regenerate figures from cached parquet outputs.")
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parent.parent.parent
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    t_all = time.time()
    if not args.figures_only:
        for label, script in STEPS_OPEN:
            run_step(root, label, script, env)
        if args.include_vault:
            if env.get("TREES_ALLOW_VAULT") != "1":
                raise PermissionError("Pass TREES_ALLOW_VAULT=1 in the environment together with --include-vault.")
            run_step(root, "Locked Vault Verification (Opening #1)", "hunt/trees/vault_verify.py", env)
            run_step(root, "Locked Vault Verification (Opening #2, Wave 3)", "hunt/trees/vault_verify_w3.py", env)
            run_step(root, "Locked Vault Verification (Opening #3, Wave 4)", "hunt/trees/vault_verify_w4.py", env)

    run_step(root, "Generate Publication Figures", "hunt/trees/make_figures.py", env)
    print(f"\nALL DONE in {time.time() - t_all:.1f}s!")


if __name__ == "__main__":
    main()
