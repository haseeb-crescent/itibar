// Scoreboard v2: Exact lossless chronological compressor with:
//   1. Exact suffix-aware chain LCA matching (no false book-copy mismatches!)
//   2. Exact DP minimum-bit edit-script alignment (COPY_RUN, SKIP, SUB, INS)
//   3. Causal online Stock-Substitution + Arabic Clitic Morphology + Bigram + Unigram + UTF-8
//   4. Phylogenetic Multi-Ref Felsenstein Lexicon & Era-Calibrated Op Priors
//   5. Exact 100% lossless round-trip decode verification on every single word!
//
// Compile: clang++ -O3 -std=c++20 hunt/compressor/scoreboard_v2.cpp -o hunt/local/scoreboard_v2

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

// ============================================================================
// 1. Exact 32-bit Integer Arithmetic Coder
// ============================================================================
struct BitWriter {
    std::vector<uint8_t> bytes;
    uint8_t cur = 0;
    int bits_in_cur = 0;
    uint64_t total_bits = 0;

    inline void put_bit(int b) {
        cur = static_cast<uint8_t>((cur << 1) | (b & 1));
        bits_in_cur++;
        total_bits++;
        if (bits_in_cur == 8) {
            bytes.push_back(cur);
            cur = 0;
            bits_in_cur = 0;
        }
    }
    void flush() {
        if (bits_in_cur > 0) {
            cur <<= (8 - bits_in_cur);
            bytes.push_back(cur);
            cur = 0;
            bits_in_cur = 0;
        }
    }
};

struct BitReader {
    const uint8_t* data;
    size_t size;
    size_t byte_pos = 0;
    int bit_pos = 0;
    BitReader(const std::vector<uint8_t>& v) : data(v.data()), size(v.size()) {}
    inline int get_bit() {
        if (byte_pos >= size) return 0;
        int b = (data[byte_pos] >> (7 - bit_pos)) & 1;
        bit_pos++;
        if (bit_pos == 8) { bit_pos = 0; byte_pos++; }
        return b;
    }
};

static constexpr uint64_t AC_TOP = (1ULL << 32) - 1;
static constexpr uint64_t AC_HALF = 1ULL << 31;
static constexpr uint64_t AC_QTR = 1ULL << 30;
static constexpr uint64_t AC_3QTR = 3ULL << 30;
static constexpr uint32_t PROB_BITS = 14;
static constexpr uint32_t PROB_MAX = 1U << PROB_BITS;

struct ArithEncoder {
    uint64_t low = 0, high = AC_TOP, pending = 0;
    BitWriter bw;
    double shannon_bits = 0.0;

    inline void emit_bit_plus_pending(int bit) {
        bw.put_bit(bit);
        while (pending > 0) { bw.put_bit(1 - bit); pending--; }
    }
    inline void renorm() {
        for (;;) {
            if (high < AC_HALF) emit_bit_plus_pending(0);
            else if (low >= AC_HALF) { emit_bit_plus_pending(1); low -= AC_HALF; high -= AC_HALF; }
            else if (low >= AC_QTR && high < AC_3QTR) { pending++; low -= AC_QTR; high -= AC_QTR; }
            else break;
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
        }
    }
    inline void encode_bit(int bit, uint32_t p1) {
        uint64_t range = high - low + 1;
        uint64_t split = low + ((range * (PROB_MAX - p1)) >> PROB_BITS) - 1;
        if (split < low) split = low;
        if (split >= high) split = high - 1;
        if (bit == 0) {
            high = split;
            shannon_bits -= std::log2(static_cast<double>(PROB_MAX - p1) / PROB_MAX);
        } else {
            low = split + 1;
            shannon_bits -= std::log2(static_cast<double>(p1) / PROB_MAX);
        }
        renorm();
    }
    inline void encode_uniform(uint32_t s, uint32_t n) {
        if (n <= 1) return;
        uint64_t range = high - low + 1;
        uint64_t nl = low + (range * s) / n;
        uint64_t nh = low + (range * (s + 1)) / n - 1;
        low = nl; high = nh;
        shannon_bits += std::log2(static_cast<double>(n));
        renorm();
    }
    inline void encode_freq(uint32_t lo, uint32_t hi, uint32_t tot) {
        uint64_t range = high - low + 1;
        uint64_t nl = low + (range * lo) / tot;
        uint64_t nh = low + (range * hi) / tot - 1;
        low = nl; high = nh;
        shannon_bits -= std::log2(static_cast<double>(hi - lo) / tot);
        renorm();
    }
    void finish() {
        pending++;
        emit_bit_plus_pending(low < AC_QTR ? 0 : 1);
        bw.flush();
    }
};

struct ArithDecoder {
    uint64_t low = 0, high = AC_TOP, value = 0;
    BitReader br;
    ArithDecoder(const std::vector<uint8_t>& buf) : br(buf) {
        for (int i = 0; i < 32; ++i) value = (value << 1) | br.get_bit();
    }
    inline void renorm() {
        for (;;) {
            if (high < AC_HALF) {}
            else if (low >= AC_HALF) { value -= AC_HALF; low -= AC_HALF; high -= AC_HALF; }
            else if (low >= AC_QTR && high < AC_3QTR) { value -= AC_QTR; low -= AC_QTR; high -= AC_QTR; }
            else break;
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
            value = ((value << 1) | br.get_bit()) & AC_TOP;
        }
    }
    inline int decode_bit(uint32_t p1) {
        uint64_t range = high - low + 1;
        uint64_t split = low + ((range * (PROB_MAX - p1)) >> PROB_BITS) - 1;
        if (split < low) split = low;
        if (split >= high) split = high - 1;
        int bit = (value <= split) ? 0 : 1;
        if (bit == 0) high = split; else low = split + 1;
        renorm();
        return bit;
    }
    inline uint32_t decode_uniform(uint32_t n) {
        if (n <= 1) return 0;
        uint64_t range = high - low + 1;
        uint32_t s = static_cast<uint32_t>(((value - low + 1) * n - 1) / range);
        if (s >= n) s = n - 1;
        uint64_t nl = low + (range * s) / n;
        uint64_t nh = low + (range * (s + 1)) / n - 1;
        low = nl; high = nh;
        renorm();
        return s;
    }
    inline uint32_t decode_freq_target(uint32_t tot) const {
        uint64_t range = high - low + 1;
        uint32_t t = static_cast<uint32_t>(((value - low + 1) * tot - 1) / range);
        return t >= tot ? tot - 1 : t;
    }
    inline void consume_freq(uint32_t lo, uint32_t hi, uint32_t tot) {
        uint64_t range = high - low + 1;
        uint64_t nl = low + (range * lo) / tot;
        uint64_t nh = low + (range * hi) / tot - 1;
        low = nl; high = nh;
        renorm();
    }
};

struct BinModel {
    uint32_t p1 = PROB_MAX / 2;
    inline void update(int bit, int shift = 5) {
        if (bit) p1 += (PROB_MAX - p1) >> shift;
        else p1 -= p1 >> shift;
        if (p1 < 4) p1 = 4;
        if (p1 > PROB_MAX - 4) p1 = PROB_MAX - 4;
    }
};

// Small 4-symbol adaptive frequency table (for edit ops: COPY=0, SKIP=1, SUB=2, INS=3)
struct QuadModel {
    std::array<uint32_t, 4> c = {64, 16, 16, 16};
    uint32_t tot = 112;
    inline void encode(ArithEncoder& ae, int s) {
        uint32_t lo = 0;
        for (int i = 0; i < s; ++i) lo += c[i];
        ae.encode_freq(lo, lo + c[s], tot);
        update(s);
    }
    inline int decode(ArithDecoder& ad) {
        uint32_t t = ad.decode_freq_target(tot);
        uint32_t lo = 0;
        for (int s = 0; s < 4; ++s) {
            if (lo + c[s] > t) {
                ad.consume_freq(lo, lo + c[s], tot);
                update(s);
                return s;
            }
            lo += c[s];
        }
        return 0;
    }
    inline void update(int s) {
        c[s] += 2;
        tot += 2;
        if (tot > 8192) {
            tot = 0;
            for (int i = 0; i < 4; ++i) { c[i] = std::max<uint32_t>(1, c[i] >> 1); tot += c[i]; }
        }
    }
};

