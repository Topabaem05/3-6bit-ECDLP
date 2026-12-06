// R4 / Goal 2(b) supplement - CZ-cost optimality of the F11^-1 inverter under the library cost metric
//   cost(CCX) = 6 CZ, cost(CX) = 1 CZ, cost(X) = 0  (X gates are free single-qubit gates).
// X gates can be pushed to the output: X o CX = CX' o X..., X o CCX = (CCX with negated controls) o X..., so a circuit
// with free X gates equals  tau o g_m o ... o g_1  with tau a translation and g_i in
//   L' = {12 CX} u {48 CCX with any control polarities}.
// F11^-1 needs >= 3 CCX (proved), so cost <= 20 requires exactly 3 polarized CCX and <= 2 CX.
// This program enumerates ALL such sequences (3 CCX + c CX, c = 0..3, every interleaving) and checks whether
// tau o P equals some even completion of x -> x^-1 mod 11 (translation-normalised: P(0) xor-ed out).
// c = 3 is a positive control (the package's 12G circuit has 3 CCX + 3 CX + 6 X).
// Build: clang++ -O3 -std=c++17 -o out/cz_cost_f11 cz_cost_f11.cpp    Run: out/cz_cost_f11
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <unordered_set>
#include <vector>

using P16 = std::array<uint8_t, 16>;
static std::vector<P16> CCXP, CXG;
static std::vector<std::array<int, 6>> CCXD;  // a, pa, b, pb, t
static std::vector<std::array<int, 2>> CXD;

static uint64_t pack(const P16& p) { uint64_t v = 0; for (int i = 0; i < 16; i++) v |= (uint64_t)p[i] << (4 * i); return v; }
static P16 normalize(const P16& p) { P16 q; for (int i = 0; i < 16; i++) q[i] = p[i] ^ p[0]; return q; }

int main() {
    for (int c = 0; c < 4; c++) for (int t = 0; t < 4; t++) if (c != t) {
        P16 g; for (int x = 0; x < 16; x++) g[x] = x ^ (((x >> c) & 1) << t); CXG.push_back(g); CXD.push_back({c, t});
    }
    for (int t = 0; t < 4; t++) for (int a = 0; a < 4; a++) for (int b = a + 1; b < 4; b++) if (t != a && t != b)
        for (int pa = 0; pa < 2; pa++) for (int pb = 0; pb < 2; pb++) {
            P16 g; for (int x = 0; x < 16; x++) { int ca = ((x >> a) & 1) == pa, cb = ((x >> b) & 1) == pb; g[x] = x ^ ((ca & cb) << t); }
            CCXP.push_back(g); CCXD.push_back({a, pa, b, pb, t, 0});
        }
    // targets: even completions of F11^-1 (all have F(0)=0, i.e. already normalised)
    std::unordered_set<uint64_t> targets;
    int base[11]; base[0] = 0; for (int x = 1; x < 11; x++) { int y = 1; for (int e = 0; e < 9; e++) y = y * x % 11; base[x] = y; }
    std::array<int, 5> dc = {11, 12, 13, 14, 15};
    do {
        P16 f; for (int x = 0; x < 11; x++) f[x] = base[x]; for (int j = 0; j < 5; j++) f[11 + j] = dc[j];
        targets.insert(pack(f));
    } while (std::next_permutation(dc.begin(), dc.end()));
    printf("{\"library\": {\"CX\": %zu, \"polarized_CCX\": %zu}, \"results\": [", CXG.size(), CCXP.size());
    for (int c = 0; c <= 3; c++) {
        int L = 3 + c;
        long long found = 0, enumerated = 0;
        std::vector<int> pattern(L, 0);  // 1 = CCX slot
        std::vector<int> idx(L, 0);
        // iterate over all placements of the 3 CCX among L slots
        std::vector<int> sel(L, 0); for (int i = L - 3; i < L; i++) sel[i] = 1;
        std::vector<std::vector<int>> firstWitness;
        do {
            std::vector<int> radix(L); for (int i = 0; i < L; i++) radix[i] = sel[i] ? (int)CCXP.size() : (int)CXG.size();
            std::fill(idx.begin(), idx.end(), 0);
            while (true) {
                P16 p; for (int x = 0; x < 16; x++) p[x] = x;
                for (int i = 0; i < L; i++) { const P16& g = sel[i] ? CCXP[idx[i]] : CXG[idx[i]]; for (int x = 0; x < 16; x++) p[x] = g[p[x]]; }
                enumerated++;
                if (targets.count(pack(normalize(p)))) {
                    if (found == 0) { std::vector<int> w; for (int i = 0; i < L; i++) w.push_back(sel[i] ? 1000 + idx[i] : idx[i]); firstWitness.push_back(w); }
                    found++;
                }
                int j = L - 1; while (j >= 0 && ++idx[j] == radix[j]) { idx[j] = 0; j--; }
                if (j < 0) break;
            }
        } while (std::next_permutation(sel.begin(), sel.end()));
        printf("%s{\"ccx\": 3, \"cx\": %d, \"cz_cost\": %d, \"sequences_enumerated\": %lld, \"hits\": %lld", c ? ", " : "", c, 18 + c, enumerated, found);
        if (!firstWitness.empty()) {
            printf(", \"witness\": [");
            auto& w = firstWitness[0];
            for (size_t i = 0; i < w.size(); i++) {
                if (w[i] >= 1000) { auto d = CCXD[w[i] - 1000]; printf("%s[\"CCX\",%d,%d,%d,\"pol\",%d,%d]", i ? "," : "", d[0], d[2], d[4], d[1], d[3]); }
                else { auto d = CXD[w[i]]; printf("%s[\"CX\",%d,%d]", i ? "," : "", d[0], d[1]); }
            }
            printf("]");
        }
        printf("}");
        fflush(stdout);
    }
    printf("]}\n");
    return 0;
}
