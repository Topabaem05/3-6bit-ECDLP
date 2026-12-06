// R6/W1a - exact minimum NCT gate count (library {X, CX, CCX}, 28 gates, unit cost) for an ARBITRARY 4-bit permutation
// with don't-cares, and emission of optimal (and near-optimal) witness circuits.
// Adapted from R4's bfs4_exact.cpp (same BFS layers + meet-in-the-middle; R4 file is not modified).
//
// Layers L_k = permutations whose optimal gate count is exactly k.  For a completed target F,
//   d(F) = min_{e<=E, B in L_e} ( e + d(F o B) ),   d(F o B) looked up in the stored ball of radius S,
// which decides d(F) exactly whenever d(F) <= S + E (every circuit of length <= S+E splits as (<=S) o (<=E)).
// All 28 gates are involutions, so B^-1 has the reversed circuit of B.
//
// Input (stdin): one target per line:  name  i0 i1 ... i10   (images of labels 0..10; labels 11..15 are don't-care)
// Usage: bfs4_dc S E slack maxwit_per_completion [nthreads]
// Output (stdout): JSON lines.  {"type":"summary",...} per target and {"type":"wit",...} per witness circuit.
// Witnesses are emitted for every EVEN completion whose optimum is <= global optimum + slack (odd completions are
// unreachable with this even-permutation library).  Gate format: ["X",t] ["CX",c,t] ["CCX",a,b,t] (time order).
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

using u64 = uint64_t;
static std::vector<std::array<uint8_t, 16>> GATES;
static std::vector<std::array<int, 4>> GDESC;  // {type 0=X 1=CX 2=CCX, a, b, t}

static inline u64 pack(const uint8_t* a) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)a[i] << (4 * i); return v; }
static inline uint8_t at(u64 p, int i) { return (p >> (4 * i)) & 15; }
static inline u64 gate_after(const std::array<uint8_t, 16>& g, u64 p) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)g[at(p, i)] << (4 * i); return v; }
static inline u64 compose(u64 F, u64 B) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)at(F, at(B, i)) << (4 * i); return v; }

static void make_gates() {
    auto add = [](auto f) { std::array<uint8_t, 16> g{}; for (int x = 0; x < 16; x++) g[x] = (uint8_t)f(x); GATES.push_back(g); };
    for (int q = 0; q < 4; q++) { add([q](int x) { return x ^ (1 << q); }); GDESC.push_back({0, q, -1, q}); }
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) { add([c, t](int x) { return x ^ (((x >> c) & 1) << t); }); GDESC.push_back({1, c, -1, t}); }
    for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (t != a && t != b) {
        add([a, b, t](int x) { return x ^ ((((x >> a) & 1) & ((x >> b) & 1)) << t); }); GDESC.push_back({2, a, b, t}); }
}

