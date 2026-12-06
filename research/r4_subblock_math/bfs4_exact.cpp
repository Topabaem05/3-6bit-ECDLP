// R4 / Goal 2(b) - exact minimal gate count for 4-bit ancilla-free inverters, gate library {X, CX, CCX} (28 gates),
// every gate costs 1. Breadth-first search over permutations of the 16 basis states + meet-in-the-middle.
//
// A permutation is packed in a uint64 (nibble i = image of i). Layers L_k = permutations whose optimal gate count is
// exactly k (all gates are involutions, so neighbours of L_k lie in L_{k-1}, L_k, L_{k+1}).
// Query: for every completion F of the don't-care inputs, d(F) <= S+E is decided exactly by
//   d(F) = min_{B in Ball(E)} ( d(B) + d(F o B) )   restricted to d(F o B) <= S,
// because Ball(E) is closed under inversion and any circuit of length <= S+E splits as (<=S gates) o (<=E gates).
//
// Build: clang++ -O3 -std=c++17 -o out/bfs4_exact bfs4_exact.cpp
// Run:   out/bfs4_exact <S> <E> <X> [p ...]     e.g.  out/bfs4_exact 6 6 0 11 13
//   X >= 1 additionally enumerates (without storing) B = g_X o ... o g_1 o B0 for B0 in L_E, covering d(F) <= S+E+X.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using u64 = uint64_t;
static std::vector<std::array<uint8_t, 16>> GATES;
static std::vector<std::array<int, 4>> GDESC;  // {type 0=X 1=CX 2=CCX, a, b, t}

static inline u64 pack(const uint8_t* a) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)a[i] << (4 * i); return v; }
static inline uint8_t at(u64 p, int i) { return (p >> (4 * i)) & 15; }
// apply gate g after permutation p: (g o p)[i] = g[p[i]]
static inline u64 gate_after(const std::array<uint8_t, 16>& g, u64 p) {
    u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)g[at(p, i)] << (4 * i); return v;
}
// (F o B)[i] = F[B[i]]
static inline u64 compose(u64 F, u64 B) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)at(F, at(B, i)) << (4 * i); return v; }

static void make_gates() {
    auto add = [](auto f) { std::array<uint8_t, 16> g{}; for (int x = 0; x < 16; x++) g[x] = (uint8_t)f(x); GATES.push_back(g); };
    for (int q = 0; q < 4; q++) { add([q](int x) { return x ^ (1 << q); }); GDESC.push_back({0, q, -1, q}); }
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) { add([c, t](int x) { return x ^ (((x >> c) & 1) << t); }); GDESC.push_back({1, c, -1, t}); }
    for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (t != a && t != b) {
        add([a, b, t](int x) { return x ^ ((((x >> a) & 1) & ((x >> b) & 1)) << t); }); GDESC.push_back({2, a, b, t}); }
}