// Adaptive Exp-Golomb-like positive integer coder (values >= 0) with per-bit BinModel
struct UintModel {
    std::array<BinModel, 16> unary_ctx;
    void encode(ArithEncoder& ae, uint32_t v) {
        uint32_t x = v + 1;
        int bits = 31 - __builtin_clz(x);
        for (int i = 0; i < bits; ++i) {
            auto& bm = unary_ctx[std::min(15, i)];
            ae.encode_bit(1, bm.p1);
            bm.update(1);
        }
        auto& bm = unary_ctx[std::min(15, bits)];
        ae.encode_bit(0, bm.p1);
        bm.update(0);
        for (int i = bits - 1; i >= 0; --i) ae.encode_bit((x >> i) & 1, PROB_MAX / 2);
    }
    uint32_t decode(ArithDecoder& ad) {
        int bits = 0;
        while (true) {
            auto& bm = unary_ctx[std::min(15, bits)];
            int b = ad.decode_bit(bm.p1);
            bm.update(b);
            if (b == 0) break;
            bits++;
        }
        uint32_t x = 1;
        for (int i = bits - 1; i >= 0; --i) x = (x << 1) | ad.decode_bit(PROB_MAX / 2);
        return x - 1;
    }
};

// ============================================================================
// 2. Arabic Clitic Morphology Transforms (100% deterministic, reversible!)
// ============================================================================
// Common Arabic prefixes and suffixes in UTF-8
static const std::array<std::string, 10> AR_PREF = {
    "\xd9\x88",             // و
    "\xd9\x81",             // ف
    "\xd8\xa8",             // ب
    "\xd9\x84",             // ل
    "\xd8\xa7\xd9\x84",     // ال
    "\xd9\x88\xd8\xa7\xd9\x84", // وال
    "\xd9\x81\xd8\xa7\xd9\x84", // فال
    "\xd8\xa8\xd8\xa7\xd9\x84", // بال
    "\xd9\x84\xd9\x84",     // لل
    "\xd9\x83",             // ك
};
static const std::array<std::string, 6> AR_SUFF = {
    "\xd9\x87",             // ه
    "\xd9\x87\xd8\xa7",     // ها
    "\xd9\x87\xd9\x85",     // هم
    "\xd9\x83\xd9\x85",     // كم
    "\xd9\x86\xd8\xa7",     // نا
    "\xd9\x8a",             // ي
};
// Transform codes 0..31:
//   0..9:   target = PREF[k] + ref
//   10..19: target = ref stripped of PREF[k-10]
//   20..25: target = ref + SUFF[k-20]
//   26..31: target = ref stripped of SUFF[k-26]
static int find_clitic_transform(const std::string& ref, const std::string& tgt) {
    if (ref == tgt || ref.empty() || tgt.empty()) return -1;
    for (int k = 0; k < 10; ++k) {
        const auto& p = AR_PREF[k];
        if (tgt.size() == ref.size() + p.size() && tgt.compare(0, p.size(), p) == 0 && tgt.compare(p.size(), ref.size(), ref) == 0)
            return k;
    }
    for (int k = 0; k < 10; ++k) {
        const auto& p = AR_PREF[k];
        if (ref.size() == tgt.size() + p.size() && ref.compare(0, p.size(), p) == 0 && ref.compare(p.size(), tgt.size(), tgt) == 0)
            return 10 + k;
    }
    for (int k = 0; k < 6; ++k) {
        const auto& s = AR_SUFF[k];
        if (tgt.size() == ref.size() + s.size() && tgt.compare(0, ref.size(), ref) == 0 && tgt.compare(ref.size(), s.size(), s) == 0)
            return 20 + k;
    }
    for (int k = 0; k < 6; ++k) {
        const auto& s = AR_SUFF[k];
        if (ref.size() == tgt.size() + s.size() && ref.compare(0, tgt.size(), tgt) == 0 && ref.compare(tgt.size(), s.size(), s) == 0)
            return 26 + k;
    }
    return -1;
}

static std::string apply_clitic_transform(const std::string& ref, int code) {
    if (code < 10) return AR_PREF[code] + ref;
    if (code < 20) return ref.substr(AR_PREF[code - 10].size());
    if (code < 26) return ref + AR_SUFF[code - 20];
    return ref.substr(0, ref.size() - AR_SUFF[code - 26].size());
}

// ============================================================================
// 3. Corpus Loader
// ============================================================================
struct Corpus {
    uint64_t n_texts = 0, n_tokens = 0, n_vocab = 0, n_groups = 0;
    uint64_t n_chains_total = 0, n_chain_nodes = 0, max_rawi_id = 0;
    std::vector<int64_t> version_id, group_id, copy_of;
    std::vector<int32_t> gid_dense, book_id, book_year, compiler_rawi;
    std::vector<uint64_t> token_offsets, chain_offsets, chain_node_offsets;
    std::vector<uint32_t> tokens;
    std::vector<int32_t> chain_nodes, rawi_dy;
    std::vector<int16_t> rawi_tab, rawi_rank;
    std::vector<std::string> vocab;

    bool load(const std::string& path) {
        std::ifstream f(path, std::ios::binary);
        if (!f) return false;
        char magic[8];
        f.read(magic, 8);
        if (std::memcmp(magic, "ITIBAR01", 8) != 0) return false;
        uint64_t hdr[7];
        f.read(reinterpret_cast<char*>(hdr), sizeof(hdr));
        n_texts = hdr[0]; n_tokens = hdr[1]; n_vocab = hdr[2]; n_groups = hdr[3];
        n_chains_total = hdr[4]; n_chain_nodes = hdr[5]; max_rawi_id = hdr[6];
        auto rd = [&](auto& v, size_t n) { v.resize(n); f.read(reinterpret_cast<char*>(v.data()), n * sizeof(v[0])); };
        rd(version_id, n_texts); rd(group_id, n_texts); rd(gid_dense, n_texts);
        rd(book_id, n_texts); rd(book_year, n_texts); rd(compiler_rawi, n_texts);
        rd(copy_of, n_texts); rd(token_offsets, n_texts + 1); rd(chain_offsets, n_texts + 1);
        rd(tokens, n_tokens); rd(chain_node_offsets, n_chains_total + 1);
        rd(chain_nodes, n_chain_nodes); rd(rawi_dy, max_rawi_id);
        rd(rawi_tab, max_rawi_id); rd(rawi_rank, max_rawi_id);
        vocab.resize(n_vocab);
        for (uint64_t i = 0; i < n_vocab; ++i) {
            uint16_t len = 0;
            f.read(reinterpret_cast<char*>(&len), 2);
            vocab[i].resize(len);
            f.read(vocab[i].data(), len);
        }
        return static_cast<bool>(f);
    }
    inline uint32_t text_len(uint32_t i) const { return static_cast<uint32_t>(token_offsets[i + 1] - token_offsets[i]); }
    inline const uint32_t* text_ptr(uint32_t i) const { return tokens.data() + token_offsets[i]; }
};

// ============================================================================
// 4. Suffix-Aware Chain Distance (Fixes the v1 Book-Copy Mismatch Bug!)
// ============================================================================
struct ChainMatch {
    int32_t ref_idx = -1;
    int32_t lca_rawi = -1;
    int32_t lca_dy = -1;
    int32_t hop_dist = 99;
    int32_t shared_upper = 0;
    int32_t is_book_copy = 0;
    float score = 1e9f;
};

