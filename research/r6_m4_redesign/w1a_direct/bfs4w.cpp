// R6/W1a - WEIGHTED exact synthesis of 4-bit permutations with don't-cares over the NCT library {X, CX, CCX}.
// Gate weights (integers) are given on the command line, e.g. the all-to-all CZ cost of the gate when it is
// additionally controlled by the stage control qubit: c-X = CX (1), c-CX = CCX (6), c-CCX = C3X (14).
//
// Dijkstra (bucket queue) from the identity gives the exact weighted distance w(P) for every P with w(P) <= R.
// Meet in the middle: for a completed target F,  w(F) = min_{B: w(B) <= E} ( w(B) + w(F o B) ),  w(F o B) <= R,
// which is EXACT for every F with w(F) <= R + E - maxw + 1 (split any circuit after its longest prefix of weight <= E).
// Gates are involutions, so B^-1 has the reversed circuit of B.
//
// Input (stdin): lines "name i0 ... i10" (labels 11..15 don't-care).
// Usage: bfs4w wX wCX wCCX R E slack maxwit [nthreads]
// Output: JSON lines (type bfs / summary / wit), witnesses for even completions with w(F) <= min + slack.
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

using u64 = uint64_t;
static std::vector<std::array<uint8_t, 16>> GATES;
static std::vector<std::array<int, 4>> GDESC;
static std::vector<int> GW;

static inline u64 pack(const uint8_t* a) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)a[i] << (4 * i); return v; }
static inline uint8_t at(u64 p, int i) { return (p >> (4 * i)) & 15; }
static inline u64 gate_after(const std::array<uint8_t, 16>& g, u64 p) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)g[at(p, i)] << (4 * i); return v; }
static inline u64 compose(u64 F, u64 B) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)at(F, at(B, i)) << (4 * i); return v; }

static void make_gates(int wx, int wcx, int wccx) {
    auto add = [](auto f) { std::array<uint8_t, 16> g{}; for (int x = 0; x < 16; x++) g[x] = (uint8_t)f(x); GATES.push_back(g); };
    for (int q = 0; q < 4; q++) { add([q](int x) { return x ^ (1 << q); }); GDESC.push_back({0, q, -1, q}); GW.push_back(wx); }
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) { add([c, t](int x) { return x ^ (((x >> c) & 1) << t); }); GDESC.push_back({1, c, -1, t}); GW.push_back(wcx); }
    for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (t != a && t != b) {
        add([a, b, t](int x) { return x ^ ((((x >> a) & 1) & ((x >> b) & 1)) << t); }); GDESC.push_back({2, a, b, t}); GW.push_back(wccx); }
}

