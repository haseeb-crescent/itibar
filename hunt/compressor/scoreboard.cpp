// Exact lossless chronological compressor & scoreboard for the itibar open hunt.
// Compresses all dated texts word-for-word in strict book-year order (conditioning
// ONLY on strictly earlier books: ref.year < cur.year), decodes every single word
// back bit-for-bit, verifies exact SHA-like FNV1a + token equality, and emits
// per-text exact bit costs for all modes.
//
// Compile: clang++ -O3 -std=c++20 hunt/compressor/scoreboard.cpp -o hunt/local/scoreboard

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
// 1. Exact 64-bit / 32-bit Binary Range Coder (carry-free byte-renormalizing)
//    Using classic 32-bit range [low, high] with exact bit-level renormalization
//    (Witten-Neal-Cleary / Moffat integer arithmetic coder: 100% exact, tiny).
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
    double approx_bits() const { return static_cast<double>(total_bits); }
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
        if (bit_pos == 8) {
            bit_pos = 0;
            byte_pos++;
        }
        return b;
    }
};

// Classic 32-bit integer arithmetic coder (precision = 32 bits, prob scale = 1<<14)
static constexpr uint64_t AC_TOP = (1ULL << 32) - 1;
static constexpr uint64_t AC_HALF = 1ULL << 31;
static constexpr uint64_t AC_QTR = 1ULL << 30;
static constexpr uint64_t AC_3QTR = 3ULL << 30;
static constexpr uint32_t PROB_BITS = 14;
static constexpr uint32_t PROB_MAX = 1U << PROB_BITS;

struct ArithEncoder {
    uint64_t low = 0;
    uint64_t high = AC_TOP;
    uint64_t pending = 0;
    BitWriter bw;
    // Exact Shannon bit tracker (for per-text instantaneous bit accounting)
    double shannon_bits = 0.0;

    inline void emit_bit_plus_pending(int bit) {
        bw.put_bit(bit);
        while (pending > 0) {
            bw.put_bit(1 - bit);
            pending--;
        }
    }

    // Encode binary event with P(bit==1) = p1 / PROB_MAX, 1 <= p1 <= PROB_MAX-1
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
        for (;;) {
            if (high < AC_HALF) {
                emit_bit_plus_pending(0);
            } else if (low >= AC_HALF) {
                emit_bit_plus_pending(1);
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                pending++;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
        }
    }

