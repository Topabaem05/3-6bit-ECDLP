// inst.cpp - R6/W1c numerical native synthesis for domain-restricted (partial) targets.
//
// Target: N basis columns x_i -> e^{i phi} y_i (ONE phi), all other columns free.  Circuit = initial 1q layer on all
// qubits, then CZ_1, 1q(a_1), 1q(b_1), CZ_2, ...  Every 1q slot is a free U(2).  Objective f = |sum_i <y_i|U|x_i>| / N,
// f = 1 iff the target is met exactly.  Optimisation: alternating sweeps, each slot set to the unitary maximising |tr(g K)|
// (polar factor of the 2x2 environment), which never decreases f.  Multi-start.
//
// Modes (stdin protocol, see main):
//   exhaust : enumerate all CZ skeletons of length n (commutation-reduced, <=3 consecutive CZ per pair, filters) for
//             n = nmin..nmax; stop at the first n with a success.  (Numerical: failure is evidence, not proof.)
//   beam    : LEAP-like growth of skeletons, keep the best `width` by f, until success or nmax.
//   inst    : instantiate one given skeleton.
//   prune   : start from a given working skeleton, greedily delete CZs while instantiation still succeeds.
// Output lines: "SOL n=<n> f=<f> skel=a-b,a-b,... gates=<re im re im re im re im>;..." (slot order as above).
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <mutex>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

using namespace std;
typedef complex<double> cd;

static int NQ = 5, DIM = 32;

struct M2 {
    cd a, b, c, d;  // [[a,b],[c,d]]
};

struct Problem {
    int N;
    vector<int> xs, ys;
    vector<pair<int, int>> edges;  // allowed CZ edges
    int control = -1;
};

struct Elem {
    int type;  // 0 slot, 1 cz
    int q, r;  // slot: q ; cz: q,r
    int slot;  // slot index
};

static vector<Elem> build_elems(const vector<pair<int, int>>& skel, int& nslots) {
    vector<Elem> el;
    int s = 0;
    for (int q = 0; q < NQ; q++) el.push_back({0, q, -1, s++});
    for (auto& e : skel) {
        el.push_back({1, e.first, e.second, -1});
        el.push_back({0, e.first, -1, s++});
        el.push_back({0, e.second, -1, s++});
    }
    nslots = s;
    return el;
}

static inline void apply_g(vector<cd>& A, int N, int q, const M2& g) {
    int bit = 1 << q;
    for (int s = 0; s < DIM; s++) {
        if (s & bit) continue;
        cd* p0 = &A[s * N];
        cd* p1 = &A[(s | bit) * N];
        for (int i = 0; i < N; i++) {
            cd a0 = p0[i], a1 = p1[i];
            p0[i] = g.a * a0 + g.b * a1;
            p1[i] = g.c * a0 + g.d * a1;
        }
    }
}

static inline M2 dag(const M2& g) { return {conj(g.a), conj(g.c), conj(g.b), conj(g.d)}; }

static inline void apply_cz(vector<cd>& A, int N, int q, int r) {
    int m = (1 << q) | (1 << r);
    for (int s = 0; s < DIM; s++)
        if ((s & m) == m)
            for (int i = 0; i < N; i++) A[s * N + i] = -A[s * N + i];
}

// K[a][b] = sum_{s, i} conj(B[(s,q=b), i]) * A[(s,q=a), i]  ; tr(B^dag g A) = sum_{b,a} g[b][a] K[a][b]
static inline void env(const vector<cd>& A, const vector<cd>& B, int N, int q, cd K[2][2]) {
    int bit = 1 << q;
    K[0][0] = K[0][1] = K[1][0] = K[1][1] = 0;
    for (int s = 0; s < DIM; s++) {
        if (s & bit) continue;
        const cd* a0 = &A[s * N];
        const cd* a1 = &A[(s | bit) * N];
        const cd* b0 = &B[s * N];
        const cd* b1 = &B[(s | bit) * N];
        for (int i = 0; i < N; i++) {
            cd cb0 = conj(b0[i]), cb1 = conj(b1[i]);
            K[0][0] += cb0 * a0[i];
            K[0][1] += cb1 * a0[i];
            K[1][0] += cb0 * a1[i];
            K[1][1] += cb1 * a1[i];
        }
    }
}

