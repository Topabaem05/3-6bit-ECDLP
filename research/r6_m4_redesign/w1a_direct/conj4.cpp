// R6/W1a - conjugation-split search for controlled 4-bit translations:
//   c-pi = A . (c-M) . A^-1   with  pi = A o M o A^-1 (A uncontrolled, M controlled by the stage control qubit).
// Cost model (all-to-all CZ proxy, qiskit 2.6.3 opt-3 numbers):
//   uncontrolled gate  X / CX / CCX           = 0 / 1 / 6       (table Tu, Dijkstra radius Ru)
//   controlled gate    c-X / c-CX / c-CCX     = 1 / 6 / 14      (table Tc, Dijkstra radius Rc)
//   total = 2 cu(A) + cc(M).
// The minimum reported is EXACT within the class {A : cu(A) <= Ru} x {M : cc(M) <= Rc} for every even completion
// of the don't-care labels 11..15 (odd completions are not reachable with the even NCT library).
// Tu uses scaled weights (X=1, CX=100, CCX=600) so that zero-cost X gates still give a well-founded path reconstruction;
// cu = scaled/100.
// Usage: conj4 Ru Rc slack maxwit [nthreads] < targets      (targets: "name i0 .. i10")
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
static inline u64 pack(const uint8_t* a) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)a[i] << (4 * i); return v; }
static inline uint8_t at(u64 p, int i) { return (p >> (4 * i)) & 15; }
static inline u64 gate_after(const std::array<uint8_t, 16>& g, u64 p) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)g[at(p, i)] << (4 * i); return v; }
static inline u64 compose(u64 F, u64 B) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)at(F, at(B, i)) << (4 * i); return v; }
static inline u64 inverse(u64 P) { u64 v = 0; for (int i = 0; i < 16; i++) v |= (u64)i << (4 * at(P, i)); return v; }

static void make_gates() {
    auto add = [](auto f) { std::array<uint8_t, 16> g{}; for (int x = 0; x < 16; x++) g[x] = (uint8_t)f(x); GATES.push_back(g); };
    for (int q = 0; q < 4; q++) { add([q](int x) { return x ^ (1 << q); }); GDESC.push_back({0, q, -1, q}); }
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) { add([c, t](int x) { return x ^ (((x >> c) & 1) << t); }); GDESC.push_back({1, c, -1, t}); }
    for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (t != a && t != b) {
        add([a, b, t](int x) { return x ^ ((((x >> a) & 1) & ((x >> b) & 1)) << t); }); GDESC.push_back({2, a, b, t}); }
}

struct Hash {
    std::vector<u64> keys; std::vector<uint16_t> dist; u64 mask; size_t n = 0;
    explicit Hash(size_t cap) { keys.assign(cap, 0); dist.assign(cap, 65535); mask = cap - 1; }
    static inline u64 h(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return k; }
    bool relax(u64 k, uint16_t d) { u64 i = h(k) & mask; while (keys[i] && keys[i] != k) i = (i + 1) & mask; if (!keys[i]) { keys[i] = k; dist[i] = d; n++; return true; } if (d < dist[i]) { dist[i] = d; return true; } return false; }
    int get(u64 k) const { u64 i = h(k) & mask; while (keys[i]) { if (keys[i] == k) return dist[i]; i = (i + 1) & mask; } return -1; }
};