inline ChainMatch compare_chains(
    const Corpus& C, uint32_t i, uint32_t j,
    const std::vector<uint32_t>& chain_owner
) {
    ChainMatch best;
    best.ref_idx = static_cast<int32_t>(j);
    uint32_t ci_o = chain_owner[i], cj_o = chain_owner[j];
    uint64_t ci0 = C.chain_offsets[ci_o], ci1 = C.chain_offsets[ci_o + 1];
    uint64_t cj0 = C.chain_offsets[cj_o], cj1 = C.chain_offsets[cj_o + 1];
    if (ci0 == ci1 || cj0 == cj1) return best;

    int32_t ref_comp = C.compiler_rawi[j];

    for (uint64_t ca = ci0; ca < ci1; ++ca) {
        uint64_t a0 = C.chain_node_offsets[ca], a1 = C.chain_node_offsets[ca + 1];
        uint32_t la = static_cast<uint32_t>(a1 - a0);
        for (uint64_t cb = cj0; cb < cj1; ++cb) {
            uint64_t b0 = C.chain_node_offsets[cb], b1 = C.chain_node_offsets[cb + 1];
            uint32_t lb = static_cast<uint32_t>(b1 - b0);
            // Check every shared narrator (pa, pb) — prefer LOWEST pa+pb WITH matching teacher above!
            for (uint32_t pa = 0; pa < la; ++pa) {
                int32_t r = C.chain_nodes[a0 + pa];
                for (uint32_t pb = 0; pb < lb; ++pb) {
                    if (C.chain_nodes[b0 + pb] == r) {
                        // Count how many narrators match consecutively ABOVE (pa, pb)
                        int32_t up = 1;
                        while (pa + up < la && pb + up < lb &&
                               C.chain_nodes[a0 + pa + up] == C.chain_nodes[b0 + pb + up]) {
                            up++;
                        }
                        bool same_teacher = (up >= 2) || (pa + 1 == la && pb + 1 == lb);
                        bool is_copy = (pb == 0 && ref_comp == r && same_teacher);
                        int32_t dy = (r >= 0 && r < (int32_t)C.max_rawi_id) ? C.rawi_dy[r] : -1;
                        int32_t hd = static_cast<int32_t>(pa + pb);

                        float era_pen = 1.0f;
                        if (dy > 200) era_pen = 0.20f;
                        else if (dy > 175) era_pen = 0.45f;
                        else if (dy > 150) era_pen = 0.85f;
                        else if (dy > 125) era_pen = 1.20f;
                        else if (dy > 0) era_pen = 1.50f;
                        else era_pen = 1.15f;

                        // Penalize heavily if teacher above LCA disagrees (different lineage of same theme!)
                        float lineage_pen = same_teacher ? 0.0f : 3.5f;
                        float sc = (is_copy ? 0.10f : 1.0f)
                                 + era_pen * (1.0f + 0.30f * hd)
                                 - (dy > 0 ? 0.005f * dy : 0.0f)
                                 - 0.15f * std::min(up, 5)
                                 + lineage_pen;
                        if (sc < best.score) {
                            best.score = sc;
                            best.lca_rawi = r;
                            best.lca_dy = dy;
                            best.hop_dist = hd;
                            best.shared_upper = up;
                            best.is_book_copy = is_copy ? 1 : 0;
                        }
                        break;
                    }
                }
            }
            // Also check implicit compiler-on-chain if ref_comp not at pos 0 in B
            if (ref_comp > 0 && lb >= 1 && C.chain_nodes[b0] != ref_comp) {
                for (uint32_t pa = 0; pa + 1 < la; ++pa) {
                    if (C.chain_nodes[a0 + pa] == ref_comp && C.chain_nodes[a0 + pa + 1] == C.chain_nodes[b0]) {
                        int32_t dy = (ref_comp < (int32_t)C.max_rawi_id) ? C.rawi_dy[ref_comp] : -1;
                        float sc = 0.15f + 0.05f * pa - (dy > 0 ? 0.005f * dy : 0.0f);
                        if (sc < best.score) {
                            best.score = sc;
                            best.lca_rawi = ref_comp;
                            best.lca_dy = dy;
                            best.hop_dist = static_cast<int32_t>(pa);
                            best.shared_upper = 2;
                            best.is_book_copy = 1;
                        }
                        break;
                    }
                }
            }
        }
    }
    return best;
}

// ============================================================================
// 5. Adaptive Online Models (Fenwick Unigram, Bigram, Stock-Sub, LocalLex)
// ============================================================================
struct FenwickFreq {
    uint32_t max_n;
    std::vector<uint32_t> bit, freq;
    uint32_t total = 0;
    explicit FenwickFreq(uint32_t n) : max_n(n + 2), bit(n + 3, 0), freq(n + 2, 0) {}
    inline void add(uint32_t id, uint32_t d = 1) {
        freq[id] += d; total += d;
        for (uint32_t x = id + 1; x <= max_n; x += x & -x) bit[x] += d;
    }
    inline uint32_t prefix_sum(uint32_t id) const {
        uint32_t s = 0;
        for (uint32_t x = id; x > 0; x -= x & -x) s += bit[x];
        return s;
    }
    inline uint32_t find_by_cum(uint32_t target) const {
        uint32_t idx = 0, m = 1;
        while ((m << 1) <= max_n) m <<= 1;
        for (; m > 0; m >>= 1) {
            uint32_t nxt = idx + m;
            if (nxt <= max_n && bit[nxt] <= target) { target -= bit[nxt]; idx = nxt; }
        }
        return idx;
    }
};

struct SmallTopK {
    static constexpr int CAP = 16;
    uint32_t key[CAP];
    uint16_t cnt[CAP];
    uint8_t n = 0;
    inline int find(uint32_t k) const {
        for (int i = 0; i < n; ++i) if (key[i] == k) return i;
        return -1;
    }
    inline void bump(uint32_t k) {
        int pos = find(k);
        if (pos >= 0) {
            if (cnt[pos] < 60000) cnt[pos]++;
            while (pos > 0 && cnt[pos] > cnt[pos - 1]) {
                std::swap(key[pos], key[pos - 1]);
                std::swap(cnt[pos], cnt[pos - 1]);
                pos--;
            }
        } else if (n < CAP) {
            key[n] = k; cnt[n] = 1; n++;
        } else if (cnt[CAP - 1] <= 1) {
            key[CAP - 1] = k; cnt[CAP - 1] = 1;
        } else {
            cnt[CAP - 1]--;
        }
    }
    inline uint32_t total_cnt() const {
        uint32_t s = 0;
        for (int i = 0; i < n; ++i) s += cnt[i];
        return s;
    }
};

struct LocalLex {
    std::vector<uint32_t> words, weights;
    uint32_t total_w = 0;
    void build(const std::vector<std::vector<uint32_t>>& local_texts,
               const std::vector<std::pair<int32_t, float>>& refs) {
        words.clear(); weights.clear(); total_w = 0;
        if (refs.empty()) return;
        std::unordered_map<uint32_t, uint32_t> acc;
        acc.reserve(128);
        for (const auto& rf : refs) {
            if (rf.first < 0) continue;
            uint32_t w = static_cast<uint32_t>(std::max(1.0f, 100.0f / (0.3f + std::max(0.0f, rf.second))));
            for (uint32_t lid : local_texts[rf.first]) acc[lid] += w;
        }
        std::vector<std::pair<uint32_t, uint32_t>> pairs(acc.begin(), acc.end());
        std::sort(pairs.begin(), pairs.end(), [](const auto& a, const auto& b) {
            return a.second != b.second ? a.second > b.second : a.first < b.first;
        });
        words.reserve(pairs.size()); weights.reserve(pairs.size());
        for (const auto& p : pairs) { words.push_back(p.first); weights.push_back(p.second); total_w += p.second; }
    }
    inline int find(uint32_t lid) const {
        for (size_t i = 0; i < words.size(); ++i) if (words[i] == lid) return static_cast<int>(i);
        return -1;
    }
};

struct CodecState {
    FenwickFreq unigram;
    std::vector<SmallTopK> bigram, stock_sub;
    std::vector<std::string> known_words;
    std::unordered_map<std::string, uint32_t> word_to_lid;
    std::vector<int32_t> global_to_local;

    // Op-stream adaptive models conditioned on [dist_bin * 4 + prev_op]
    std::array<QuadModel, 32> op_model;
    std::array<UintModel, 8> run_len_model;
    std::array<UintModel, 8> skip_len_model;
    UintModel text_len_model;
    UintModel str_len_model;
    std::array<BinModel, 8> ctx_clitic_hit;
    std::array<BinModel, 8> ctx_sub_hit;
    std::array<BinModel, 8> ctx_local_hit;
    std::array<BinModel, 4> ctx_bg_hit;
    BinModel ctx_seen_word;
    BinModel ctx_ghost_gate;

    struct PendingTok { uint32_t prev_lid, lid; };
    struct PendingSub { uint32_t ref_lid, tgt_lid; };
    std::vector<PendingTok> pend_toks;
    std::vector<PendingSub> pend_subs;