// best unitary g maximising |tr(g K)| : K = W S V^dag -> g = V W^dag   (V, W always exactly unitary)
static M2 best_unitary(cd K[2][2], mt19937_64& rng) {
    (void)rng;
    // scale invariance: normalise K by its largest entry (avoids denormal precision loss)
    double kmax = max(max(abs(K[0][0]), abs(K[0][1])), max(abs(K[1][0]), abs(K[1][1])));
    if (!(kmax > 1e-280)) return {1, 0, 0, 1};
    cd k00 = K[0][0] / kmax, k01 = K[0][1] / kmax, k10 = K[1][0] / kmax, k11 = K[1][1] / kmax;
    auto flush = [](cd z) { return (abs(z) < 1e-150) ? cd(0, 0) : z; };
    k00 = flush(k00);
    k01 = flush(k01);
    k10 = flush(k10);
    k11 = flush(k11);
    double p = norm(k00) + norm(k10);
    double r = norm(k01) + norm(k11);
    cd q = conj(k00) * k01 + conj(k10) * k11;  // H = K^dag K = [[p, q], [conj q, r]]
    double tr = p + r;
    if (tr < 1e-300) return {1, 0, 0, 1};
    double disc = sqrt(0.25 * (p - r) * (p - r) + norm(q));
    double l1 = 0.5 * (p + r) + disc;
    cd v1[2];
    if (p >= r) {
        v1[0] = l1 - r;  // = (p-r)/2 + disc >= 0, no cancellation
        v1[1] = conj(q);
    } else {
        v1[0] = q;
        v1[1] = l1 - p;
    }
    auto unitvec = [](cd* v) {
        double m = max(abs(v[0]), abs(v[1]));
        if (!(m > 1e-280)) {
            v[0] = 1;
            v[1] = 0;
            return false;
        }
        v[0] /= m;
        v[1] /= m;
        double nn = sqrt(norm(v[0]) + norm(v[1]));
        v[0] /= nn;
        v[1] /= nn;
        return true;
    };
    unitvec(v1);
    cd v2[2] = {-conj(v1[1]), conj(v1[0])};
    cd w1[2] = {k00 * v1[0] + k01 * v1[1], k10 * v1[0] + k11 * v1[1]};
    if (!unitvec(w1)) return {1, 0, 0, 1};
    // w2 = e^{i a} w1perp with the phase making <w2|K v2> real >= 0
    cd w1p[2] = {-conj(w1[1]), conj(w1[0])};
    cd kv2[2] = {k00 * v2[0] + k01 * v2[1], k10 * v2[0] + k11 * v2[1]};
    cd ov = conj(w1p[0]) * kv2[0] + conj(w1p[1]) * kv2[1];
    cd ph = abs(ov) > 1e-300 ? ov / abs(ov) : cd(1, 0);
    cd w2[2] = {w1p[0] * ph, w1p[1] * ph};
    M2 g;
    g.a = v1[0] * conj(w1[0]) + v2[0] * conj(w2[0]);
    g.b = v1[0] * conj(w1[1]) + v2[0] * conj(w2[1]);
    g.c = v1[1] * conj(w1[0]) + v2[1] * conj(w2[0]);
    g.d = v1[1] * conj(w1[1]) + v2[1] * conj(w2[1]);
    // final re-unitarisation (Gram-Schmidt on rows) -> unitary to machine precision
    {
        cd r0[2] = {g.a, g.b};
        unitvec(r0);
        cd r1[2] = {g.c, g.d};
        cd ov2 = conj(r0[0]) * r1[0] + conj(r0[1]) * r1[1];
        r1[0] -= ov2 * r0[0];
        r1[1] -= ov2 * r0[1];
        if (!(max(abs(r1[0]), abs(r1[1])) > 1e-6)) {
            r1[0] = -conj(r0[1]);
            r1[1] = conj(r0[0]);
        }
        unitvec(r1);
        g = {r0[0], r0[1], r1[0], r1[1]};
    }
    return g;
}

