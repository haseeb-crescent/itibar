"""One-shot locked holdout & vault verification for Phase 3 Claims 10-14.

Requires BOTH:
  HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1

Run using the isolated PyTorch MPS venv (`hunt/local/.ml_venv/bin/python`) with BypassSandbox=True
so frozen open-split fine-tuned CAMeLBERT-CA runs on Apple M5 Max MPS GPU!
(Imports only lightweight stdlib + numpy/pandas/duckdb/torch/transformers/sklearn — zero itibar pkg dependency!)

Outputs:
  - hunt/local/firewall_cache/vault_results_p3.json
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import pickle
import re
import struct
import subprocess
import time
from collections import Counter, defaultdict

import duckdb
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from scipy.sparse import csr_matrix, hstack
from scipy.stats import fisher_exact
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from transformers import AutoModel, AutoTokenizer

WORKTREE = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/firewall-map")
CACHE_DIR = WORKTREE / "hunt" / "local" / "firewall_cache"
BASE_MODEL_DIR = WORKTREE / "hunt" / "local" / "camelbert_ca_clean"
FT_MODEL_DIR = WORKTREE / "hunt" / "local" / "camelbert_hadith_contrastive"
OPEN_HUNT_SPLIT = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local/group_vault_split.parquet")
ITIBAR_DATA = pathlib.Path("/Users/hasee/dev/itibar")

ERA_EDGES = np.array([0.0, 100.0, 140.0, 160.0, 180.0, 200.0, 220.0, 400.0], dtype=np.float64)


def assert_unlocked() -> None:
    if os.environ.get("HUNT_ALLOW_VAULT") != "1" or os.environ.get("HUNT_ALLOW_EXT_HOLDOUT") != "1":
        raise RuntimeError("vault_verify_p3.py requires HUNT_ALLOW_VAULT=1 and HUNT_ALLOW_EXT_HOLDOUT=1")


def get_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute(f"CREATE VIEW vault_split AS SELECT * FROM '{OPEN_HUNT_SPLIT}'")
    con.execute(f"CREATE VIEW books AS SELECT * FROM '{ITIBAR_DATA / 'out/books.parquet'}'")
    con.execute(f"CREATE VIEW rawis AS SELECT * FROM '{ITIBAR_DATA / 'data/parquet/rawis.parquet'}'")
    con.execute(f"CREATE VIEW sanad_rawis AS SELECT * FROM '{ITIBAR_DATA / 'data/parquet/sanad_rawis.parquet'}'")
    con.execute(
        f"CREATE VIEW texts_open AS SELECT t.* FROM '{ITIBAR_DATA / 'out/texts.parquet'}' t "
        f"JOIN vault_split v ON t.group_id = v.group_id WHERE NOT v.in_vault"
    )
    con.execute(
        f"CREATE VIEW texts_vault AS SELECT t.* FROM '{ITIBAR_DATA / 'out/texts.parquet'}' t "
        f"JOIN vault_split v ON t.group_id = v.group_id WHERE v.in_vault"
    )
    return con


def simple_norm(s: str) -> str:
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", str(s))
    s = re.sub(r"[إأآا]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ئ", "ء").replace("ؤ", "ء")
    s = re.sub(r"[^\u0621-\u064A\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def simple_skeleton(w: str) -> str:
    w = simple_norm(w)
    w = re.sub(r"ء$", "", w)
    return w.replace("ا", "")


def simple_stem(w: str) -> str:
    for p in ("وال", "فال", "بال", "كال", "لل", "ال", "و", "ف", "ب", "ل"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            return w[len(p):]
    return w


def simple_dice(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    ca = Counter(a)
    inter = 0
    for w in b:
        if ca[w] > 0:
            inter += 1
            ca[w] -= 1
    return 2.0 * inter / (len(a) + len(b))


def simple_exact_tract(a: list[str], b: list[str]) -> int:
    pos_b = defaultdict(list)
    for j, w in enumerate(b):
        pos_b[w].append(j)
    best = 0
    active = {}
    for i, w in enumerate(a):
        for j in pos_b.get(w, ()):
            cur = active.get((i - 1, j - 1), 0) + 1
            active[(i, j)] = cur
            if cur > best:
                best = cur
    return best


def token_edit_sim(a: list[str], b: list[str]) -> float:
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        return 0.0
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        ai = a[i - 1]
        for j in range(1, m + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ai == b[j - 1] else 1))
        prev = cur
    return 1.0 - prev[m] / max(n, m)


@torch.no_grad()
def embed_bert(model_dir: pathlib.Path, texts: list[str], device: torch.device, batch_size: int = 128, max_len: int = 96) -> np.ndarray:
    tok = AutoTokenizer.from_pretrained(str(model_dir))
    mod = AutoModel.from_pretrained(str(model_dir), use_safetensors=True).to(device).eval()
    embs = []
    for i in range(0, len(texts), batch_size):
        b = texts[i : i + batch_size]
        enc = tok(b, padding=True, truncation=True, max_length=max_len, return_tensors="pt")
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16) if device.type == "mps" else torch.no_grad():
            out = mod(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            pooled = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
            e = F.normalize(pooled, p=2, dim=-1)
        embs.append(e.float().cpu().numpy())
    del mod
    if device.type == "mps":
        torch.mps.empty_cache()
    return np.vstack(embs) if embs else np.zeros((0, 768), dtype=np.float32)


def verify_claim10_halabi_vs_amash(con, ext_hold: pd.DataFrame, model_surp: dict) -> dict:
    print("\n================ CLAIM 10: Written-Book Signature of 148 AH al-Halabi vs Kufan Oral al-A'mash (LOCKED!) ================")
    bg_df_ge2 = model_surp["bg_df_ge2"]
    max_bg_df = int(0.03 * model_surp["n_themes"])

    # 10A: Strictly lower-chain-disjoint al-Halabi (148) + Muhammad b. Muslim (150) on LOCKED 50% Phase 2/3 holdouts!
    sh_h = ext_hold[ext_hold["book_key"].isin(["kafi", "faqih", "tahdhib", "mahasin", "qurb"])].copy()
    pat_hm = re.compile(r"(?:الحلبي|محمد بن مسلم)")
    pat_dir = re.compile(r"(?:محمد بن يعقوب|الكليني|محمد بن علي بن الحسين|ابن بابويه|الصدوق)")
    chain_stop = {simple_skeleton(w) for w in ("عن", "بن", "ابن", "ابي", "ابو", "عبد", "الله", "محمد", "علي", "احمد", "الحسن", "الحسين", "جعفر", "قال", "حدثنا", "اخبرنا", "روي", "عنه", "وعنه", "الشيخ", "عده", "اصحابنا", "ابيه")}

    hm_rows = []
    for r in sh_h.itertuples(index=False):
        ni = simple_norm(r.isnad_text)
        m = pat_hm.search(ni)
        if not m or pat_dir.search(ni):
            continue
        pref = {simple_skeleton(w) for w in ni[: m.start()].split() if len(simple_skeleton(w)) >= 3 and simple_skeleton(w) not in chain_stop}
        hm_rows.append((r.book_key, m.group(0), pref, list(r.non_quran_tokens)))

    # Index by rare bigrams and collect strictly lower-chain-disjoint pairs across distinct books!
    inv = defaultdict(list)
    for idx, (_, _, _, toks) in enumerate(hm_rows):
        if not (10 <= len(toks) <= 80): continue
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg_df_ge2.get(bg, 1) <= max_bg_df:
                inv[bg].append(idx)

    shii_dices, shii_edits = [], []
    seen_p = set()
    for i, (bi, auth_i, pref_i, ti) in enumerate(hm_rows):
        if not (10 <= len(ti) <= 80) or len(pref_i) == 0: continue
        cands = Counter()
        for k in range(len(ti) - 1):
            bg = (ti[k], ti[k + 1])
            if bg in inv and len(inv[bg]) <= 50:
                for j in inv[bg]:
                    if j > i: cands[j] += 1
        for j, cnt in cands.most_common(6):
            if cnt < 2 or (i, j) in seen_p: continue
            bj, auth_j, pref_j, tj = hm_rows[j]
            if bi == bj or auth_i != auth_j or len(pref_j) == 0 or len(pref_i & pref_j) > 0:
                continue
            if not (0.65 <= len(ti) / max(1, len(tj)) <= 1.54):
                continue
            dc = simple_dice(ti, tj)
            tr = simple_exact_tract(ti, tj)
            if dc >= 0.40 and tr >= 4:
                seen_p.add((i, j))
                shii_dices.append(dc)
                shii_edits.append(token_edit_sim(ti, tj))

    # 10B: Apples-to-apples orthology-matched Kufan Sunni al-A'mash (d. 148, rawi 3629) & Malik (d. 179, rawi 6659) on VAULT!
    sunni_v = {}
    for lbl, rid in [("al_Amash_148_Kufa", 3629), ("Malik_179_Medina", 6659)]:
        df_s = con.execute(
            f"""
            WITH tc AS (
                SELECT t.group_id, t.tok_cmp, t.tok_quran, sr_s.rawi_id AS sid
                FROM texts_vault t
                JOIN sanad_rawis sr_t ON sr_t.sanad_id = t.chains[1] AND sr_t.rawi_id = {rid}
                JOIN sanad_rawis sr_s ON sr_s.sanad_id = t.chains[1] AND sr_s.pos = sr_t.pos - 1
                WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 80 AND t.book_id NOT IN (55, 56) AND len(t.chains) >= 1
            ),
            dedup AS (
                SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id, sid ORDER BY len(tok_cmp) DESC) AS rn FROM tc
            )
            SELECT group_id, sid, tok_cmp, tok_quran FROM dedup WHERE rn = 1
            """
        ).fetchdf()
        ds, es = [], []
        for gid, grp in df_s.groupby("group_id"):
            seqs = [[r.tok_cmp[k] for k in range(len(r.tok_cmp)) if r.tok_quran is None or k >= len(r.tok_quran) or not r.tok_quran[k]] for r in grp.itertuples(index=False)][:6]
            for a in range(len(seqs)):
                for b in range(a + 1, len(seqs)):
                    if 0.65 <= len(seqs[a]) / max(1, len(seqs[b])) <= 1.54:
                        dc = simple_dice(seqs[a], seqs[b])
                        tr = simple_exact_tract(seqs[a], seqs[b])
                        if dc >= 0.40 and tr >= 4:
                            ds.append(dc)
                            es.append(token_edit_sim(seqs[a], seqs[b]))
        sunni_v[lbl] = {
            "n": len(ds), "dice": round(float(np.mean(ds)), 4) if ds else 0.0,
            "edit": round(float(np.mean(es)), 4) if es else 0.0,
            "order_ratio": round(float(np.mean(es) / max(1e-6, np.mean(ds))), 3) if ds else 0.0,
        }

    sh_d = float(np.mean(shii_dices)) if shii_dices else 0.0
    sh_e = float(np.mean(shii_edits)) if shii_edits else 0.0
    sh_ord = sh_e / max(1e-6, sh_d)
    am_d = sunni_v["al_Amash_148_Kufa"]["dice"]
    am_ord = sunni_v["al_Amash_148_Kufa"]["order_ratio"]
    print(f"  LOCKED Strictly Disjoint Kufan Usul (al-Halabi 148 + Muh. b. Muslim 150, n={len(shii_dices)}): Dice={sh_d:.4f}, Edit={sh_e:.4f}, OrderRatio={sh_ord:.3f}")
    print(f"  VAULT Matched Kufan Sunni al-A'mash (148, n={sunni_v['al_Amash_148_Kufa']['n']}): Dice={am_d:.4f}, Edit={sunni_v['al_Amash_148_Kufa']['edit']:.4f}, OrderRatio={am_ord:.3f}")
    print(f"  VAULT Matched Medinan Malik (179, n={sunni_v['Malik_179_Medina']['n']}): Dice={sunni_v['Malik_179_Medina']['dice']:.4f}, Edit={sunni_v['Malik_179_Medina']['edit']:.4f}, OrderRatio={sunni_v['Malik_179_Medina']['order_ratio']:.3f}")

    passed = (sh_d >= 0.74) and (sh_d > am_d + 0.03) and (sh_ord >= 0.83) and (sh_ord > am_ord + 0.03)
    verdict = "SURVIVED" if passed else "FALSIFIED"
    print(f"  >>> CLAIM 10 VERDICT: {verdict}")
    return {
        "verdict": verdict, "locked_shii_n": len(shii_dices), "locked_shii_dice": round(sh_d, 4),
        "locked_shii_edit": round(sh_e, 4), "locked_shii_order_ratio": round(sh_ord, 3),
        "vault_sunni": sunni_v,
    }


def verify_claim11_cpp_atlas_vault(con, model_surp: dict) -> dict:
    print("\n================ CLAIM 11: Full-Corpus C++ Admixture Atlas Replication on 20% Vault ================")
    p1 = json.loads((CACHE_DIR / "p2_1_ctmc_phylo_open.json").read_text(encoding="utf-8"))
    rates = np.array(p1["learned_rates"], dtype=np.float64)
    extra_floor = float(p1["extra_floor"])

    wb, wdf, n_th = model_surp["word_bits"], model_surp["word_df"], model_surp["n_themes"]
    stem_df = Counter()
    w2s = {}
    for w, c in wdf.items():
        if wb.get(w, 0.0) >= 2.5 and len(w) > 1:
            st = simple_stem(w)
            if len(st) >= 2:
                w2s[w] = st
                stem_df[st] += c

    books_df = con.execute("SELECT book_id, name, author_no, year, quoting FROM books").fetchdf()
    bmeta = {}
    for r in books_df.itertuples(index=False):
        bid = int(r.book_id)
        yr = 220.0 if bid == 56 else (200.0 if bid == 55 else (float(r.year) if pd.notna(r.year) else 350.0))
        q = "" if pd.isna(r.quoting) else str(r.quoting).strip()
        is_p = 1 if (bid in (55, 56) or (yr <= 420.0 and q == "")) else 0
        ano = int(r.author_no) if pd.notna(r.author_no) else -bid
        bmeta[bid] = (str(r.name), ano, yr, is_p)

    rdf = con.execute("SELECT id AS rawi_id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchdf()
    r_death = {int(r.rawi_id): float(r.death_year) for r in rdf.itertuples(index=False)}

    df = con.execute(
        """
        WITH vt AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                   CASE WHEN len(t.chains) >= 1 THEN t.chains[1] ELSE NULL END AS sanad_id
            FROM texts_vault t WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 8 AND 100
        ),
        mg AS (SELECT group_id FROM vt GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 3),
        db AS (
            SELECT vt.*, ROW_NUMBER() OVER (PARTITION BY vt.group_id, vt.book_id ORDER BY len(vt.tok_cmp) DESC, vt.version_id) AS rn
            FROM vt JOIN mg ON vt.group_id = mg.group_id
        ),
        k AS (SELECT * FROM db WHERE rn = 1),
        cr AS (
            SELECT k.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM k JOIN sanad_rawis sr ON k.sanad_id = sr.sanad_id WHERE k.sanad_id IS NOT NULL GROUP BY k.version_id
        )
        SELECT k.group_id, k.version_id, k.book_id, k.tok_cmp, k.tok_quran, cr.rawis_topdown
        FROM k LEFT JOIN cr ON k.version_id = cr.version_id ORDER BY k.group_id, k.book_id
        """
    ).fetchdf()

    bin_in = CACHE_DIR / "p3_vault_atlas_in.bin"
    w_tsv = CACHE_DIR / "p3_vault_atlas_w.tsv"
    n_tsv = CACHE_DIR / "p3_vault_atlas_n.tsv"

    blobs = []
    for gid, grp in df.groupby("group_id", sort=False):
        rows = list(grp.itertuples(index=False))
        if len(rows) > 48:
            rows.sort(key=lambda r: (0 if r.book_id in (55, 56) else (1 if bmeta.get(int(r.book_id), ("", 0, 999, 0))[3] == 1 else 2), bmeta.get(int(r.book_id), ("", 0, 999, 0))[2]))
            rows = rows[:48]
        stems_l, vset = [], set()
        for r in rows:
            toks, qm = r.tok_cmp, r.tok_quran
            ss = set()
            for idx_t in range(len(toks)):
                if qm is not None and idx_t < len(qm) and qm[idx_t]: continue
                st = w2s.get(toks[idx_t], "")
                if st:
                    ss.add(st)
                    vset.add(st)
            stems_l.append(ss)
        if len(vset) < 6: continue
        vocab = sorted(vset)
        vi = {w: i for i, w in enumerate(vocab)}
        pi_a = np.array([min(0.35, max(0.025, 0.02 + 0.30 * math.pow((stem_df.get(w, 1) + 1.0) / (n_th + 10.0), 0.38))) for w in vocab], dtype=np.float64)
        idf_a = np.array([-math.log2((stem_df.get(w, 1) + 0.5) / (n_th + 1.0)) for w in vocab], dtype=np.float64)
        parts = [struct.pack("<iii", int(gid), len(rows), len(vocab)), pi_a.tobytes(), idf_a.tobytes()]
        for r, ss in zip(rows, stems_l):
            bid = int(r.book_id)
            _, ano, byr, is_p = bmeta.get(bid, ("", -bid, 350.0, 0))
            ch = list(r.rawis_topdown) if isinstance(r.rawis_topdown, (list, tuple, np.ndarray)) else []
            ch_d = [r_death.get(int(rid), -1.0) for rid in ch]
            sids = [vi[w] for w in ss]
            parts.append(struct.pack("<iiiid", int(r.version_id), bid, int(ano), int(is_p), float(byr)))
            parts.append(struct.pack("<i", len(ch)))
            if ch:
                parts.append(struct.pack(f"<{len(ch)}i", *[int(x) for x in ch]))
                parts.append(struct.pack(f"<{len(ch_d)}d", *ch_d))
            parts.append(struct.pack("<i", len(sids)))
            if sids:
                parts.append(struct.pack(f"<{len(sids)}i", *sids))
        blobs.append(b"".join(parts))

    with open(bin_in, "wb") as f:
        f.write(ERA_EDGES.tobytes())
        f.write(rates.tobytes())
        f.write(struct.pack("<di", extra_floor, len(blobs)))
        for b in blobs: f.write(b)

    subprocess.run([str(CACHE_DIR / "admixture_atlas"), str(bin_in), str(w_tsv), str(n_tsv), "4"], check=True)
    wr = pd.read_csv(w_tsv, sep="\t")
    nr = pd.read_csv(n_tsv, sep="\t")

    pw = wr[wr["is_primary"] == 1].copy()
    pw["is_hgt5"] = (pw["delta_ll_hgt"] >= 5.0).astype(int)
    pw["clock_anom"] = np.where(pw["mean_rel_lca"] > 0, pw["mean_rel_t_pair"] - pw["mean_rel_lca"], np.nan)

    # 11A: Rabi' #1 among primary books (n>=20 on vault)
    bk = pw.groupby("book_id").agg(n=("version_id", "count"), pct5=("is_hgt5", "mean"), mdll=("delta_ll_hgt", "mean")).reset_index()
    bk20 = bk[bk["n"] >= 20].sort_values("pct5", ascending=False)
    rabi_rate = 100.0 * float(bk[bk["book_id"] == 56]["pct5"].iloc[0])
    top_sunni_rate = 100.0 * float(bk20[~bk20["book_id"].isin([55, 56])]["pct5"].iloc[0])

    # 11B: Pre-registered Too-Fresh 4th-c. Fawa'id books vs Too-Old Paraphrase/Abridgement books!
    fresh_ids = {107, 102, 420, 97, 94, 74, 105}
    old_ids = {277, 141, 170, 179, 317, 211, 25}
    fresh_anom = float(pw[pw["book_id"].isin(fresh_ids)]["clock_anom"].mean())
    old_anom = float(pw[pw["book_id"].isin(old_ids)]["clock_anom"].mean())

    # 11C: Narrator-level HGT by classical grade on VAULT!
    sunni_pw = pw[~pw["book_id"].isin([55, 56])][["version_id", "group_id", "delta_ll_hgt", "is_hgt5"]]
    con.register("pw_v", sunni_pw)
    nw = con.execute(
        """
        SELECT sr.rawi_id, r.rank_no, AVG(pw.delta_ll_hgt) AS mdll, AVG(pw.is_hgt5) AS r5
        FROM pw_v pw JOIN texts_vault t ON pw.version_id = t.version_id
        JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1] JOIN rawis r ON sr.rawi_id = r.id
        WHERE len(t.chains) >= 1 AND sr.pos > 0 AND r.death_year BETWEEN 100 AND 260 AND r.rank_no IS NOT NULL
        GROUP BY sr.rawi_id, r.rank_no HAVING COUNT(DISTINCT pw.group_id) >= 8
        """
    ).fetchdf()
    tr_r5 = 100.0 * float(nw[nw["rank_no"] <= 4]["r5"].mean())
    ac_r5 = 100.0 * float(nw[nw["rank_no"] >= 7]["r5"].mean())
    tr_dll = float(nw[nw["rank_no"] <= 4]["mdll"].mean())
    ac_dll = float(nw[nw["rank_no"] >= 7]["mdll"].mean())

    # 11D: All-Corpus Orbital Neptune on Vault
    nel = nr[nr["n_prim"] >= 3]
    pct_n5 = 100.0 * float((nel["neptune_bf"] >= 5.0).mean())

    print(f"  11A Vault Rabi' HGT>=5 = {rabi_rate:.1f}% vs #1 Primary Sunni = {top_sunni_rate:.1f}%")
    print(f"  11B Vault Clock Anomaly: 4th-c. Fawa'id = {fresh_anom:+.1f}y vs Paraphrase/Abridgements = {old_anom:+.1f}y (gap={fresh_anom-old_anom:+.1f}y!)")
    print(f"  11C Vault Narrator HGT: Trusted (1-4) dLL={tr_dll:.3f} ({tr_r5:.2f}%) vs Flagged (7-12) dLL={ac_dll:.3f} ({ac_r5:.2f}%)")
    print(f"  11D Vault All-Corpus Neptune BF>=5.0 = {pct_n5:.2f}% ({int((nel['neptune_bf']>=5).sum())}/{len(nel)})")

    p11a = (rabi_rate >= 45.0) and (rabi_rate - top_sunni_rate >= 15.0)
    p11b = (fresh_anom >= 20.0) and (old_anom <= -15.0)
    p11c = (ac_dll > tr_dll) and (ac_r5 > tr_r5)
    p11d = pct_n5 < 3.0
    verdict = "SURVIVED" if (p11a and p11b and p11c and p11d) else ("PARTIAL" if (p11a and p11b and p11d) else "FALSIFIED")
    print(f"  >>> CLAIM 11 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_11a": p11a, "pass_11b": p11b, "pass_11c": p11c, "pass_11d": p11d,
        "vault_themes": len(nr), "vault_witnesses": len(wr),
        "rabi_hgt5_pct": round(rabi_rate, 1), "top_sunni_hgt5_pct": round(top_sunni_rate, 1),
        "fresh_fawaid_anom": round(fresh_anom, 1), "old_abridge_anom": round(old_anom, 1),
        "trusted_dll": round(tr_dll, 3), "flagged_dll": round(ac_dll, 3),
        "trusted_hgt5": round(tr_r5, 2), "flagged_hgt5": round(ac_r5, 2),
        "neptune_bf5_pct": round(pct_n5, 2),
    }


def verify_claim12_camelbert_locked(con, ext_hold: pd.DataFrame, device: torch.device) -> tuple[dict, set[int]]:
    print("\n================ CLAIM 12: Fine-Tuned CAMeLBERT-CA Zero-Root Conceptual Smuggling (LOCKED!) ================")
    p33 = json.loads((CACHE_DIR / "p3_3_camelbert_mps_open.json").read_text(encoding="utf-8"))
    cos_thresh = float(p33["cos_thresh"])

    # 12A: Vault Zero-Bigram & ULTRA-HARD Zero/1-Rare-Word Paraphrase Evaluation (Zero-Shot vs Fine-Tuned!)
    df_v = con.execute(
        """
        WITH good_g AS (
            SELECT group_id FROM texts_vault
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 75 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 2
            ORDER BY hash(group_id) LIMIT 1800
        ),
        ranked AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                   ROW_NUMBER() OVER (PARTITION BY t.group_id, t.book_id ORDER BY len(t.tok_cmp) DESC) AS rn_b
            FROM texts_vault t JOIN good_g g ON t.group_id = g.group_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 75 AND t.book_id NOT IN (55, 56)
        ),
        capped AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY hash(version_id)) AS rn_g FROM ranked WHERE rn_b = 1)
        SELECT group_id, tok_cmp, tok_quran FROM capped WHERE rn_g <= 4
        """
    ).fetchdf()
    v_nq = [[r.tok_cmp[k] for k in range(len(r.tok_cmp)) if r.tok_quran is None or k >= len(r.tok_quran) or not r.tok_quran[k]] for r in df_v.itertuples(index=False)]
    v_tx = [" ".join(t[:80]) for t in v_nq]
    wdf = Counter(w for t in v_nq for w in set(t))
    rare_w = {w for w, c in wdf.items() if len(w) >= 4 and c <= int(0.015 * len(df_v))}

    zbg, zrt = [], []
    for gid, idxs in df_v.groupby("group_id").indices.items():
        if len(idxs) < 2: continue
        for a_i in range(len(idxs)):
            ia = idxs[a_i]; sa = set(v_nq[ia])
            if len(sa) < 7: continue
            for b_i in range(a_i + 1, len(idxs)):
                ib = idxs[b_i]; sb = set(v_nq[ib])
                if len(sb) < 7: continue
                if 2.0 * len(sa & sb) / (len(sa) + len(sb)) < 0.30:
                    tr = simple_exact_tract(v_nq[ia], v_nq[ib])
                    if tr <= 2:
                        nr = len((sa & sb) & rare_w)
                        zbg.append((ia, ib))
                        if tr <= 1 and nr <= 1:
                            zrt.append((ia, ib))

    E_base = embed_bert(BASE_MODEL_DIR, v_tx, device)
    E_ft = embed_bert(FT_MODEL_DIR, v_tx, device)

    def eval_e(E, pairs):
        gal_n = min(5000, len(E))
        G = E[:gal_n]
        qs = [(a, b) for a, b in pairs if a < gal_n and b < gal_n][:500]
        r10 = 0
        ps = []
        for a, b in qs:
            sims = G @ G[a]; sims[a] = -9.0
            ps.append(float(sims[b]))
            if int(np.sum(sims > sims[b])) + 1 <= 10: r10 += 1
        rng = np.random.default_rng(42)
        na, nb = rng.integers(0, gal_n, len(qs)), rng.integers(0, gal_n, len(qs))
        gc = df_v["group_id"].values[:gal_n]
        ok = gc[na] != gc[nb]
        ns = np.sum(G[na[ok]] * G[nb[ok]], axis=1)
        auc = float(roc_auc_score([1] * len(ps) + [0] * len(ns), np.concatenate([ps, ns])))
        return round(r10 / max(1, len(qs)), 4), round(auc, 4)

    b_zbg_r10, b_zbg_auc = eval_e(E_base, zbg)
    f_zbg_r10, f_zbg_auc = eval_e(E_ft, zbg)
    b_zrt_r10, b_zrt_auc = eval_e(E_base, zrt)
    f_zrt_r10, f_zrt_auc = eval_e(E_ft, zrt)
    print(f"  12A Vault Zero-Bigram (n={min(500,len(zbg))}): ZeroShot R@10={100*b_zbg_r10:.1f}% AUC={b_zbg_auc:.4f} -> FineTuned R@10={100*f_zbg_r10:.1f}% AUC={f_zbg_auc:.4f}")
    print(f"      Vault ZERO/1-RARE (n={min(500,len(zrt))}): ZeroShot R@10={100*b_zrt_r10:.1f}% AUC={b_zrt_auc:.4f} -> FineTuned R@10={100*f_zrt_r10:.1f}% AUC={f_zrt_auc:.4f}")

    # 12B: Scan ALL 100% UNSEEN LOCKED 50% external holdouts against Sunni themes!
    su_rep = con.execute(
        """
        WITH all_t AS (
            SELECT group_id, book_id, tok_cmp, tok_quran, cmp_text FROM texts_open WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 80 AND book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, book_id, tok_cmp, tok_quran, cmp_text FROM texts_vault WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 80 AND book_id NOT IN (55, 56)
        ),
        ranked AS (
            SELECT a.*, b.name AS book_name, b.year AS book_yr,
                   ROW_NUMBER() OVER (PARTITION BY a.group_id ORDER BY b.year ASC NULLS LAST, len(a.tok_cmp) DESC) AS rn
            FROM all_t a JOIN books b ON a.book_id = b.book_id
        )
        SELECT group_id, book_name, book_yr, tok_cmp, tok_quran, cmp_text FROM ranked WHERE rn = 1
        """
    ).fetchdf()
    su_nq = [[r.tok_cmp[k] for k in range(len(r.tok_cmp)) if r.tok_quran is None or k >= len(r.tok_quran) or not r.tok_quran[k]] for r in su_rep.itertuples(index=False)]
    su_tx = [" ".join(t[:80]) for t in su_nq]
    E_su = embed_bert(FT_MODEL_DIR, su_tx, device)

    ext_sub = ext_hold[(ext_hold["book_key"] != "mudawwana_ghanim_kubra") & (ext_hold["n_non_quran"].between(12, 80))].reset_index(drop=True)
    e_nq = [list(r.non_quran_tokens) for r in ext_sub.itertuples(index=False)]
    E_ex = embed_bert(FT_MODEL_DIR, [" ".join(t[:80]) for t in e_nq], device)

    n_zero_rare = 0
    by_bk = Counter()
    kafi_locked_neural_idxs: set[int] = set()
    sample_zr = []
    for st in range(0, len(E_ex), 1024):
        en = min(len(E_ex), st + 1024)
        S = E_ex[st:en] @ E_su.T
        bj = np.argmax(S, axis=1)
        bc = S[np.arange(en - st), bj]
        for li in range(en - st):
            cv = float(bc[li])
            if cv < cos_thresh: continue
            ir = st + li; js = int(bj[li])
            bk = ext_sub.iloc[ir].book_key
            ridx = int(ext_sub.iloc[ir].report_idx)
            if bk == "kafi":
                kafi_locked_neural_idxs.add(ridx)
            et, st_t = e_nq[ir], su_nq[js]
            tr = simple_exact_tract(et, st_t)
            if tr <= 1:
                sa, sb = set(et), set(st_t)
                nr = len((sa & sb) & rare_w)
                if nr <= 1 and (2.0 * len(sa & sb) / max(1, len(sa) + len(sb))) < 0.30:
                    n_zero_rare += 1
                    by_bk[bk] += 1
                    if len(sample_zr) < 12:
                        sample_zr.append({
                            "ext_book": bk, "ext_idx": ridx, "cos": round(cv, 4),
                            "sunni_gid": int(su_rep.iloc[js].group_id), "sunni_book": str(su_rep.iloc[js].book_name)[:35],
                            "ext_matn": str(ext_sub.iloc[ir].matn_text)[:120], "sunni_matn": str(su_rep.iloc[js].cmp_text)[:120],
                        })

    print(f"  12B LOCKED 50% Holdouts ULTRA-HARD ZERO/1-RARE-WORD Conceptual Crossings (cos>={cos_thresh:.3f}, tr<=1): total={n_zero_rare:,} | top books={by_bk.most_common(6)}")
    p12a = (f_zbg_r10 >= b_zbg_r10 + 0.25) and (f_zrt_r10 >= b_zrt_r10 + 0.15) and (f_zbg_auc >= 0.90)
    p12b = n_zero_rare >= 100
    verdict = "SURVIVED" if (p12a and p12b) else "FALSIFIED"
    print(f"  >>> CLAIM 12 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_12a": p12a, "pass_12b": p12b,
        "vault_zbg_base": [b_zbg_r10, b_zbg_auc], "vault_zbg_ft": [f_zbg_r10, f_zbg_auc],
        "vault_zrt_base": [b_zrt_r10, b_zrt_auc], "vault_zrt_ft": [f_zrt_r10, f_zrt_auc],
        "locked_zero_one_rare_total": int(n_zero_rare), "locked_by_book": dict(by_bk),
        "sample_locked_zero_rare": sample_zr[:8],
    }, kafi_locked_neural_idxs


def verify_claim13_relabelling_and_orphan(con, ext_open: pd.DataFrame, ext_hold: pd.DataFrame, model_surp: dict, kafi_locked_neural: set[int]) -> dict:
    print("\n================ CLAIM 13: Customs Relabelling Operator & Closed-Loop Orphan Detector (LOCKED!) ================")
    # 13A: Match locked Imami holdout against Sunni texts (fast rare-bigram match) & check Companion survival: Ali vs non-Alid!
    bg_df_ge2 = model_surp["bg_df_ge2"]
    max_bg_df = int(0.03 * model_surp["n_themes"])

    su_df = con.execute(
        """
        WITH all_t AS (
            SELECT group_id, tok_cmp, tok_quran, companions FROM texts_open WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 90 AND book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, tok_cmp, tok_quran, companions FROM texts_vault WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 90 AND book_id NOT IN (55, 56)
        ),
        ranked AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY len(tok_cmp) DESC) AS rn FROM all_t)
        SELECT group_id, tok_cmp, tok_quran, companions FROM ranked WHERE rn = 1
        """
    ).fetchdf()
    su_rows = []
    su_inv = defaultdict(list)
    for idx, r in enumerate(su_df.itertuples(index=False)):
        nq = [r.tok_cmp[k] for k in range(len(r.tok_cmp)) if r.tok_quran is None or k >= len(r.tok_quran) or not r.tok_quran[k]]
        cs = [str(x) for x in (r.companions if isinstance(r.companions, (list, np.ndarray)) else [])]
        su_rows.append((int(r.group_id), nq, cs))
        for k in range(len(nq) - 1):
            bg = (nq[k], nq[k + 1])
            if bg_df_ge2.get(bg, 1) <= max_bg_df:
                su_inv[bg].append(idx)

    im_h = ext_hold[ext_hold["book_key"].isin(["kafi", "faqih", "mahasin", "khisal", "amali_saduq"])].reset_index(drop=True)
    non_alid_ids = {"4396", "4883", "720", "4967", "5079"}
    non_alid_pat = re.compile(r"(?:ابي هريره|ابو هريره|ابن عباس|انس بن مالك|ابن عمر|ابن مسعود)")
    ali_pat = re.compile(r"(?:علي|امير المءمنين)")

    na_keep = na_tot = ali_keep = ali_tot = 0
    kafi_locked_verb_idxs: set[int] = set()

    for r in im_h.itertuples(index=False):
        toks = list(r.non_quran_tokens)
        if len(toks) < 8 or len(toks) > 120: continue
        cands = Counter()
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg in su_inv and len(su_inv[bg]) <= 60:
                for j in su_inv[bg]: cands[j] += 1
        best_j = None
        for j, c in cands.most_common(5):
            if c < 2: continue
            tr = simple_exact_tract(toks, su_rows[j][1])
            dc = simple_dice(toks, su_rows[j][1])
            if tr >= 4 and dc >= 0.38:
                best_j = j
                break
        if best_j is None: continue
        if r.book_key == "kafi":
            kafi_locked_verb_idxs.add(int(r.report_idx))
        cs = set(su_rows[best_j][2])
        comb = simple_norm(str(r.isnad_text) + " " + str(r.raw_text)[:280])
        if "5722" in cs:
            ali_tot += 1
            if ali_pat.search(comb): ali_keep += 1
        elif cs & non_alid_ids:
            na_tot += 1
            if non_alid_pat.search(comb): na_keep += 1

    na_pct = 100.0 * na_keep / max(1, na_tot)
    ali_pct = 100.0 * ali_keep / max(1, ali_tot)
    _, p_surv = fisher_exact([[ali_keep, ali_tot - ali_keep], [na_keep, na_tot - na_keep]], alternative="greater")
    print(f"  13A LOCKED Companion Survival: Ali b. Abi Talib = {ali_keep}/{ali_tot} ({ali_pct:.1f}%) vs Non-Alid 5 Companions = {na_keep}/{na_tot} ({na_pct:.1f}%) | Fisher p={p_surv:.2e}")

    # 13B: Fit Chain-Only Orphan Detector STRICTLY on OPEN al-Kafi -> Predict LOCKED 50% al-Kafi!
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    k_open_verb = set(m_it[(m_it["ext_book"] == "kafi") & (~m_it["best_book_id"].isin([55, 56])) & (m_it["rare_bg_bits"] >= 30.0)]["ext_idx"].astype(int).tolist())

    k_tr = ext_open[(ext_open["book_key"] == "kafi") & (ext_open["n_non_quran"].between(10, 90))].reset_index(drop=True)
    k_te = ext_hold[(ext_hold["book_key"] == "kafi") & (ext_hold["n_non_quran"].between(10, 90))].reset_index(drop=True)

    def make_struct(df_k):
        docs = [simple_norm(x) for x in df_k["isnad_text"]]
        sf = []
        for r in df_k.itertuples(index=False):
            c = simple_norm(str(r.isnad_text) + " " + str(r.raw_text)[:300])
            idx_i = int(r.report_idx)
            b = 0 if idx_i <= 1650 else (1 if idx_i <= 3800 else (2 if idx_i <= 7400 else (3 if idx_i <= 11600 else 4)))
            sf.append([
                int("رسول الله" in c or "النبي" in c),
                int("ابي عبد الله" in c or "ابو عبد الله" in c or "جعفر بن محمد" in c),
                int("ابي جعفر" in c or "ابو جعفر" in c),
                int("امير المءمنين" in c or "عن علي" in c),
                math.log1p(len(str(r.isnad_text).split())),
                str(r.isnad_text).count("عن") / 10.0,
                int("مرسلا" in str(r.isnad_text) or "رفعه" in str(r.isnad_text) or "بعض أصحابنا" in str(r.isnad_text)),
                math.log1p(int(r.n_non_quran)),
                int(b == 0), int(b == 1), int(b == 2), int(b == 3), int(b == 4),
            ])
        return docs, np.array(sf, dtype=np.float64)

    tr_docs, Xtr_s = make_struct(k_tr)
    te_docs, Xte_s = make_struct(k_te)
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=2000)
    Xtr = hstack([vec.fit_transform(tr_docs), csr_matrix(Xtr_s)]).tocsr()
    Xte = hstack([vec.transform(te_docs), csr_matrix(Xte_s)]).tocsr()
    y_tr = k_tr["report_idx"].astype(int).isin(k_open_verb).astype(int).values
    y_te = k_te["report_idx"].astype(int).isin(kafi_locked_verb_idxs).astype(int).values

    clf = LogisticRegression(C=0.8, max_iter=500, class_weight="balanced").fit(Xtr, y_tr)
    p_te = clf.predict_proba(Xte)[:, 1]
    auc_locked = float(roc_auc_score(y_te, p_te))

    # Closed-Loop Orphan Validation strictly on ZERO-VERBATIM-MATCH locked al-Kafi reports!
    k_te["score"] = p_te
    k_te["y_verb"] = y_te
    k_te["is_neural"] = k_te["report_idx"].astype(int).isin(kafi_locked_neural).astype(int)
    nv = k_te[k_te["y_verb"] == 0]
    q90 = float(np.percentile(nv["score"], 90))
    q50 = float(np.percentile(nv["score"], 50))
    top10 = nv[nv["score"] >= q90]
    bot50 = nv[nv["score"] < q50]
    r_top = float(top10["is_neural"].mean())
    r_bot = float(bot50["is_neural"].mean())
    lift = r_top / max(r_bot, 1e-6)
    _, p_orph = fisher_exact(
        [[int(top10["is_neural"].sum()), int((1 - top10["is_neural"]).sum())],
         [int(bot50["is_neural"].sum()), int((1 - bot50["is_neural"]).sum())]],
        alternative="greater",
    )
    print(f"  13B LOCKED al-Kafi Chain-Only Orphan AUC (ZERO Matn Words!, n={len(k_te):,}, pos={y_te.sum()}): AUC = {auc_locked:.4f}")
    print(f"      CLOSED-LOOP ORPHAN VALIDATION (zero-verbatim locked al-Kafi, n={len(nv):,}):")
    print(f"      Top-10% Chain-Predicted Orphans -> CAMeLBERT Conceptual Sunni Hit = {100*r_top:.2f}% ({int(top10['is_neural'].sum())}/{len(top10)}) vs Bot-50% = {100*r_bot:.2f}% -> LIFT = {lift:.2f}x (p={p_orph:.2e})!")

    # Locked al-Kafi Conceptual-Only vs Verbatim Topic Permeability (Law vs Ethics vs Theology!)
    def kafi_bucket(idx_i: int) -> str:
        if idx_i <= 1650: return "1_Usul_Theology_Imamate"
        if idx_i <= 3800: return "2_Usul_Iman_Dua_Ethics"
        if idx_i <= 7400: return "3_Furu_Ritual_Ibadat"
        if idx_i <= 11600: return "4_Furu_Family_Wills_Penal"
        return "5_Furu_Late_Misc_Rawda"

    k_te["bucket"] = k_te["report_idx"].astype(int).map(kafi_bucket)
    k_te["para_only"] = ((k_te["is_neural"] == 1) & (k_te["y_verb"] == 0)).astype(int)
    locked_kafi_perm = {}
    print("      LOCKED al-Kafi Conceptual-Only vs Verbatim Topic Permeability:")
    for bkt, grp in k_te.groupby("bucket"):
        pv = 100.0 * float(grp["y_verb"].mean())
        pn = 100.0 * float(grp["is_neural"].mean())
        pp = 100.0 * float(grp["para_only"].mean())
        locked_kafi_perm[bkt] = {"n": int(len(grp)), "pct_verb": round(pv, 2), "pct_neural": round(pn, 2), "pct_para_only": round(pp, 2)}
        print(f"        {bkt:26s} (n={len(grp):4d}): Verb={pv:5.2f}% | Neural={pn:5.2f}% | Conceptual-Only={pp:5.2f}% (Para/Verb={pp/max(0.01,pv):.2f}x)")

    p13a = (na_pct < 5.0) and (ali_pct >= 50.0) and (p_surv < 1e-10)
    p13b = (auc_locked >= 0.65) and (lift >= 1.50) and (p_orph < 1e-3)
    verdict = "SURVIVED" if (p13a and p13b) else ("PARTIAL" if (p13a or p13b) else "FALSIFIED")
    print(f"  >>> CLAIM 13 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_13a": p13a, "pass_13b": p13b,
        "ali_survival_pct": round(ali_pct, 1), "ali_n": ali_tot,
        "non_alid_survival_pct": round(na_pct, 1), "non_alid_n": na_tot,
        "survival_fisher_p": float(p_surv),
        "locked_orphan_auc": round(auc_locked, 4),
        "orphan_top10_neural_pct": round(100 * r_top, 2), "orphan_bot50_neural_pct": round(100 * r_bot, 2),
        "orphan_neural_lift": round(lift, 2), "orphan_fisher_p": float(p_orph),
        "locked_kafi_topic_permeability": locked_kafi_perm,
    }


def main() -> None:
    assert_unlocked()
    t0 = time.time()
    device = torch.device("mps") if torch.backends.mps.is_available() else torch.device("cpu")
    print(f"Running Phase 3 One-Shot Locked Verification on device={device}...")

    con = get_con()
    with open(CACHE_DIR / "surprisal_model_open.pkl", "rb") as f:
        model_surp = pickle.load(f)

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_all = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_all[~ext_all["is_holdout"]].copy()
    ext_hold = ext_all[ext_all["is_holdout"]].copy()

    c10 = verify_claim10_halabi_vs_amash(con, ext_hold, model_surp)
    c11 = verify_claim11_cpp_atlas_vault(con, model_surp)
    c12, kafi_lk_neural = verify_claim12_camelbert_locked(con, ext_hold, device)
    c13 = verify_claim13_relabelling_and_orphan(con, ext_open, ext_hold, model_surp, kafi_lk_neural)

    out = {
        "claim10_halabi_vs_amash": c10,
        "claim11_cpp_atlas_vault": c11,
        "claim12_camelbert_zero_root": c12,
        "claim13_relabelling_orphan": c13,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    out_p = CACHE_DIR / "vault_results_p3.json"
    out_p.write_text(
        json.dumps(
            out,
            indent=2,
            ensure_ascii=False,
            default=lambda x: bool(x) if isinstance(x, np.bool_) else (int(x) if isinstance(x, np.integer) else float(x)),
        ),
        encoding="utf-8",
    )
    print(f"\n=== ALL PHASE 3 LOCKED VERIFICATIONS COMPLETE in {out['elapsed_sec']}s -> {out_p} ===")
    for k, v in out.items():
        if isinstance(v, dict) and "verdict" in v:
            print(f"  {k:30s}: {v['verdict']}")


if __name__ == "__main__":
    main()