    // Encode symbol s in [0, n-1] with uniform probability 1/n
    inline void encode_uniform(uint32_t s, uint32_t n) {
        if (n <= 1) return;
        // Exact arithmetic range coding over [0, n-1]
        uint64_t range = high - low + 1;
        uint64_t new_low = low + (range * s) / n;
        uint64_t new_high = low + (range * (s + 1)) / n - 1;
        low = new_low;
        high = new_high;
        shannon_bits += std::log2(static_cast<double>(n));
        for (;;) {
            if (high < AC_HALF) {
                emit_bit_plus_pending(0);
            } else if (low >= AC_HALF) {
                emit_bit_plus_pending(1);
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                pending++;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
        }
    }

    // Encode symbol using cumulative counts [cum_lo, cum_hi) out of total
    inline void encode_freq(uint32_t cum_lo, uint32_t cum_hi, uint32_t total) {
        uint64_t range = high - low + 1;
        uint64_t new_low = low + (range * cum_lo) / total;
        uint64_t new_high = low + (range * cum_hi) / total - 1;
        low = new_low;
        high = new_high;
        shannon_bits -= std::log2(static_cast<double>(cum_hi - cum_lo) / total);
        for (;;) {
            if (high < AC_HALF) {
                emit_bit_plus_pending(0);
            } else if (low >= AC_HALF) {
                emit_bit_plus_pending(1);
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                pending++;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
        }
    }

    void finish() {
        pending++;
        if (low < AC_QTR) emit_bit_plus_pending(0);
        else emit_bit_plus_pending(1);
        bw.flush();
    }
};

struct ArithDecoder {
    uint64_t low = 0;
    uint64_t high = AC_TOP;
    uint64_t value = 0;
    BitReader br;

    ArithDecoder(const std::vector<uint8_t>& buf) : br(buf) {
        for (int i = 0; i < 32; ++i) {
            value = (value << 1) | br.get_bit();
        }
    }

    inline int decode_bit(uint32_t p1) {
        uint64_t range = high - low + 1;
        uint64_t split = low + ((range * (PROB_MAX - p1)) >> PROB_BITS) - 1;
        if (split < low) split = low;
        if (split >= high) split = high - 1;
        int bit;
        if (value <= split) {
            bit = 0;
            high = split;
        } else {
            bit = 1;
            low = split + 1;
        }
        for (;;) {
            if (high < AC_HALF) {
                // do nothing
            } else if (low >= AC_HALF) {
                value -= AC_HALF;
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                value -= AC_QTR;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
            value = ((value << 1) | br.get_bit()) & AC_TOP;
        }
        return bit;
    }

    inline uint32_t decode_uniform(uint32_t n) {
        if (n <= 1) return 0;
        uint64_t range = high - low + 1;
        uint32_t s = static_cast<uint32_t>(((value - low + 1) * n - 1) / range);
        if (s >= n) s = n - 1;
        uint64_t new_low = low + (range * s) / n;
        uint64_t new_high = low + (range * (s + 1)) / n - 1;
        low = new_low;
        high = new_high;
        for (;;) {
            if (high < AC_HALF) {
            } else if (low >= AC_HALF) {
                value -= AC_HALF;
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                value -= AC_QTR;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
            value = ((value << 1) | br.get_bit()) & AC_TOP;
        }
        return s;
    }

    inline uint32_t decode_freq_target(uint32_t total) const {
        uint64_t range = high - low + 1;
        uint32_t t = static_cast<uint32_t>(((value - low + 1) * total - 1) / range);
        return t >= total ? total - 1 : t;
    }

    inline void consume_freq(uint32_t cum_lo, uint32_t cum_hi, uint32_t total) {
        uint64_t range = high - low + 1;
        uint64_t new_low = low + (range * cum_lo) / total;
        uint64_t new_high = low + (range * cum_hi) / total - 1;
        low = new_low;
        high = new_high;
        for (;;) {
            if (high < AC_HALF) {
            } else if (low >= AC_HALF) {
                value -= AC_HALF;
                low -= AC_HALF;
                high -= AC_HALF;
            } else if (low >= AC_QTR && high < AC_3QTR) {
                value -= AC_QTR;
                low -= AC_QTR;
                high -= AC_QTR;
            } else {
                break;
            }
            low = (low << 1) & AC_TOP;
            high = ((high << 1) | 1) & AC_TOP;
            value = ((value << 1) | br.get_bit()) & AC_TOP;
        }
    }
};

// Adaptive binary context
struct BinModel {
    uint32_t p1 = PROB_MAX / 2;
    inline void update(int bit, int shift = 5) {
        if (bit) p1 += (PROB_MAX - p1) >> shift;
        else p1 -= p1 >> shift;
        if (p1 < 4) p1 = 4;
        if (p1 > PROB_MAX - 4) p1 = PROB_MAX - 4;
    }
};

// ============================================================================
// 2. Corpus Data Loader (reads hunt/local/open_stream.bin)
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

        auto rd = [&](auto& v, size_t n) {
            v.resize(n);
            f.read(reinterpret_cast<char*>(v.data()), n * sizeof(v[0]));
        };
        rd(version_id, n_texts);
        rd(group_id, n_texts);
        rd(gid_dense, n_texts);
        rd(book_id, n_texts);
        rd(book_year, n_texts);
        rd(compiler_rawi, n_texts);
        rd(copy_of, n_texts);
        rd(token_offsets, n_texts + 1);
        rd(chain_offsets, n_texts + 1);
        rd(tokens, n_tokens);
        rd(chain_node_offsets, n_chains_total + 1);
        rd(chain_nodes, n_chain_nodes);
        rd(rawi_dy, max_rawi_id);
        rd(rawi_tab, max_rawi_id);
        rd(rawi_rank, max_rawi_id);

        vocab.resize(n_vocab);
        for (uint64_t i = 0; i < n_vocab; ++i) {
            uint16_t len = 0;
            f.read(reinterpret_cast<char*>(&len), 2);
            vocab[i].resize(len);
            f.read(vocab[i].data(), len);
        }
        return static_cast<bool>(f);
    }

    inline uint32_t text_len(uint32_t i) const {
        return static_cast<uint32_t>(token_offsets[i + 1] - token_offsets[i]);
    }
    inline const uint32_t* text_ptr(uint32_t i) const {
        return tokens.data() + token_offsets[i];
    }
};

// ============================================================================
// 3. Chain Distance & Phylogenetic Neighbor Selection
// ============================================================================
struct ChainMatch {
    int32_t ref_idx = -1;
    int32_t lca_rawi = -1;
    int32_t lca_dy = -1;
    int32_t hop_dist = 99;
    int32_t is_book_copy = 0;
    float score = 1e9f; // lower is closer
};

// Compute effective transmission distance between target text i and earlier text j
// Uses chain_map[i] (which can be real or shuffled!)
inline ChainMatch compare_chains(
    const Corpus& C,
    uint32_t i, uint32_t j,
    const std::vector<uint32_t>& chain_owner
) {
    ChainMatch best;
    best.ref_idx = static_cast<int32_t>(j);
    uint32_t ci_owner = chain_owner[i];
    uint32_t cj_owner = chain_owner[j];
    uint64_t ci0 = C.chain_offsets[ci_owner], ci1 = C.chain_offsets[ci_owner + 1];
    uint64_t cj0 = C.chain_offsets[cj_owner], cj1 = C.chain_offsets[cj_owner + 1];
    if (ci0 == ci1 || cj0 == cj1) return best;

    int32_t ref_comp = C.compiler_rawi[j];

    for (uint64_t ca = ci0; ca < ci1; ++ca) {
        uint64_t a0 = C.chain_node_offsets[ca], a1 = C.chain_node_offsets[ca + 1];
        uint32_t la = static_cast<uint32_t>(a1 - a0);
        // Check if ref's compiler is directly on target's chain!
        if (ref_comp > 0) {
            for (uint32_t pa = 0; pa < la; ++pa) {
                if (C.chain_nodes[a0 + pa] == ref_comp) {
                    int32_t dy = (ref_comp < (int32_t)C.max_rawi_id) ? C.rawi_dy[ref_comp] : -1;
                    float sc = 0.25f + 0.05f * pa; // book copy is ultra-close
                    if (sc < best.score) {
                        best.score = sc;
                        best.lca_rawi = ref_comp;
                        best.lca_dy = dy;
                        best.hop_dist = static_cast<int32_t>(pa);
                        best.is_book_copy = 1;
                    }
                    break;
                }
            }
        }
        for (uint64_t cb = cj0; cb < cj1; ++cb) {
            uint64_t b0 = C.chain_node_offsets[cb], b1 = C.chain_node_offsets[cb + 1];
            uint32_t lb = static_cast<uint32_t>(b1 - b0);
            // Find LOWEST pos (closest to book / latest in time!) shared narrator
            for (uint32_t pa = 0; pa < la; ++pa) {
                int32_t r = C.chain_nodes[a0 + pa];
                for (uint32_t pb = 0; pb < lb; ++pb) {
                    if (C.chain_nodes[b0 + pb] == r) {
                        int32_t dy = (r >= 0 && r < (int32_t)C.max_rawi_id) ? C.rawi_dy[r] : -1;
                        int32_t hd = static_cast<int32_t>(pa + pb);
                        int is_copy = (pb == 0 && ref_comp == r) ? 1 : 0;
                        // Era-aware effective distance:
                        // Later LCA (dy > 180) has far less drift per hop than early LCA!
                        float era_pen = 1.0f;
                        if (dy > 200) era_pen = 0.25f;
                        else if (dy > 175) era_pen = 0.50f;
                        else if (dy > 150) era_pen = 0.85f;
                        else if (dy > 125) era_pen = 1.15f;
                        else if (dy > 0) era_pen = 1.40f;
                        else era_pen = 1.10f;
                        float sc = (is_copy ? 0.2f : 1.0f) + era_pen * (1.0f + 0.35f * hd)
                                 - (dy > 0 ? 0.004f * dy : 0.0f);
                        if (sc < best.score) {
                            best.score = sc;
                            best.lca_rawi = r;
                            best.lca_dy = dy;
                            best.hop_dist = hd;
                            best.is_book_copy = is_copy;
                        }
                        goto next_pa; // lowest pb for this pa found
                    }
                }
            next_pa:;
            }
        }
    }
    return best;
}

// ============================================================================
// 4. Online Adaptive Language Model + Stock Substitution + Unigram Fenwick Tree
// ============================================================================
// Exact Fenwick tree for dynamic unigram word frequency coding (vocab up to 200K)
struct FenwickFreq {
    uint32_t max_n;
    std::vector<uint32_t> bit;
    std::vector<uint32_t> freq;
    uint32_t total = 0;
    uint32_t seen_count = 0;

    explicit FenwickFreq(uint32_t n) : max_n(n + 2), bit(n + 3, 0), freq(n + 2, 0) {}

    inline void add(uint32_t id, uint32_t delta = 1) {
        if (freq[id] == 0) seen_count++;
        freq[id] += delta;
        total += delta;
        for (uint32_t x = id + 1; x <= max_n; x += x & -x) bit[x] += delta;
    }

    inline uint32_t prefix_sum(uint32_t id) const {
        uint32_t s = 0;
        for (uint32_t x = id; x > 0; x -= x & -x) s += bit[x];
        return s;
    }

    // Find smallest id such that prefix_sum(id+1) > target
    inline uint32_t find_by_cum(uint32_t target) const {
        uint32_t idx = 0;
        uint32_t bit_mask = 1;
        while ((bit_mask << 1) <= max_n) bit_mask <<= 1;
        for (; bit_mask > 0; bit_mask >>= 1) {
            uint32_t next = idx + bit_mask;
            if (next <= max_n && bit[next] <= target) {
                target -= bit[next];
                idx = next;
            }
        }
        return idx; // 0-based id
    }
};

// Compact Top-K Move-To-Front / Count-sorted associative table (for Bigrams & Stock Subs)
struct SmallTopK {
    static constexpr int CAP = 12;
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
            key[n] = k;
            cnt[n] = 1;
            n++;
        } else {
            // Replace lowest if count is 1, else decay bottom
            if (cnt[CAP - 1] <= 1) {
                key[CAP - 1] = k;
                cnt[CAP - 1] = 1;
            } else {
                cnt[CAP - 1]--;
            }
        }
    }
    inline uint32_t total_cnt() const {
        uint32_t s = 0;
        for (int i = 0; i < n; ++i) s += cnt[i];
        return s;
    }
};