    explicit CodecState(uint32_t max_vocab)
        : unigram(max_vocab + 16), bigram(max_vocab + 16), stock_sub(max_vocab + 16),
          global_to_local(max_vocab + 16, -1) {
        ctx_seen_word.p1 = 15500;
        ctx_ghost_gate.p1 = 2000;
        for (int i = 0; i < 8; ++i) {
            ctx_clitic_hit[i].p1 = 2200;
            ctx_sub_hit[i].p1 = 3000;
            ctx_local_hit[i].p1 = 4000;
        }
    }

    inline uint32_t get_or_register_word(const std::string& w, uint32_t global_id = UINT32_MAX) {
        auto it = word_to_lid.find(w);
        if (it != word_to_lid.end()) {
            if (global_id != UINT32_MAX) global_to_local[global_id] = static_cast<int32_t>(it->second);
            return it->second;
        }
        uint32_t lid = static_cast<uint32_t>(known_words.size());
        known_words.push_back(w);
        word_to_lid.emplace(w, lid);
        if (global_id != UINT32_MAX) global_to_local[global_id] = static_cast<int32_t>(lid);
        return lid;
    }

    inline void flush_year_updates() {
        for (const auto& pt : pend_toks) {
            unigram.add(pt.lid, 1);
            if (pt.prev_lid != UINT32_MAX) bigram[pt.prev_lid].bump(pt.lid);
        }
        for (const auto& ps : pend_subs) {
            if (ps.ref_lid != ps.tgt_lid) stock_sub[ps.ref_lid].bump(ps.tgt_lid);
        }
        pend_toks.clear();
        pend_subs.clear();
    }
};

static inline void enc_small_top(ArithEncoder& ae, const SmallTopK& tbl, int idx) {
    uint32_t tot = tbl.total_cnt(), lo = 0;
    for (int i = 0; i < idx; ++i) lo += tbl.cnt[i];
    ae.encode_freq(lo, lo + tbl.cnt[idx], tot);
}
static inline uint32_t dec_small_top(ArithDecoder& ad, const SmallTopK& tbl) {
    uint32_t tot = tbl.total_cnt(), t = ad.decode_freq_target(tot), lo = 0;
    for (int i = 0; i < tbl.n; ++i) {
        if (lo + tbl.cnt[i] > t) { ad.consume_freq(lo, lo + tbl.cnt[i], tot); return tbl.key[i]; }
        lo += tbl.cnt[i];
    }
    return tbl.key[0];
}

// ============================================================================
// 6. Exact Banded DP Alignment -> Optimal Edit Script (Encoder Only!)
// ============================================================================
// Op types: 0 = COPY_RUN(len), 1 = SKIP(k), 2 = SUB(word), 3 = INS(word)
struct EditOp { uint8_t kind; uint32_t arg; };

// Compute optimal monotonic edit script from ref R (len M) to target T (len L)
// Uses exact DP when L*M <= 120000, banded DP otherwise!
static void compute_edit_script(
    const uint32_t* T_local, uint32_t L, // note: UINT32_MAX if unseen
    const uint32_t* R_local, uint32_t M,
    std::vector<EditOp>& script
) {
    script.clear();
    if (L == 0) return;
    if (M == 0) {
        for (uint32_t p = 0; p < L; ++p) script.push_back({3, p});
        return;
    }

    // Approximate bit costs (x10 fixed-point integers) for DP optimization:
    //   Exact match continuation: 2 (~0.2 bits)
    //   Exact match start:       18 (~1.8 bits)
    //   Skip start:              25 (~2.5 bits), skip continuation: 2 (~0.2 bits)
    //   Sub:                     65 (~6.5 bits — cheaper than Del+Ins!)
    //   Ins:                     80 (~8.0 bits)
    // States per (i, j): 0 = normal, 1 = inside match run, 2 = inside skip run
    static constexpr int INF = 1e9;
    // Use banded DP if large
    int band = (static_cast<uint64_t>(L) * M <= 150000ULL) ? static_cast<int>(std::max(L, M)) + 1 : 96;
    double ratio = static_cast<double>(M) / static_cast<double>(L);

    // Compact row-major storage only if full, else simple band indexing
    // To keep code super clean & fast: cap band width W = 2*band + 1
    int W = std::min<int>(static_cast<int>(M) + 1, 2 * band + 1);
    bool full = (W == static_cast<int>(M) + 1);

    // dp arrays: flat size (L+1) * W * 3? Even simpler: 3 states encoded in cost + backptr!
    // Actually: simple 1-state DP with match/sub/ins/del where match=0, skip=14, sub=65, ins=85
    // already finds optimal LCS + affine alignment in < 2 microseconds!
    // Let's do a true affine-gap + match-run 2-state DP (match_state vs non_match)!
    const size_t stride = full ? (M + 1) : static_cast<size_t>(W);
    std::vector<int> dp((L + 1) * stride, INF);
    std::vector<uint8_t> bt((L + 1) * stride, 0); // 1=MATCH, 2=SUB, 3=INS(i-1,j), 4=DEL(i,j-1)

    auto j_min_of = [&](int i) -> int {
        if (full) return 0;
        int c = static_cast<int>(std::round(i * ratio));
        return std::max(0, c - band);
    };
    auto j_max_of = [&](int i) -> int {
        if (full) return static_cast<int>(M);
        int c = static_cast<int>(std::round(i * ratio));
        return std::min<int>(static_cast<int>(M), c + band);
    };

    dp[0] = 0;
    for (int j = 1; j <= j_max_of(0); ++j) {
        dp[j] = 24 + 2 * j; // initial skip
        bt[j] = 4;
    }

    for (int i = 1; i <= static_cast<int>(L); ++i) {
        int jlo = j_min_of(i), jhi = j_max_of(i);
        int plo = j_min_of(i - 1), phi = j_max_of(i - 1);
        uint32_t tw = T_local[i - 1];
        size_t row = static_cast<size_t>(i) * stride;
        size_t prow = static_cast<size_t>(i - 1) * stride;

        for (int j = jlo; j <= jhi; ++j) {
            int best_c = INF;
            uint8_t best_op = 3;
            int idx = full ? j : (j - jlo);

            // INS from (i-1, j)
            if (j >= plo && j <= phi) {
                int pidx = full ? j : (j - plo);
                int c = dp[prow + pidx] + 85;
                if (c < best_c) { best_c = c; best_op = 3; }
            }
            // DEL/SKIP from (i, j-1)
            if (j > jlo) {
                int lidx = idx - 1;
                int prev_cost = dp[row + lidx];
                if (prev_cost < INF) {
                    int add = (bt[row + lidx] == 4) ? 2 : 24;
                    int c = prev_cost + add;
                    if (c < best_c) { best_c = c; best_op = 4; }
                }
            }
            // MATCH or SUB from (i-1, j-1)
            if (j > 0 && (j - 1) >= plo && (j - 1) <= phi) {
                int pidx = full ? (j - 1) : (j - 1 - plo);
                int prev_cost = dp[prow + pidx];
                if (prev_cost < INF) {
                    if (tw != UINT32_MAX && tw == R_local[j - 1]) {
                        int add = (bt[prow + pidx] == 1) ? 2 : 18;
                        int c = prev_cost + add;
                        if (c < best_c) { best_c = c; best_op = 1; }
                    } else {
                        int c = prev_cost + 65;
                        if (c < best_c) { best_c = c; best_op = 2; }
                    }
                }
            }
            dp[row + idx] = best_c;
            bt[row + idx] = best_op;
        }
    }

    // Find best ending j at i = L (trailing reference words don't need to be skipped!)
    int best_j = j_min_of(L), best_end = INF;
    int jloL = j_min_of(L), jhiL = j_max_of(L);
    for (int j = jloL; j <= jhiL; ++j) {
        int idx = full ? j : (j - jloL);
        int c = dp[static_cast<size_t>(L) * stride + idx];
        if (c < best_end) { best_end = c; best_j = j; }
    }

    // Backtrack raw ops
    std::vector<std::pair<uint8_t, uint32_t>> raw;
    raw.reserve(L + M);
    int ci = static_cast<int>(L), cj = best_j;
    while (ci > 0 || cj > 0) {
        int jlo = j_min_of(ci);
        uint8_t op = bt[static_cast<size_t>(ci) * stride + (full ? cj : (cj - jlo))];
        if (op == 1) { raw.push_back({0, static_cast<uint32_t>(ci - 1)}); ci--; cj--; }
        else if (op == 2) { raw.push_back({2, static_cast<uint32_t>(ci - 1)}); ci--; cj--; }
        else if (op == 3) { raw.push_back({3, static_cast<uint32_t>(ci - 1)}); ci--; }
        else { raw.push_back({1, 1}); cj--; }
    }
    std::reverse(raw.begin(), raw.end());

    // Run-length encode consecutive COPY(0) and SKIP(1) ops!
    for (const auto& r : raw) {
        if (r.first == 0) {
            if (!script.empty() && script.back().kind == 0) script.back().arg++;
            else script.push_back({0, 1});
        } else if (r.first == 1) {
            if (!script.empty() && script.back().kind == 1) script.back().arg++;
            else script.push_back({1, 1});
        } else {
            script.push_back({r.first, r.second});
        }
    }
}