static Hash* dijkstra(const std::vector<int>& W, int R, std::vector<size_t>& nlev) {
    std::vector<std::vector<u64>> bucket(R + 1);
    uint8_t idp[16]; for (int i = 0; i < 16; i++) idp[i] = i;
    u64 I = pack(idp);
    Hash* H = new Hash(1 << 20);
    H->relax(I, 0); bucket[0].push_back(I);
    nlev.assign(R + 1, 0);
    for (int d = 0; d <= R; d++) {
        for (size_t bi = 0; bi < bucket[d].size(); bi++) {
            u64 p = bucket[d][bi];
            if (H->get(p) != d) continue;
            nlev[d]++;
            for (size_t g = 0; g < GATES.size(); g++) {
                int nd = d + W[g]; if (nd > R) continue;
                if (H->n * 2 > H->keys.size()) {
                    Hash* H2 = new Hash(H->keys.size() * 2);
                    for (size_t i = 0; i < H->keys.size(); i++) if (H->keys[i]) H2->relax(H->keys[i], H->dist[i]);
                    delete H; H = H2;
                }
                u64 q = gate_after(GATES[g], p);
                if (H->relax(q, (uint16_t)nd)) bucket[nd].push_back(q);
            }
        }
        std::vector<u64>().swap(bucket[d]);
    }
    return H;
}
static bool one_path(u64 P, const Hash& H, const std::vector<int>& W, std::vector<int>& seq) {  // time order
    int k = H.get(P); seq.clear();
    while (k > 0) {
        bool ok = false;
        for (size_t g = 0; g < GATES.size(); g++) { u64 Q = gate_after(GATES[g], P); if (H.get(Q) == k - W[g]) { seq.push_back((int)g); P = Q; k -= W[g]; ok = true; break; } }
        if (!ok) return false;
    }
    std::reverse(seq.begin(), seq.end());
    return true;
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
    if (argc < 5) { fprintf(stderr, "usage: %s Ru Rc slack maxwit [nthreads [ucx uccx cx ccx ccc]]\n", argv[0]); return 1; }
    int Ru = atoi(argv[1]), Rc = atoi(argv[2]), slack = atoi(argv[3]); size_t maxwit = (size_t)atol(argv[4]);
    int NT = argc > 5 ? atoi(argv[5]) : 8;
    // weights: uncontrolled CX, CCX (X is free); controlled X, CX, CCX.  Default = exact-gate all-to-all CZ costs.
    int ucx = argc > 6 ? atoi(argv[6]) : 1, uccx = argc > 7 ? atoi(argv[7]) : 6;
    int cx_ = argc > 8 ? atoi(argv[8]) : 1, ccx_ = argc > 9 ? atoi(argv[9]) : 6, cccx_ = argc > 10 ? atoi(argv[10]) : 14;
    make_gates();
    std::vector<int> Wc, Wu;
    for (auto& d : GDESC) { Wc.push_back(d[0] == 0 ? cx_ : d[0] == 1 ? ccx_ : cccx_); Wu.push_back(d[0] == 0 ? 1 : d[0] == 1 ? 100 * ucx : 100 * uccx); }
    auto t0 = std::chrono::steady_clock::now();
    std::vector<size_t> nlc, nlu;
    Hash* Hc = dijkstra(Wc, Rc, nlc);
    int RuS = 100 * Ru + 30;  // <= 30 X gates in a min-(cost, #X) circuit
    Hash* Hu = dijkstra(Wu, RuS, nlu);
    std::vector<u64> As; std::vector<uint16_t> Acu;
    for (size_t i = 0; i < Hu->keys.size(); i++) if (Hu->keys[i] && Hu->dist[i] / 100 <= Ru) { As.push_back(Hu->keys[i]); Acu.push_back(Hu->dist[i] / 100); }
    std::vector<u64> Ainv(As.size()); for (size_t i = 0; i < As.size(); i++) Ainv[i] = inverse(As[i]);
    double tb = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("{\"type\":\"tables\",\"Ru\":%d,\"Rc\":%d,\"weights_u\":[0,%d,%d],\"weights_c\":[%d,%d,%d],\"nA\":%zu,\"nM\":%zu,\"sec\":%.1f}\n", Ru, Rc, ucx, uccx, cx_, ccx_, cccx_, As.size(), Hc->n, tb); fflush(stdout);

    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::istringstream is(line); std::string name; is >> name;
        int img[11]; for (int i = 0; i < 11; i++) is >> img[i];
        std::vector<std::array<uint8_t, 16>> comps;
        int im[5] = {11, 12, 13, 14, 15};
        do { std::array<uint8_t, 16> f{}; for (int i = 0; i < 11; i++) f[i] = (uint8_t)img[i]; for (int j = 0; j < 5; j++) f[11 + j] = (uint8_t)im[j];
             if (perm_sign(f.data()) == 1) comps.push_back(f); } while (std::next_permutation(im, im + 5));
        auto tq = std::chrono::steady_clock::now();
        std::vector<int> best(comps.size(), 100000);
        std::mutex mu;
        struct Hit { int tot; size_t ci; size_t ai; };
        std::vector<Hit> hits;
        for (size_t ci = 0; ci < comps.size(); ci++) {
            u64 F = pack(comps[ci].data());
            std::atomic<size_t> next{0};
            std::vector<int> tb(NT, 100000);
            std::vector<std::vector<Hit>> th_hits(NT);
            auto worker = [&](int tid) {
                size_t blk;
                while ((blk = next.fetch_add(4096)) < As.size()) {
                    size_t hi = std::min(As.size(), blk + 4096);
                    for (size_t i = blk; i < hi; i++) {
                        int base = 2 * Acu[i]; if (base > tb[tid] + slack) continue;
                        u64 M = compose(Ainv[i], compose(F, As[i]));
                        int c = Hc->get(M); if (c < 0) continue;
                        int tot = base + c;
                        if (tot < tb[tid]) tb[tid] = tot;
                        if (tot <= tb[tid] + slack) th_hits[tid].push_back({tot, ci, i});
                    }
                }
            };
            std::vector<std::thread> th; for (int t = 0; t < NT; t++) th.emplace_back(worker, t); for (auto& t : th) t.join();
            int b = *std::min_element(tb.begin(), tb.end()); best[ci] = b;
            for (auto& v : th_hits) for (auto& h : v) if (h.tot <= b + slack) hits.push_back(h);
        }
        int g = *std::min_element(best.begin(), best.end());
        double tqs = std::chrono::duration<double>(std::chrono::steady_clock::now() - tq).count();
        printf("{\"type\":\"summary\",\"name\":\"%s\",\"min\":%d,\"sec\":%.1f,\"per_completion\":[", name.c_str(), g >= 100000 ? -1 : g, tqs);
        for (size_t ci = 0; ci < comps.size(); ci++) printf("%s{\"c\":[%d,%d,%d,%d,%d],\"t\":%d}", ci ? "," : "", comps[ci][11], comps[ci][12], comps[ci][13], comps[ci][14], comps[ci][15], best[ci] >= 100000 ? -1 : best[ci]);
        printf("]}\n"); fflush(stdout);
        std::sort(hits.begin(), hits.end(), [](const Hit& a, const Hit& b) { return a.tot < b.tot; });
        size_t nw = 0;
        for (auto& h : hits) {
            if (h.tot > g + slack || nw >= maxwit) break;
            u64 F = pack(comps[h.ci].data()); u64 A = As[h.ai];
            u64 M = compose(Ainv[h.ai], compose(F, A));
            std::vector<int> pa, pm;
            if (!one_path(A, *Hu, Wu, pa) || !one_path(M, *Hc, Wc, pm)) continue;
            printf("{\"type\":\"wit\",\"name\":\"%s\",\"c\":[%d,%d,%d,%d,%d],\"tot\":%d,\"cuA\":%d,\"ccM\":%d,\"A\":%s,\"M\":%s}\n", name.c_str(),
                   comps[h.ci][11], comps[h.ci][12], comps[h.ci][13], comps[h.ci][14], comps[h.ci][15], h.tot, (int)Acu[h.ai], Hc->get(M), circ_json(pa).c_str(), circ_json(pm).c_str());
            nw++;
        }
        fflush(stdout);
    }
    return 0;
}