static M2 haar(mt19937_64& rng) {
    normal_distribution<double> nd(0, 1);
    cd a(nd(rng), nd(rng)), b(nd(rng), nd(rng));
    double n = sqrt(norm(a) + norm(b));
    a /= n;
    b /= n;
    uniform_real_distribution<double> ud(0, 2 * M_PI);
    cd ph = polar(1.0, ud(rng));
    return {a, -conj(b) * ph, b, conj(a) * ph};
}

struct InstResult {
    double f;
    vector<M2> gates;
    int sweeps;
};

struct Inst {
    const Problem& P;
    vector<Elem> el;
    int nslots;
    vector<cd> X, Y;
    Inst(const Problem& P_, const vector<pair<int, int>>& skel) : P(P_) {
        el = build_elems(skel, nslots);
        X.assign(DIM * P.N, 0);
        Y.assign(DIM * P.N, 0);
        for (int i = 0; i < P.N; i++) {
            X[P.xs[i] * P.N + i] = 1;
            Y[P.ys[i] * P.N + i] = 1;
        }
    }
    double fval(const vector<cd>& A) const {
        cd t = 0;
        for (int i = 0; i < P.N; i++) t += A[P.ys[i] * P.N + i];
        return abs(t) / P.N;
    }
    // preallocated buffers (one Inst per thread)
    vector<cd> Aenv, Benv, A, B;
    void alloc() {
        size_t sz = (size_t)DIM * P.N;
        Aenv.assign(sz * nslots, 0);
        Benv.assign(sz * nslots, 0);
        A.assign(sz, 0);
        B.assign(sz, 0);
    }
    // run sweeps from initial gates g.  f is read off after each backward sweep: tr = sum_i conj(B[x_i, i]).
    InstResult run(vector<M2> g, int maxsweeps, double tol, mt19937_64& rng, int stuck_after = 50) {
        int N = P.N;
        size_t sz = (size_t)DIM * N;
        if (Aenv.size() != sz * nslots) alloc();
        // initial backward pass (environments only)
        B = Y;
        for (int k = (int)el.size() - 1; k >= 0; k--) {
            const Elem& e = el[k];
            if (e.type == 1)
                apply_cz(B, N, e.q, e.r);
            else {
                std::copy(B.begin(), B.end(), Benv.begin() + sz * e.slot);
                apply_g(B, N, e.q, dag(g[e.slot]));
            }
        }
        vector<cd> tmpA(sz), tmpB(sz);
        double f = 0, fmark = 0;
        int sw, mark = 0;
        for (sw = 0; sw < maxsweeps; sw++) {
            A = X;
            for (size_t k = 0; k < el.size(); k++) {
                const Elem& e = el[k];
                if (e.type == 1)
                    apply_cz(A, N, e.q, e.r);
                else {
                    cd K[2][2];
                    std::copy(Benv.begin() + sz * e.slot, Benv.begin() + sz * (e.slot + 1), tmpB.begin());
                    env(A, tmpB, N, e.q, K);
                    g[e.slot] = best_unitary(K, rng);
                    std::copy(A.begin(), A.end(), Aenv.begin() + sz * e.slot);
                    apply_g(A, N, e.q, g[e.slot]);
                }
            }
            B = Y;
            for (int k = (int)el.size() - 1; k >= 0; k--) {
                const Elem& e = el[k];
                if (e.type == 1)
                    apply_cz(B, N, e.q, e.r);
                else {
                    cd K[2][2];
                    std::copy(Aenv.begin() + sz * e.slot, Aenv.begin() + sz * (e.slot + 1), tmpA.begin());
                    env(tmpA, B, N, e.q, K);
                    g[e.slot] = best_unitary(K, rng);
                    std::copy(B.begin(), B.end(), Benv.begin() + sz * e.slot);
                    apply_g(B, N, e.q, dag(g[e.slot]));
                }
            }
            cd t = 0;
            for (int i = 0; i < N; i++) t += conj(B[P.xs[i] * N + i]);
            f = abs(t) / N;
            if (f > 1 + 1e-9) {  // impossible for unitary gates: numerical breakdown -> treat as failure
                f = 0;
                break;
            }
            if (f > 1 - tol) break;
            if (sw - mark >= stuck_after) {
                if (f - fmark < 0.01 * (1 - f)) break;  // < 1% of the remaining gap closed in `stuck_after` sweeps
                mark = sw;
                fmark = f;
            }
        }
        return {f, g, sw};
    }
    InstResult multistart(int restarts, int maxsweeps, double tol, mt19937_64& rng, const vector<M2>* warm = nullptr) {
        InstResult best{-1, {}, 0};
        for (int r = 0; r < restarts; r++) {
            vector<M2> g(nslots);
            if (warm && r == 0) {
                g = *warm;
            } else {
                for (int s = 0; s < nslots; s++) g[s] = haar(rng);
            }
            InstResult res = run(g, maxsweeps, tol, rng);
            if (res.f > best.f) best = res;
            if (best.f > 1 - tol) break;
        }
        return best;
    }
};