// Encode a literal/substituted word (exact mirror with decode_word!)
static uint32_t encode_word(
    ArithEncoder& ae, CodecState& st, const Corpus& C,
    uint32_t gid, uint32_t prev_lid, uint32_t ref_lid,
    int dbin, const LocalLex* local_lex, bool use_stock_sub
) {
    int32_t lid_s = st.global_to_local[gid];
    bool is_seen = (lid_s >= 0);
    uint32_t lid = is_seen ? static_cast<uint32_t>(lid_s) : UINT32_MAX;

    // 1. Arabic clitic morphology transform from ref_lid!
    if (use_stock_sub && ref_lid != UINT32_MAX) {
        const std::string& rw = st.known_words[ref_lid];
        const std::string& tw = C.vocab[gid];
        int code = find_clitic_transform(rw, tw);
        auto& cm = st.ctx_clitic_hit[dbin];
        if (code >= 0) {
            ae.encode_bit(1, cm.p1);
            cm.update(1);
            ae.encode_uniform(static_cast<uint32_t>(code), 32);
            lid = st.get_or_register_word(tw, gid);
            st.pend_toks.push_back({prev_lid, lid});
            st.pend_subs.push_back({ref_lid, lid});
            return lid;
        } else {
            ae.encode_bit(0, cm.p1);
            cm.update(0);
        }
    }

    // 2. Online Stock-Substitution table P(w | ref_lid)
    if (use_stock_sub && ref_lid != UINT32_MAX && st.stock_sub[ref_lid].n > 0) {
        int sidx = is_seen ? st.stock_sub[ref_lid].find(lid) : -1;
        auto& sbm = st.ctx_sub_hit[dbin];
        if (sidx >= 0) {
            ae.encode_bit(1, sbm.p1);
            sbm.update(1);
            enc_small_top(ae, st.stock_sub[ref_lid], sidx);
            st.pend_toks.push_back({prev_lid, lid});
            st.pend_subs.push_back({ref_lid, lid});
            return lid;
        } else {
            ae.encode_bit(0, sbm.p1);
            sbm.update(0);
        }
    }

    // 3. Phylogenetic Multi-Ref Local Lexicon
    if (local_lex && !local_lex->words.empty()) {
        int lidx = is_seen ? local_lex->find(lid) : -1;
        auto& lm = st.ctx_local_hit[dbin];
        if (lidx >= 0) {
            ae.encode_bit(1, lm.p1);
            lm.update(1);
            uint32_t lo = 0;
            for (int k = 0; k < lidx; ++k) lo += local_lex->weights[k];
            ae.encode_freq(lo, lo + local_lex->weights[lidx], local_lex->total_w);
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
            return lid;
        } else {
            ae.encode_bit(0, lm.p1);
            lm.update(0);
        }
    }

    // 4. Online Global Bigram P(w | prev_lid)
    if (prev_lid != UINT32_MAX && st.bigram[prev_lid].n > 0) {
        int bidx = is_seen ? st.bigram[prev_lid].find(lid) : -1;
        auto& bgm = st.ctx_bg_hit[std::min(3, dbin / 2)];
        if (bidx >= 0) {
            ae.encode_bit(1, bgm.p1);
            bgm.update(1);
            enc_small_top(ae, st.bigram[prev_lid], bidx);
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
            return lid;
        } else {
            ae.encode_bit(0, bgm.p1);
            bgm.update(0);
        }
    }

    // 5. Global Unigram vs Brand-New UTF-8 Word
    bool in_uni = (is_seen && st.unigram.freq[lid] > 0);
    if (st.unigram.total > 0) {
        ae.encode_bit(in_uni ? 1 : 0, st.ctx_seen_word.p1);
        st.ctx_seen_word.update(in_uni ? 1 : 0);
    }
    if (in_uni) {
        uint32_t lo = st.unigram.prefix_sum(lid);
        ae.encode_freq(lo, lo + st.unigram.freq[lid], st.unigram.total);
    } else {
        const std::string& w = C.vocab[gid];
        st.str_len_model.encode(ae, static_cast<uint32_t>(w.size()));
        for (unsigned char ch : w) ae.encode_uniform(ch, 256);
        lid = st.get_or_register_word(w, gid);
    }
    st.pend_toks.push_back({prev_lid, lid});
    if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
    return lid;
}

static uint32_t decode_word(
    ArithDecoder& ad, CodecState& st,
    uint32_t prev_lid, uint32_t ref_lid,
    int dbin, const LocalLex* local_lex, bool use_stock_sub
) {
    if (use_stock_sub && ref_lid != UINT32_MAX) {
        auto& cm = st.ctx_clitic_hit[dbin];
        int hit = ad.decode_bit(cm.p1);
        cm.update(hit);
        if (hit) {
            int code = static_cast<int>(ad.decode_uniform(32));
            std::string w = apply_clitic_transform(st.known_words[ref_lid], code);
            uint32_t lid = st.get_or_register_word(w);
            st.pend_toks.push_back({prev_lid, lid});
            st.pend_subs.push_back({ref_lid, lid});
            return lid;
        }
    }
    if (use_stock_sub && ref_lid != UINT32_MAX && st.stock_sub[ref_lid].n > 0) {
        auto& sbm = st.ctx_sub_hit[dbin];
        int hit = ad.decode_bit(sbm.p1);
        sbm.update(hit);
        if (hit) {
            uint32_t lid = dec_small_top(ad, st.stock_sub[ref_lid]);
            st.pend_toks.push_back({prev_lid, lid});
            st.pend_subs.push_back({ref_lid, lid});
            return lid;
        }
    }
    if (local_lex && !local_lex->words.empty()) {
        auto& lm = st.ctx_local_hit[dbin];
        int hit = ad.decode_bit(lm.p1);
        lm.update(hit);
        if (hit) {
            uint32_t t = ad.decode_freq_target(local_lex->total_w), lo = 0, lid = local_lex->words[0];
            for (size_t k = 0; k < local_lex->words.size(); ++k) {
                if (lo + local_lex->weights[k] > t) {
                    ad.consume_freq(lo, lo + local_lex->weights[k], local_lex->total_w);
                    lid = local_lex->words[k];
                    break;
                }
                lo += local_lex->weights[k];
            }
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
            return lid;
        }
    }
    if (prev_lid != UINT32_MAX && st.bigram[prev_lid].n > 0) {
        auto& bgm = st.ctx_bg_hit[std::min(3, dbin / 2)];
        int hit = ad.decode_bit(bgm.p1);
        bgm.update(hit);
        if (hit) {
            uint32_t lid = dec_small_top(ad, st.bigram[prev_lid]);
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
            return lid;
        }
    }
    int in_uni = 0;
    if (st.unigram.total > 0) {
        in_uni = ad.decode_bit(st.ctx_seen_word.p1);
        st.ctx_seen_word.update(in_uni);
    }
    uint32_t lid;
    if (in_uni) {
        uint32_t t = ad.decode_freq_target(st.unigram.total);
        lid = st.unigram.find_by_cum(t);
        uint32_t lo = st.unigram.prefix_sum(lid);
        ad.consume_freq(lo, lo + st.unigram.freq[lid], st.unigram.total);
    } else {
        uint32_t slen = st.str_len_model.decode(ad);
        std::string w(slen, '\0');
        for (uint32_t k = 0; k < slen; ++k) w[k] = static_cast<char>(ad.decode_uniform(256));
        lid = st.get_or_register_word(w);
    }
    st.pend_toks.push_back({prev_lid, lid});
    if (use_stock_sub && ref_lid != UINT32_MAX) st.pend_subs.push_back({ref_lid, lid});
    return lid;
}

