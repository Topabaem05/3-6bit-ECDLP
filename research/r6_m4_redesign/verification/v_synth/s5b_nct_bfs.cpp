// V-synth step 5b: independent check of W1a finding F1 (minimum 4-bit NCT gate count of pi_C, labels 11..15 free).
// Library: X (4), CX (12), CCX (12) on 4 bits, unit cost, no ancilla.  Every such gate is an even permutation of the
// 16 basis states, so only the 60 even completions can be reached; we nevertheless test all 120.
// Method (own implementation): BFS layers of the Cayley graph up to depth 6 (sorted vectors), ball(6) in an
// open-addressing hash table with depths; for each target T and each L in ball(5): if T o L^-1 is in ball(6) with depth r
// then dist(T) <= |L| + r.  Every word of length <= 11 splits as (<=5)+(<=6), so the minimum found is exact whenever
// it is <= 11, and "not found" proves dist(T) >= 12.
// Usage: s5b_nct_bfs < targets.txt   (lines: name p0 .. p10)
#include <cstdint>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <string>
#include <thread>
#include <atomic>
#include <iostream>
#include <sstream>
#include <array>
using u64 = uint64_t;
static const u64 ONES = 0x1111111111111111ULL;
struct Gate { int type, a, b, t; };
static std::vector<Gate> gates;
static inline u64 apply(const Gate& g, u64 P) {  // g o P (gate acts on the output values)
  if (g.type == 0) return P ^ (ONES << g.t);
  if (g.type == 1) return P ^ (((P >> g.a) & ONES) << g.t);
  return P ^ ((((P >> g.a) & (P >> g.b)) & ONES) << g.t);
}
static inline int get(u64 P, int i) { return (P >> (4 * i)) & 15; }
static inline u64 inv(u64 P) { u64 Q = 0; for (int i = 0; i < 16; i++) Q |= (u64)i << (4 * get(P, i)); return Q; }
static inline u64 compose(u64 A, u64 B) { u64 R = 0; for (int i = 0; i < 16; i++) R |= (u64)get(A, get(B, i)) << (4 * i); return R; }
// hash table
static const int HB = 26; static const u64 HS = 1ULL << HB;
static std::vector<u64> hk; static std::vector<uint8_t> hd;
static inline u64 hh(u64 x) { x ^= x >> 31; x *= 0x9E3779B97F4A7C15ULL; x ^= x >> 29; return x >> (64 - HB); }
static void hput(u64 k, uint8_t d) { u64 i = hh(k); while (hk[i] && hk[i] != k) i = (i + 1) & (HS - 1); hk[i] = k; hd[i] = d; }
static inline int hget(u64 k) { u64 i = hh(k); while (hk[i]) { if (hk[i] == k) return hd[i]; i = (i + 1) & (HS - 1); } return -1; }
int main() {
  for (int t = 0; t < 4; t++) gates.push_back({0, 0, 0, t});
  for (int a = 0; a < 4; a++) for (int t = 0; t < 4; t++) if (a != t) gates.push_back({1, a, 0, t});
  for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (a != t && b != t) gates.push_back({2, a, b, t});
  fprintf(stderr, "gates %zu\n", gates.size());
  u64 id = 0; for (int i = 0; i < 16; i++) id |= (u64)i << (4 * i);
  std::vector<std::vector<u64>> L; L.push_back({id});
  for (int d = 0; d < 6; d++) {
    std::vector<u64> c; c.reserve(L[d].size() * gates.size());
    for (u64 P : L[d]) for (auto& g : gates) c.push_back(apply(g, P));
    std::sort(c.begin(), c.end()); c.erase(std::unique(c.begin(), c.end()), c.end());
    std::vector<u64> t1, t2;
    std::set_difference(c.begin(), c.end(), L[d].begin(), L[d].end(), std::back_inserter(t1));
    if (d > 0) std::set_difference(t1.begin(), t1.end(), L[d - 1].begin(), L[d - 1].end(), std::back_inserter(t2)); else t2 = t1;
    L.push_back(t2);
  }
  printf("{\"type\":\"layers\",\"sizes\":[");
  for (int d = 0; d <= 6; d++) printf("%s%zu", d ? "," : "", L[d].size());
  printf("]}\n"); fflush(stdout);
  hk.assign(HS, 0); hd.assign(HS, 0);
  for (int d = 0; d <= 6; d++) for (u64 P : L[d]) hput(P, d);
  std::vector<u64> ball5; std::vector<uint8_t> ball5d;
  for (int d = 0; d <= 5; d++) for (u64 P : L[d]) { ball5.push_back(inv(P)); ball5d.push_back(d); }
  // targets
  std::string line; std::vector<std::pair<std::string, std::array<int, 11>>> tg;
  while (std::getline(std::cin, line)) {
    if (line.empty()) continue; std::istringstream is(line); std::string nm; is >> nm; std::array<int, 11> p; for (int i = 0; i < 11; i++) is >> p[i]; tg.push_back({nm, p});
  }
  std::vector<std::array<int, 5>> comps; std::array<int, 5> c = {11, 12, 13, 14, 15};
  do comps.push_back(c); while (std::next_permutation(c.begin(), c.end()));
  for (auto& [nm, p] : tg) {
    std::vector<int> res(comps.size(), 99);
    std::atomic<int> next(0);
    auto work = [&]() {
      for (;;) {
        int ci = next++; if (ci >= (int)comps.size()) break;
        u64 T = 0; for (int i = 0; i < 11; i++) T |= (u64)p[i] << (4 * i);
        for (int j = 0; j < 5; j++) T |= (u64)comps[ci][j] << (4 * (11 + j));
        int best = 99;
        for (size_t i = 0; i < ball5.size(); i++) {
          if (ball5d[i] >= best) continue;
          int r = hget(compose(T, ball5[i]));
          if (r >= 0 && ball5d[i] + r < best) best = ball5d[i] + r;
        }
        res[ci] = best;
      }
    };
    std::vector<std::thread> th; for (int i = 0; i < 8; i++) th.emplace_back(work); for (auto& t : th) t.join();
    int mn = 99, nmin = 0, neven_found = 0, nodd_found = 0;
    for (size_t ci = 0; ci < comps.size(); ci++) {
      // parity of completion
      int inv_ = 0; for (int a = 0; a < 5; a++) for (int b = a + 1; b < 5; b++) if (comps[ci][a] > comps[ci][b]) inv_++;
      if (res[ci] < 99) { if (inv_ % 2) nodd_found++; else neven_found++; }
      if (res[ci] < mn) { mn = res[ci]; nmin = 0; } if (res[ci] == mn) nmin++;
    }
    printf("{\"type\":\"target\",\"name\":\"%s\",\"min_le11\":%d,\"n_completions_at_min\":%d,\"even_found\":%d,\"odd_found\":%d}\n",
           nm.c_str(), mn == 99 ? -1 : mn, mn == 99 ? 0 : nmin, neven_found, nodd_found);
    fflush(stdout);
  }
}
