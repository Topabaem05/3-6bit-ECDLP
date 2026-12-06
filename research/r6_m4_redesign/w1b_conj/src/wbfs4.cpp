// wbfs4.cpp  (R6 / W1b)  -- exact WEIGHTED synthesis of 4-bit reversible permutations with don't-cares.
//
// Adapted from ../../r4_subblock_math/bfs4_exact.cpp (unit-cost BFS + meet-in-the-middle) to
//   * per-gate integer costs (a "register cost model": X = 0, CX(i->j) = cx[i][j], CCX(a,b->t) = ccx[t][{a,b}]),
//   * all control polarities of CCX (X gates are free, so we work on classes  X_b . P . X_a ),
//   * arbitrary target permutations with don't-cares (all completions are tried, odd ones are skipped because
//     every gate of the library is an even permutation of the 16 basis states),
//   * emission of an optimal circuit (gate list in time order, incl. the free X masks).
//
// Exactness: Dijkstra over classes gives exact distances d(P) <= S. A query F is answered by
//   d(F) = min_{B: d(B) <= E} d(B) + d(F o B)          (meet in the middle, B enumerated over all class elements)
// which is exact for every value <= S + E - wmax + 1 (split an optimal circuit at the last gate boundary whose prefix
// cost is <= E; the suffix then costs <= S).  Larger values are reported as lower bounds ("> decided").
//
// Build: clang++ -O3 -std=c++17 -march=native -o out/wbfs4 src/wbfs4.cpp
// Usage: wbfs4 <costfile> <S> <E> < queries
//   costfile: 12 lines "CX i j cost" and 12 lines "CCX a b t cost" (unordered controls a<b), '#' comments.
//   query line: "Q <name> f0 ... f15"   with -1 = don't care input (its image is any unused value)
//   also:       "DUMP <K> <path>"       binary dump of all classes with d <= K  (u64 canonical code, u8 cost)
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
#include <arm_neon.h>
#include <atomic>

using u64 = uint64_t;
using std::vector;

struct Gate { int type; int a, b, t, pa, pb; int cost; uint8_t tab[16]; };
static vector<Gate> GATES;
static int WMAX = 0;

static inline uint8x16_t unpack(u64 P) {
    uint8_t b[16]; for (int i = 0; i < 16; i++) b[i] = (P >> (4 * i)) & 15; return vld1q_u8(b);
}
static inline u64 pack(uint8x16_t v) {
    uint8_t b[16]; vst1q_u8(b, v); u64 r = 0; for (int i = 0; i < 16; i++) r |= (u64)b[i] << (4 * i); return r;
}
static uint8x16_t XIDX[16];
static void init_xidx() { for (int a = 0; a < 16; a++) { uint8_t b[16]; for (int i = 0; i < 16; i++) b[i] = i ^ a; XIDX[a] = vld1q_u8(b); } }
static inline __uint128_t as128(uint8x16_t v) { __uint128_t r; memcpy(&r, &v, 16); return r; }
// kappa: canonical representative of the class {X_c P X_a}: min over a of L(P X_a), L = left-normalise P(0)=0.
static inline uint8x16_t kappa_v(uint8x16_t p) {
    uint8x16_t best = vdupq_n_u8(0xFF); __uint128_t bk = ~(__uint128_t)0;
    for (int a = 0; a < 16; a++) {
        uint8x16_t q = vqtbl1q_u8(p, XIDX[a]);
        q = veorq_u8(q, vdupq_n_u8(vgetq_lane_u8(q, 0)));
        __uint128_t k = as128(q);
        if (k < bk) { bk = k; best = q; }
    }
    return best;
}
static inline u64 kappa(u64 P) { return pack(kappa_v(unpack(P))); }
static inline uint8x16_t gate_after(const Gate& g, uint8x16_t p) { return vqtbl1q_u8(vld1q_u8(g.tab), p); }
static inline u64 compose(u64 F, u64 B) { // (F o B)[i] = F[B[i]]
    return pack(vqtbl1q_u8(unpack(F), unpack(B)));
}
static inline u64 inverse(u64 P) { u64 r = 0; for (int i = 0; i < 16; i++) r |= (u64)i << (4 * ((P >> (4 * i)) & 15)); return r; }
static inline u64 xmask_perm(int m) { u64 r = 0; for (int i = 0; i < 16; i++) r |= (u64)(i ^ m) << (4 * i); return r; }
static const u64 IDENT = 0xFEDCBA9876543210ULL;