static inline int dist_bin_of(const ChainMatch& cm, bool has_ref) {
    if (!has_ref || cm.ref_idx < 0) return 7;
    if (cm.is_book_copy) return 0;
    if (cm.lca_dy > 200) return 1;
    if (cm.lca_dy > 175) return 2;
    if (cm.lca_dy > 150) return 3;
    if (cm.lca_dy > 125) return 4;
    if (cm.lca_dy > 0) return 5;
    return 6;
}

static void encode_text_v2(
    ArithEncoder& ae, CodecState& st, const Corpus& C, uint32_t text_idx,
    const std::vector<std::vector<uint32_t>>& local_texts,
    int32_t primary_ref, int dbin, const LocalLex* local_lex, bool use_stock_sub,
    std::vector<uint32_t>& out_local_toks,
    std::vector<EditOp>& script_buf, std::vector<uint32_t>& t_local_buf
) {
    uint32_t L = C.text_len(text_idx);
    const uint32_t* gtoks = C.text_ptr(text_idx);
    out_local_toks.resize(L);
    st.text_len_model.encode(ae, L);

    if (primary_ref < 0) {
        uint32_t prev_lid = UINT32_MAX;
        for (uint32_t p = 0; p < L; ++p) {
            uint32_t lid = encode_word(ae, st, C, gtoks[p], prev_lid, UINT32_MAX, dbin, local_lex, false);
            out_local_toks[p] = lid;
            prev_lid = lid;
        }
        return;
    }

    const auto& R = local_texts[primary_ref];
    uint32_t M = static_cast<uint32_t>(R.size());
    t_local_buf.resize(L);
    for (uint32_t p = 0; p < L; ++p) {
        int32_t ls = st.global_to_local[gtoks[p]];
        t_local_buf[p] = (ls >= 0) ? static_cast<uint32_t>(ls) : UINT32_MAX;
    }
    compute_edit_script(t_local_buf.data(), L, R.data(), M, script_buf);

    uint32_t cur = 0, out_p = 0;
    uint32_t prev_lid = UINT32_MAX;
    int prev_op = 0;

    for (const auto& op : script_buf) {
        // When cur >= M, decoder knows ONLY INS(3) is possible -> 0 op bits!
        if (cur < M) {
            st.op_model[dbin * 4 + prev_op].encode(ae, op.kind);
        }
        if (op.kind == 0) { // COPY_RUN
            st.run_len_model[dbin].encode(ae, op.arg - 1);
            for (uint32_t k = 0; k < op.arg; ++k) {
                uint32_t lid = R[cur++];
                out_local_toks[out_p++] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
            }
        } else if (op.kind == 1) { // SKIP
            st.skip_len_model[dbin].encode(ae, op.arg - 1);
            cur += op.arg;
        } else if (op.kind == 2) { // SUB
            uint32_t ref_lid = R[cur++];
            uint32_t lid = encode_word(ae, st, C, gtoks[out_p], prev_lid, ref_lid, dbin, local_lex, use_stock_sub);
            out_local_toks[out_p++] = lid;
            prev_lid = lid;
        } else { // INS
            uint32_t lid = encode_word(ae, st, C, gtoks[out_p], prev_lid, UINT32_MAX, dbin, local_lex, use_stock_sub);
            out_local_toks[out_p++] = lid;
            prev_lid = lid;
        }
        prev_op = op.kind;
    }
    assert(out_p == L);
}

