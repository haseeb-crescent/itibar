"""One-command deterministic rebuild of the entire firewall-map study and all figures.

Usage:
    # Rebuild all open-split analyses and figures (uses cached OpenITI texts if present):
    PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py

    # Also download OpenITI texts if missing (requires network):
    PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py --download

    # Also re-run the logged one-shot Vault & External Holdout verification:
    HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1 PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py --include-vault
"""
from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import time

FIREWALL_DIR = pathlib.Path(__file__).resolve().parent
WORKTREE_ROOT = FIREWALL_DIR.parents[1]


def run_step(label: str, script: pathlib.Path, env: dict[str, str]) -> None:
    print(f"\n==================== {label} ====================", flush=True)
    t0 = time.time()
    cmd = [sys.executable, str(script)]
    res = subprocess.run(cmd, cwd=str(WORKTREE_ROOT), env=env)
    if res.returncode != 0:
        raise RuntimeError(f"Step failed ({res.returncode}): {script}")
    print(f"--- Done {label} in {time.time()-t0:.1f}s ---", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Rebuild all firewall-map analyses and figures.")
    ap.add_argument("--download", action="store_true", help="Download OpenITI external texts (requires network).")
    ap.add_argument("--include-vault", action="store_true", help="Also run logged vault_verify.py (requires HUNT_ALLOW_VAULT=1 & HUNT_ALLOW_EXT_HOLDOUT=1).")
    ap.add_argument("--figures-only", action="store_true", help="Regenerate figures only.")
    args = ap.parse_args()

    env = dict(os.environ)
    env["PYTHONPATH"] = str(WORKTREE_ROOT) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    mpl_dir = WORKTREE_ROOT / "hunt" / "local" / ".mpl"
    mpl_dir.mkdir(parents=True, exist_ok=True)
    env["MPLCONFIGDIR"] = str(mpl_dir)

    t_all = time.time()
    if args.figures_only:
        run_step("Figures (Phase 1)", FIREWALL_DIR / "make_figures.py", env)
        run_step("Figures (Phase 2)", FIREWALL_DIR / "make_figures_p2.py", env)
        run_step("Figures (Phase 3)", FIREWALL_DIR / "make_figures_p3.py", env)
        return

    if args.download or not (WORKTREE_ROOT / "hunt" / "local" / "external" / "manifest.json").exists():
        run_step("Download OpenITI External Texts", FIREWALL_DIR / "scripts" / "download_openiti.py", env)

    steps = [
        ("Parse External Texts & Build Quran Mask", FIREWALL_DIR / "scripts" / "parse_external.py"),
        ("Probe 0: Rajani (2021) Calibration Benchmark", FIREWALL_DIR / "probes" / "probe_0_rajani_calibration.py"),
        ("Probe 1: Five-Community Firewall Map (Open)", FIREWALL_DIR / "probes" / "probe_1_cross_sectarian_map.py"),
        ("Probe 2: Settle Find 1 Odds & Part III (Open)", FIREWALL_DIR / "probes" / "probe_2_settle_find1.py"),
        ("Probe 3: 425x425 Digest-Filtered Conduit Matrix", FIREWALL_DIR / "probes" / "probe_3_conduit_matrix_425.py"),
        ("Probe 4c: Hiding-Validated Neptune Clique Test", FIREWALL_DIR / "probes" / "probe_4c_neptune_clique.py"),
        ("Probe 5a: External Cross-Sectarian Epidemiology", FIREWALL_DIR / "probes" / "probe_5a_ext_epidemiology.py"),
        ("Probe 5b: Sunni-Shi'i Forensics & Permeability", FIREWALL_DIR / "probes" / "probe_5b_sunni_firewall_forensics.py"),
        ("Probe 6: Reverse Smuggling & Ja'far DNA", FIREWALL_DIR / "probes" / "probe_6_wild_directionality_isotopes.py"),
        ("Probe 7: Synteny, Da'a'im DNA & Sunni Conduits", FIREWALL_DIR / "probes" / "probe_7_wild_synteny_dacaim_sulaym_conduits.py"),
        ("Probe 8: Red-Team Kill-Tests", FIREWALL_DIR / "probes" / "probe_8_redteam_killtests.py"),
        ("Phase 2 Parse Unseen OpenITI Texts & Clean Kubra", FIREWALL_DIR / "scripts" / "parse_external_p2.py"),
        ("Phase 2 Pillar 1: Bayesian CTMC Phylogeny, HGT & Radiocarbon Clock", FIREWALL_DIR / "probes" / "probe_p2_1_ctmc_phylo_hgt.py"),
        ("Phase 2 Pillar 2: Soft Neptune Pre-160 Oral-Erosion Benchmark & Scan", FIREWALL_DIR / "probes" / "probe_p2_2_soft_neptune.py"),
        ("Phase 2 Pillar 3: Shi'i ASR & Freezing Curve", FIREWALL_DIR / "probes" / "probe_p2_3_shii_asr_and_freeze.py"),
        ("Phase 2 Pillar 3b: Shi'i Early-Freeze Chain-Independence Kill-Test", FIREWALL_DIR / "probes" / "probe_p2_3b_shii_freeze_killtest.py"),
        ("Phase 2 Pillar 4: Leakage-Free Syntactic Isotope Audit", FIREWALL_DIR / "probes" / "probe_p2_4_syntactic_isotopes.py"),
        ("Phase 2 Pillar 5: Contrastive Paraphrase-Smuggling Retriever", FIREWALL_DIR / "probes" / "probe_p2_5_paraphrase_smuggling.py"),
        ("Phase 2 Pillar 6: Reverse-Smuggling Ring, Kitab Sulaym & 200 AH Kubra", FIREWALL_DIR / "probes" / "probe_p2_6_rings_sulaym_kubra.py"),
        ("Phase 3 Pillar 1: Reconstruct 148-150 AH Kufan Legal Books & Controlled Kufa Experiment", FIREWALL_DIR / "probes" / "probe_p3_1_reconstruct_kufan_books.py"),
        ("Phase 3 Pillar 2: Full-Corpus Native C++ Admixture Atlas", FIREWALL_DIR / "probes" / "probe_p3_2_full_admixture_atlas.py"),
        ("Phase 3 Pillar 4: Customs Relabelling Operator & Chain-Only Orphan Detector", FIREWALL_DIR / "probes" / "probe_p3_4_customs_relabelling.py"),
        ("Phase 3 Pillar 5: Neutral 5-Community Network Physics & Universal Core", FIREWALL_DIR / "probes" / "probe_p3_5_network_physics_and_mutations.py"),
    ]
    for lbl, sc in steps:
        run_step(lbl, sc, env)

    ml_py = WORKTREE_ROOT / "hunt" / "local" / ".ml_venv" / "bin" / "python"
    if ml_py.exists() and (WORKTREE_ROOT / "hunt" / "local" / "camelbert_ca_clean").exists():
        print("\n==================== Phase 3 Pillar 3: Fine-Tuned CAMeLBERT-CA (MPS) ====================", flush=True)
        env_ml = dict(env)
        env_ml["HF_HUB_OFFLINE"] = "1"
        res = subprocess.run([str(ml_py), str(FIREWALL_DIR / "probes" / "probe_p3_3_camelbert_mps_smuggling.py")], cwd=str(WORKTREE_ROOT), env=env_ml)
        if res.returncode != 0:
            raise RuntimeError("Phase 3 Pillar 3 CAMeLBERT MPS step failed")
        run_step("Phase 3 Pillar 4 (Closed-Loop Re-run)", FIREWALL_DIR / "probes" / "probe_p3_4_customs_relabelling.py", env)

    if args.include_vault:
        run_step("Pre-Registered Vault & Holdout Verification (Phase 1)", FIREWALL_DIR / "vault_verify.py", env)
        run_step("Pre-Registered Vault & Holdout Verification (Phase 2)", FIREWALL_DIR / "vault_verify_p2.py", env)
        if ml_py.exists():
            env_ml = dict(env)
            env_ml["HF_HUB_OFFLINE"] = "1"
            res = subprocess.run([str(ml_py), str(FIREWALL_DIR / "vault_verify_p3.py")], cwd=str(WORKTREE_ROOT), env=env_ml)
            if res.returncode != 0:
                raise RuntimeError("Pre-Registered Vault & Holdout Verification (Phase 3) failed")

    run_step("Generate Figures (Phase 1)", FIREWALL_DIR / "make_figures.py", env)
    run_step("Generate Figures (Phase 2)", FIREWALL_DIR / "make_figures_p2.py", env)
    run_step("Generate Figures (Phase 3)", FIREWALL_DIR / "make_figures_p3.py", env)
    print(f"\nALL FIREWALL-MAP REBUILD STEPS COMPLETED in {time.time()-t_all:.1f}s.")


if __name__ == "__main__":
    main()
