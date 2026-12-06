// coresearch.cpp (R6 / W1b) -- exhaustive weighted search for the cheapest controlled 11-cycle "inner core".
//
// Model. One control qubit c and a 4-bit register. A circuit is a sequence of
//   * uncontrolled register gates g (CX / CCX of all polarities, cost per register cost model, X free), and
//   * controlled gates: CX(c->b) [register factor X_b], CCX(c,bi->bj) [factor CX(bi->bj), both polarities of bi],
//     optional C3X(c,bi,bj->bk) [factor CCX], each also with NEGATIVE control polarity on c (fires on c=0).
// With A = action on the c=0 branch and B = action on the c=1 branch, the block is c-D up to the outer uncontrolled
// relabelings sigma/tau (absorbed in L-conj), with D = A^-1 B.  The state that determines all future possibilities is
// M = B A^-1 (expressed in the current frame):
//     uncontrolled g:          M -> g M g^-1          (conjugation; never changes the cycle type)
//     controlled h on c=1:     M -> h M
//     controlled h on c=0:     M -> M h
// Goal: M has an 11-cycle (then D = A^-1 M A is an 11-cycle on 11 basis states + a permutation of the other 5).
// X gates are free, so states are classes under X-conjugation.  Dijkstra by cost levels -> exact minimum in the model.
//
// Build: clang++ -O3 -std=c++17 -mcpu=native -o out/coresearch src/coresearch.cpp
// Usage: coresearch <costfile> <maxcost> <extra_levels> [threads]
//   costfile lines: "CX i j w", "CCX a b t w" (register model, unordered a<b),
//                   "CCX_C i j w" (controlled CCX(c,i->j)), "CX_C b w" (controlled X on b), "C3X_C a b t w" (optional)
// Output (stdout JSON): layer sizes, minimum cost, and witnesses (move sequences) for all goal classes found in the
// first <extra_levels>+1 goal levels (capped).
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
#include <arm_neon.h>
using u64 = uint64_t;
using std::vector;

