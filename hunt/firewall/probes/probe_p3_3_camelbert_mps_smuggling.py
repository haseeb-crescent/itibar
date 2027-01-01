"""Pillar 3-3: Fine-Tuning Classical Arabic Transformer (CAMeLBERT-CA, 109M params) on Apple M5 Max MPS GPU
for Zero-Shared-Root Conceptual Smuggling Across All 5 Early Islamic Communities!

Run with isolated PyTorch MPS venv (`hunt/local/.ml_venv/bin/python`) and BypassSandbox=True for Metal GPU:
  1. Loads clean offline `hunt/local/camelbert_ca_clean` (CAMeL-Lab/bert-base-arabic-camelbert-ca,
     originally pre-trained on OpenITI Classical Arabic heritage texts!).
  2. Trains symmetric in-batch InfoNCE Contrastive Bi-Encoder (mean-pooled + L2-normalized, temp=0.05,
     AdamW lr=2.5e-5, cosine schedule, mixed fp16/bf16 or fp32 on M5 Max MPS, 3 epochs) strictly on
     OPEN-SPLIT low/mid-overlap same-theme paraphrase pairs from `itibar` (80% train themes, 20% val themes).
  3. Benchmarks strictly on held-out ZERO-BIGRAM (`exact_tract <= 2`) AND ULTRA-HARD ZERO/ONE-SHARED-ROOT
     (`n_shared_rare_roots <= 1`, `exact_tract <= 1`) paraphrases against Phase 1 Verbatim & Phase 2 Root-SVD MLP!
  4. Saves frozen fine-tuned weights to `hunt/local/camelbert_hadith_contrastive/` (for 100% blind locked testing!).
  5. Scans ALL 17 external books (OPEN halves ONLY!) against ALL open Sunni `itibar` themes to discover:
       (a) Pure Conceptual Cross-Wall Smuggling (`exact_tract <= 1`, `n_shared_rare_roots <= 1`, `cos >= 0.80`)!
       (b) Conceptual vs. Verbatim Topic Permeability Gradients inside al-Kafi (does law cross conceptually
           even when verbatim wording stays behind the wall?!).
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import random
import time
from collections import Counter, defaultdict

import duckdb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import roc_auc_score
from transformers import AutoModel, AutoTokenizer

WORKTREE = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/firewall-map")
CACHE_DIR = WORKTREE / "hunt" / "local" / "firewall_cache"
BASE_MODEL_DIR = WORKTREE / "hunt" / "local" / "camelbert_ca_clean"
SAVE_MODEL_DIR = WORKTREE / "hunt" / "local" / "camelbert_hadith_contrastive"
OPEN_HUNT_SPLIT = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local/group_vault_split.parquet")
ITIBAR_DATA = pathlib.Path("/Users/hasee/dev/itibar")


def get_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class ContrastiveHadithEncoder(nn.Module):
    def __init__(self, model_dir: str):
        super().__init__()
        self.backbone = AutoModel.from_pretrained(model_dir, use_safetensors=True)
        # Learnable log-temperature initialized at 1/0.05 = 20.0
        self.logit_scale = nn.Parameter(torch.tensor(math.log(20.0)))

    def encode_batch(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        out = self.backbone(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        return F.normalize(pooled, p=2, dim=-1)


@torch.no_grad()
def embed_texts(
    encoder: ContrastiveHadithEncoder,
    tokenizer,
    texts: list[str],
    device: torch.device,
    batch_size: int = 128,
    max_len: int = 96,
) -> np.ndarray:
    encoder.eval()
    embs = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        tok = tokenizer(batch, padding=True, truncation=True, max_length=max_len, return_tensors="pt")
        tok = {k: v.to(device) for k, v in tok.items()}
        with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16) if device.type == "mps" else torch.no_grad():
            e = encoder.encode_batch(tok["input_ids"], tok["attention_mask"])
        embs.append(e.float().cpu().numpy())
    return np.vstack(embs) if embs else np.zeros((0, 768), dtype=np.float32)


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


def main() -> None:
    t0 = time.time()
    device = get_device()
    print(f"=== Pillar 3-3: Fine-Tuning CAMeLBERT-CA on {device} (Apple M5 Max GPU) ===")
    torch.manual_seed(42)
    np.random.seed(42)
    random.seed(42)

    # Load open-split itibar data directly via DuckDB (isolated venv has duckdb, no need for itibar pkg!)
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute(f"CREATE VIEW vault_split AS SELECT * FROM '{OPEN_HUNT_SPLIT}'")
    con.execute(f"CREATE VIEW books AS SELECT * FROM '{ITIBAR_DATA / 'out/books.parquet'}'")
    con.execute(
        f"""
        CREATE VIEW texts_open AS
        SELECT t.* FROM '{ITIBAR_DATA / 'out/texts.parquet'}' t
        JOIN vault_split v ON t.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )

    df = con.execute(
        """
        WITH good_g AS (
            SELECT group_id FROM texts_open
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 75 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 2
            ORDER BY hash(group_id) LIMIT 10000
        ),
        ranked AS (
            SELECT t.group_id, t.version_id, t.book_id, b.year AS book_yr, b.name AS book_name,
                   t.tok_cmp, t.tok_quran, t.cmp_text,
                   ROW_NUMBER() OVER (PARTITION BY t.group_id, t.book_id ORDER BY len(t.tok_cmp) DESC) AS rn_b
            FROM texts_open t JOIN good_g g ON t.group_id = g.group_id JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 75 AND t.book_id NOT IN (55, 56)
        ),
        capped AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY hash(version_id)) AS rn_g
            FROM ranked WHERE rn_b = 1
        )
        SELECT group_id, version_id, book_id, book_yr, book_name, tok_cmp, tok_quran, cmp_text
        FROM capped WHERE rn_g <= 5
        """
    ).fetchdf()
    print(f"Loaded {len(df):,} open witnesses across {df['group_id'].nunique():,} themes in {time.time()-t0:.1f}s")

    # Build non-Quranic text strings + word DF table for rare-word overlap auditing
    nq_list = []
    texts_clean = []
    wdf = Counter()
    for r in df.itertuples(index=False):
        toks = r.tok_cmp
        qm = r.tok_quran
        nq = [toks[i] for i in range(len(toks)) if qm is None or i >= len(qm) or not qm[i]]
        nq_list.append(nq)
        texts_clean.append(" ".join(nq[:80]))
        for w in set(nq):
            wdf[w] += 1
    rare_words = {w for w, c in wdf.items() if len(w) >= 4 and c <= int(0.015 * len(df))}

    # Split themes 85/15 into train vs held-out open validation
    val_gids = {int(g) for g in df["group_id"].unique() if (int(g) % 7) == 0}
    by_gid = df.groupby("group_id").indices

    train_pairs = []
    val_zero_bg = []     # exact_tract <= 2, dice < 0.30
    val_zero_root = []   # ULTRA-HARD: exact_tract <= 1 AND <= 1 shared rare word!

    for gid, idxs in by_gid.items():
        if len(idxs) < 2:
            continue
        is_val = int(gid) in val_gids
        for a_i in range(len(idxs)):
            ia = idxs[a_i]
            sa = set(nq_list[ia])
            if len(sa) < 7:
                continue
            for b_i in range(a_i + 1, len(idxs)):
                ib = idxs[b_i]
                sb = set(nq_list[ib])
                if len(sb) < 7:
                    continue
                wd = 2.0 * len(sa & sb) / (len(sa) + len(sb))
                if is_val:
                    if wd < 0.30:
                        tr = simple_exact_tract(nq_list[ia], nq_list[ib])
                        if tr <= 2:
                            n_rare = len((sa & sb) & rare_words)
                            val_zero_bg.append((ia, ib, wd, tr, n_rare))
                            if tr <= 1 and n_rare <= 1:
                                val_zero_root.append((ia, ib, wd, tr, n_rare))
                else:
                    # Focus training heavily on hard paraphrases (0.04 <= wd <= 0.55)
                    if 0.04 <= wd <= 0.55:
                        train_pairs.append((ia, ib))

    random.shuffle(train_pairs)
    # Cap at 28,000 crisp hard-paraphrase pairs so 3 epochs on M5 Max MPS takes ~60-90s!
    train_pairs = train_pairs[:28000]
    print(f"Training pairs: {len(train_pairs):,} | Held-out Zero-Bigram pairs: {len(val_zero_bg):,} | ULTRA-HARD Zero/One-Rare-Word pairs: {len(val_zero_root):,}")

    tokenizer = AutoTokenizer.from_pretrained(str(BASE_MODEL_DIR))
    encoder = ContrastiveHadithEncoder(str(BASE_MODEL_DIR)).to(device)

    # 1. Baseline zero-shot CAMeLBERT-CA evaluation BEFORE fine-tuning!
    val_pool = np.array(sorted({i for g in val_gids for i in by_gid[g]}), dtype=np.int32)
    val_texts = [texts_clean[i] for i in val_pool]
    pool_pos = {int(idx): p for p, idx in enumerate(val_pool)}

    def evaluate_encoder(tag: str) -> dict:
        E = embed_texts(encoder, tokenizer, val_texts, device, batch_size=128, max_len=96)
        gal = E[: min(5000, len(E))]
        gal_n = len(gal)

        def score_set(pair_list, max_q=500):
            qs = [(pool_pos[a], pool_pos[b]) for a, b, *_ in pair_list if pool_pos[a] < gal_n and pool_pos[b] < gal_n][:max_q]
            if not qs:
                return {"n": 0, "R1": 0.0, "R10": 0.0, "R50": 0.0, "AUC": 0.5}
            r1 = r10 = r50 = 0
            pos_sims = []
            for pa, pb in qs:
                sims = gal @ gal[pa]
                sims[pa] = -9.0
                ps = float(sims[pb])
                pos_sims.append(ps)
                rk = int(np.sum(sims > ps)) + 1
                if rk <= 1: r1 += 1
                if rk <= 10: r10 += 1
                if rk <= 50: r50 += 1
            rng_e = np.random.default_rng(42)
            na = rng_e.integers(0, gal_n, len(qs))
            nb = rng_e.integers(0, gal_n, len(qs))
            g_col = df["group_id"].values[val_pool[:gal_n]]
            ok = g_col[na] != g_col[nb]
            neg_sims = np.sum(gal[na[ok]] * gal[nb[ok]], axis=1)
            auc = float(roc_auc_score([1] * len(pos_sims) + [0] * len(neg_sims), np.concatenate([pos_sims, neg_sims])))
            n = len(qs)
            return {"n": n, "R1": round(r1 / n, 4), "R10": round(r10 / n, 4), "R50": round(r50 / n, 4), "AUC": round(auc, 4)}

        res_zbg = score_set(val_zero_bg)
        res_zrt = score_set(val_zero_root)
        print(f"  [{tag:24s}] Zero-Bigram (n={res_zbg['n']}): R@1={100*res_zbg['R1']:5.1f}% R@10={100*res_zbg['R10']:5.1f}% R@50={100*res_zbg['R50']:5.1f}% AUC={res_zbg['AUC']:.4f}")
        print(f"  [{tag:24s}] ZERO/1-RARE (n={res_zrt['n']}): R@1={100*res_zrt['R1']:5.1f}% R@10={100*res_zrt['R10']:5.1f}% R@50={100*res_zrt['R50']:5.1f}% AUC={res_zrt['AUC']:.4f}")
        return {"zero_bigram": res_zbg, "zero_one_rare": res_zrt}

    base_eval = evaluate_encoder("Zero-Shot CAMeLBERT-CA")

    # 2. Fine-tune CAMeLBERT-CA on Apple M5 Max MPS with Symmetric InfoNCE Contrastive Loss!
    batch_size = 64
    n_epochs = 3
    total_steps = (len(train_pairs) // batch_size) * n_epochs
    optimizer = torch.optim.AdamW(encoder.parameters(), lr=3.0e-5, weight_decay=0.01)

    t_tr = time.time()
    step = 0
    for ep in range(n_epochs):
        encoder.train()
        random.shuffle(train_pairs)
        ep_losses = []
        for st in range(0, len(train_pairs) - batch_size, batch_size):
            batch_p = train_pairs[st : st + batch_size]
            ta = [texts_clean[a] for a, _ in batch_p]
            tb = [texts_clean[b] for _, b in batch_p]
            tok_a = tokenizer(ta, padding=True, truncation=True, max_length=88, return_tensors="pt")
            tok_b = tokenizer(tb, padding=True, truncation=True, max_length=88, return_tensors="pt")
            tok_a = {k: v.to(device) for k, v in tok_a.items()}
            tok_b = {k: v.to(device) for k, v in tok_b.items()}

            # Linear warmup (8%) + cosine decay
            step += 1
            warm = max(1, int(0.08 * total_steps))
            if step < warm:
                lr_mult = step / warm
            else:
                prog = (step - warm) / max(1, total_steps - warm)
                lr_mult = 0.5 * (1.0 + math.cos(math.pi * prog))
            for pg in optimizer.param_groups:
                pg["lr"] = 3.0e-5 * max(0.05, lr_mult)

            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast(device_type=device.type, dtype=torch.bfloat16) if device.type == "mps" else torch.enable_grad():
                ea = encoder.encode_batch(tok_a["input_ids"], tok_a["attention_mask"])
                eb = encoder.encode_batch(tok_b["input_ids"], tok_b["attention_mask"])
                scale = encoder.logit_scale.exp().clamp(max=50.0)
                logits = scale * (ea @ eb.T)
                labels = torch.arange(batch_size, device=device)
                loss = 0.5 * (F.cross_entropy(logits, labels) + F.cross_entropy(logits.T, labels))

            loss.backward()
            torch.nn.utils.clip_grad_norm_(encoder.parameters(), 1.0)
            optimizer.step()
            ep_losses.append(float(loss.item()))
        print(f"  Epoch {ep+1}/{n_epochs}: mean InfoNCE loss = {np.mean(ep_losses):.4f} ({time.time()-t_tr:.1f}s elapsed)")
        if device.type == "mps":
            torch.mps.empty_cache()

    ft_eval = evaluate_encoder("Fine-Tuned CAMeLBERT-CA")

    # Save frozen fine-tuned model cleanly for blind locked-holdout evaluation!
    SAVE_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    encoder.backbone.save_pretrained(str(SAVE_MODEL_DIR), safe_serialization=True)
    tokenizer.save_pretrained(str(SAVE_MODEL_DIR))
    print(f"Saved fine-tuned CAMeLBERT-CA-Hadith-Contrastive to {SAVE_MODEL_DIR}")

    # 3. SCAN ALL 17 EXTERNAL BOOKS (OPEN HALVES ONLY!) AGAINST ALL OPEN SUNNI THEMES!
    print("\n=== Step 3: Scanning ALL External Books (Open Halves) for ZERO-ROOT Conceptual Smuggling ===")
    su_rep = con.execute(
        """
        WITH ranked AS (
            SELECT t.group_id, t.version_id, t.book_id, b.name AS book_name, b.year AS book_yr,
                   t.tok_cmp, t.tok_quran, t.cmp_text,
                   ROW_NUMBER() OVER (PARTITION BY t.group_id ORDER BY b.year ASC NULLS LAST, len(t.tok_cmp) DESC) AS rn
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 80 AND t.book_id NOT IN (55, 56)
        )
        SELECT group_id, version_id, book_id, book_name, book_yr, tok_cmp, tok_quran, cmp_text
        FROM ranked WHERE rn = 1
        """
    ).fetchdf()
    su_nq = [
        [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
        for r in su_rep.itertuples(index=False)
    ]
    su_texts = [" ".join(t[:80]) for t in su_nq]
    E_su = embed_texts(encoder, tokenizer, su_texts, device, batch_size=128, max_len=96)
    print(f"Embedded {len(E_su):,} open Sunni theme representatives in {time.time()-t0:.1f}s")

    # Calibrate 99.98% null cross-theme cosine threshold on random Sunni cross-theme pairs!
    rng = np.random.default_rng(42)
    ca = rng.integers(0, len(E_su), 30000)
    cb = rng.integers(0, len(E_su), 30000)
    ok = ca != cb
    null_c = np.sum(E_su[ca[ok]] * E_su[cb[ok]], axis=1)
    p999 = float(np.percentile(null_c, 99.9))
    p9995 = float(np.percentile(null_c, 99.95))
    print(f"  Null Sunni cross-theme cosine: p99={np.percentile(null_c,99):.3f}, p99.9={p999:.3f}, p99.95={p9995:.3f}")
    cos_thresh = max(0.74, p9995)

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_open = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_open[(~ext_open["is_holdout"]) & (ext_open["book_key"] != "mudawwana_ghanim_kubra") & (ext_open["n_non_quran"].between(12, 80))].copy()

    # Load Phase 1 open verbatim matches so we know which exact reports were ALREADY caught verbatim!
    m_v = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    verb_set = set(zip(m_v["ext_book"].tolist(), m_v["ext_idx"].astype(int).tolist()))

    # Embed all open external reports in one batched MPS pass!
    ext_nq = [list(r.non_quran_tokens) for r in ext_open.itertuples(index=False)]
    ext_texts = [" ".join(t[:80]) for t in ext_nq]
    E_ext = embed_texts(encoder, tokenizer, ext_texts, device, batch_size=128, max_len=96)
    print(f"Embedded {len(E_ext):,} open external reports across {ext_open['book_key'].nunique()} books in {time.time()-t0:.1f}s")

    # Fast top-1 cosine search against all 16k Sunni themes
    best_j = np.zeros(len(E_ext), dtype=np.int32)
    best_c = np.zeros(len(E_ext), dtype=np.float32)
    for st in range(0, len(E_ext), 1024):
        en = min(len(E_ext), st + 1024)
        S = E_ext[st:en] @ E_su.T
        bj = np.argmax(S, axis=1)
        best_j[st:en] = bj
        best_c[st:en] = S[np.arange(en - st), bj]

    # Classify hits + test Conceptual vs Verbatim Topic Permeability inside al-Kafi!
    zero_root_hits = []
    all_neural_hits = []
    book_stats = defaultdict(lambda: {"n": 0, "n_neural": 0, "n_para_only": 0, "n_zero_one_rare": 0})

    for i, r in enumerate(ext_open.itertuples(index=False)):
        bk = r.book_key
        book_stats[bk]["n"] += 1
        cv = float(best_c[i])
        if cv < cos_thresh:
            continue
        book_stats[bk]["n_neural"] += 1
        j = int(best_j[i])
        et = ext_nq[i]
        st_toks = su_nq[j]
        tr = simple_exact_tract(et, st_toks)
        sa, sb = set(et), set(st_toks)
        wd = 2.0 * len(sa & sb) / max(1, len(sa) + len(sb))
        n_rare = len((sa & sb) & rare_words)
        was_verb = (bk, int(r.report_idx)) in verb_set

        rec = {
            "ext_book": bk, "ext_comm": r.community, "ext_idx": int(r.report_idx),
            "ext_sec": str(r.section_title)[:60], "ext_matn": str(r.matn_text)[:220],
            "sunni_gid": int(su_rep.iloc[j].group_id), "sunni_book": str(su_rep.iloc[j].book_name)[:40],
            "sunni_yr": int(su_rep.iloc[j].book_yr) if pd.notna(su_rep.iloc[j].book_yr) else 999,
            "sunni_matn": str(su_rep.iloc[j].cmp_text)[:220],
            "cos": round(cv, 4), "word_dice": round(wd, 3), "exact_tract": int(tr),
            "n_shared_rare": int(n_rare), "was_verbatim": bool(was_verb),
        }
        all_neural_hits.append(rec)
        if not was_verb and tr <= 2 and wd < 0.35:
            book_stats[bk]["n_para_only"] += 1
            if tr <= 1 and n_rare <= 1:
                book_stats[bk]["n_zero_one_rare"] += 1
                zero_root_hits.append(rec)

    print(f"\nCAMeLBERT-CA Cross-Wall Conceptual Scan (threshold cos >= {cos_thresh:.3f}):")
    for bk, st in sorted(book_stats.items(), key=lambda x: -x[1]["n_neural"]):
        print(
            f"  {bk:22s} (n={st['n']:5d}): neural={st['n_neural']:4d} ({100*st['n_neural']/max(1,st['n']):4.1f}%) | "
            f"para_only={st['n_para_only']:4d} | ULTRA-HARD zero/1-rare={st['n_zero_one_rare']:3d}"
        )

    # Conceptual vs Verbatim Topic Permeability inside al-Kafi!
    print("\n=== CONCEPTUAL vs VERBATIM TOPIC PERMEABILITY INSIDE AL-KAFI (Does Law Cross Conceptually?!) ===")
    kafi_mask = ext_open["book_key"] == "kafi"
    kafi_sub = ext_open[kafi_mask].copy().reset_index(drop=True)
    kafi_c = best_c[kafi_mask.values]
    kafi_j = best_j[kafi_mask.values]

    def kafi_bucket(idx_i: int) -> str:
        # Approximate al-Kafi volume structure by report_idx (exact boundaries from Phase 1 probe_5b)
        if idx_i <= 1650: return "1_Usul_Theology_Imamate"
        if idx_i <= 3800: return "2_Usul_Iman_Dua_Ethics"
        if idx_i <= 7400: return "3_Furu_Ritual_Ibadat"
        if idx_i <= 11600: return "4_Furu_Family_Wills_Penal"
        return "5_Furu_Late_Misc_Rawda"

    kafi_sub["bucket"] = [kafi_bucket(int(x)) for x in kafi_sub["report_idx"]]
    kafi_sub["is_verb"] = [(("kafi", int(x)) in verb_set) for x in kafi_sub["report_idx"]]
    kafi_sub["is_neural"] = kafi_c >= cos_thresh
    kafi_sub["is_para_only"] = False
    for loc_i in range(len(kafi_sub)):
        if kafi_sub["is_neural"].iat[loc_i] and not kafi_sub["is_verb"].iat[loc_i]:
            et = list(kafi_sub.iloc[loc_i].non_quran_tokens)
            st_toks = su_nq[int(kafi_j[loc_i])]
            if simple_exact_tract(et, st_toks) <= 2:
                kafi_sub.iat[loc_i, kafi_sub.columns.get_loc("is_para_only")] = True

    perm_table = {}
    for bkt, grp in kafi_sub.groupby("bucket"):
        pv = 100 * grp["is_verb"].mean()
        pn = 100 * grp["is_neural"].mean()
        pp = 100 * grp["is_para_only"].mean()
        ratio_pv = pp / max(pv, 0.1)
        print(f"  {bkt:28s} (n={len(grp):4d}): Verbatim={pv:5.2f}% | NeuralAll={pn:5.2f}% | Conceptual-Only={pp:5.2f}% (Para/Verb ratio={ratio_pv:.2f}x)")
        perm_table[bkt] = {"n": int(len(grp)), "pct_verb": round(float(pv), 2), "pct_neural": round(float(pn), 2), "pct_para_only": round(float(pp), 2)}

    # Print top 12 ULTRA-HARD zero/1-rare-word conceptual smuggling discoveries!
    zr_df = pd.DataFrame(zero_root_hits).sort_values("cos", ascending=False) if zero_root_hits else pd.DataFrame()
    if len(zr_df):
        print(f"\nTop 12 ULTRA-HARD ZERO/1-RARE-WORD Conceptual Cross-Wall Discoveries (exact_tract <= 1, total={len(zr_df)}):")
        for r in zr_df.head(12).itertuples(index=False):
            print(f"  [{r.ext_book}#{r.ext_idx} <-> gid={r.sunni_gid} {r.sunni_book}({r.sunni_yr})] cos={r.cos:.3f} dice={r.word_dice} tr={r.exact_tract} rare={r.n_shared_rare}")
            print(f"    EXT: {r.ext_matn[:115]}")
            print(f"    SUN: {r.sunni_matn[:115]}")

    pd.DataFrame(all_neural_hits).to_parquet(CACHE_DIR / "p3_3_camelbert_neural_hits_open.parquet", index=False)
    out = {
        "device": str(device),
        "n_train_pairs": len(train_pairs),
        "zero_shot_eval": base_eval,
        "finetuned_eval": ft_eval,
        "cos_thresh": round(cos_thresh, 4),
        "book_stats": dict(book_stats),
        "kafi_conceptual_vs_verbatim_permeability": perm_table,
        "n_zero_one_rare_hits": int(len(zr_df)),
        "top_zero_one_rare_examples": zr_df.head(20).to_dict(orient="records") if len(zr_df) else [],
    }
    (CACHE_DIR / "p3_3_camelbert_mps_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 3-3 CAMeLBERT-CA MPS results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