struct Hash {
    std::vector<u64> keys; std::vector<uint8_t> dist; u64 mask;
    explicit Hash(size_t n) { size_t cap = 1; while (cap < n * 2) cap <<= 1; keys.assign(cap, 0); dist.assign(cap, 255); mask = cap - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    void put(u64 k, uint8_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; keys[i] = k; dist[i] = d; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};

// all optimal gate sequences (time order) for P, capped
static void all_paths(u64 P, const Hash& H, std::vector<int>& cur, std::vector<std::vector<int>>& out, size_t cap) {
    if (out.size() >= cap) return;
    int k = H.get(P);
    if (k == 0) { out.emplace_back(cur.rbegin(), cur.rend()); return; }
    for (size_t g = 0; g < GATES.size(); g++) {
        u64 Q = gate_after(GATES[g], P);
        if (H.get(Q) == k - 1) { cur.push_back((int)g); all_paths(Q, H, cur, out, cap); cur.pop_back(); if (out.size() >= cap) return; }
    }
}
static std::string circ_json(const std::vector<int>& c) {
    std::ostringstream os; os << "[";
    for (size_t i = 0; i < c.size(); i++) {
        auto d = GDESC[c[i]]; if (i) os << ",";
        if (d[0] == 0) os << "[\"X\"," << d[1] << "]";
        else if (d[0] == 1) os << "[\"CX\"," << d[1] << "," << d[3] << "]";
        else os << "[\"CCX\"," << d[1] << "," << d[2] << "," << d[3] << "]";
    }
    os << "]"; return os.str();
}
static int perm_sign(const uint8_t* p) {
    bool seen[16] = {}; int sw = 0;
    for (int i = 0; i < 16; i++) if (!seen[i]) { int c = i, L = 0; while (!seen[c]) { seen[c] = true; c = p[c]; L++; } sw += L - 1; }
    return (sw % 2) ? -1 : 1;
}

int main(int argc, char** argv) {
    if (argc < 5) { fprintf(stderr, "usage: %s S E slack maxwit [nthreads] < targets\n", argv[0]); return 1; }
    int S = atoi(argv[1]), E = atoi(argv[2]), slack = atoi(argv[3]); size_t maxwit = (size_t)atol(argv[4]);
    int NT = argc > 5 ? atoi(argv[5]) : 8;
    int K = std::max(S, E);
    make_gates();
    auto t0 = std::chrono::steady_clock::now();
    std::vector<std::vector<u64>> L(K + 1);
    uint8_t idp[16]; for (int i = 0; i < 16; i++) idp[i] = i;
    L[0] = {pack(idp)};
    for (int k = 0; k < K; k++) {
        std::vector<u64> cand; cand.reserve(L[k].size() * GATES.size());
        for (u64 p : L[k]) for (auto& g : GATES) cand.push_back(gate_after(g, p));
        std::sort(cand.begin(), cand.end()); cand.erase(std::unique(cand.begin(), cand.end()), cand.end());
        std::vector<u64> tmp, nxt;
        std::set_difference(cand.begin(), cand.end(), L[k].begin(), L[k].end(), std::back_inserter(tmp));
        if (k >= 1) std::set_difference(tmp.begin(), tmp.end(), L[k - 1].begin(), L[k - 1].end(), std::back_inserter(nxt)); else nxt.swap(tmp);
        L[k + 1].swap(nxt);
    }
    size_t nstore = 0; for (int k = 0; k <= S; k++) nstore += L[k].size();
    Hash H(nstore);
    for (int k = 0; k <= S; k++) for (u64 p : L[k]) H.put(p, (uint8_t)k);
    std::vector<u64> ball; std::vector<uint8_t> balld;
    for (int e = 0; e <= E; e++) for (u64 B : L[e]) { ball.push_back(B); balld.push_back((uint8_t)e); }
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("{\"type\":\"bfs\",\"layers\":[");
    for (int k = 0; k <= K; k++) printf("%s%zu", k ? "," : "", L[k].size());
    printf("],\"sec\":%.1f,\"S\":%d,\"E\":%d}\n", tb, S, E); fflush(stdout);

    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::istringstream is(line); std::string name; is >> name;
        int img[11]; for (int i = 0; i < 11; i++) is >> img[i];
        std::vector<std::array<uint8_t, 16>> comps;
        int dc[5] = {11, 12, 13, 14, 15}; int im[5] = {11, 12, 13, 14, 15};
        do { std::array<uint8_t, 16> f{}; for (int i = 0; i < 11; i++) f[i] = (uint8_t)img[i]; for (int j = 0; j < 5; j++) f[dc[j]] = (uint8_t)im[j];
             if (perm_sign(f.data()) == 1) comps.push_back(f); } while (std::next_permutation(im, im + 5));
        auto tq = std::chrono::steady_clock::now();
        std::vector<int> best(comps.size(), 1000);
        std::atomic<size_t> nextc{0};
        auto worker = [&]() {
            size_t ci;
            while ((ci = nextc.fetch_add(1)) < comps.size()) {
                u64 F = pack(comps[ci].data()); int b = 1000;
                for (size_t i = 0; i < ball.size(); i++) { if (balld[i] >= b) break; int d = H.get(compose(F, ball[i])); if (d >= 0 && d + balld[i] < b) b = d + balld[i]; }
                best[ci] = b;
            }
        };
        std::vector<std::thread> th; for (int t = 0; t < NT; t++) th.emplace_back(worker); for (auto& t : th) t.join();
        int g = *std::min_element(best.begin(), best.end());
        int hist[64] = {}; for (int b : best) hist[b < 63 ? b : 63]++;
        double tqs = std::chrono::duration<double>(std::chrono::steady_clock::now() - tq).count();
        printf("{\"type\":\"summary\",\"name\":\"%s\",\"even_completions\":%zu,\"decides_up_to\":%d,\"min\":%d,\"sec\":%.1f,\"hist\":{",
               name.c_str(), comps.size(), S + E, g >= 1000 ? -1 : g, tqs);
        bool fh = true; for (int d = 0; d < 63; d++) if (hist[d]) { printf("%s\"%d\":%d", fh ? "" : ",", d, hist[d]); fh = false; }
        if (hist[63]) printf("%s\">%d\":%d", fh ? "" : ",", S + E, hist[63]);
        printf("},\"per_completion\":[");
        for (size_t ci = 0; ci < comps.size(); ci++) { printf("%s{\"c\":[%d,%d,%d,%d,%d],\"d\":%d}", ci ? "," : "", comps[ci][11], comps[ci][12], comps[ci][13], comps[ci][14], comps[ci][15], best[ci] >= 1000 ? -1 : best[ci]); }
        printf("]}\n"); fflush(stdout);
        if (g >= 1000) continue;
        // witnesses
        std::mutex mu;
        nextc = 0;
        auto wworker = [&]() {
            size_t ci;
            while ((ci = nextc.fetch_add(1)) < comps.size()) {
                if (best[ci] > g + slack || best[ci] >= 1000) continue;
                u64 F = pack(comps[ci].data()); int b = best[ci];
                std::vector<std::string> outl; size_t nw = 0;
                for (size_t i = 0; i < ball.size() && nw < maxwit; i++) {
                    if (balld[i] > b) break;
                    u64 A = compose(F, ball[i]); int d = H.get(A);
                    if (d < 0 || d + balld[i] != b) continue;
                    std::vector<std::vector<int>> pa, pb; std::vector<int> cur;
                    all_paths(A, H, cur, pa, 64); cur.clear(); all_paths(ball[i], H, cur, pb, 64);
                    for (auto& rb : pb) for (auto& ra : pa) {
                        if (nw >= maxwit) break;
                        std::vector<int> w(rb.rbegin(), rb.rend()); w.insert(w.end(), ra.begin(), ra.end());
                        std::ostringstream os;
                        os << "{\"type\":\"wit\",\"name\":\"" << name << "\",\"c\":[" << (int)comps[ci][11] << "," << (int)comps[ci][12] << "," << (int)comps[ci][13] << "," << (int)comps[ci][14] << "," << (int)comps[ci][15]
                           << "],\"len\":" << w.size() << ",\"gates\":" << circ_json(w) << "}";
                        outl.push_back(os.str()); nw++;
                    }
                }
                std::lock_guard<std::mutex> lk(mu);
                for (auto& s : outl) printf("%s\n", s.c_str());
                fflush(stdout);
            }
        };
        std::vector<std::thread> th2; for (int t = 0; t < NT; t++) th2.emplace_back(wworker); for (auto& t : th2) t.join();
    }
    return 0;
}