static string skel_str(const vector<pair<int, int>>& sk) {
    string s;
    for (size_t i = 0; i < sk.size(); i++) {
        if (i) s += ",";
        s += to_string(sk[i].first) + "-" + to_string(sk[i].second);
    }
    return s;
}

static string gates_str(const vector<M2>& g) {
    ostringstream os;
    os.precision(17);
    for (size_t i = 0; i < g.size(); i++) {
        if (i) os << ";";
        const M2& m = g[i];
        os << m.a.real() << " " << m.a.imag() << " " << m.b.real() << " " << m.b.imag() << " " << m.c.real() << " "
           << m.c.imag() << " " << m.d.real() << " " << m.d.imag();
    }
    return os.str();
}

// --------------------------------------------------------------------------------------------- skeleton enumeration
struct Enumerator {
    const Problem& P;
    int n;
    vector<int> required;  // qubits that must be touched / connected to control
    vector<vector<pair<int, int>>> out;
    Enumerator(const Problem& P_, int n_, const vector<int>& req) : P(P_), n(n_), required(req) {}
    static bool disjoint(pair<int, int> a, pair<int, int> b) {
        return a.first != b.first && a.first != b.second && a.second != b.first && a.second != b.second;
    }
    bool filter(const vector<int>& seq) {
        // connectivity of control + required within used edges
        int E = P.edges.size();
        vector<int> par(NQ);
        for (int i = 0; i < NQ; i++) par[i] = i;
        function<int(int)> fd = [&](int x) { return par[x] == x ? x : par[x] = fd(par[x]); };
        for (int e : seq) par[fd(P.edges[e].first)] = fd(P.edges[e].second);
        (void)E;
        for (int q : required)
            if (fd(q) != fd(P.control)) return false;
        return true;
    }
    void rec(vector<int>& seq, vector<int>& cnt) {
        if ((int)seq.size() == n) {
            if (filter(seq)) {
                vector<pair<int, int>> sk;
                for (int e : seq) sk.push_back(P.edges[e]);
                out.push_back(sk);
            }
            return;
        }
        int E = P.edges.size();
        for (int e = 0; e < E; e++) {
            if (!seq.empty()) {
                int pe = seq.back();
                if (disjoint(P.edges[pe], P.edges[e]) && e < pe) continue;  // commutation normal form (adjacent)
            }
            // consecutive-on-pair counter
            vector<int> cnt2 = cnt;
            cnt2[e]++;
            for (int f = 0; f < E; f++)
                if (f != e && !disjoint(P.edges[f], P.edges[e])) cnt2[f] = 0;
            if (cnt2[e] > 3) continue;
            seq.push_back(e);
            rec(seq, cnt2);
            seq.pop_back();
        }
    }
    void run() {
        vector<int> seq, cnt(P.edges.size(), 0);
        rec(seq, cnt);
    }
};