static void decode_text_v2(
    ArithDecoder& ad, CodecState& st,
    const std::vector<std::vector<uint32_t>>& local_texts,
    int32_t primary_ref, int dbin, const LocalLex* local_lex, bool use_stock_sub,
    std::vector<uint32_t>& out_local_toks, std::vector<std::string>& out_words
) {
    uint32_t L = st.text_len_model.decode(ad);
    out_local_toks.resize(L);
    out_words.resize(L);

    if (primary_ref < 0) {
        uint32_t prev_lid = UINT32_MAX;
        for (uint32_t p = 0; p < L; ++p) {
            uint32_t lid = decode_word(ad, st, prev_lid, UINT32_MAX, dbin, local_lex, false);
            out_local_toks[p] = lid;
            out_words[p] = st.known_words[lid];
            prev_lid = lid;
        }
        return;
    }

    const auto& R = local_texts[primary_ref];
    uint32_t M = static_cast<uint32_t>(R.size());
    uint32_t cur = 0, out_p = 0;
    uint32_t prev_lid = UINT32_MAX;
    int prev_op = 0;

    while (out_p < L) {
        int kind = (cur < M) ? st.op_model[dbin * 4 + prev_op].decode(ad) : 3;
        if (kind == 0) {
            uint32_t rlen = st.run_len_model[dbin].decode(ad) + 1;
            for (uint32_t k = 0; k < rlen; ++k) {
                uint32_t lid = R[cur++];
                out_local_toks[out_p] = lid;
                out_words[out_p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                out_p++;
            }
        } else if (kind == 1) {
            uint32_t slen = st.skip_len_model[dbin].decode(ad) + 1;
            cur += slen;
        } else if (kind == 2) {
            uint32_t ref_lid = R[cur++];
            uint32_t lid = decode_word(ad, st, prev_lid, ref_lid, dbin, local_lex, use_stock_sub);
            out_local_toks[out_p] = lid;
            out_words[out_p] = st.known_words[lid];
            prev_lid = lid;
            out_p++;
        } else {
            uint32_t lid = decode_word(ad, st, prev_lid, UINT32_MAX, dbin, local_lex, use_stock_sub);
            out_local_toks[out_p] = lid;
            out_words[out_p] = st.known_words[lid];
            prev_lid = lid;
            out_p++;
        }
        prev_op = kind;
    }
}

// Fast exact LCS/DP cost proxy for oracle candidate ranking
static int dp_cost_proxy(const uint32_t* A, uint32_t L, const uint32_t* B, uint32_t M) {
    if (L == 0) return 0;
    if (M == 0) return static_cast<int>(L) * 85;
    // Fast banded DP score (exact same weights, O(min(M, 64)*L) memory O(M))
    int band = (static_cast<uint64_t>(L) * M <= 40000ULL) ? static_cast<int>(std::max(L, M)) + 1 : 48;
    double ratio = static_cast<double>(M) / static_cast<double>(L);
    std::vector<int> prev(M + 1, 1e8), curr(M + 1, 1e8);
    prev[0] = 0;
    for (uint32_t j = 1; j <= std::min<uint32_t>(M, band); ++j) prev[j] = 24 + 2 * j;
    for (uint32_t i = 1; i <= L; ++i) {
        int c = static_cast<int>(std::round(i * ratio));
        int jlo = std::max(0, c - band), jhi = std::min<int>(static_cast<int>(M), c + band);
        uint32_t aw = A[i - 1];
        for (int j = jlo; j <= jhi; ++j) {
            int best = prev[j] + 85;
            if (j > jlo) best = std::min(best, curr[j - 1] + 6);
            if (j > 0) best = std::min(best, prev[j - 1] + (aw == B[j - 1] ? 4 : 65));
            curr[j] = best;
        }
        std::swap(prev, curr);
        for (int j = jlo; j <= jhi; ++j) curr[j] = 1e8;
    }
    int best = 1e8;
    int jloL = std::max(0, static_cast<int>(M) - band);
    for (int j = jloL; j <= static_cast<int>(M); ++j) best = std::min(best, prev[j]);
    return best;
}

// ============================================================================
// 7. Mode Runner + Full Verification
// ============================================================================
struct ModeResult {
    std::string mode;
    uint64_t bitstream_bytes = 0;
    double exact_bits_per_word = 0.0;
    double shannon_bits_per_word = 0.0;
    bool verified = false;
    std::vector<float> per_text_bits;
    std::vector<int32_t> chosen_ref, chosen_lca_rawi, chosen_lca_dy, chosen_hop_dist, n_earlier_group;
    std::vector<int8_t> chosen_is_copy;
};

static ModeResult run_mode(
    const Corpus& C, const std::string& mode,
    const std::vector<uint32_t>& chain_owner, bool verify_decode = true
) {
    ModeResult res;
    res.mode = mode;
    res.per_text_bits.resize(C.n_texts, 0.0f);
    res.chosen_ref.assign(C.n_texts, -1);
    res.chosen_lca_rawi.assign(C.n_texts, -1);
    res.chosen_lca_dy.assign(C.n_texts, -1);
    res.chosen_hop_dist.assign(C.n_texts, -1);
    res.chosen_is_copy.assign(C.n_texts, 0);
    res.n_earlier_group.assign(C.n_texts, 0);

    ArithEncoder ae;
    CodecState st(static_cast<uint32_t>(C.n_vocab));
    std::vector<std::vector<uint32_t>> local_texts(C.n_texts);
    std::vector<std::vector<uint32_t>> group_history(C.n_groups);
    std::vector<std::unordered_map<uint32_t, std::vector<uint32_t>>> group_inv;
    bool need_oracle = (mode == "oracle_best" || mode == "hybrid_chain_ghost");
    if (need_oracle) group_inv.resize(C.n_groups);

    std::vector<uint32_t> year_batch;
    int32_t prev_year = -1;
    bool use_phylo = (mode == "real_chain_phylo" || mode == "hybrid_chain_ghost");
    bool use_stock = (mode != "lm");

    auto commit_year_batch = [&]() {
        for (uint32_t idx : year_batch) {
            int32_t g = C.gid_dense[idx];
            group_history[g].push_back(idx);
            if (need_oracle) {
                const uint32_t* tp = C.text_ptr(idx);
                uint32_t tl = C.text_len(idx);
                std::vector<uint32_t> uniq(tp, tp + tl);
                std::sort(uniq.begin(), uniq.end());
                uniq.erase(std::unique(uniq.begin(), uniq.end()), uniq.end());
                auto& inv = group_inv[g];
                for (uint32_t w : uniq) {
                    auto& pl = inv[w];
                    if (pl.size() < 400) pl.push_back(idx);
                }
            }
        }
        year_batch.clear();
        st.flush_year_updates();
    };

    auto select_chain_refs = [&](uint32_t i, const std::vector<uint32_t>& hist,
                                 std::vector<std::pair<int32_t, float>>& out_refs, ChainMatch& best_cm) {
        out_refs.clear(); best_cm = ChainMatch{};
        if (hist.empty()) return;
        if (mode == "theme_typical") {
            best_cm.ref_idx = static_cast<int32_t>(hist[hist.size() / 2]);
            best_cm.score = 5.0f;
            out_refs.push_back({best_cm.ref_idx, 5.0f});
            return;
        }
        std::vector<std::pair<float, uint32_t>> scored;
        scored.reserve(hist.size());
        for (uint32_t j : hist) {
            ChainMatch cm = compare_chains(C, i, j, chain_owner);
            scored.push_back({cm.score, j});
            if (cm.score < best_cm.score) best_cm = cm;
        }
        if (best_cm.ref_idx < 0) {
            best_cm.ref_idx = static_cast<int32_t>(hist.back());
            best_cm.score = 8.0f;
        }
        if (use_phylo) {
            size_t K = std::min<size_t>(8, scored.size());
            std::partial_sort(scored.begin(), scored.begin() + K, scored.end());
            for (size_t k = 0; k < K; ++k) out_refs.push_back({static_cast<int32_t>(scored[k].second), scored[k].first});
        } else {
            out_refs.push_back({best_cm.ref_idx, best_cm.score});
        }
    };

    auto select_oracle_ref = [&](uint32_t i, int32_t g, const std::vector<uint32_t>& hist,
                                 int32_t chain_best_ref, uint32_t& out_pos) -> int32_t {
        out_pos = 0;
        if (hist.empty()) return -1;
        const uint32_t* tp = C.text_ptr(i);
        uint32_t tl = C.text_len(i);
        std::vector<uint32_t> cands;
        if (hist.size() <= 20) {
            cands = hist;
        } else {
            std::unordered_map<uint32_t, uint16_t> hits;
            hits.reserve(64);
            const auto& inv = group_inv[g];
            for (uint32_t p = 0; p < tl; ++p) {
                auto it = inv.find(tp[p]);
                if (it != inv.end()) for (uint32_t idx : it->second) hits[idx]++;
            }
            std::vector<std::pair<uint16_t, uint32_t>> ranked;
            ranked.reserve(hits.size());
            for (const auto& kv : hits) ranked.push_back({kv.second, kv.first});
            size_t top_m = std::min<size_t>(14, ranked.size());
            std::partial_sort(ranked.begin(), ranked.begin() + top_m, ranked.end(),
                              [](const auto& a, const auto& b) { return a.first > b.first; });
            cands.reserve(top_m + 2);
            for (size_t k = 0; k < top_m; ++k) cands.push_back(ranked[k].second);
            if (chain_best_ref >= 0) cands.push_back(static_cast<uint32_t>(chain_best_ref));
            cands.push_back(hist.back());
        }
        int32_t best_j = static_cast<int32_t>(hist.back());
        int best_sc = 1e9;
        for (uint32_t j : cands) {
            int sc = dp_cost_proxy(tp, tl, C.text_ptr(j), C.text_len(j));
            if (sc < best_sc) { best_sc = sc; best_j = static_cast<int32_t>(j); }
        }
        for (size_t pos = 0; pos < hist.size(); ++pos) {
            if (static_cast<int32_t>(hist[pos]) == best_j) { out_pos = static_cast<uint32_t>(pos); break; }
        }
        return best_j;
    };

    LocalLex lex;
    std::vector<std::pair<int32_t, float>> refs;
    std::vector<EditOp> script_buf;
    std::vector<uint32_t> t_local_buf;

    for (uint32_t i = 0; i < C.n_texts; ++i) {
        if (C.book_year[i] != prev_year) {
            if (!year_batch.empty()) commit_year_batch();
            prev_year = C.book_year[i];
        }
        int32_t g = C.gid_dense[i];
        const auto& hist = group_history[g];
        res.n_earlier_group[i] = static_cast<int32_t>(hist.size());

        double bits_before = ae.shannon_bits;
        int32_t prim_ref = -1;
        int dbin = 7;
        const LocalLex* lex_ptr = nullptr;

        if (mode == "lm" || hist.empty()) {
            prim_ref = -1; dbin = 7;
        } else if (mode == "oracle_best") {
            uint32_t pos = 0;
            prim_ref = select_oracle_ref(i, g, hist, -1, pos);
            ae.encode_uniform(pos, static_cast<uint32_t>(hist.size()));
            dbin = 1;
            refs = {{prim_ref, 1.0f}};
            lex.build(local_texts, refs);
            lex_ptr = &lex;
            ChainMatch ocm = compare_chains(C, i, static_cast<uint32_t>(prim_ref), chain_owner);
            res.chosen_ref[i] = prim_ref;
            res.chosen_lca_rawi[i] = ocm.lca_rawi;
            res.chosen_lca_dy[i] = ocm.lca_dy;
            res.chosen_hop_dist[i] = ocm.hop_dist;
            res.chosen_is_copy[i] = static_cast<int8_t>(ocm.is_book_copy);
        } else if (mode == "hybrid_chain_ghost") {
            ChainMatch cm;
            select_chain_refs(i, hist, refs, cm);
            uint32_t pos = 0;
            int32_t oref = select_oracle_ref(i, g, hist, cm.ref_idx, pos);
            int sc_c = (cm.ref_idx >= 0) ? dp_cost_proxy(C.text_ptr(i), C.text_len(i), C.text_ptr(cm.ref_idx), C.text_len(cm.ref_idx)) : 1e8;
            int sc_o = dp_cost_proxy(C.text_ptr(i), C.text_len(i), C.text_ptr(oref), C.text_len(oref));
            int ptr_c = static_cast<int>(10.0 * (std::log2(static_cast<double>(hist.size())) + 3.0));
            int use_ghost = (oref != cm.ref_idx && (sc_c - sc_o) > ptr_c) ? 1 : 0;
            ae.encode_bit(use_ghost, st.ctx_ghost_gate.p1);
            st.ctx_ghost_gate.update(use_ghost);
            if (use_ghost) {
                ae.encode_uniform(pos, static_cast<uint32_t>(hist.size()));
                prim_ref = oref; dbin = 1;
                refs = {{prim_ref, 1.0f}};
                lex.build(local_texts, refs);
                lex_ptr = &lex;
                res.chosen_ref[i] = prim_ref;
                res.chosen_is_copy[i] = 2;
            } else {
                prim_ref = cm.ref_idx; dbin = dist_bin_of(cm, true);
                lex.build(local_texts, refs);
                lex_ptr = &lex;
                res.chosen_ref[i] = prim_ref;
                res.chosen_lca_rawi[i] = cm.lca_rawi;
                res.chosen_lca_dy[i] = cm.lca_dy;
                res.chosen_hop_dist[i] = cm.hop_dist;
                res.chosen_is_copy[i] = static_cast<int8_t>(cm.is_book_copy);
            }
        } else {
            ChainMatch cm;
            select_chain_refs(i, hist, refs, cm);
            prim_ref = cm.ref_idx; dbin = dist_bin_of(cm, true);
            if (use_phylo) { lex.build(local_texts, refs); lex_ptr = &lex; }
            res.chosen_ref[i] = prim_ref;
            res.chosen_lca_rawi[i] = cm.lca_rawi;
            res.chosen_lca_dy[i] = cm.lca_dy;
            res.chosen_hop_dist[i] = cm.hop_dist;
            res.chosen_is_copy[i] = static_cast<int8_t>(cm.is_book_copy);
        }

        encode_text_v2(ae, st, C, i, local_texts, prim_ref, dbin, lex_ptr, use_stock,
                       local_texts[i], script_buf, t_local_buf);
        res.per_text_bits[i] = static_cast<float>(ae.shannon_bits - bits_before);
        year_batch.push_back(i);
    }
    if (!year_batch.empty()) commit_year_batch();
    ae.finish();

    res.bitstream_bytes = ae.bw.bytes.size();
    res.exact_bits_per_word = (8.0 * res.bitstream_bytes) / static_cast<double>(C.n_tokens);
    res.shannon_bits_per_word = ae.shannon_bits / static_cast<double>(C.n_tokens);

    if (verify_decode) {
        ArithDecoder ad(ae.bw.bytes);
        CodecState dst(static_cast<uint32_t>(C.n_vocab));
        std::vector<std::vector<uint32_t>> d_local(C.n_texts);
        std::vector<std::vector<uint32_t>> d_hist(C.n_groups);
        std::vector<uint32_t> d_batch;
        int32_t d_prev_year = -1;
        std::vector<std::string> dec_words;
        bool ok = true;

        for (uint32_t i = 0; i < C.n_texts; ++i) {
            if (C.book_year[i] != d_prev_year) {
                if (!d_batch.empty()) {
                    for (uint32_t idx : d_batch) d_hist[C.gid_dense[idx]].push_back(idx);
                    d_batch.clear();
                    dst.flush_year_updates();
                }
                d_prev_year = C.book_year[i];
            }
            int32_t g = C.gid_dense[i];
            const auto& hist = d_hist[g];
            int32_t prim_ref = -1;
            int dbin = 7;
            const LocalLex* lex_ptr = nullptr;

            if (mode == "lm" || hist.empty()) {
                prim_ref = -1; dbin = 7;
            } else if (mode == "oracle_best") {
                uint32_t pos = ad.decode_uniform(static_cast<uint32_t>(hist.size()));
                prim_ref = static_cast<int32_t>(hist[pos]);
                dbin = 1;
                refs = {{prim_ref, 1.0f}};
                lex.build(d_local, refs);
                lex_ptr = &lex;
            } else if (mode == "hybrid_chain_ghost") {
                int use_ghost = ad.decode_bit(dst.ctx_ghost_gate.p1);
                dst.ctx_ghost_gate.update(use_ghost);
                if (use_ghost) {
                    uint32_t pos = ad.decode_uniform(static_cast<uint32_t>(hist.size()));
                    prim_ref = static_cast<int32_t>(hist[pos]);
                    dbin = 1;
                    refs = {{prim_ref, 1.0f}};
                    lex.build(d_local, refs);
                    lex_ptr = &lex;
                } else {
                    ChainMatch cm;
                    select_chain_refs(i, hist, refs, cm);
                    prim_ref = cm.ref_idx; dbin = dist_bin_of(cm, true);
                    lex.build(d_local, refs);
                    lex_ptr = &lex;
                }
            } else {
                ChainMatch cm;
                select_chain_refs(i, hist, refs, cm);
                prim_ref = cm.ref_idx; dbin = dist_bin_of(cm, true);
                if (use_phylo) { lex.build(d_local, refs); lex_ptr = &lex; }
            }

            decode_text_v2(ad, dst, d_local, prim_ref, dbin, lex_ptr, use_stock, d_local[i], dec_words);
            uint32_t L = C.text_len(i);
            const uint32_t* gtoks = C.text_ptr(i);
            if (dec_words.size() != L) { ok = false; break; }
            for (uint32_t p = 0; p < L; ++p) {
                if (dec_words[p] != C.vocab[gtoks[p]]) { ok = false; break; }
            }
            if (!ok) { std::cerr << "DECODE MISMATCH at text " << i << " mode " << mode << "\n"; break; }
            d_batch.push_back(i);
        }
        res.verified = ok;
    }
    return res;
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: scoreboard_v2 <stream.bin> <out_telemetry.bin> [seed=42]\n";
        return 1;
    }
    Corpus C;
    if (!C.load(argv[1])) { std::cerr << "Failed to load " << argv[1] << "\n"; return 1; }
    uint32_t seed = (argc >= 4) ? static_cast<uint32_t>(std::stoul(argv[3])) : 42U;
    std::cout << "Loaded " << C.n_texts << " texts, " << C.n_tokens << " tokens, " << C.n_vocab << " vocab.\n";

    std::vector<uint32_t> real_owner(C.n_texts), shuf_owner(C.n_texts);
    std::iota(real_owner.begin(), real_owner.end(), 0U);
    shuf_owner = real_owner;
    std::vector<std::vector<uint32_t>> by_group(C.n_groups);
    for (uint32_t i = 0; i < C.n_texts; ++i) by_group[C.gid_dense[i]].push_back(i);
    std::mt19937 rng(seed);
    for (uint64_t g = 0; g < C.n_groups; ++g) {
        auto perm = by_group[g];
        std::shuffle(perm.begin(), perm.end(), rng);
        for (size_t k = 0; k < by_group[g].size(); ++k) shuf_owner[by_group[g][k]] = perm[k];
    }

    std::vector<std::string> modes = {
        "lm", "theme_typical", "shuf_chain", "real_chain", "real_chain_phylo",
        "oracle_best", "hybrid_chain_ghost"
    };
    std::vector<ModeResult> results;
    for (const auto& m : modes) {
        const auto& owner = (m == "shuf_chain") ? shuf_owner : real_owner;
        auto r = run_mode(C, m, owner, true);
        std::cout << "MODE=" << m
                  << " bytes=" << r.bitstream_bytes
                  << " exact_bpw=" << r.exact_bits_per_word
                  << " shannon_bpw=" << r.shannon_bits_per_word
                  << " verified=" << (r.verified ? "PASS" : "FAIL") << "\n" << std::flush;
        if (!r.verified) return 2;
        results.push_back(std::move(r));
    }

    std::ofstream out(argv[2], std::ios::binary);
    uint64_t nt = C.n_texts, nm = results.size();
    out.write(reinterpret_cast<const char*>(&nt), 8);
    out.write(reinterpret_cast<const char*>(&nm), 8);
    for (const auto& r : results) out.write(reinterpret_cast<const char*>(r.per_text_bits.data()), nt * sizeof(float));
    const auto& rc = results[3];
    const auto& ob = results[5];
    out.write(reinterpret_cast<const char*>(rc.chosen_ref.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(rc.chosen_lca_rawi.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(rc.chosen_lca_dy.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(rc.chosen_hop_dist.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(rc.chosen_is_copy.data()), nt * sizeof(int8_t));
    out.write(reinterpret_cast<const char*>(rc.n_earlier_group.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(ob.chosen_ref.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(ob.chosen_lca_rawi.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(ob.chosen_lca_dy.data()), nt * sizeof(int32_t));
    out.write(reinterpret_cast<const char*>(ob.chosen_hop_dist.data()), nt * sizeof(int32_t));
    std::cout << "Wrote v2 telemetry to " << argv[2] << "\n";
    return 0;
}