struct Hash {
    vector<u64> keys; vector<uint8_t> dist; u64 mask; size_t n = 0;
    void init(size_t cap_pow2) { keys.assign(cap_pow2, 0); dist.assign(cap_pow2, 255); mask = cap_pow2 - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    // returns true if inserted (new)
    bool put(u64 k, uint8_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; if (keys[i] == k) return false; keys[i] = k; dist[i] = d; n++; return true; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};
static Hash H;
static vector<vector<u64>> LAYER;  // LAYER[c] = sorted canonical classes with exact distance c

static void make_gates(const char* costfile) {
    int cx[4][4]; int ccx[4][4][4];
    for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) { cx[i][j] = -1; for (int k = 0; k < 4; k++) ccx[i][j][k] = -1; }
    FILE* f = fopen(costfile, "r"); if (!f) { perror("costfile"); exit(1); }
    char line[256];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#' || line[0] == '\n') continue;
        char ty[8]; int a, b, c, d;
        if (sscanf(line, "%7s %d %d %d %d", ty, &a, &b, &c, &d) >= 4) {
            if (!strcmp(ty, "CX")) { cx[a][b] = c; }
            else if (!strcmp(ty, "CCX")) { ccx[std::min(a, b)][std::max(a, b)][c] = d; }
        }
    }
    fclose(f);
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) {
        if (cx[c][t] < 0) { fprintf(stderr, "missing CX %d %d\n", c, t); exit(1); }
        if (cx[c][t] >= 250) continue;
        Gate g{1, c, -1, t, 1, 1, cx[c][t], {}};
        for (int x = 0; x < 16; x++) g.tab[x] = x ^ (((x >> c) & 1) << t);
        GATES.push_back(g);
    }
    for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) for (int t = 0; t < 4; t++) if (t != a && t != b) {
        int w = ccx[a][b][t]; if (w < 0) { fprintf(stderr, "missing CCX %d %d %d\n", a, b, t); exit(1); }
        if (w >= 250) continue;
        for (int pa = 0; pa < 2; pa++) for (int pb = 0; pb < 2; pb++) {
            Gate g{2, a, b, t, pa, pb, w, {}};
            for (int x = 0; x < 16; x++) g.tab[x] = x ^ (((((x >> a) & 1) == pa) && (((x >> b) & 1) == pb)) << t);
            GATES.push_back(g);
        }
    }
    for (auto& g : GATES) WMAX = std::max(WMAX, g.cost);
}

static void build(int S, int nthreads) {
    LAYER.assign(S + 1, {});
    LAYER[0] = {kappa(IDENT)};
    size_t total = 1, cap = 1; while (cap < (size_t)1 << 20) cap <<= 1;
    // capacity grows by rebuild if needed
    H.init((size_t)1 << 24);
    H.put(LAYER[0][0], 0);
    for (int c = 1; c <= S; c++) {
        vector<vector<u64>> parts(nthreads);
        // gather work items (source layer, gate)
        vector<std::pair<int, int>> srcs;  // (layer, gate)
        for (int gi = 0; gi < (int)GATES.size(); gi++) { int l = c - GATES[gi].cost; if (l >= 0 && !LAYER[l].empty()) srcs.push_back({l, gi}); }
        auto work = [&](int tid) {
            auto& out = parts[tid];
            for (auto [l, gi] : srcs) {
                const auto& Lv = LAYER[l]; size_t n = Lv.size();
                size_t lo = n * tid / nthreads, hi = n * (tid + 1) / nthreads;
                const Gate& g = GATES[gi];
                for (size_t i = lo; i < hi; i++) {
                    u64 q = pack(kappa_v(gate_after(g, unpack(Lv[i]))));
                    if (H.get(q) < 0) out.push_back(q);
                }
            }
            std::sort(out.begin(), out.end()); out.erase(std::unique(out.begin(), out.end()), out.end());
        };
        vector<std::thread> th; for (int t = 0; t < nthreads; t++) th.emplace_back(work, t); for (auto& t : th) t.join();
        vector<u64> all; size_t tot = 0; for (auto& p : parts) tot += p.size(); all.reserve(tot);
        for (auto& p : parts) { all.insert(all.end(), p.begin(), p.end()); vector<u64>().swap(p); }
        std::sort(all.begin(), all.end()); all.erase(std::unique(all.begin(), all.end()), all.end());
        // grow hash if needed
        if ((H.n + all.size()) * 2 > H.keys.size()) {
            size_t ncap = H.keys.size(); while ((H.n + all.size()) * 2 > ncap) ncap <<= 1;
            Hash H2; H2.init(ncap);
            for (size_t i = 0; i < H.keys.size(); i++) if (H.keys[i]) H2.put(H.keys[i], H.dist[i]);
            H = std::move(H2);
        }
        for (u64 q : all) H.put(q, (uint8_t)c);
        LAYER[c].swap(all);
        total += LAYER[c].size();
        fprintf(stderr, "layer %d: %zu (total %zu)\n", c, LAYER[c].size(), total);
    }
}