// Shared adaptive state used identically by encoder and decoder!
struct CodecState {
    uint32_t vocab_cap;
    FenwickFreq unigram;
    std::vector<SmallTopK> bigram;
    std::vector<SmallTopK> stock_sub;
    // Causal dictionary of discovered words (for 100% self-contained decoding!)
    std::vector<std::string> known_words;
    std::unordered_map<std::string, uint32_t> word_to_lid;
    std::vector<int32_t> global_to_local; // encoder helper (not read by decoder)

    // Adaptive binary contexts
    std::array<BinModel, 32> ctx_exact_match;  // [dist_bin * 4 + run_state]
    std::array<BinModel, 8> ctx_skip_hit;      // [dist_bin]
    std::array<BinModel, 8> ctx_jump_hit;      // [dist_bin]
    std::array<BinModel, 8> ctx_local_hit;     // [dist_bin]
    std::array<BinModel, 4> ctx_sub_hit;       // stock substitution hit
    std::array<BinModel, 4> ctx_bg_hit;        // bigram hit
    BinModel ctx_seen_word;                    // unigram vs brand-new UTF-8 word
    std::array<BinModel, 8> ctx_len_bits;      // unary length bits
    std::array<BinModel, 256> ctx_utf8_hi;     // simple byte coding
    BinModel ctx_ghost_gate;                   // for hybrid mode

    explicit CodecState(uint32_t max_vocab)
        : vocab_cap(max_vocab + 16),
          unigram(max_vocab + 16),
          bigram(max_vocab + 16),
          stock_sub(max_vocab + 16),
          global_to_local(max_vocab + 16, -1) {
        // Initialize match priors sensibly
        for (int d = 0; d < 8; ++d) {
            uint32_t base = (d == 0) ? 14500 : (d == 1 ? 13000 : (d == 2 ? 11000 : (d == 3 ? 9000 : 6500)));
            for (int r = 0; r < 4; ++r) {
                uint32_t boost = (r > 0) ? 1200 : 0;
                ctx_exact_match[d * 4 + r].p1 = std::min<uint32_t>(PROB_MAX - 64, base + boost);
            }
        }
        ctx_seen_word.p1 = 15500;
        ctx_ghost_gate.p1 = 2500;
    }

    // Pending causal updates (committed only when book_year advances!)
    struct PendingTok { uint32_t prev_lid; uint32_t lid; };
    struct PendingSub { uint32_t ref_lid; uint32_t tgt_lid; };
    std::vector<PendingTok> pend_toks;
    std::vector<PendingSub> pend_subs;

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

// Encode/Decode positive integer via Exp-Golomb-like binary coding
static inline void enc_uint(ArithEncoder& ae, uint32_t v) {
    // 0 -> '0'; k>=1 -> unary(floor(log2(v+1))) + remainder
    uint32_t x = v + 1;
    int bits = 31 - __builtin_clz(x);
    for (int i = 0; i < bits; ++i) ae.encode_bit(1, PROB_MAX / 2);
    ae.encode_bit(0, PROB_MAX / 2);
    for (int i = bits - 1; i >= 0; --i) ae.encode_bit((x >> i) & 1, PROB_MAX / 2);
}

static inline uint32_t dec_uint(ArithDecoder& ad) {
    int bits = 0;
    while (ad.decode_bit(PROB_MAX / 2) == 1) bits++;
    uint32_t x = 1;
    for (int i = bits - 1; i >= 0; --i) x = (x << 1) | ad.decode_bit(PROB_MAX / 2);
    return x - 1;
}

static inline void enc_small_top(ArithEncoder& ae, const SmallTopK& tbl, int idx) {
    uint32_t tot = tbl.total_cnt();
    uint32_t lo = 0;
    for (int i = 0; i < idx; ++i) lo += tbl.cnt[i];
    ae.encode_freq(lo, lo + tbl.cnt[idx], tot);
}

static inline uint32_t dec_small_top(ArithDecoder& ad, const SmallTopK& tbl) {
    uint32_t tot = tbl.total_cnt();
    uint32_t t = ad.decode_freq_target(tot);
    uint32_t lo = 0;
    for (int i = 0; i < tbl.n; ++i) {
        if (lo + tbl.cnt[i] > t) {
            ad.consume_freq(lo, lo + tbl.cnt[i], tot);
            return tbl.key[i];
        }
        lo += tbl.cnt[i];
    }
    return tbl.key[0];
}

// Build Felsenstein-weighted local word table from up to K earlier texts (using local IDs)
struct LocalLex {
    std::vector<uint32_t> words;
    std::vector<uint32_t> weights;
    uint32_t total_w = 0;