struct Hash {  // open addressing, key 0 is never a permutation code? identity = 0xFEDCBA9876543210 != 0; perm code 0 impossible
    std::vector<u64> keys; std::vector<uint8_t> dist; u64 mask;
    explicit Hash(size_t n) { size_t cap = 1; while (cap < n * 2) cap <<= 1; keys.assign(cap, 0); dist.assign(cap, 255); mask = cap - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    void put(u64 k, uint8_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; keys[i] = k; dist[i] = d; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};

// gate indices in TIME order for P (d(P) must be <= S)
static std::vector<int> reconstruct(u64 P, const Hash& H) {
    int k = H.get(P); std::vector<int> seq;
    while (k > 0) {
        bool ok = false;
        for (size_t g = 0; g < GATES.size(); g++) { u64 Q = gate_after(GATES[g], P); if (H.get(Q) == k - 1) { seq.push_back((int)g); P = Q; k--; ok = true; break; } }
        if (!ok) { fprintf(stderr, "reconstruct failed\n"); exit(2); }
    }
    std::reverse(seq.begin(), seq.end());
    return seq;
}
static void print_circuit(const std::vector<int>& c) {
    printf("[");
    for (size_t i = 0; i < c.size(); i++) {
        auto d = GDESC[c[i]];
        if (d[0] == 0) printf("%s[\"X\",%d]", i ? "," : "", d[1]);
        else if (d[0] == 1) printf("%s[\"CX\",%d,%d]", i ? "," : "", d[1], d[3]);
        else printf("%s[\"CCX\",%d,%d,%d]", i ? "," : "", d[1], d[2], d[3]);
    }
    printf("]");
}
static int perm_sign(const uint8_t* p) {
    bool seen[16] = {}; int sw = 0;
    for (int i = 0; i < 16; i++) if (!seen[i]) { int c = i, L = 0; while (!seen[c]) { seen[c] = true; c = p[c]; L++; } sw += L - 1; }
    return (sw % 2) ? -1 : 1;
}

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "usage: %s S E X [p...]\n", argv[0]); return 1; }
    int S = atoi(argv[1]), E = atoi(argv[2]), X = atoi(argv[3]);
    int K = std::max(S, E);
    make_gates();
    auto t0 = std::chrono::steady_clock::now();
    std::vector<std::vector<u64>> L(K + 1);
    uint8_t idp[16]; for (int i = 0; i < 16; i++) idp[i] = i;
    L[0] = {pack(idp)};
    size_t total = 1;
    printf("{\"gates\": %zu, \"layers\": [1", GATES.size());
    for (int k = 0; k < K; k++) {
        std::vector<u64> cand; cand.reserve(L[k].size() * GATES.size());
        for (u64 p : L[k]) for (auto& g : GATES) cand.push_back(gate_after(g, p));
        std::sort(cand.begin(), cand.end()); cand.erase(std::unique(cand.begin(), cand.end()), cand.end());
        std::vector<u64> tmp, nxt;
        std::set_difference(cand.begin(), cand.end(), L[k].begin(), L[k].end(), std::back_inserter(tmp));
        if (k >= 1) std::set_difference(tmp.begin(), tmp.end(), L[k - 1].begin(), L[k - 1].end(), std::back_inserter(nxt));
        else nxt.swap(tmp);
        L[k + 1].swap(nxt);
        total += L[k + 1].size();
        printf(", %zu", L[k + 1].size()); fflush(stdout);
    }
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("], \"bfs_sec\": %.2f", tb);
    size_t nstore = 0; for (int k = 0; k <= S; k++) nstore += L[k].size();
    Hash H(nstore);
    for (int k = 0; k <= S; k++) for (u64 p : L[k]) H.put(p, (uint8_t)k);
    printf(", \"S\": %d, \"E\": %d, \"queries\": [", S, E);
    bool firstq = true;
    for (int ai = 4; ai < argc; ai++) {
        int p = atoi(argv[ai]);
        uint8_t base[16];
        base[0] = 0; for (int x = 1; x < p; x++) { int y = 1; for (int e = 0; e < p - 2; e++) y = (y * x) % p; base[x] = (uint8_t)y; }
        std::vector<int> dc; for (int x = p; x < 16; x++) dc.push_back(x);
        std::vector<int> imgs = dc;
        int best_overall = 1000; int n_even = 0, n_done = 0; int hist[64] = {};
        std::vector<u64> best_codes;
        auto tq = std::chrono::steady_clock::now();
        do {
            uint8_t f[16]; for (int x = 0; x < p; x++) f[x] = base[x];
            for (size_t j = 0; j < dc.size(); j++) f[dc[j]] = (uint8_t)imgs[j];
            if (perm_sign(f) != 1) continue;  // odd completions are not NCT-realizable without ancilla
            n_even++;
            u64 F = pack(f);
            int best = 1000;
            for (int e = 0; e <= E && e < best; e++)
                for (u64 B : L[e]) { int d = H.get(compose(F, B)); if (d >= 0 && d + e < best) best = d + e; }
            // on-the-fly extra levels (upper-bound enumeration of Ball(E+x) \ Ball(E); d(B) <= E+x)
            for (int x = 1; x <= X && E + x < best; x++) {
                std::vector<int> idx(x, 0);
                size_t ng = GATES.size();
                for (u64 B0 : L[E]) {
                    // iterate all x-tuples of gates
                    std::fill(idx.begin(), idx.end(), 0);
                    while (true) {
                        u64 B = B0; for (int j = 0; j < x; j++) B = gate_after(GATES[idx[j]], B);
                        int d = H.get(compose(F, B)); if (d >= 0 && d + E + x < best) best = d + E + x;
                        int j = 0; while (j < x && ++idx[j] == (int)ng) { idx[j] = 0; j++; }
                        if (j == x) break;
                    }
                }
            }
            n_done++;
            if (best < 64) hist[best]++; else hist[63]++;
            if (best < best_overall) { best_overall = best; best_codes.clear(); }
            if (best == best_overall) best_codes.push_back(F);
        } while (std::next_permutation(imgs.begin(), imgs.end()));
        double tqs = std::chrono::duration<double>(std::chrono::steady_clock::now() - tq).count();
        char mbuf[32];
        if (best_overall >= 1000) snprintf(mbuf, sizeof mbuf, "\">%d\"", S + E + X); else snprintf(mbuf, sizeof mbuf, "%d", best_overall);
        printf("%s{\"p\": %d, \"even_completions\": %d, \"decides_up_to\": %d, \"min_over_completions\": %s, \"sec\": %.1f, \"hist\": {",
               firstq ? "" : ", ", p, n_even, S + E + X, mbuf, tqs);
        bool fh = true;
        for (int d = 0; d < 63; d++) if (hist[d]) { printf("%s\"%d\": %d", fh ? "" : ", ", d, hist[d]); fh = false; }
        if (hist[63]) printf("%s\">%d\": %d", fh ? "" : ", ", S + E + X, hist[63]);
        printf("}");
        // witnesses (only when the optimum was found inside stored layers)
        if (best_overall <= S + E) {
            printf(", \"witnesses\": [");
            int nw = 0, minccx = 99, maxccx = -1; long nsplit = 0;
            for (u64 F : best_codes) {
                for (int e = 0; e <= E; e++) for (u64 B : L[e]) {
                    u64 A = compose(F, B); int d = H.get(A);
                    if (d < 0 || d + e != best_overall) continue;
                    std::vector<int> rb = reconstruct(B, H), ra = reconstruct(A, H), w(rb.rbegin(), rb.rend());
                    w.insert(w.end(), ra.begin(), ra.end());
                    int nc = 0; for (int g : w) nc += GDESC[g][0] == 2;
                    minccx = std::min(minccx, nc); maxccx = std::max(maxccx, nc); nsplit++;
                    if (nw < 6) { printf("%s", nw ? ", " : ""); print_circuit(w); nw++; }
                }
            }
            printf("], \"n_split_witnesses\": %ld, \"ccx_range_among_witnesses\": [%d, %d]", nsplit, minccx, maxccx);
        }
        printf("}");
        firstq = false; fflush(stdout);
    }
    printf("]}\n");
    return 0;
}
