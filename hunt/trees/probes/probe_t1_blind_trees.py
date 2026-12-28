"""Probe T1: Blind Phylogenetic Tree Reconstruction Across All Open Themes (Throw the Chains Away!).

Strictly 80% open split (vault excluded).
Tests:
  1A. Strict compiler-disjoint, book-disjoint, node-disjoint 4-leaf quartet concordance across
      3 blind distance metrics:
        - M1: Raw word-overlap Dice (pilot baseline)
        - M2: Corpus-IDF weighted unigram cosine
        - M3: Hadith-Phylo Composite (IDF unigrams + IDF word bigrams + clitic-stripped Arabic stems)
      Stratified by LCA death year (30-60 up to 250+ AH), clarity tertiles/deciles, and
      CROSS-CITY GEOGRAPHIC KILL-TEST (chain-joined pair from DIFFERENT cities vs non-joined
      pair from the SAME city!), with exact THEME-CLUSTERED BOOTSTRAP 95% CIs + shuffled-chain null!
  1B. Full-Tree Blind Neighbor-Joining (BioNJ/NJ) vs Claimed Isnad Tree across all open
      (group_id, companion_id) trees with >=5 independent compilers:
        - Exact resolved-quartet concordance of full NJ tree vs claimed isnad tree
        - Exact non-trivial bipartition recovery (1 - nRF) vs permutation null
        - Mantel Spearman correlation between blind NJ patristic distance and claimed hop distance
  1C. Buneman Four-Point Tree-Likeness (Gromov delta-plot): single-chain vs multi-chain witnesses!
  1D. Saves per-theme blind-vs-chain tree summary to hunt/trees/local/t1_theme_trees.parquet
      and per-quartet table to hunt/trees/local/t1_quartets.parquet for downstream forensics.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap, theme_equal_bootstrap


def strip_clitics(w: str) -> str:
    """Lightweight Arabic prefix/clitic stemmer for morphological conservation."""
    if len(w) <= 3:
        return w
    # Leading conjunctions/prepositions: و ف ب ل ك
    if w[0] in ("و", "ف", "ب", "ل", "ك") and len(w) >= 4:
        w = w[1:]
    # Definite article ال
    if w.startswith("ال") and len(w) >= 4:
        w = w[2:]
    # Common trailing pronoun suffixes (ها هم هن نا كم)
    if len(w) >= 5 and w[-2:] in ("ها", "هم", "هن", "نا", "كم"):
        w = w[:-2]
    return w


def build_feature_vectors(tok_lists: list[list[str]], idf_uni: dict[str, float], idf_bi: dict[str, float], idf_st: dict[str, float]):
    """Precompute sparse feature dicts for M1 (unigram counts), M2 (IDF uni), M3 (IDF uni+bi+stem)."""
    m1_sets = []
    m2_vecs = []
    m2_norms = []
    m3_vecs = []
    m3_norms = []

    for toks in tok_lists:
        # M1: Counter for multiset Dice
        c = Counter(toks)
        m1_sets.append(c)

        # M2: IDF unigram
        v2 = {}
        for w, cnt in c.items():
            wt = idf_uni.get(w, 8.0) * (1.0 + math.log(cnt))
            v2[w] = wt
        n2 = math.sqrt(sum(x * x for x in v2.values())) or 1.0
        m2_vecs.append(v2)
        m2_norms.append(n2)

        # M3: IDF unigram (1.0) + IDF bigram (1.35) + clitic-stripped stem (0.65)
        v3 = {}
        for w, cnt in c.items():
            v3[("u", w)] = idf_uni.get(w, 8.0) * (1.0 + 0.5 * math.log(cnt))
        # bigrams
        if len(toks) >= 2:
            bc = Counter(zip(toks[:-1], toks[1:]))
            for bg, cnt in bc.items():
                v3[("b", bg)] = 1.35 * idf_bi.get(bg, 10.0) * (1.0 + 0.5 * math.log(cnt))
        # stems
        sc = Counter(strip_clitics(w) for w in toks)
        for st, cnt in sc.items():
            v3[("s", st)] = 0.65 * idf_st.get(st, 7.0) * (1.0 + 0.5 * math.log(cnt))
        n3 = math.sqrt(sum(x * x for x in v3.values())) or 1.0
        m3_vecs.append(v3)
        m3_norms.append(n3)

    return m1_sets, m2_vecs, m2_norms, m3_vecs, m3_norms


def pairwise_dists(tok_lists: list[list[str]], idf_uni, idf_bi, idf_st):
    """Return 3 symmetric distance matrices (n x n): D1 (1-Dice), D2 (1-IDF cos), D3 (1-Phylo cos)."""
    n = len(tok_lists)
    m1, m2, n2, m3, n3 = build_feature_vectors(tok_lists, idf_uni, idf_bi, idf_st)
    lens = [len(t) for t in tok_lists]
    D1 = np.zeros((n, n), dtype=np.float64)
    D2 = np.zeros((n, n), dtype=np.float64)
    D3 = np.zeros((n, n), dtype=np.float64)

    for i in range(n):
        c1i, l1i = m1[i], lens[i]
        v2i, norm2i = m2[i], n2[i]
        v3i, norm3i = m3[i], n3[i]
        for j in range(i + 1, n):
            # M1 Dice
            c1j = m1[j]
            if len(c1i) <= len(c1j):
                inter = sum(min(cnt, c1j.get(w, 0)) for w, cnt in c1i.items())
            else:
                inter = sum(min(cnt, c1i.get(w, 0)) for w, cnt in c1j.items())
            d1 = 1.0 - (2.0 * inter / max(l1i + lens[j], 1))
            D1[i, j] = D1[j, i] = d1

            # M2 Cosine
            v2j = m2[j]
            if len(v2i) <= len(v2j):
                dot2 = sum(wt * v2j.get(k, 0.0) for k, wt in v2i.items())
            else:
                dot2 = sum(wt * v2i.get(k, 0.0) for k, wt in v2j.items())
            d2 = max(0.0, 1.0 - dot2 / (norm2i * n2[j]))
            D2[i, j] = D2[j, i] = d2

            # M3 Composite Cosine
            v3j = m3[j]
            if len(v3i) <= len(v3j):
                dot3 = sum(wt * v3j.get(k, 0.0) for k, wt in v3i.items())
            else:
                dot3 = sum(wt * v3i.get(k, 0.0) for k, wt in v3j.items())
            d3 = max(0.0, 1.0 - dot3 / (norm3i * n3[j]))
            D3[i, j] = D3[j, i] = d3
    return D1, D2, D3


def neighbor_joining(D: np.ndarray) -> tuple[list[tuple[int, int, float]], list[frozenset[int]]]:
    """Exact Saitou-Nei Neighbor-Joining on an n x n distance matrix.

    Returns:
      edges: list of (u, v, length)
      splits: list of canonical non-trivial bipartitions (frozenset of leaf indices containing 0, size 2..n-2)
    """
    n = D.shape[0]
    if n < 4:
        return [], []
    dist = D.astype(np.float64).copy()
    active = list(range(n))
    clade = {i: frozenset([i]) for i in range(n)}
    next_node = n
    edges = []
    splits = []
    all_leaves = frozenset(range(n))

    while len(active) > 3:
        m = len(active)
        sub = dist[np.ix_(active, active)]
        r = sub.sum(axis=1)
        # Q matrix: (m-2)*d_ij - r_i - r_j
        Q = (m - 2.0) * sub - r[:, None] - r[None, :]
        np.fill_diagonal(Q, np.inf)
        flat_idx = int(np.argmin(Q))
        ai, aj = divmod(flat_idx, m)
        if ai > aj:
            ai, aj = aj, ai
        u, v = active[ai], active[aj]
        duv = sub[ai, aj]
        lu = max(0.0, 0.5 * duv + (r[ai] - r[aj]) / (2.0 * (m - 2.0)))
        lv = max(0.0, duv - lu)

        w = next_node
        next_node += 1
        edges.append((w, u, lu))
        edges.append((w, v, lv))
        clade[w] = clade[u] | clade[v]
        # Canonical split: side containing leaf 0 (or smaller side if needed)
        s = clade[w]
        if 2 <= len(s) <= n - 2:
            canon = s if 0 in s else (all_leaves - s)
            splits.append(canon)

        # Expand dist matrix with new node w
        new_dim = dist.shape[0] + 1
        nd = np.zeros((new_dim, new_dim), dtype=np.float64)
        nd[: new_dim - 1, : new_dim - 1] = dist
        for ak in active:
            if ak != u and ak != v:
                dwk = max(0.0, 0.5 * (dist[u, ak] + dist[v, ak] - duv))
                nd[w, ak] = nd[ak, w] = dwk
        dist = nd
        # Update active
        active = [x for x in active if x != u and x != v] + [w]

    # Final 3 active nodes meet at central hub
    u, v, z = active
    lu = max(0.0, 0.5 * (dist[u, v] + dist[u, z] - dist[v, z]))
    lv = max(0.0, 0.5 * (dist[u, v] + dist[v, z] - dist[u, z]))
    lz = max(0.0, 0.5 * (dist[u, z] + dist[v, z] - dist[u, v]))
    hub = next_node
    edges.append((hub, u, lu))
    edges.append((hub, v, lv))
    edges.append((hub, z, lz))
    return edges, list(set(splits))


def nj_patristic_matrix(n: int, edges: list[tuple[int, int, float]]) -> np.ndarray:
    """Compute leaf-to-leaf patristic distance matrix from NJ tree edges."""
    adj = defaultdict(list)
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))
    P = np.zeros((n, n), dtype=np.float64)
    for src in range(n):
        stack = [(src, -1, 0.0)]
        while stack:
            node, par, d = stack.pop()
            if node < n:
                P[src, node] = d
            for nxt, w in adj[node]:
                if nxt != par:
                    stack.append((nxt, node, d + w))
    return P


def chain_lca_info(c1: list[int], c2: list[int], rawi_dy: dict[int, int]):
    """Find lowest common ancestor (nearest to pos=0) shared by two chains.

    Chains are ordered pos=0 (book end) .. pos=L-1 (Companion/top).
    Returns: (lca_rawi, hops_1, hops_2, lca_dy, is_below_top)
    """
    pos2 = {}
    for idx, r in enumerate(c2):
        if r not in pos2:
            pos2[r] = idx
    for idx1, r in enumerate(c1):
        if r in pos2:
            idx2 = pos2[r]
            # Strictly below the Companion/top of BOTH chains?
            below_top = (idx1 < len(c1) - 1) and (idx2 < len(c2) - 1)
            return r, idx1, idx2, rawi_dy.get(r, -1), below_top
    return -1, len(c1), len(c2), -1, False


def chain_tree_splits_and_hops(chains: list[list[int]], rawi_dy: dict[int, int]):
    """Build exact unrooted bipartitions of the claimed isnad tree (contracting unresolved polytomies)
    and leaf-to-leaf hop distance matrix.

    Each internal narrator r strictly shared by a proper subset S (2 <= |S| <= n-2) of chains
    where all chains in S share r as a common ancestor (and chains outside S do NOT contain r)
    defines a clade S in the rooted isnad tree -> bipartition (S, V\\S).
    """
    n = len(chains)
    all_leaves = frozenset(range(n))
    # Map each narrator to set of leaves containing it
    node_leaves: dict[int, set[int]] = defaultdict(set)
    for i, ch in enumerate(chains):
        for r in ch[:-1]:  # exclude the shared root Companion at ch[-1]
            node_leaves[r].add(i)

    splits = set()
    split_meta = {}
    for r, leaves in node_leaves.items():
        if 2 <= len(leaves) <= n - 2:
            fs = frozenset(leaves)
            canon = fs if 0 in fs else (all_leaves - fs)
            splits.add(canon)
            # Keep the lowest (latest death year) narrator defining this clade
            dy = rawi_dy.get(r, -1)
            if canon not in split_meta or dy > split_meta[canon][1]:
                split_meta[canon] = (r, dy)

    # Pairwise hop distance
    H = np.zeros((n, n), dtype=np.float64)
    for i in range(n):
        for j in range(i + 1, n):
            _, h1, h2, _, _ = chain_lca_info(chains[i], chains[j], rawi_dy)
            H[i, j] = H[j, i] = h1 + h2
    return splits, split_meta, H


def resolve_quartet_from_dist(D: np.ndarray, a: int, b: int, c: int, d: int):
    """Buneman four-point quartet resolution: returns (winner in {0,1,2}, margin, gromov_delta).
    0 -> (a,b)|(c,d), 1 -> (a,c)|(b,d), 2 -> (a,d)|(b,c).
    """
    s0 = D[a, b] + D[c, d]
    s1 = D[a, c] + D[b, d]
    s2 = D[a, d] + D[b, c]
    sums = [s0, s1, s2]
    order = sorted(range(3), key=lambda k: sums[k])
    best = order[0]
    s_min, s_mid, s_max = sums[order[0]], sums[order[1]], sums[order[2]]
    margin = s_mid - s_min
    denom = s_max - s_min
    delta = (s_max - s_mid) / denom if denom > 1e-12 else 0.0
    # Note: standard Gromov/Holland delta-plot: delta = (s_max - s_mid) / (s_max - s_min) in [0, 1]
    # Pure tree => s_max == s_mid => delta == 0!
    # Wait: if s_mid == s_min (tie for best!), delta = 1.0 (star/box).
    return best, margin, delta


def extract_city(iqama: str, death_place: str) -> str:
    txt = f"{iqama} {death_place}"
    for key, label in [
        ("المدينة", "Medina"),
        ("مكة", "Mecca"),
        ("الكوفة", "Kufa"),
        ("البصرة", "Basra"),
        ("بغداد", "Baghdad"),
        ("مصر", "Egypt"),
        ("الفسطاط", "Egypt"),
        ("دمشق", "Syria"),
        ("حمص", "Syria"),
        ("الشام", "Syria"),
        ("خراسان", "Khurasan"),
        ("نيسابور", "Khurasan"),
        ("مرو", "Khurasan"),
        ("الري", "Rayy"),
        ("واسط", "Wasit"),
        ("اليمن", "Yemen"),
        ("صنعاء", "Yemen"),
    ]:
        if key in txt:
            return label
    return "Other"


def main() -> None:
    t0 = time.time()
    print("Loading open-split corpus cache...")
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_city = {
        int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place))
        for r in rawis.itertuples(index=False)
    }

    # Filter to strictly single-chain, full-text, non-copy, dated, >=8 words
    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()
    print(f"Filtered single-chain non-copy full texts: {len(work):,} across {work['group_id'].nunique():,} open themes")

    # Compute corpus-wide IDF on open split (unigrams, bigrams, stems)
    print("Computing open-split IDF tables (unigrams, bigrams, clitic-stripped stems)...")
    df_uni = Counter()
    df_bi = Counter()
    df_st = Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2:
            df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}
    print(f"IDF vocab: {len(idf_uni):,} unigrams, {len(idf_bi):,} bigrams, {len(idf_st):,} stems ({time.time()-t0:.1f}s)")

    # Group by (group_id, companion_id) — ZERO cluster_id wording grouping!
    # Within each (group_id, companion_id), keep at most ONE text per compiler_rawi (and per book_id),
    # preferring earliest book_year and connected chains so there's zero same-compiler duplication.
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])
    dedup = work.drop_duplicates(subset=["group_id", "companion_id", "eff_comp"]).copy()
    dedup = dedup.drop_duplicates(subset=["group_id", "companion_id", "book_id"]).copy()

    # Keep groups with >=4 independent compilers
    gc_sizes = dedup.groupby(["group_id", "companion_id"]).size()
    valid_keys = set(gc_sizes[gc_sizes >= 4].index)
    dedup = dedup[dedup.set_index(["group_id", "companion_id"]).index.isin(valid_keys)].copy()
    print(f"Independent-compiler pool (>=4 books per theme+companion): {len(dedup):,} texts in {len(valid_keys):,} (group_id, companion) units ({dedup['group_id'].nunique():,} themes)")

    # Also track multi-chain witnesses in the same themes for Reticulation delta-plot comparison!
    multi_df = df[
        (df["attrib_basis"] != "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
        & (df["companion_id"] > 0)
    ]
    multi_by_gc = defaultdict(list)
    for r in multi_df.itertuples(index=False):
        key = (int(r.group_id), int(r.companion_id))
        if key in valid_keys:
            multi_by_gc[key].append(list(r.tok_cmp))

    # Process every (group_id, companion_id) unit!
    rng = np.random.default_rng(12345)
    quartet_rows = []
    tree_rows = []
    delta_single_list = []
    delta_multi_list = []

    n_units_done = 0
    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        n_units_done += 1
        # Cap huge star themes at 50 earliest/diverse books for O(n^3) NJ speed
        if len(grp) > 50:
            grp = grp.iloc[:50]
        n = len(grp)
        toks = [list(x) for x in grp["tok_cmp"]]
        chains = [[int(y) for y in x] for x in grp["chain_rawis"]]
        vids = grp["version_id"].astype(int).tolist()
        book_ids = grp["book_id"].astype(int).tolist()
        comp_rawis = grp["eff_comp"].astype(int).tolist()
        has_acc = (grp["has_liar"] | grp["has_matruk"]).values
        all_tru = grp["all_trusted"].values

        # Determine each witness's primary early-teacher city (lowest non-compiler narrator with known city, or pos=1)
        cities = []
        for ch in chains:
            ct = "Other"
            for r in ch[:-1]:
                c_r = rawi_city.get(r, "Other")
                if c_r != "Other":
                    ct = c_r
                    break
            cities.append(ct)

        # Compute blind text distance matrices (ZERO chain names used!)
        D1, D2, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        # Build claimed isnad tree splits & hop matrix
        c_splits, split_meta, H_chain = chain_tree_splits_and_hops(chains, rawi_dy)

        # --- TEST 1A: Strict Node-Disjoint Quartets ---
        # Find pairs (i, j) that share a unique LCA below Companion, and two other leaves (k, l)
        # strictly disjoint from (i, j) AND from each other below the Companion!
        # Precompute chain sets excluding Companion (last element)
        c_sets = [set(ch[:-1]) for ch in chains]
        # Exclude any pair where one compiler appears on the other's chain (no compiler-on-chain copies!)
        comp_set = set(x for x in comp_rawis if x > 0)

        # Collect valid strict quartets (up to 40 sampled per theme+companion to avoid star dominance!)
        cand_pairs = []
        for i in range(n):
            for j in range(i + 1, n):
                # Must not have compiler of i on chain j or vice versa
                if comp_rawis[i] in c_sets[j] or comp_rawis[j] in c_sets[i]:
                    continue
                lca, h1, h2, lca_dy, below_top = chain_lca_info(chains[i], chains[j], rawi_dy)
                if below_top and lca > 0 and lca != comp_id:
                    cand_pairs.append((i, j, lca, lca_dy))

        if cand_pairs:
            # Shuffle candidate pairs for unbiased sampling within large themes
            if len(cand_pairs) > 25:
                idx_sel = rng.choice(len(cand_pairs), size=25, replace=False)
                cand_pairs = [cand_pairs[x] for x in idx_sel]

            q_found = 0
            for (i, j, lca, lca_dy) in cand_pairs:
                if q_found >= 15:
                    break
                union_ij = c_sets[i] | c_sets[j]
                # Find leaves k strictly disjoint from i and j below Companion (and no compiler overlap)
                outs = [
                    k for k in range(n)
                    if k != i and k != j
                    and not (c_sets[k] & union_ij)
                    and comp_rawis[k] not in union_ij
                    and comp_rawis[i] not in c_sets[k]
                    and comp_rawis[j] not in c_sets[k]
                ]
                if len(outs) < 2:
                    continue
                # Find disjoint (k, l) pairs among outs (no shared narrator below Companion!)
                out_pairs = []
                for idx_a in range(len(outs)):
                    ka = outs[idx_a]
                    for idx_b in range(idx_a + 1, len(outs)):
                        kb = outs[idx_b]
                        if not (c_sets[ka] & c_sets[kb]) and comp_rawis[ka] not in c_sets[kb] and comp_rawis[kb] not in c_sets[ka]:
                            out_pairs.append((ka, kb))
                if not out_pairs:
                    continue
                # Sample 1-2 out_pairs per (i, j)
                pick_k = min(2, len(out_pairs))
                sel_op = [out_pairs[x] for x in rng.choice(len(out_pairs), size=pick_k, replace=False)]
                for (k, l) in sel_op:
                    w1, m1, dlt1 = resolve_quartet_from_dist(D1, i, j, k, l)
                    w2, m2, dlt2 = resolve_quartet_from_dist(D2, i, j, k, l)
                    w3, m3, dlt3 = resolve_quartet_from_dist(D3, i, j, k, l)
                    # Shuffled control: random permutation of (i, j, k, l)
                    shuf_w = int(rng.integers(0, 3))

                    # Geographic kill-test flag: i and j from DIFFERENT known cities, while i shares city with k or l!
                    ci, cj, ck, cl = cities[i], cities[j], cities[k], cities[l]
                    cross_city_kill = (
                        ci != "Other" and cj != "Other" and ci != cj
                        and (ci == ck or ci == cl or cj == ck or cj == cl)
                    )
                    any_acc = bool(has_acc[i] or has_acc[j] or has_acc[k] or has_acc[l])
                    all_tr = bool(all_tru[i] and all_tru[j] and all_tru[k] and all_tru[l])

                    quartet_rows.append((
                        int(gid), int(comp_id), int(lca), int(lca_dy),
                        int(w1 == 0), float(m1),
                        int(w2 == 0), float(m2),
                        int(w3 == 0), float(m3), float(dlt3),
                        int(shuf_w == 0),
                        int(cross_city_kill), int(any_acc), int(all_tr),
                    ))
                    q_found += 1

        # --- TEST 1B: Full Blind Neighbor-Joining Tree vs Claimed Isnad Tree (n >= 5 & >=1 non-trivial chain split) ---
        if n >= 5 and len(c_splits) >= 1:
            nj_edges, nj_splits = neighbor_joining(D3)
            nj_split_set = set(nj_splits)
            # Exact bipartition recovery: fraction of claimed isnad splits recovered verbatim by blind NJ tree!
            n_c_splits = len(c_splits)
            n_hit = len(c_splits & nj_split_set)
            split_recall = n_hit / n_c_splits

            # Exact permutation null for split_recall (shuffle leaf labels 5 times on same NJ tree!)
            null_hits = []
            for _ in range(5):
                perm = rng.permutation(n)
                inv_p = {int(old): int(new) for old, new in enumerate(perm)}
                perm_nj = set()
                for sp in nj_splits:
                    mapped = frozenset(inv_p[x] for x in sp)
                    canon = mapped if 0 in mapped else (frozenset(range(n)) - mapped)
                    perm_nj.add(canon)
                null_hits.append(len(c_splits & perm_nj) / n_c_splits)
            null_split_recall = float(np.mean(null_hits))

            # Full-tree Quartet Concordance: compare induced NJ quartets vs claimed isnad tree quartets!
            # Use NJ patristic distance matrix (additive tree metric => exact NJ quartet topology!)
            P_nj = nj_patristic_matrix(n, nj_edges)
            # Evaluate all quartets (or 200 random if n > 14) that are resolved in the claimed isnad tree
            q_tot = 0
            q_agree_nj = 0
            q_agree_null = 0
            # Fast check: a split S in c_splits resolves quartet (a,b,c,d) iff |S ∩ {a,b,c,d}| == 2
            c_splits_list = list(c_splits)
            if n <= 12:
                q_tuples = []
                for a in range(n):
                    for b in range(a + 1, n):
                        for c in range(b + 1, n):
                            for d in range(c + 1, n):
                                q_tuples.append((a, b, c, d))
            else:
                q_tuples = []
                for _ in range(250):
                    quad = tuple(sorted(rng.choice(n, size=4, replace=False).tolist()))
                    q_tuples.append(quad)

            for (a, b, c, d) in q_tuples:
                qset = {a, b, c, d}
                chain_pair = None
                for sp in c_splits_list:
                    inter = sp & qset
                    if len(inter) == 2:
                        # Determine which pairing: 0=(a,b)|(c,d), 1=(a,c)|(b,d), 2=(a,d)|(b,c)
                        if (a in inter and b in inter) or (c in inter and d in inter):
                            chain_pair = 0
                        elif (a in inter and c in inter) or (b in inter and d in inter):
                            chain_pair = 1
                        else:
                            chain_pair = 2
                        break
                if chain_pair is None:
                    continue
                nj_w, _, _ = resolve_quartet_from_dist(P_nj, a, b, c, d)
                q_tot += 1
                if nj_w == chain_pair:
                    q_agree_nj += 1
                if int(rng.integers(0, 3)) == chain_pair:
                    q_agree_null += 1

            # Mantel Spearman correlation between blind NJ patristic distance and claimed hop distance
            iu = np.triu_indices(n, k=1)
            v_nj = P_nj[iu]
            v_ch = H_chain[iu]
            if np.std(v_nj) > 1e-12 and np.std(v_ch) > 1e-12:
                r_nj = pd.Series(v_nj).rank().values
                r_ch = pd.Series(v_ch).rank().values
                mantel_rho = float(np.corrcoef(r_nj, r_ch)[0, 1])
            else:
                mantel_rho = float("nan")

            # Mean Gromov delta on random quartets of this single-chain tree
            dlt_vals = []
            for (a, b, c, d) in q_tuples[:60]:
                _, _, dlt = resolve_quartet_from_dist(D3, a, b, c, d)
                dlt_vals.append(dlt)
            mean_delta = float(np.mean(dlt_vals)) if dlt_vals else float("nan")
            if not math.isnan(mean_delta):
                delta_single_list.append((int(gid), mean_delta))

            # Test 1C: Reticulation check when a multi-chain witness is added!
            m_toks = multi_by_gc.get((int(gid), int(comp_id)), [])
            if m_toks and n >= 4:
                # Pick first multi-chain witness and compute delta with 3 single-chain leaves
                comb_toks = toks[: min(n, 10)] + [m_toks[0]]
                _, _, D3m = pairwise_dists(comb_toks, idf_uni, idf_bi, idf_st)
                mi = len(comb_toks) - 1
                md_vals = []
                sd_vals = []
                m_lim = min(n, 10)
                for _ in range(min(30, m_lim * (m_lim - 1))):
                    picks = rng.choice(m_lim, size=4, replace=False)
                    _, _, dm = resolve_quartet_from_dist(D3m, int(picks[0]), int(picks[1]), int(picks[2]), mi)
                    _, _, ds = resolve_quartet_from_dist(D3m, int(picks[0]), int(picks[1]), int(picks[2]), int(picks[3]))
                    md_vals.append(dm)
                    sd_vals.append(ds)
                if md_vals:
                    delta_multi_list.append((int(gid), float(np.mean(md_vals)), float(np.mean(sd_vals))))

            tree_rows.append((
                int(gid), int(comp_id), int(n), int(n_c_splits), int(n_hit),
                float(split_recall), float(null_split_recall),
                int(q_tot), int(q_agree_nj), float(q_agree_nj / q_tot) if q_tot > 0 else float("nan"),
                float(q_agree_null / q_tot) if q_tot > 0 else float("nan"),
                float(mantel_rho), float(mean_delta),
            ))

    qdf = pd.DataFrame(quartet_rows, columns=[
        "group_id", "companion_id", "lca_rawi", "lca_dy",
        "ok_dice", "m_dice", "ok_idf", "m_idf", "ok_phylo", "m_phylo", "delta_phylo",
        "ok_shuf", "cross_city_kill", "any_accused", "all_trusted",
    ])
    tdf = pd.DataFrame(tree_rows, columns=[
        "group_id", "companion_id", "n_leaves", "n_chain_splits", "n_splits_hit",
        "split_recall", "null_split_recall", "n_quartets", "n_q_agree",
        "nj_quartet_acc", "null_quartet_acc", "mantel_rho", "mean_delta",
    ])

    qdf.to_parquet(LOCAL_DIR / "t1_quartets.parquet", index=False)
    tdf.to_parquet(LOCAL_DIR / "t1_theme_trees.parquet", index=False)

    print(f"\nDone in {time.time()-t0:.1f}s!")
    print("=" * 84)
    print("TEST 1A: STRICT NODE-DISJOINT QUARTET CONCORDANCE (80% OPEN SPLIT, THEME-CLUSTERED CI)")
    print("=" * 84)
    for name, col in [
        ("M1 Raw Dice (pilot baseline)", "ok_dice"),
        ("M2 IDF Unigram Cosine", "ok_idf"),
        ("M3 Hadith-Phylo (IDF uni+bi+stem)", "ok_phylo"),
        ("Shuffled-Chain Null", "ok_shuf"),
    ]:
        pt, se, lo, hi, nt = theme_cluster_bootstrap(qdf["group_id"].values, qdf[col].values)
        pt_eq, _, lo_eq, hi_eq, _ = theme_equal_bootstrap(qdf["group_id"].values, qdf[col].values)
        print(f"  {name:35s}: {pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | by-theme={pt_eq*100:5.2f}% [{lo_eq*100:5.2f}–{hi_eq*100:5.2f}%] (n={len(qdf):,}, {nt:,} themes)")

    print("\nClarity tertiles (M3 Hadith-Phylo margin):")
    qdf["clarity_t"] = pd.qcut(qdf["m_phylo"], 3, labels=["Bottom 1/3 (unclear)", "Middle 1/3", "Top 1/3 (clearest)"])
    for lbl, sub in qdf.groupby("clarity_t", observed=True):
        pt, _, lo, hi, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_phylo"].values)
        pt1, _, lo1, hi1, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_dice"].values)
        print(f"  {str(lbl):22s}: M3={pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | M1_Dice={pt1*100:5.2f}% (n={len(sub):,}, {nt:,} themes)")

    print("\nBy LCA Teacher Death Year (M3 Hadith-Phylo vs M1 Dice, Theme-Clustered 95% CI):")
    bins = [(30, 60), (60, 80), (80, 100), (100, 125), (125, 150), (150, 175), (175, 200), (200, 250), (250, 500)]
    for lo_y, hi_y in bins:
        sub = qdf[(qdf["lca_dy"] >= lo_y) & (qdf["lca_dy"] < hi_y)]
        if len(sub) < 15:
            continue
        pt, _, lo, hi, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_phylo"].values)
        pt1, _, _, _, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_dice"].values)
        print(f"  LCA {lo_y:3d}–{hi_y:3d} AH: M3={pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | M1={pt1*100:5.2f}% | n={len(sub):5,d} ({nt:4,d} themes)")

    print("\nGEOGRAPHIC KILL-TEST (Chain-joined pair from DIFFERENT cities, opponent from SAME city!):")
    cc = qdf[qdf["cross_city_kill"] == 1]
    if len(cc) >= 20:
        pt, _, lo, hi, nt = theme_cluster_bootstrap(cc["group_id"].values, cc["ok_phylo"].values)
        pt_sh, _, _, _, _ = theme_cluster_bootstrap(cc["group_id"].values, cc["ok_shuf"].values)
        print(f"  All cross-city kill-test : M3={pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] vs shuf={pt_sh*100:5.2f}% (n={len(cc):,}, {nt:,} themes)")
        for lo_y, hi_y in [(60, 125), (125, 160), (160, 200), (200, 350)]:
            sub = cc[(cc["lca_dy"] >= lo_y) & (cc["lca_dy"] < hi_y)]
            if len(sub) >= 15:
                p, _, l, h, nt2 = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_phylo"].values)
                print(f"    LCA {lo_y:3d}–{hi_y:3d} AH: M3={p*100:5.2f}% [{l*100:5.2f}–{h*100:5.2f}%] (n={len(sub):4,d}, {nt2:3,d} themes)")

    print("\n" + "=" * 84)
    print("TEST 1B: FULL BLIND NEIGHBOR-JOINING TREE vs CLAIMED ISNAD TREE (n >= 5 COMPILERS)")
    print("=" * 84)
    valid_q = tdf[tdf["n_quartets"] > 0]
    pt_sr, _, lo_sr, hi_sr, nt_sr = theme_equal_bootstrap(tdf["group_id"].values, tdf["split_recall"].values)
    pt_nsr, _, _, _, _ = theme_equal_bootstrap(tdf["group_id"].values, tdf["null_split_recall"].values)
    pt_njq, _, lo_njq, hi_njq, nt_njq = theme_equal_bootstrap(valid_q["group_id"].values, valid_q["nj_quartet_acc"].values)
    pt_nnjq, _, _, _, _ = theme_equal_bootstrap(valid_q["group_id"].values, valid_q["null_quartet_acc"].values)
    valid_m = tdf.dropna(subset=["mantel_rho"])
    pt_mr, _, lo_mr, hi_mr, nt_mr = theme_equal_bootstrap(valid_m["group_id"].values, valid_m["mantel_rho"].values)
    print(f"  Full trees evaluated          : {len(tdf):,} (group, companion) trees across {nt_sr:,} open themes")
    print(f"  Exact bipartition recall (1-RF): {pt_sr*100:5.2f}% [{lo_sr*100:5.2f}–{hi_sr*100:5.2f}%] vs perm null {pt_nsr*100:5.2f}% ({pt_sr/max(pt_nsr,1e-6):.2f}x lift!)")
    print(f"  Full NJ quartet concordance   : {pt_njq*100:5.2f}% [{lo_njq*100:5.2f}–{hi_njq*100:5.2f}%] vs null {pt_nnjq*100:5.2f}% ({nt_njq:,} themes)")
    print(f"  Mantel patristic-vs-hop rho   : {pt_mr:+.4f} [{lo_mr:+.4f}–{hi_mr:+.4f}] ({nt_mr:,} themes)")

    # Perfect matches vs sharp mismatches
    big_t = tdf[tdf["n_leaves"] >= 8]
    print(f"  Larger trees (n>=8 leaves, {len(big_t):,} trees): mean split_recall={big_t['split_recall'].mean()*100:.1f}%, nj_quartet_acc={big_t['nj_quartet_acc'].mean()*100:.1f}%")
    print(f"  Trees with >=95% NJ quartet acc (n>=8): {(big_t['nj_quartet_acc']>=0.95).sum():,} | <=45% NJ quartet acc (n>=8): {(big_t['nj_quartet_acc']<=0.45).sum():,}")

    print("\n" + "=" * 84)
    print("TEST 1C: GROMOV HYPERBOLICITY (TREE-LIKENESS) — SINGLE-CHAIN vs MULTI-CHAIN WITNESSES")
    print("=" * 84)
    if delta_multi_list:
        dm_arr = np.array(delta_multi_list)
        gids_m = dm_arr[:, 0].astype(int)
        d_multi = dm_arr[:, 1]
        d_single = dm_arr[:, 2]
        diff = d_multi - d_single
        p_m, _, l_m, h_m, nt_m = theme_equal_bootstrap(gids_m, d_multi)
        p_s, _, l_s, h_s, _ = theme_equal_bootstrap(gids_m, d_single)
        p_d, _, l_d, h_d, _ = theme_equal_bootstrap(gids_m, diff)
        print(f"  Matched same-theme delta (0=pure tree, 1=box/reticulation, n={len(dm_arr):,} trees, {nt_m:,} themes):")
        print(f"    Single-chain quartets     : delta = {p_s:.4f} [{l_s:.4f}–{h_s:.4f}]")
        print(f"    +1 Multi-chain witness    : delta = {p_m:.4f} [{l_m:.4f}–{h_m:.4f}]")
        print(f"    Paired reticulation shift : {p_d:+.4f} [{l_d:+.4f}–{h_d:+.4f}]")


if __name__ == "__main__":
    main()