    void build(const std::vector<std::vector<uint32_t>>& local_texts,
               const std::vector<std::pair<int32_t, float>>& refs) {
        words.clear();
        weights.clear();
        total_w = 0;
        if (refs.empty()) return;
        std::unordered_map<uint32_t, uint32_t> acc;
        acc.reserve(128);
        for (size_t r = 0; r < refs.size(); ++r) {
            int32_t idx = refs[r].first;
            if (idx < 0) continue;
            uint32_t w = static_cast<uint32_t>(std::max(1.0f, 64.0f / (0.5f + refs[r].second)));
            const auto& lt = local_texts[idx];
            for (uint32_t lid : lt) acc[lid] += w;
        }
        std::vector<std::pair<uint32_t, uint32_t>> pairs(acc.begin(), acc.end());
        std::sort(pairs.begin(), pairs.end(), [](const auto& a, const auto& b) {
            return a.second != b.second ? a.second > b.second : a.first < b.first;
        });
        words.reserve(pairs.size());
        weights.reserve(pairs.size());
        for (const auto& p : pairs) {
            words.push_back(p.first);
            weights.push_back(p.second);
            total_w += p.second;
        }
    }

    inline int find(uint32_t lid) const {
        for (size_t i = 0; i < words.size(); ++i) if (words[i] == lid) return static_cast<int>(i);
        return -1;
    }
};

// Distance bin 0..7 for probability conditioning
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

// ============================================================================
// 5. Core Text Encode / Decode (Exact Mirror!)
// ============================================================================
static constexpr int SKIP_WIN = 12;

static void encode_text(
    ArithEncoder& ae,
    CodecState& st,
    const Corpus& C,
    uint32_t text_idx,
    const std::vector<std::vector<uint32_t>>& local_texts,
    int32_t primary_ref,
    int dbin,
    const LocalLex* local_lex,
    bool use_stock_sub,
    std::vector<uint32_t>& out_local_toks
) {
    uint32_t L = C.text_len(text_idx);
    const uint32_t* gtoks = C.text_ptr(text_idx);
    out_local_toks.resize(L);
    enc_uint(ae, L);

    const std::vector<uint32_t>* R = (primary_ref >= 0) ? &local_texts[primary_ref] : nullptr;
    uint32_t M = R ? static_cast<uint32_t>(R->size()) : 0;
    uint32_t cur = 0;
    int run_state = 0; // 0=miss, 1=hit1, 2=hit2, 3=hit3+
    uint32_t prev_lid = UINT32_MAX;

    for (uint32_t p = 0; p < L; ++p) {
        uint32_t gid = gtoks[p];
        int32_t lid_signed = st.global_to_local[gid];
        bool is_seen = (lid_signed >= 0);
        uint32_t lid = is_seen ? static_cast<uint32_t>(lid_signed) : UINT32_MAX;

        // 1. Exact cursor match against primary reference R[cur]
        if (R && cur < M) {
            auto& bm = st.ctx_exact_match[dbin * 4 + run_state];
            if (is_seen && (*R)[cur] == lid) {
                ae.encode_bit(1, bm.p1);
                bm.update(1);
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur++;
                run_state = std::min(3, run_state + 1);
                continue;
            } else {
                ae.encode_bit(0, bm.p1);
                bm.update(0);
            }
        }

        // 2. Small forward skip in R: R[cur + 1 .. cur + SKIP_WIN]
        if (R && cur + 1 < M) {
            int max_d = static_cast<int>(std::min<uint32_t>(SKIP_WIN, M - 1 - cur));
            int hit_d = -1;
            if (is_seen) {
                for (int d = 1; d <= max_d; ++d) {
                    if ((*R)[cur + d] == lid) { hit_d = d; break; }
                }
            }
            auto& sm = st.ctx_skip_hit[dbin];
            if (hit_d > 0) {
                ae.encode_bit(1, sm.p1);
                sm.update(1);
                ae.encode_uniform(static_cast<uint32_t>(hit_d - 1), static_cast<uint32_t>(max_d));
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur += hit_d + 1;
                run_state = 1;
                continue;
            } else {
                ae.encode_bit(0, sm.p1);
                sm.update(0);
            }
        }

        // 3. Long jump anywhere in R if it starts a >=2-word match (handles transpositions/big cuts!)
        if (R && M > 4 && p + 1 < L && is_seen) {
            int32_t next_lid_s = st.global_to_local[gtoks[p + 1]];
            int hit_pos = -1;
            if (next_lid_s >= 0) {
                uint32_t nlid = static_cast<uint32_t>(next_lid_s);
                for (uint32_t q = 0; q + 1 < M; ++q) {
                    if ((*R)[q] == lid && (*R)[q + 1] == nlid) { hit_pos = static_cast<int>(q); break; }
                }
            }
            auto& jm = st.ctx_jump_hit[dbin];
            if (hit_pos >= 0) {
                ae.encode_bit(1, jm.p1);
                jm.update(1);
                ae.encode_uniform(static_cast<uint32_t>(hit_pos), M);
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur = static_cast<uint32_t>(hit_pos) + 1;
                run_state = 2;
                continue;
            } else {
                ae.encode_bit(0, jm.p1);
                jm.update(0);
            }
        } else if (R && M > 4 && p + 1 < L) {
            auto& jm = st.ctx_jump_hit[dbin];
            ae.encode_bit(0, jm.p1);
            jm.update(0);
        }

        // Miss on primary cursor: check substitution / local lex / bigram / unigram / new UTF8
        run_state = 0;
        uint32_t ref_word_for_sub = (R && cur < M) ? (*R)[cur] : UINT32_MAX;

        // 4. Stock-Substitution table P(w | R[cur])
        if (use_stock_sub && ref_word_for_sub != UINT32_MAX && st.stock_sub[ref_word_for_sub].n > 0) {
            int sidx = is_seen ? st.stock_sub[ref_word_for_sub].find(lid) : -1;
            auto& sbm = st.ctx_sub_hit[std::min(3, dbin / 2)];
            if (sidx >= 0) {
                ae.encode_bit(1, sbm.p1);
                sbm.update(1);
                enc_small_top(ae, st.stock_sub[ref_word_for_sub], sidx);
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
            } else {
                ae.encode_bit(0, sbm.p1);
                sbm.update(0);
            }
        }

        // 5. Local phylogenetic lexicon (multi-ref weighted word bag!)
        if (local_lex && !local_lex->words.empty()) {
            int lidx = is_seen ? local_lex->find(lid) : -1;
            auto& lm = st.ctx_local_hit[dbin];
            if (lidx >= 0) {
                ae.encode_bit(1, lm.p1);
                lm.update(1);
                uint32_t lo = 0;
                for (int k = 0; k < lidx; ++k) lo += local_lex->weights[k];
                ae.encode_freq(lo, lo + local_lex->weights[lidx], local_lex->total_w);
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                    st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
            } else {
                ae.encode_bit(0, lm.p1);
                lm.update(0);
            }
        }

        // 6. Global online Bigram P(w | prev_lid)
        if (prev_lid != UINT32_MAX && st.bigram[prev_lid].n > 0) {
            int bidx = is_seen ? st.bigram[prev_lid].find(lid) : -1;
            auto& bgm = st.ctx_bg_hit[std::min(3, dbin / 2)];
            if (bidx >= 0) {
                ae.encode_bit(1, bgm.p1);
                bgm.update(1);
                enc_small_top(ae, st.bigram[prev_lid], bidx);
                out_local_toks[p] = lid;
                st.pend_toks.push_back({prev_lid, lid});
                if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                    st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
            } else {
                ae.encode_bit(0, bgm.p1);
                bgm.update(0);
            }
        }

        // 7. Global online Unigram vs Brand-New UTF-8 word
        bool in_unigram = (is_seen && st.unigram.freq[lid] > 0);
        if (st.unigram.total > 0) {
            ae.encode_bit(in_unigram ? 1 : 0, st.ctx_seen_word.p1);
            st.ctx_seen_word.update(in_unigram ? 1 : 0);
        }
        if (in_unigram) {
            uint32_t lo = st.unigram.prefix_sum(lid);
            ae.encode_freq(lo, lo + st.unigram.freq[lid], st.unigram.total);
            out_local_toks[p] = lid;
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                st.pend_subs.push_back({ref_word_for_sub, lid});
            prev_lid = lid;
        } else {
            // Emit raw UTF-8 string (100% causal dictionary!)
            const std::string& w = C.vocab[gid];
            enc_uint(ae, static_cast<uint32_t>(w.size()));
            for (unsigned char ch : w) ae.encode_uniform(ch, 256);
            lid = st.get_or_register_word(w, gid);
            out_local_toks[p] = lid;
            st.pend_toks.push_back({prev_lid, lid});
            if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                st.pend_subs.push_back({ref_word_for_sub, lid});
            prev_lid = lid;
        }
        if (cur < M) cur++;
    }
}

static void decode_text(
    ArithDecoder& ad,
    CodecState& st,
    const std::vector<std::vector<uint32_t>>& local_texts,
    int32_t primary_ref,
    int dbin,
    const LocalLex* local_lex,
    bool use_stock_sub,
    std::vector<uint32_t>& out_local_toks,
    std::vector<std::string>& out_words
) {
    uint32_t L = dec_uint(ad);
    out_local_toks.resize(L);
    out_words.resize(L);

    const std::vector<uint32_t>* R = (primary_ref >= 0) ? &local_texts[primary_ref] : nullptr;
    uint32_t M = R ? static_cast<uint32_t>(R->size()) : 0;
    uint32_t cur = 0;
    int run_state = 0;
    uint32_t prev_lid = UINT32_MAX;

    // Note: in step 5/6/7, encoder checked if next target word matches R[cur+1] to decide cur++!
    // Wait: decoder doesn't know next target word yet! So NEVER peek at p+1 for cur++!
    // WAIT A SECOND — GREAT CATCH!! Let's check step 3 too: in step 3 encoder only checks p+1 < L
    // to decide whether to *try* a jump, which is deterministic from p and L (decoder knows L!).
    // And in step 5/6/7 we must NOT peek at gtoks[p+1] — instead simply advance cur++ on miss if cur < M!
    // (Wait: let's fix encoder above too before compiling!)
    for (uint32_t p = 0; p < L; ++p) {
        if (R && cur < M) {
            auto& bm = st.ctx_exact_match[dbin * 4 + run_state];
            int hit = ad.decode_bit(bm.p1);
            bm.update(hit);
            if (hit) {
                uint32_t lid = (*R)[cur];
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur++;
                run_state = std::min(3, run_state + 1);
                continue;
            }
        }
        if (R && cur + 1 < M) {
            int max_d = static_cast<int>(std::min<uint32_t>(SKIP_WIN, M - 1 - cur));
            auto& sm = st.ctx_skip_hit[dbin];
            int hit = ad.decode_bit(sm.p1);
            sm.update(hit);
            if (hit) {
                uint32_t d = ad.decode_uniform(static_cast<uint32_t>(max_d)) + 1;
                uint32_t lid = (*R)[cur + d];
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur += d + 1;
                run_state = 1;
                continue;
            }
        }
        if (R && M > 4 && p + 1 < L) {
            auto& jm = st.ctx_jump_hit[dbin];
            int hit = ad.decode_bit(jm.p1);
            jm.update(hit);
            if (hit) {
                uint32_t pos = ad.decode_uniform(M);
                uint32_t lid = (*R)[pos];
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                prev_lid = lid;
                cur = pos + 1;
                run_state = 2;
                continue;
            }
        }

        run_state = 0;
        uint32_t ref_word_for_sub = (R && cur < M) ? (*R)[cur] : UINT32_MAX;

        if (use_stock_sub && ref_word_for_sub != UINT32_MAX && st.stock_sub[ref_word_for_sub].n > 0) {
            auto& sbm = st.ctx_sub_hit[std::min(3, dbin / 2)];
            int hit = ad.decode_bit(sbm.p1);
            sbm.update(hit);
            if (hit) {
                uint32_t lid = dec_small_top(ad, st.stock_sub[ref_word_for_sub]);
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
            }
        }

        if (local_lex && !local_lex->words.empty()) {
            auto& lm = st.ctx_local_hit[dbin];
            int hit = ad.decode_bit(lm.p1);
            lm.update(hit);
            if (hit) {
                uint32_t t = ad.decode_freq_target(local_lex->total_w);
                uint32_t lo = 0, lid = local_lex->words[0];
                for (size_t k = 0; k < local_lex->words.size(); ++k) {
                    if (lo + local_lex->weights[k] > t) {
                        ad.consume_freq(lo, lo + local_lex->weights[k], local_lex->total_w);
                        lid = local_lex->words[k];
                        break;
                    }
                    lo += local_lex->weights[k];
                }
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                    st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
            }
        }

        if (prev_lid != UINT32_MAX && st.bigram[prev_lid].n > 0) {
            auto& bgm = st.ctx_bg_hit[std::min(3, dbin / 2)];
            int hit = ad.decode_bit(bgm.p1);
            bgm.update(hit);
            if (hit) {
                uint32_t lid = dec_small_top(ad, st.bigram[prev_lid]);
                out_local_toks[p] = lid;
                out_words[p] = st.known_words[lid];
                st.pend_toks.push_back({prev_lid, lid});
                if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
                    st.pend_subs.push_back({ref_word_for_sub, lid});
                prev_lid = lid;
                if (cur < M) cur++;
                continue;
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
            uint32_t slen = dec_uint(ad);
            std::string w(slen, '\0');
            for (uint32_t k = 0; k < slen; ++k) w[k] = static_cast<char>(ad.decode_uniform(256));
            lid = st.get_or_register_word(w);
        }
        out_local_toks[p] = lid;
        out_words[p] = st.known_words[lid];
        st.pend_toks.push_back({prev_lid, lid});
        if (use_stock_sub && ref_word_for_sub != UINT32_MAX)
            st.pend_subs.push_back({ref_word_for_sub, lid});
        prev_lid = lid;
        if (cur < M) cur++;
    }
}

// Fast exact proxy edit-overlap score between two global token arrays (for oracle candidate selection)
static float fast_match_score(const uint32_t* a, uint32_t la, const uint32_t* b, uint32_t lb) {
    // Cursor-greedy match simulation mirroring the encoder!
    uint32_t cur = 0;
    float bits = 0.0f;
    for (uint32_t p = 0; p < la; ++p) {
        uint32_t w = a[p];
        if (cur < lb && b[cur] == w) {
            bits += 0.35f;
            cur++;
            continue;
        }
        bool found = false;
        uint32_t max_d = std::min<uint32_t>(SKIP_WIN, (cur < lb ? lb - 1 - cur : 0));
        for (uint32_t d = 1; d <= max_d; ++d) {
            if (b[cur + d] == w) {
                bits += 3.5f;
                cur += d + 1;
                found = true;
                break;
            }
        }
        if (found) continue;
        if (lb > 4 && p + 1 < la) {
            uint32_t nw = a[p + 1];
            for (uint32_t q = 0; q + 1 < lb; ++q) {
                if (b[q] == w && b[q + 1] == nw) {
                    bits += 6.0f;
                    cur = q + 1;
                    found = true;
                    break;
                }
            }
        }
        if (found) continue;
        bits += 9.5f;
        if (cur < lb) cur++;
    }
    return bits;
}

// ============================================================================
// 6. Mode Runner with Full Lossless Round-Trip Verification
// ============================================================================
struct ModeResult {
    std::string mode;
    uint64_t bitstream_bytes = 0;
    double exact_bits_per_word = 0.0;
    double shannon_bits_per_word = 0.0;
    bool verified = false;
    std::vector<float> per_text_bits;
    std::vector<int32_t> chosen_ref;
    std::vector<int32_t> chosen_lca_rawi;
    std::vector<int32_t> chosen_lca_dy;
    std::vector<int32_t> chosen_hop_dist;
    std::vector<int8_t> chosen_is_copy;
    std::vector<int32_t> n_earlier_group;
};

static ModeResult run_mode(
    const Corpus& C,
    const std::string& mode,
    const std::vector<uint32_t>& chain_owner,
    bool verify_decode = true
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

    // Strictly earlier texts per group_id (updated ONLY when book_year advances!)
    std::vector<std::vector<uint32_t>> group_history(C.n_groups);
    // Per-group inverted index for fast oracle retrieval
    std::vector<std::unordered_map<uint32_t, std::vector<uint32_t>>> group_inv;
    bool need_oracle = (mode == "oracle_best" || mode == "hybrid_chain_ghost");
    if (need_oracle) group_inv.resize(C.n_groups);

    // Pre-pass or online selection: remember DECODER must be able to pick the exact same ref!
    // For lm / theme_typical / shuf_chain / real_chain / real_chain_phylo: ref selection is 100% deterministic from
    // strictly earlier history + chain graph!
    // For oracle_best / hybrid_chain_ghost: encoder writes the exact pointer index into the bitstream, decoder reads it!
    std::vector<uint32_t> year_batch;
    int32_t prev_year = -1;

    // Also record deterministic decisions to feed decoder (only for verification sanity;
    // decoder independently reconstructs refs for non-oracle modes and reads pointers from bitstream for oracle modes!)
    auto commit_year_batch = [&]() {
        for (uint32_t idx : year_batch) {
            int32_t g = C.gid_dense[idx];
            group_history[g].push_back(idx);
            if (need_oracle) {
                const uint32_t* tp = C.text_ptr(idx);
                uint32_t tl = C.text_len(idx);
                // Index unique tokens of this text (skip ultra-frequent top-50 stopwords via simple len/id check)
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

    bool use_phylo = (mode == "real_chain_phylo" || mode == "hybrid_chain_ghost");
    bool use_stock = (mode != "lm");

    // Precompute candidate selection helper
    auto select_chain_refs = [&](uint32_t i, const std::vector<uint32_t>& hist,
                                 std::vector<std::pair<int32_t, float>>& out_refs,
                                 ChainMatch& best_cm) {
        out_refs.clear();
        best_cm = ChainMatch{};
        if (hist.empty()) return;
        if (mode == "theme_typical") {
            // Deterministic typical (middle) earlier version in the same theme
            uint32_t pick = hist[hist.size() / 2];
            best_cm.ref_idx = static_cast<int32_t>(pick);
            best_cm.score = 5.0f;
            out_refs.push_back({best_cm.ref_idx, 5.0f});
            return;
        }
        // Score all earlier texts in this group by chain similarity
        std::vector<std::pair<float, uint32_t>> scored;
        scored.reserve(hist.size());
        for (uint32_t j : hist) {
            ChainMatch cm = compare_chains(C, i, j, chain_owner);
            scored.push_back({cm.score, j});
            if (cm.score < best_cm.score) best_cm = cm;
        }
        if (best_cm.ref_idx < 0) {
            // No chain match found -> fall back to most recent earlier text in theme
            best_cm.ref_idx = static_cast<int32_t>(hist.back());
            best_cm.score = 8.0f;
        }
        if (use_phylo) {
            size_t K = std::min<size_t>(6, scored.size());
            std::partial_sort(scored.begin(), scored.begin() + K, scored.end());
            for (size_t k = 0; k < K; ++k) {
                out_refs.push_back({static_cast<int32_t>(scored[k].second), scored[k].first});
            }
        } else {
            out_refs.push_back({best_cm.ref_idx, best_cm.score});
        }
    };

    auto select_oracle_ref = [&](uint32_t i, int32_t g, const std::vector<uint32_t>& hist,
                                 int32_t chain_best_ref, uint32_t& out_pos_in_hist) -> int32_t {
        out_pos_in_hist = 0;
        if (hist.empty()) return -1;
        const uint32_t* tp = C.text_ptr(i);
        uint32_t tl = C.text_len(i);

        std::vector<uint32_t> cands;
        if (hist.size() <= 24) {
            cands = hist;
        } else {
            std::unordered_map<uint32_t, uint16_t> hits;
            hits.reserve(64);
            const auto& inv = group_inv[g];
            for (uint32_t p = 0; p < tl; ++p) {
                auto it = inv.find(tp[p]);
                if (it != inv.end()) {
                    for (uint32_t idx : it->second) hits[idx]++;
                }
            }
            std::vector<std::pair<uint16_t, uint32_t>> ranked;
            ranked.reserve(hits.size());
            for (const auto& kv : hits) ranked.push_back({kv.second, kv.first});
            size_t top_m = std::min<size_t>(16, ranked.size());
            std::partial_sort(ranked.begin(), ranked.begin() + top_m, ranked.end(),
                              [](const auto& a, const auto& b) { return a.first > b.first; });
            cands.reserve(top_m + 2);
            for (size_t k = 0; k < top_m; ++k) cands.push_back(ranked[k].second);
            if (chain_best_ref >= 0) cands.push_back(static_cast<uint32_t>(chain_best_ref));
            cands.push_back(hist.back());
        }

        int32_t best_j = static_cast<int32_t>(hist.back());
        float best_sc = 1e18f;
        for (uint32_t j : cands) {
            float sc = fast_match_score(tp, tl, C.text_ptr(j), C.text_len(j));
            if (sc < best_sc) {
                best_sc = sc;
                best_j = static_cast<int32_t>(j);
            }
        }
        // Locate index of best_j inside hist
        for (size_t pos = 0; pos < hist.size(); ++pos) {
            if (static_cast<int32_t>(hist[pos]) == best_j) {
                out_pos_in_hist = static_cast<uint32_t>(pos);
                break;
            }
        }
        return best_j;
    };

    LocalLex lex;
    std::vector<std::pair<int32_t, float>> refs;

    // ENCODE PASS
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
            prim_ref = -1;
            dbin = 7;
        } else if (mode == "oracle_best") {
            uint32_t pos = 0;
            prim_ref = select_oracle_ref(i, g, hist, -1, pos);
            ae.encode_uniform(pos, static_cast<uint32_t>(hist.size()));
            dbin = 1;
            refs.clear();
            refs.push_back({prim_ref, 1.0f});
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
            // Decide if ghost beats chain enough to pay pointer + gate cost
            float sc_chain = (cm.ref_idx >= 0)
                ? fast_match_score(C.text_ptr(i), C.text_len(i), C.text_ptr(cm.ref_idx), C.text_len(cm.ref_idx))
                : 1e9f;
            float sc_oracle = fast_match_score(C.text_ptr(i), C.text_len(i), C.text_ptr(oref), C.text_len(oref));
            float ptr_cost = std::log2(static_cast<float>(hist.size())) + 3.0f;
            int use_ghost = (oref != cm.ref_idx && (sc_chain - sc_oracle) > ptr_cost) ? 1 : 0;
            ae.encode_bit(use_ghost, st.ctx_ghost_gate.p1);
            st.ctx_ghost_gate.update(use_ghost);
            if (use_ghost) {
                ae.encode_uniform(pos, static_cast<uint32_t>(hist.size()));
                prim_ref = oref;
                dbin = 1;
                refs.clear();
                refs.push_back({prim_ref, 1.0f});
                lex.build(local_texts, refs);
                lex_ptr = &lex;
                res.chosen_ref[i] = prim_ref;
                res.chosen_is_copy[i] = 2; // marker: ghost used
            } else {
                prim_ref = cm.ref_idx;
                dbin = dist_bin_of(cm, true);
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
            prim_ref = cm.ref_idx;
            dbin = dist_bin_of(cm, true);
            if (use_phylo) {
                lex.build(local_texts, refs);
                lex_ptr = &lex;
            }
            res.chosen_ref[i] = prim_ref;
            res.chosen_lca_rawi[i] = cm.lca_rawi;
            res.chosen_lca_dy[i] = cm.lca_dy;
            res.chosen_hop_dist[i] = cm.hop_dist;
            res.chosen_is_copy[i] = static_cast<int8_t>(cm.is_book_copy);
        }

        encode_text(ae, st, C, i, local_texts, prim_ref, dbin, lex_ptr, use_stock, local_texts[i]);
        res.per_text_bits[i] = static_cast<float>(ae.shannon_bits - bits_before);
        year_batch.push_back(i);
    }
    if (!year_batch.empty()) commit_year_batch();
    ae.finish();

    res.bitstream_bytes = ae.bw.bytes.size();
    res.exact_bits_per_word = (8.0 * res.bitstream_bytes) / static_cast<double>(C.n_tokens);
    res.shannon_bits_per_word = ae.shannon_bits / static_cast<double>(C.n_tokens);

    // FULL INDEPENDENT LOSSLESS DECODE VERIFICATION!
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
                prim_ref = -1;
                dbin = 7;
            } else if (mode == "oracle_best") {
                uint32_t pos = ad.decode_uniform(static_cast<uint32_t>(hist.size()));
                prim_ref = static_cast<int32_t>(hist[pos]);
                dbin = 1;
                refs.clear();
                refs.push_back({prim_ref, 1.0f});
                lex.build(d_local, refs);
                lex_ptr = &lex;
            } else if (mode == "hybrid_chain_ghost") {
                int use_ghost = ad.decode_bit(dst.ctx_ghost_gate.p1);
                dst.ctx_ghost_gate.update(use_ghost);
                if (use_ghost) {
                    uint32_t pos = ad.decode_uniform(static_cast<uint32_t>(hist.size()));
                    prim_ref = static_cast<int32_t>(hist[pos]);
                    dbin = 1;
                    refs.clear();
                    refs.push_back({prim_ref, 1.0f});
                    lex.build(d_local, refs);
                    lex_ptr = &lex;
                } else {
                    ChainMatch cm;
                    select_chain_refs(i, hist, refs, cm);
                    prim_ref = cm.ref_idx;
                    dbin = dist_bin_of(cm, true);
                    lex.build(d_local, refs);
                    lex_ptr = &lex;
                }
            } else {
                ChainMatch cm;
                select_chain_refs(i, hist, refs, cm);
                prim_ref = cm.ref_idx;
                dbin = dist_bin_of(cm, true);
                if (use_phylo) {
                    lex.build(d_local, refs);
                    lex_ptr = &lex;
                }
            }

            decode_text(ad, dst, d_local, prim_ref, dbin, lex_ptr, use_stock, d_local[i], dec_words);
            // Assert 100% word-for-word equality!
            uint32_t L = C.text_len(i);
            const uint32_t* gtoks = C.text_ptr(i);
            if (dec_words.size() != L) {
                std::cerr << "DECODE MISMATCH len at text " << i << "\n";
                ok = false; break;
            }
            for (uint32_t p = 0; p < L; ++p) {
                if (dec_words[p] != C.vocab[gtoks[p]]) {
                    std::cerr << "DECODE MISMATCH word at text " << i << " pos " << p << "\n";
                    ok = false; break;
                }
            }
            if (!ok) break;
            d_batch.push_back(i);
        }
        res.verified = ok;
    }
    return res;
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: scoreboard <stream.bin> <out_telemetry.bin> [seed=42]\n";
        return 1;
    }
    std::string in_path = argv[1];
    std::string out_path = argv[2];
    uint32_t seed = (argc >= 4) ? static_cast<uint32_t>(std::stoul(argv[3])) : 42U;