struct Move { int kind; /*0 conj, 1 left, 2 right*/ int cost; uint8_t tab[16]; char desc[64]; };
static vector<Move> MOVES;
static uint8x16_t XIDX[16];
static inline uint8x16_t unpack(u64 P) { uint8_t b[16]; for (int i = 0; i < 16; i++) b[i] = (P >> (4 * i)) & 15; return vld1q_u8(b); }
static inline u64 pack(uint8x16_t v) { uint8_t b[16]; vst1q_u8(b, v); u64 r = 0; for (int i = 0; i < 16; i++) r |= (u64)b[i] << (4 * i); return r; }
static inline __uint128_t as128(uint8x16_t v) { __uint128_t r; memcpy(&r, &v, 16); return r; }
// canonical under X-conjugation: min_m X_m M X_m ; (X_m M X_m)(i) = M(i^m)^m
static inline uint8x16_t canon(uint8x16_t p) {
    uint8x16_t best = p; __uint128_t bk = as128(p);
    for (int m = 1; m < 16; m++) { uint8x16_t q = veorq_u8(vqtbl1q_u8(p, XIDX[m]), vdupq_n_u8(m)); __uint128_t k = as128(q); if (k < bk) { bk = k; best = q; } }
    return best;
}
static inline uint8x16_t apply_move(const Move& mv, uint8x16_t M) {
    uint8x16_t g = vld1q_u8(mv.tab);
    if (mv.kind == 0) return vqtbl1q_u8(g, vqtbl1q_u8(M, g));   // g o M o g   (g involution)
    if (mv.kind == 1) return vqtbl1q_u8(g, M);                    // h o M
    return vqtbl1q_u8(M, g);                                      // M o h
}
static bool has11(u64 P) {
    bool seen[16] = {};
    for (int i = 0; i < 16; i++) if (!seen[i]) { int c = i, L = 0; while (!seen[c]) { seen[c] = true; c = (P >> (4 * c)) & 15; L++; } if (L == 11) return true; }
    return false;
}
struct Hash {
    vector<u64> keys; vector<uint8_t> dist; u64 mask; size_t n = 0;
    void init(size_t cap) { keys.assign(cap, 0); dist.assign(cap, 255); mask = cap - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    bool put(u64 k, uint8_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; if (keys[i] == k) return false; keys[i] = k; dist[i] = d; n++; return true; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};
static Hash HS;
static const u64 IDENT = 0xFEDCBA9876543210ULL;

static void addmove(int kind, int cost, auto f, const char* desc) {
    Move m; m.kind = kind; m.cost = cost; for (int x = 0; x < 16; x++) m.tab[x] = (uint8_t)f(x); snprintf(m.desc, sizeof m.desc, "%s", desc); MOVES.push_back(m);
}
static void load(const char* path) {
    FILE* f = fopen(path, "r"); if (!f) { perror(path); exit(1); }
    char line[256];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#' || line[0] == '\n') continue;
        char ty[16]; int a = -1, b = -1, c = -1, d = -1;
        int n = sscanf(line, "%15s %d %d %d %d", ty, &a, &b, &c, &d);
        char desc[64];
        if (!strcmp(ty, "CX") && n >= 4) {
            if (c >= 250) continue;
            snprintf(desc, 64, "U:CX(%d,%d)", a, b);
            addmove(0, c, [=](int x) { return x ^ (((x >> a) & 1) << b); }, desc);
        } else if (!strcmp(ty, "CCX") && n >= 5) {
            if (d >= 250) continue;
            for (int pa = 0; pa < 2; pa++) for (int pb = 0; pb < 2; pb++) {
                snprintf(desc, 64, "U:CCX(%d%s,%d%s,%d)", a, pa ? "" : "'", b, pb ? "" : "'", c);
                addmove(0, d, [=](int x) { return x ^ (((((x >> a) & 1) == pa) && (((x >> b) & 1) == pb)) << c); }, desc);
            }
        } else if (!strcmp(ty, "CX_C") && n >= 3) {
            if (b >= 250) continue;
            for (int k = 1; k <= 2; k++) { snprintf(desc, 64, "%s:CX(c,%d)", k == 1 ? "C1" : "C0", a); addmove(k, b, [=](int x) { return x ^ (1 << a); }, desc); }
        } else if (!strcmp(ty, "CCX_C") && n >= 4) {   // CCX(c, a -> b)
            if (c >= 250) continue;
            for (int pa = 0; pa < 2; pa++) for (int k = 1; k <= 2; k++) {
                snprintf(desc, 64, "%s:CCX(c,%d%s,%d)", k == 1 ? "C1" : "C0", a, pa ? "" : "'", b);
                addmove(k, c, [=](int x) { return x ^ ((((x >> a) & 1) == pa) << b); }, desc);
            }
        } else if (!strcmp(ty, "C3X_C") && n >= 5) {   // C3X(c, a, b -> t)
            if (d >= 250) continue;
            for (int pa = 0; pa < 2; pa++) for (int pb = 0; pb < 2; pb++) for (int k = 1; k <= 2; k++) {
                snprintf(desc, 64, "%s:C3X(c,%d%s,%d%s,%d)", k == 1 ? "C1" : "C0", a, pa ? "" : "'", b, pb ? "" : "'", c);
                addmove(k, d, [=](int x) { return x ^ (((((x >> a) & 1) == pa) && (((x >> b) & 1) == pb)) << c); }, desc);
            }
        }
    }
    fclose(f);
}

int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "usage: coresearch costfile maxcost extra_levels [threads]\n"); return 1; }
    for (int m = 0; m < 16; m++) { uint8_t b[16]; for (int i = 0; i < 16; i++) b[i] = i ^ m; XIDX[m] = vld1q_u8(b); }
    load(argv[1]);
    int maxc = atoi(argv[2]), extra = atoi(argv[3]); int nth = argc > 4 ? atoi(argv[4]) : 12;
    auto t0 = std::chrono::steady_clock::now();
    vector<vector<u64>> L(maxc + 1);
    HS.init((size_t)1 << 22);
    u64 s0 = pack(canon(unpack(IDENT)));
    L[0] = {s0}; HS.put(s0, 0);
    int first_goal = -1; vector<std::pair<int, u64>> goals;
    printf("{\"moves\": %zu, \"layers\": [1", MOVES.size());
    for (int c = 1; c <= maxc; c++) {
        vector<std::pair<int, int>> srcs;
        for (int mi = 0; mi < (int)MOVES.size(); mi++) { int l = c - MOVES[mi].cost; if (l >= 0 && !L[l].empty()) srcs.push_back({l, mi}); }
        vector<vector<u64>> parts(nth);
        auto work = [&](int tid) {
            auto& out = parts[tid];
            for (auto [l, mi] : srcs) {
                const auto& Lv = L[l]; size_t n = Lv.size(), lo = n * tid / nth, hi = n * (tid + 1) / nth;
                for (size_t i = lo; i < hi; i++) { u64 q = pack(canon(apply_move(MOVES[mi], unpack(Lv[i])))); if (HS.get(q) < 0) out.push_back(q); }
            }
            std::sort(out.begin(), out.end()); out.erase(std::unique(out.begin(), out.end()), out.end());
        };
        vector<std::thread> th; for (int t = 0; t < nth; t++) th.emplace_back(work, t); for (auto& t : th) t.join();
        vector<u64> all; for (auto& p : parts) { all.insert(all.end(), p.begin(), p.end()); vector<u64>().swap(p); }
        std::sort(all.begin(), all.end()); all.erase(std::unique(all.begin(), all.end()), all.end());
        if ((HS.n + all.size()) * 2 > HS.keys.size()) {
            size_t nc = HS.keys.size(); while ((HS.n + all.size()) * 2 > nc) nc <<= 1;
            Hash H2; H2.init(nc); for (size_t i = 0; i < HS.keys.size(); i++) if (HS.keys[i]) H2.put(HS.keys[i], HS.dist[i]); HS = std::move(H2);
        }
        size_t ng = 0;
        for (u64 q : all) { HS.put(q, (uint8_t)c); if (has11(q)) { ng++; if (goals.size() < 200000) goals.push_back({c, q}); } }
        L[c].swap(all);
        printf(", %zu", L[c].size()); fflush(stdout);
        fprintf(stderr, "level %d: %zu states, %zu goal (%.1fs)\n", c, L[c].size(), ng, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        if (ng && first_goal < 0) first_goal = c;
        if (first_goal >= 0 && c >= first_goal + extra) { maxc = c; break; }
    }
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("], \"sec\": %.1f, \"searched_up_to\": %d, \"min_cost\": %d, \"goals\": [\n", tb, maxc, first_goal);
    // reconstruct witnesses: backward search on actual states
    size_t nout = 0;
    for (auto [c, q] : goals) {
        if (nout >= 400) break;
        // backtrack from canonical q at cost c
        vector<int> back; vector<u64> chain{q}; u64 cur = q; int k = c; bool fail = false;
        while (k > 0) {
            bool ok = false;
            for (int mi = 0; mi < (int)MOVES.size() && !ok; mi++) {
                const Move& mv = MOVES[mi]; if (mv.cost > k) continue;
                // predecessor P with apply(mv, P) ~ cur.  Try all X-conjugates of cur (16) and invert the move.
                for (int m = 0; m < 16 && !ok; m++) {
                    uint8x16_t C = unpack(cur); C = veorq_u8(vqtbl1q_u8(C, XIDX[m]), vdupq_n_u8(m));
                    uint8x16_t g = vld1q_u8(mv.tab), P;
                    if (mv.kind == 0) P = vqtbl1q_u8(g, vqtbl1q_u8(C, g));
                    else if (mv.kind == 1) P = vqtbl1q_u8(g, C);
                    else P = vqtbl1q_u8(C, g);
                    u64 Pc = pack(canon(P));
                    if (HS.get(Pc) == k - mv.cost) { back.push_back(mi); cur = Pc; chain.push_back(Pc); k -= mv.cost; ok = true; }
                }
            }
            if (!ok) { fail = true; break; }
        }
        printf("%s{\"cost\": %d, \"M\": \"%016llx\", \"moves\": [", nout ? ",\n" : "", c, (unsigned long long)q);
        for (int i = (int)back.size() - 1; i >= 0; i--) printf("\"%s\"%s", MOVES[back[i]].desc, i ? ", " : "");
        printf("], \"chain\": [");
        for (int i = (int)chain.size() - 1; i >= 0; i--) printf("\"%016llx\"%s", (unsigned long long)chain[i], i ? ", " : "");
        printf("]%s}", fail ? ", \"reconstruct_failed\": true" : "");
        nout++;
    }
    printf("\n], \"n_goal_classes_recorded\": %zu}\n", goals.size());
    return 0;
}