struct Hash {
    std::vector<u64> keys; std::vector<uint8_t> dist; u64 mask; size_t n = 0;
    explicit Hash(size_t cap_pow2) { keys.assign(cap_pow2, 0); dist.assign(cap_pow2, 255); mask = cap_pow2 - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    // returns true if inserted / improved
    bool relax(u64 k, uint8_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; if (!keys[i]) { keys[i] = k; dist[i] = d; n++; return true; } if (d < dist[i]) { dist[i] = d; return true; } return false; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};

static void all_paths(u64 P, const Hash& H, std::vector<int>& cur, std::vector<std::vector<int>>& out, size_t cap) {
    if (out.size() >= cap) return;
    int k = H.get(P);
    if (k == 0) { out.emplace_back(cur.rbegin(), cur.rend()); return; }
    for (size_t g = 0; g < GATES.size(); g++) {
        u64 Q = gate_after(GATES[g], P);
        if (H.get(Q) == k - GW[g]) { cur.push_back((int)g); all_paths(Q, H, cur, out, cap); cur.pop_back(); if (out.size() >= cap) return; }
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
    if (argc < 8) { fprintf(stderr, "usage: %s wX wCX wCCX R E slack maxwit [nthreads] < targets\n", argv[0]); return 1; }
    int wx = atoi(argv[1]), wcx = atoi(argv[2]), wccx = atoi(argv[3]);
    int R = atoi(argv[4]), E = atoi(argv[5]), slack = atoi(argv[6]); size_t maxwit = (size_t)atol(argv[7]);
    int NT = argc > 8 ? atoi(argv[8]) : 8;
    make_gates(wx, wcx, wccx);
    int maxw = std::max(wx, std::max(wcx, wccx));
    auto t0 = std::chrono::steady_clock::now();
    // Dijkstra with buckets 0..R
    std::vector<std::vector<u64>> bucket(R + 1);
    uint8_t idp[16]; for (int i = 0; i < 16; i++) idp[i] = i;
    u64 I = pack(idp);
    size_t cap = 1 << 20;
    Hash* H = new Hash(cap);
    bucket[0].push_back(I); H->relax(I, 0);
    std::vector<size_t> nlev(R + 1, 0);
    for (int d = 0; d <= R; d++) {
        // index loop: zero-weight gates push into the bucket being processed
        std::vector<u64> done;
        for (size_t bi = 0; bi < bucket[d].size(); bi++) {
            u64 p = bucket[d][bi];
            if (H->get(p) != d) continue;  // stale
            nlev[d]++;
            for (size_t g = 0; g < GATES.size(); g++) {
                int nd = d + GW[g]; if (nd > R) continue;
                u64 q = gate_after(GATES[g], p);
                if (H->n * 2 > H->keys.size()) {  // grow
                    Hash* H2 = new Hash(H->keys.size() * 2);
                    for (size_t i = 0; i < H->keys.size(); i++) if (H->keys[i]) H2->relax(H->keys[i], H->dist[i]);
                    delete H; H = H2;
                }
                if (H->relax(q, (uint8_t)nd)) bucket[nd].push_back(q);
            }
        }
        std::vector<u64>().swap(bucket[d]);
    }
    // ball for E side (sorted by weight)
    std::vector<u64> ball; std::vector<uint8_t> balld;
    for (int e = 0; e <= E; e++) for (size_t i = 0; i < H->keys.size(); i++) if (H->keys[i] && H->dist[i] == e) { ball.push_back(H->keys[i]); balld.push_back((uint8_t)e); }
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    int decides = R + E - maxw + 1;
    printf("{\"type\":\"bfs\",\"weights\":[%d,%d,%d],\"R\":%d,\"E\":%d,\"decides_up_to\":%d,\"stored\":%zu,\"ball\":%zu,\"levels\":[", wx, wcx, wccx, R, E, decides, H->n, ball.size());
    for (int d = 0; d <= R; d++) printf("%s%zu", d ? "," : "", nlev[d]);
    printf("],\"sec\":%.1f}\n", tb); fflush(stdout);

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
        std::vector<int> best(comps.size(), 100000);
        std::atomic<size_t> nextc{0};
        auto worker = [&]() {
            size_t ci;
            while ((ci = nextc.fetch_add(1)) < comps.size()) {
                u64 F = pack(comps[ci].data()); int b = 100000;
                for (size_t i = 0; i < ball.size(); i++) { if (balld[i] >= b) break; int d = H->get(compose(F, ball[i])); if (d >= 0 && d + balld[i] < b) b = d + balld[i]; }
                best[ci] = b;
            }
        };
        std::vector<std::thread> th; for (int t = 0; t < NT; t++) th.emplace_back(worker); for (auto& t : th) t.join();
        int g = *std::min_element(best.begin(), best.end());
        double tqs = std::chrono::duration<double>(std::chrono::steady_clock::now() - tq).count();
        printf("{\"type\":\"summary\",\"name\":\"%s\",\"even_completions\":%zu,\"decides_up_to\":%d,\"min\":%d,\"min_is_exact\":%s,\"sec\":%.1f,\"per_completion\":[",
               name.c_str(), comps.size(), decides, g >= 100000 ? -1 : g, (g <= decides ? "true" : "false"), tqs);
        for (size_t ci = 0; ci < comps.size(); ci++) printf("%s{\"c\":[%d,%d,%d,%d,%d],\"w\":%d}", ci ? "," : "", comps[ci][11], comps[ci][12], comps[ci][13], comps[ci][14], comps[ci][15], best[ci] >= 100000 ? -1 : best[ci]);
        printf("]}\n"); fflush(stdout);
        if (g >= 100000) continue;
        std::mutex mu; nextc = 0;
        auto wworker = [&]() {
            size_t ci;
            while ((ci = nextc.fetch_add(1)) < comps.size()) {
                if (best[ci] > g + slack || best[ci] >= 100000) continue;
                u64 F = pack(comps[ci].data()); int b = best[ci];
                std::vector<std::string> outl; size_t nw = 0;
                for (size_t i = 0; i < ball.size() && nw < maxwit; i++) {
                    if (balld[i] > b) break;
                    u64 A = compose(F, ball[i]); int d = H->get(A);
                    if (d < 0 || d + balld[i] != b) continue;
                    std::vector<std::vector<int>> pa, pb; std::vector<int> cur;
                    all_paths(A, *H, cur, pa, 16); cur.clear(); all_paths(ball[i], *H, cur, pb, 16);
                    for (auto& rb : pb) for (auto& ra : pa) {
                        if (nw >= maxwit) break;
                        std::vector<int> w(rb.rbegin(), rb.rend()); w.insert(w.end(), ra.begin(), ra.end());
                        std::ostringstream os;
                        os << "{\"type\":\"wit\",\"name\":\"" << name << "\",\"c\":[" << (int)comps[ci][11] << "," << (int)comps[ci][12] << "," << (int)comps[ci][13] << "," << (int)comps[ci][14] << "," << (int)comps[ci][15]
                           << "],\"w\":" << b << ",\"len\":" << w.size() << ",\"gates\":" << circ_json(w) << "}";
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