// Exact reconstruction on ACTUAL permutations.  Returns ops in time order: op >= 0 gate index, op < 0 X-mask (-1-mask).
// Product of the returned ops equals T exactly (T must have d(kappa(T)) <= S).
static vector<int> reconstruct(u64 T) {
    int k = H.get(kappa(T)); vector<int> back; u64 Q = T;
    if (k < 0) { fprintf(stderr, "reconstruct: not in ball\n"); exit(2); }
    while (k > 0) {
        bool ok = false;
        for (size_t gi = 0; gi < GATES.size() && !ok; gi++) {
            int w = GATES[gi].cost; if (w > k) continue;
            for (int c = 0; c < 16 && !ok; c++) {
                u64 Qp = compose(pack(vld1q_u8(GATES[gi].tab)), compose(xmask_perm(c), Q));  // Q = X_c o g o Qp
                if (H.get(kappa(Qp)) == k - w) { back.push_back(-1 - c); back.push_back((int)gi); Q = Qp; k -= w; ok = true; }
            }
        }
        if (!ok) { fprintf(stderr, "reconstruct failed\n"); exit(2); }
    }
    // Q is now a translation X_m
    int m = (int)(Q & 15);
    if (Q != xmask_perm(m)) { fprintf(stderr, "reconstruct: residual not a translation\n"); exit(2); }
    vector<int> ops; ops.push_back(-1 - m);
    for (int i = (int)back.size() - 1; i >= 0; i--) ops.push_back(back[i]);
    return ops;
}
static u64 apply_ops(const vector<int>& ops) {
    uint8x16_t p = unpack(IDENT);
    for (int o : ops) { if (o >= 0) p = gate_after(GATES[o], p); else p = vqtbl1q_u8(unpack(xmask_perm(-1 - o)), p); }
    return pack(p);
}
static void print_ops(FILE* o, const vector<int>& ops) {
    fprintf(o, "["); bool first = true; auto sep = [&]() { if (!first) fprintf(o, ","); first = false; };
    for (int op : ops) {
        if (op < 0) { int m = -1 - op; for (int q = 0; q < 4; q++) if (m >> q & 1) { sep(); fprintf(o, "[\"X\",%d]", q); } continue; }
        const Gate& g = GATES[op]; sep();
        if (g.type == 1) fprintf(o, "[\"CX\",%d,%d]", g.a, g.t);
        else fprintf(o, "[\"CCX\",%d,%d,%d,%d,%d]", g.a, g.b, g.t, g.pa, g.pb);
    }
    fprintf(o, "]");
}
static int perm_sign(u64 P) {
    bool seen[16] = {}; int sw = 0;
    for (int i = 0; i < 16; i++) if (!seen[i]) { int c = i, L = 0; while (!seen[c]) { seen[c] = true; c = (P >> (4 * c)) & 15; L++; } sw += L - 1; }
    return (sw & 1) ? -1 : 1;
}

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "usage: %s costfile S E [threads]\n", argv[0]); return 1; }
    init_xidx();
    make_gates(argv[1]);
    int S = atoi(argv[2]), E = atoi(argv[3]); int nth = argc > 4 ? atoi(argv[4]) : 12; bool nocirc = argc > 5 && !strcmp(argv[5], "nocirc");
    auto t0 = std::chrono::steady_clock::now();
    build(S, nth);
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    int decided = std::max(S, S + E - WMAX + 1);
    printf("{\"gates\": %zu, \"wmax\": %d, \"S\": %d, \"E\": %d, \"decides_up_to\": %d, \"build_sec\": %.2f, \"layers\": [", GATES.size(), WMAX, S, E, decided, tb);
    for (int c = 0; c <= S; c++) printf("%s%zu", c ? ", " : "", LAYER[c].size());
    printf("], \"results\": [\n");
    fflush(stdout);
    // ---- queries: "Q name f0..f15 [UB]" ; processed in parallel, printed in input order
    struct Qry { std::string name; int f[16]; int ub; std::string out; };
    vector<Qry> qs;
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        if (line[0] != 'Q') continue;
        Qry q; char name[256]; int off = 0;
        if (sscanf(line + 1, "%255s%n", name, &off) < 1) continue;
        q.name = name; char* p = line + 1 + off;
        for (int i = 0; i < 16; i++) q.f[i] = (int)strtol(p, &p, 10);
        char* p2; long ub = strtol(p, &p2, 10); q.ub = (p2 != p) ? (int)ub : 1000;
        qs.push_back(q);
    }
    std::atomic<size_t> next{0};
    auto worker = [&]() {
        while (true) {
            size_t qi = next++; if (qi >= qs.size()) break;
            Qry& Q = qs[qi]; const int* f = Q.f;
            auto tq = std::chrono::steady_clock::now();
            bool used[16] = {}; vector<int> dcin, dcout;
            for (int i = 0; i < 16; i++) if (f[i] >= 0) used[f[i]] = true; else dcin.push_back(i);
            for (int v = 0; v < 16; v++) if (!used[v]) dcout.push_back(v);
            vector<int> imgs = dcout; std::sort(imgs.begin(), imgs.end());
            vector<u64> comps; int nodd = 0;
            do {
                u64 F = 0; int fi[16]; memcpy(fi, f, sizeof fi);
                for (size_t j = 0; j < dcin.size(); j++) fi[dcin[j]] = imgs[j];
                for (int i = 0; i < 16; i++) F |= (u64)fi[i] << (4 * i);
                if (perm_sign(F) != 1) { nodd++; continue; }
                comps.push_back(F);
            } while (std::next_permutation(imgs.begin(), imgs.end()));
            int best = Q.ub; u64 bestF = 0, bestB = 0; bool found = false;
            for (u64 F : comps) { int d = H.get(kappa(F)); if (d >= 0 && d < best) { best = d; bestF = F; found = true; } }
            if (best > S && E > 0) {
                for (int e = 1; e <= E && e < best; e++)
                    for (u64 Bc : LAYER[e]) for (int c = 0; c < 16; c++) {
                        u64 B = compose(xmask_perm(c), Bc);
                        for (u64 F : comps) {
                            int d = H.get(kappa(compose(F, B)));
                            if (d >= 0 && d + e < best) { best = d + e; bestF = F; bestB = B; found = true; }
                        }
                    }
            }
            double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - tq).count();
            char buf[512];
            if (!found) {
                // nothing below min(ub, decided+1)
                int lb = std::min(Q.ub, decided + 1);
                snprintf(buf, sizeof buf, "{\"name\": \"%s\", \"cost\": null, \"lower_bound\": %d, \"ub_given\": %d, \"sec\": %.2f}", Q.name.c_str(), lb, Q.ub, sec);
                Q.out = buf; continue;
            }
            snprintf(buf, sizeof buf, "{\"name\": \"%s\", \"cost\": %d, \"exact\": %s, \"sec\": %.2f, \"target\": \"%016llx\"", Q.name.c_str(), best,
                     best <= decided ? "true" : "false", sec, (unsigned long long)bestF);
            Q.out = buf;
            if (!nocirc) {
                vector<int> ops;
                if (bestB == 0) ops = reconstruct(bestF);
                else { ops = reconstruct(inverse(bestB)); auto oa = reconstruct(compose(bestF, bestB)); ops.insert(ops.end(), oa.begin(), oa.end()); }
                if (apply_ops(ops) != bestF) { fprintf(stderr, "witness check failed for %s\n", Q.name.c_str()); exit(3); }
                int ccost = 0; for (int op : ops) if (op >= 0) ccost += GATES[op].cost;
                if (ccost != best) { fprintf(stderr, "witness cost mismatch %d vs %d\n", ccost, best); exit(3); }
                char* mb = nullptr; size_t ms = 0; FILE* mf = open_memstream(&mb, &ms);
                fprintf(mf, ", \"circuit\": "); print_ops(mf, ops); fclose(mf);
                Q.out += mb; free(mb);
            }
            Q.out += "}";
        }
    };
    {
        vector<std::thread> th; for (int t = 0; t < nth; t++) th.emplace_back(worker); for (auto& t : th) t.join();
    }
    for (size_t i = 0; i < qs.size(); i++) printf("%s%s", i ? ",\n" : "", qs[i].out.c_str());
    printf("\n]}\n");
    return 0;
}