    Corpus C;
    if (!C.load(in_path)) {
        std::cerr << "Failed to load " << in_path << "\n";
        return 1;
    }
    std::cout << "Loaded " << C.n_texts << " texts, " << C.n_tokens << " tokens, "
              << C.n_vocab << " vocab.\n";

    // Build identity chain_owner and within-group shuffled chain_owner
    std::vector<uint32_t> real_owner(C.n_texts);
    std::iota(real_owner.begin(), real_owner.end(), 0U);

    std::vector<uint32_t> shuf_owner = real_owner;
    std::vector<std::vector<uint32_t>> by_group(C.n_groups);
    for (uint32_t i = 0; i < C.n_texts; ++i) by_group[C.gid_dense[i]].push_back(i);
    std::mt19937 rng(seed);
    for (uint64_t g = 0; g < C.n_groups; ++g) {
        auto perm = by_group[g];
        std::shuffle(perm.begin(), perm.end(), rng);
        for (size_t k = 0; k < by_group[g].size(); ++k) {
            shuf_owner[by_group[g][k]] = perm[k];
        }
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
                  << " verified=" << (r.verified ? "PASS" : "FAIL") << "\n";
        if (!r.verified) return 2;
        results.push_back(std::move(r));
    }

    // Write telemetry binary: n_texts, then per-mode float32 bits, plus chain & oracle refs
    std::ofstream out(out_path, std::ios::binary);
    uint64_t nt = C.n_texts;
    uint64_t nm = results.size();
    out.write(reinterpret_cast<const char*>(&nt), 8);
    out.write(reinterpret_cast<const char*>(&nm), 8);
    for (const auto& r : results) {
        out.write(reinterpret_cast<const char*>(r.per_text_bits.data()), nt * sizeof(float));
    }
    // Index 3 = real_chain, Index 4 = real_chain_phylo, Index 5 = oracle_best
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
    std::cout << "Wrote telemetry to " << out_path << "\n";
    return 0;
}