int main(int argc, char** argv) {
    // stdin: mode nthreads restarts maxsweeps seed
    //        N  then N pairs x y ; E then E pairs ; control ; nreq then req qubits
    //        mode-specific: exhaust: nmin nmax maxsol ; beam: width nmax ; inst/prune: n then n pairs
    string mode;
    int nthreads, restarts, maxsweeps;
    unsigned long long seed;
    cin >> mode >> nthreads >> restarts >> maxsweeps >> seed;
    Problem P;
    cin >> P.N;
    P.xs.resize(P.N);
    P.ys.resize(P.N);
    for (int i = 0; i < P.N; i++) cin >> P.xs[i] >> P.ys[i];
    int E;
    cin >> E;
    for (int i = 0; i < E; i++) {
        int a, b;
        cin >> a >> b;
        P.edges.push_back({a, b});
    }
    cin >> P.control;
    int nreq;
    cin >> nreq;
    vector<int> req(nreq);
    for (auto& q : req) cin >> q;
    const double TOL = 1e-12;
    auto t0 = chrono::steady_clock::now();
    auto elapsed = [&]() { return chrono::duration<double>(chrono::steady_clock::now() - t0).count(); };

    if (mode == "exhaust") {
        int nmin, nmax, maxsol;
        double tlimit;
        cin >> nmin >> nmax >> maxsol >> tlimit;
        for (int n = nmin; n <= nmax; n++) {
            Enumerator en(P, n, req);
            en.run();
            auto& sks = en.out;
            atomic<int> idx(0), nsol(0);
            mutex mu;
            vector<thread> th;
            atomic<bool> timeout(false);
            for (int t = 0; t < nthreads; t++) {
                th.emplace_back([&, t]() {
                    mt19937_64 rng(seed * 7919 + t * 104729 + n);
                    while (true) {
                        int i = idx++;
                        if (i >= (int)sks.size()) break;
                        if (nsol >= maxsol) break;
                        if (elapsed() > tlimit) {
                            timeout = true;
                            break;
                        }
                        Inst in(P, sks[i]);
                        InstResult r = in.multistart(restarts, maxsweeps, TOL, rng);
                        if (r.f > 1 - TOL) {
                            lock_guard<mutex> lk(mu);
                            if (nsol < maxsol) {
                                nsol++;
                                printf("SOL n=%d f=%.17g skel=%s gates=%s\n", n, r.f, skel_str(sks[i]).c_str(),
                                       gates_str(r.gates).c_str());
                                fflush(stdout);
                            }
                        }
                    }
                });
            }
            for (auto& x : th) x.join();
            printf("INFO n=%d skeletons=%zu solutions=%d timeout=%d elapsed=%.1f\n", n, sks.size(), (int)nsol,
                   (int)timeout, elapsed());
            fflush(stdout);
            if (nsol > 0 || timeout) break;
        }
    } else if (mode == "beam") {
        int width, nmax;
        double tlimit;
        cin >> width >> nmax >> tlimit;
        int quick = 0;  // optional: sweeps for ranking beam children (0 = use maxsweeps); children with f > 1-1e-5 are
        cin >> quick;   // then converged with maxsweeps
        if (!cin) quick = 0;
        struct Cand {
            double f;
            vector<pair<int, int>> sk;
            vector<M2> g;
        };
        vector<Cand> beam;
        // optional initial skeleton + warm gates (hierarchical start)
        int n0 = 0;
        vector<pair<int, int>> sk0;
        vector<M2> g0;
        if (cin >> n0) {
            sk0.resize(n0);
            for (auto& e : sk0) cin >> e.first >> e.second;
            int hw = 0;
            cin >> hw;
            if (hw) {
                g0.resize(NQ + 2 * n0);
                for (auto& m : g0) {
                    double v[8];
                    for (int j = 0; j < 8; j++) cin >> v[j];
                    m = {cd(v[0], v[1]), cd(v[2], v[3]), cd(v[4], v[5]), cd(v[6], v[7])};
                }
            }
        } else {
            n0 = 0;
        }
        {
            mt19937_64 rng(seed);
            Inst in(P, sk0);
            InstResult r = in.multistart(restarts, maxsweeps, TOL, rng, g0.empty() ? nullptr : &g0);
            beam.push_back({r.f, sk0, r.gates});
            if (r.f > 1 - TOL) {
                printf("SOL n=%d f=%.17g skel=%s gates=%s\n", n0, r.f, skel_str(sk0).c_str(), gates_str(r.gates).c_str());
                return 0;
            }
            printf("INFO start n=%d f=%.12f\n", n0, r.f);
        }
        for (int n = n0 + 1; n <= nmax; n++) {
            vector<Cand> next;
            mutex mu;
            vector<pair<int, int>> jobs;  // (beam idx, edge idx)
            for (int b = 0; b < (int)beam.size(); b++)
                for (int e = 0; e < (int)P.edges.size(); e++) jobs.push_back({b, e});
            atomic<int> idx(0);
            vector<thread> th;
            for (int t = 0; t < nthreads; t++) {
                th.emplace_back([&, t]() {
                    mt19937_64 rng(seed * 31 + t * 1009 + n * 7);
                    while (true) {
                        int i = idx++;
                        if (i >= (int)jobs.size()) break;
                        auto [b, e] = jobs[i];
                        vector<pair<int, int>> sk = beam[b].sk;
                        sk.push_back(P.edges[e]);
                        Inst in(P, sk);
                        // warm start: parent gates + identity on new slots
                        vector<M2> warm = beam[b].g;
                        warm.push_back({1, 0, 0, 1});
                        warm.push_back({1, 0, 0, 1});
                        // perturb identity slightly to allow escape: new slots random
                        InstResult r;
                        if (quick > 0) {
                            r = in.multistart(restarts, quick, TOL, rng, &warm);
                            if (r.f > 1 - 1e-5 && r.f < 1 - TOL) {
                                InstResult r2 = in.multistart(1, maxsweeps, TOL, rng, &r.gates);
                                if (r2.f > r.f) r = r2;
                            }
                        } else {
                            r = in.multistart(restarts, maxsweeps, TOL, rng, &warm);
                        }
                        lock_guard<mutex> lk(mu);
                        next.push_back({r.f, sk, r.gates});
                    }
                });
            }
            for (auto& x : th) x.join();
            sort(next.begin(), next.end(), [](const Cand& a, const Cand& b) { return a.f > b.f; });
            // dedupe by skeleton string
            set<string> seen;
            vector<Cand> nb;
            for (auto& c : next) {
                string k = skel_str(c.sk);
                if (seen.count(k)) continue;
                seen.insert(k);
                nb.push_back(c);
                if ((int)nb.size() >= width) break;
            }
            beam = nb;
            printf("INFO n=%d best_f=%.12f elapsed=%.1f\n", n, beam[0].f, elapsed());
            fflush(stdout);
            if (beam[0].f > 1 - TOL) {
                int cnt = 0;
                for (auto& c : beam)
                    if (c.f > 1 - TOL && cnt < 8) {
                        printf("SOL n=%d f=%.17g skel=%s gates=%s\n", n, c.f, skel_str(c.sk).c_str(),
                               gates_str(c.g).c_str());
                        cnt++;
                    }
                break;
            }
            if (elapsed() > tlimit) {
                printf("INFO timeout\n");
                break;
            }
        }
    } else if (mode == "grow") {
        // ADAPT-like growth: insert a single CZ or an identity pair CZ.I.CZ at ANY position (pair insertion leaves the
        // circuit unchanged, so f never decreases), re-optimise (warm start), keep the best `width`.
        int width, nmax, quick, sample;
        double tlimit;
        cin >> width >> nmax >> tlimit >> quick >> sample;
        int n0;
        cin >> n0;
        vector<pair<int, int>> sk0(n0);
        for (auto& e : sk0) cin >> e.first >> e.second;
        int haswarm = 0;
        cin >> haswarm;
        vector<M2> g0;
        if (haswarm) {
            g0.resize(NQ + 2 * n0);
            for (auto& m : g0) {
                double v[8];
                for (int j = 0; j < 8; j++) cin >> v[j];
                m = {cd(v[0], v[1]), cd(v[2], v[3]), cd(v[4], v[5]), cd(v[6], v[7])};
            }
        }
        struct Cand {
            double f;
            vector<pair<int, int>> sk;
            vector<M2> g;
        };
        mt19937_64 rng0(seed);
        vector<Cand> beam;
        {
            Inst in(P, sk0);
            InstResult r = in.multistart(haswarm ? 1 : restarts, maxsweeps, TOL, rng0, haswarm ? &g0 : nullptr);
            beam.push_back({r.f, sk0, r.gates});
        }
        const M2 I2 = {1, 0, 0, 1};
        int step = 0;
        while (beam[0].f < 1 - TOL && (int)beam[0].sk.size() < nmax && elapsed() < tlimit) {
            step++;
            struct Job {
                int b, p, e, pair;
            };
            vector<Job> jobs;
            for (int b = 0; b < (int)beam.size(); b++) {
                vector<Job> js;
                int n = beam[b].sk.size();
                for (int p = 0; p <= n; p++)
                    for (int e = 0; e < (int)P.edges.size(); e++)
                        for (int pr = 0; pr < 2; pr++) js.push_back({b, p, e, pr});
                if (sample > 0 && (int)js.size() > sample) {
                    shuffle(js.begin(), js.end(), rng0);
                    js.resize(sample);
                }
                jobs.insert(jobs.end(), js.begin(), js.end());
            }
            vector<Cand> next(jobs.size());
            atomic<int> idx(0);
            vector<thread> th;
            for (int t = 0; t < nthreads; t++) {
                th.emplace_back([&, t]() {
                    mt19937_64 rng(seed * 131 + t * 1009 + step * 7);
                    while (true) {
                        int i = idx++;
                        if (i >= (int)jobs.size()) break;
                        const Job& J = jobs[i];
                        const Cand& B = beam[J.b];
                        vector<pair<int, int>> sk = B.sk;
                        vector<M2> g = B.g;
                        int k = J.pair ? 2 : 1;
                        sk.insert(sk.begin() + J.p, k, P.edges[J.e]);
                        g.insert(g.begin() + NQ + 2 * J.p, 2 * k, I2);
                        Inst in(P, sk);
                        InstResult r = in.multistart(1, quick, TOL, rng, &g);
                        next[i] = {r.f, sk, r.gates};
                    }
                });
            }
            for (auto& x : th) x.join();
            // rank: f, then fewer CZ
            sort(next.begin(), next.end(), [](const Cand& a, const Cand& b) {
                if (fabs(a.f - b.f) > 1e-12) return a.f > b.f;
                return a.sk.size() < b.sk.size();
            });
            set<string> seen;
            vector<Cand> nb;
            for (auto& c : next) {
                string key = skel_str(c.sk);
                if (seen.count(key)) continue;
                seen.insert(key);
                nb.push_back(c);
                if ((int)nb.size() >= width) break;
            }
            // full convergence for the leader
            {
                Inst in(P, nb[0].sk);
                InstResult r = in.multistart(1, maxsweeps, TOL, rng0, &nb[0].g);
                if (r.f >= nb[0].f) {
                    nb[0].f = r.f;
                    nb[0].g = r.gates;
                }
            }
            beam = nb;
            printf("INFO step=%d n=%zu best_f=%.12f elapsed=%.1f\n", step, beam[0].sk.size(), beam[0].f, elapsed());
            fflush(stdout);
        }
        for (auto& c : beam)
            if (c.f > 1 - TOL) {
                printf("SOL n=%zu f=%.17g skel=%s gates=%s\n", c.sk.size(), c.f, skel_str(c.sk).c_str(),
                       gates_str(c.g).c_str());
            }
        if (beam[0].f < 1 - TOL) printf("INFO nosol best_f=%.12f n=%zu\n", beam[0].f, beam[0].sk.size());
    } else if (mode == "inst" || mode == "prune") {
        int n;
        double tlimit;
        cin >> tlimit >> n;
        vector<pair<int, int>> sk(n);
        for (auto& e : sk) cin >> e.first >> e.second;
        int haswarm = 0;
        cin >> haswarm;
        vector<M2> warm;
        if (haswarm) {
            warm.resize(NQ + 2 * n);
            for (auto& m : warm) {
                double v[8];
                for (int j = 0; j < 8; j++) cin >> v[j];
                m = {cd(v[0], v[1]), cd(v[2], v[3]), cd(v[4], v[5]), cd(v[6], v[7])};
            }
        }
        mt19937_64 rng(seed);
        auto mul = [](const M2& x, const M2& y) {  // x*y
            return M2{x.a * y.a + x.b * y.c, x.a * y.b + x.b * y.d, x.c * y.a + x.d * y.c, x.c * y.b + x.d * y.d};
        };
        auto delete_warm = [&](const vector<pair<int, int>>& skl, vector<M2> g, int i) {
            int a = skl[i].first, b = skl[i].second;
            M2 ga = g[NQ + 2 * i], gb = g[NQ + 2 * i + 1];
            for (int qq = 0; qq < 2; qq++) {
                int q = qq ? b : a;
                const M2& gq = qq ? gb : ga;
                int slot = q;
                for (int j = i - 1; j >= 0; j--) {
                    if (skl[j].first == q) {
                        slot = NQ + 2 * j;
                        break;
                    }
                    if (skl[j].second == q) {
                        slot = NQ + 2 * j + 1;
                        break;
                    }
                }
                g[slot] = mul(gq, g[slot]);
            }
            g.erase(g.begin() + NQ + 2 * i, g.begin() + NQ + 2 * i + 2);
            return g;
        };
        if (mode == "inst") {
            Inst in(P, sk);
            InstResult r = in.multistart(restarts, maxsweeps, TOL, rng, haswarm ? &warm : nullptr);
            printf("%s n=%d f=%.17g skel=%s gates=%s\n", r.f > 1 - TOL ? "SOL" : "FAIL", n, r.f, skel_str(sk).c_str(),
                   gates_str(r.gates).c_str());
        } else {
            Inst in0(P, sk);
            InstResult r0 = in0.multistart(restarts, maxsweeps, TOL, rng, haswarm ? &warm : nullptr);
            if (r0.f < 1 - TOL) {
                printf("FAIL start skeleton f=%.17g\n", r0.f);
                return 0;
            }
            vector<pair<int, int>> cur = sk;
            InstResult curr = r0;
            bool improved = true;
            while (improved && elapsed() < tlimit) {
                improved = false;
                int m = cur.size();
                atomic<int> idx(0);
                atomic<int> found(-1);
                vector<InstResult> res(m);
                vector<thread> th;
                for (int t = 0; t < nthreads; t++) {
                    th.emplace_back([&, t]() {
                        mt19937_64 rng2(seed * 13 + t * 7 + m);
                        while (true) {
                            int i = idx++;
                            if (i >= m) break;
                            if (found >= 0) break;
                            auto c = cur;
                            c.erase(c.begin() + i);
                            vector<M2> w = delete_warm(cur, curr.gates, i);
                            Inst in(P, c);
                            InstResult r = in.multistart(restarts, maxsweeps, TOL, rng2, &w);
                            res[i] = r;
                            if (r.f > 1 - TOL) {
                                int exp = -1;
                                found.compare_exchange_strong(exp, i);
                            }
                        }
                    });
                }
                for (auto& x : th) x.join();
                if (found >= 0) {
                    cur.erase(cur.begin() + found);
                    curr = res[found];
                    improved = true;
                    printf("INFO pruned to n=%zu elapsed=%.1f\n", cur.size(), elapsed());
                    fflush(stdout);
                }
            }
            printf("SOL n=%zu f=%.17g skel=%s gates=%s\n", cur.size(), curr.f, skel_str(cur).c_str(),
                   gates_str(curr.gates).c_str());
        }
    }
    return 0;
}
