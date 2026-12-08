# Function-level source diff

The complete unified diff below compares same-named functions from the producer `RuleSGeo` and verifier `RuleS` classes, then same-named top-level driver functions. Function line ranges, source hashes, and diff-line counts are recorded in `results.json`.

```diff
--- geo_lib.py:__init__
+++ vrs.py:__init__
@@ -1,22 +1,27 @@
-    def __init__(self, laws: np.ndarray, keys: Sequence[int], Ma: int, Mb: int,
-                 alpha1: float, alpha2: float, eta0: float = 0.5):
-        self.P = np.asarray(laws, float)  # (K, ncell)
+    def __init__(self, m, A, B, keys, alpha1=1e-7, alpha2=1e-7, eta0=0.5, f=None, centre=True,
+                 ref_marg=None):
+        self.m = np.asarray(m, dtype=float)
+        self.K, self.C = self.m.shape
+        assert self.C == A * B
+        self.A, self.B = A, B
         self.keys = list(keys)
-        self.K = len(self.keys)
-        self.Ma, self.Mb = Ma, Mb
-        self.ncell = Ma * Mb
         self.alpha1, self.alpha2 = alpha1, alpha2
-        self.thr1, self.thr2 = math.log(1 / alpha1), math.log(1 / alpha2)
-        self.F = double_center(np.log(eta0 * self.P + (1 - eta0) / self.ncell), Ma, Mb)
-        self.theta = np.geomspace(0.05, 0.95, 12)
-        self.logw = np.log(np.full(12, 1 / 12))
+        if f is None:
+            f = np.log(eta0 * self.m + (1.0 - eta0) / self.C)
+            if centre:
+                f = double_centre(f, A, B)
+        self.f = np.asarray(f, dtype=float)
         K = self.K
+        # b_ji = max_x (f_i - f_j); log(1 + theta Y_ji(x)) is evaluated lazily on observed cells
         self.b = np.full((K, K), np.nan)
         for j in range(K):
             for i in range(K):
-                if i != j:
-                    self.b[j, i] = np.max(self.F[i] - self.F[j])
-        assert np.all(self.b[~np.isnan(self.b)] > 0)
-        Pa = self.P.reshape(K, Ma, Mb).sum(2).mean(0)
-        Pb = self.P.reshape(K, Ma, Mb).sum(1).mean(0)
-        self.pa_ref, self.pb_ref = Pa / Pa.sum(), Pb / Pb.sum()
+                if i == j:
+                    continue
+                b = float(np.max(self.f[i] - self.f[j]))
+                assert b > 0, (j, i, b)
+                self.b[j, i] = b
+        if ref_marg is None:
+            M3 = self.m.reshape(K, A, B)
+            ref_marg = (M3.sum(axis=2).mean(axis=0), M3.sum(axis=1).mean(axis=0))
+        self.ref_a, self.ref_b = ref_marg
--- geo_lib.py:_profile_eta
+++ vrs.py:_profile_eta
@@ -0,0 +1,30 @@
+    def _profile_eta(n0, mj, Bg, iters=80):
+        """argmax_eta in [0,1] of sum n0 log(eta mj + (1-eta) Bg); returns (L, eta)."""
+        sel = n0 > 0
+        if not np.any(sel):
+            return 0.0, 0.5
+        n, a, b = n0[sel], mj[sel], Bg[sel]
+
+        def score(e):
+            den = e * a + (1 - e) * b
+            with np.errstate(divide="ignore", invalid="ignore"):
+                return float(np.sum(n * (a - b) / den))
+
+        def ll(e):
+            den = e * a + (1 - e) * b
+            with np.errstate(divide="ignore"):
+                return float(np.sum(n * np.log(den)))
+        if score(0.0) <= 0:
+            return ll(0.0), 0.0
+        s1 = score(1.0)
+        if np.isfinite(s1) and s1 >= 0:
+            return ll(1.0), 1.0
+        lo, hi = 0.0, 1.0
+        for _ in range(iters):
+            mid = 0.5 * (lo + hi)
+            if score(mid) > 0:
+                lo = mid
+            else:
+                hi = mid
+        e = 0.5 * (lo + hi)
+        return ll(e), e
--- geo_lib.py:bound
+++ vrs.py:bound
@@ -1,2 +0,0 @@
-    def bound(self):
-        return max(self.alpha2, (self.K - 1) * self.alpha1)
--- geo_lib.py:decide
+++ vrs.py:decide
@@ -1,17 +1,11 @@
-    def decide(self, cells, split_seed):
-        """cells: int array of cell indices (u*Mb + v) for one run."""
-        cells = np.asarray(cells)
-        N = len(cells)
-        rng = np.random.default_rng(split_seed)
-        perm = rng.permutation(N)
-        n0 = (N * 2) // 8
-        in0 = np.zeros(N, bool)
-        in0[perm[:n0]] = True
-        c_full = np.bincount(cells, minlength=self.ncell).astype(float)
-        c0 = np.bincount(cells[in0], minlength=self.ncell).astype(float)
-        c1 = c_full - c0
-        LE = self.pair_log_e(c_full)
-        LI, fits = self.log_e_indep(c0, c1)
-        out = self.decide_from(LE, LI)
-        out.update(N=int(N), n0=int(n0), n1=int(N - n0), d0_fits=fits)
-        return out, LE, LI
+    def decide(self, full, n0, n1):
+        PL = self.pair_log_e(full)
+        minpair = PL.min(axis=1)
+        thr1 = math.log(1 / self.alpha1)
+        thr2 = math.log(1 / self.alpha2)
+        A_set = [self.keys[j] for j in range(self.K) if minpair[j] >= thr1]
+        lei, fits = self.log_e_indep(n0, n1, return_fit=True)
+        cert = A_set[0] if (len(A_set) == 1 and lei >= thr2) else None
+        dhat = self.keys[int(np.argmax(minpair))]
+        return {"certified": cert, "A_set": A_set, "min_pair_log_e": {self.keys[j]: float(minpair[j]) for j in range(self.K)},
+                "log_e_indep": float(lei), "d0_fits": fits, "dhat": dhat, "thr1": thr1, "thr2": thr2}
--- geo_lib.py:decide_from
+++ vrs.py:decide_from
@@ -1,15 +0,0 @@
-    def decide_from(self, LE, LI):
-        Lm = np.where(np.isnan(LE), np.inf, LE).min(1)
-        passes = Lm >= self.thr1
-        d_hat_i = int(np.argmax(Lm))
-        cert = bool(passes.sum() == 1 and passes[d_hat_i] and LI >= self.thr2)
-        return {
-            "d_hat": self.keys[d_hat_i],
-            "certified": cert,
-            "certified_key": self.keys[d_hat_i] if cert else None,
-            "n_keys_passing_pairs": int(passes.sum()),
-            "min_pair_log_e_by_key": {str(k): float(x) for k, x in zip(self.keys, Lm)},
-            "log_EI": float(LI),
-            "thr_pair": self.thr1,
-            "thr_indep": self.thr2,
-        }
--- geo_lib.py:log_e_indep
+++ vrs.py:log_e_indep
@@ -1,28 +1,30 @@
-    def log_e_indep(self, c0, c1):
-        c0 = np.asarray(c0, float).ravel()
-        c1 = np.asarray(c1, float).ravel()
-        n0, n1 = c0.sum(), c1.sum()
-        comps = []
-        fits = []
-        for bg in ("uniform", "product_d0"):
-            if bg == "uniform":
-                B = np.full(self.ncell, 1.0 / self.ncell)
-            else:
-                C0 = c0.reshape(self.Ma, self.Mb)
-                s = 16.0
-                pa = (C0.sum(1) + s * self.pa_ref) / (n0 + s)
-                pb = (C0.sum(0) + s * self.pb_ref) / (n0 + s)
-                B = (pa[:, None] * pb[None, :]).ravel()
-            eta, ll = self.profile_eta(c0, B, self.P)
-            m = ll.max()
-            tol = 1e-9 * max(1.0, abs(m))
-            best = int(np.argmax(ll >= m - tol))
-            Q = 0.99 * (B + eta[best] * (self.P[best] - B)) + 0.01 / self.ncell
-            comps.append(float((c1 * np.log(Q)).sum()))
-            fits.append({"background": bg, "d0_key": self.keys[best], "eta": float(eta[best])})
-        num = float(_logsumexp(np.array(comps) + np.log(0.5), axis=0))
-        C1 = c1.reshape(self.Ma, self.Mb)
-        a1, b1 = C1.sum(1), C1.sum(0)
+    def log_e_indep(self, n0, n1, return_fit=False):
+        n0 = np.asarray(n0, dtype=float)
+        n1 = np.asarray(n1, dtype=float)
+        A, B, C = self.A, self.B, self.C
+        N0 = n0.sum()
+        a0 = n0.reshape(A, B).sum(axis=1)
+        b0 = n0.reshape(A, B).sum(axis=0)
+        pa = (a0 + 16 * self.ref_a) / (N0 + 16)
+        pb = (b0 + 16 * self.ref_b) / (N0 + 16)
+        backgrounds = [np.full(C, 1.0 / C), np.outer(pa, pb).ravel()]
+        ells, fits = [], []
+        for Bg in backgrounds:
+            res = [self._profile_eta(n0, self.m[j], Bg) for j in range(self.K)]
+            Ls = np.array([r[0] for r in res])
+            Lmax = Ls.max()
+            tol = 1e-9 * max(1.0, abs(Lmax))
+            jsel = int(np.nonzero(Ls >= Lmax - tol)[0][0])
+            eta = res[jsel][1]
+            Qh = 0.99 * (eta * self.m[jsel] + (1 - eta) * Bg) + 0.01 / C
+            ells.append(float(np.sum(n1 * np.log(Qh))))
+            fits.append((self.keys[jsel], eta))
+        N1 = n1.sum()
+        a1 = n1.reshape(A, B).sum(axis=1)
+        b1 = n1.reshape(A, B).sum(axis=0)
         with np.errstate(divide="ignore", invalid="ignore"):
-            den = float(np.where(a1 > 0, a1 * np.log(a1 / n1), 0).sum() + np.where(b1 > 0, b1 * np.log(b1 / n1), 0).sum())
-        return num - den, fits
+            den = float(np.sum(np.where(a1 > 0, a1 * np.log(a1 / N1), 0.0)) +
+                        np.sum(np.where(b1 > 0, b1 * np.log(b1 / N1), 0.0)))
+        num = logsumexp(np.array(ells) + math.log(0.5))
+        val = num - den
+        return (val, fits) if return_fit else val
--- geo_lib.py:pair_log_e
+++ vrs.py:pair_log_e
@@ -1,14 +1,15 @@
     def pair_log_e(self, counts):
-        c = np.asarray(counts, float).ravel()
-        nz = np.nonzero(c)[0]
-        cz = c[nz]
+        """counts: (C,) -> (K, K) log E_ji (diagonal +inf)."""
+        c = np.asarray(counts, dtype=float)
+        idx = np.nonzero(c)[0]
+        cv = c[idx]
+        fx = self.f[:, idx]                                   # (K, n_obs)
         K = self.K
-        LE = np.full((K, K), np.nan)
+        out = np.full((K, K), np.inf)
         for j in range(K):
-            for i in range(K):
-                if i == j:
-                    continue
-                Y = (self.F[j, nz] - self.F[i, nz]) / self.b[j, i]
-                L = (cz[None, :] * np.log1p(self.theta[:, None] * np.maximum(Y[None, :], -1.0))).sum(1)
-                LE[j, i] = float(_logsumexp(L + self.logw, axis=0))
-        return LE
+            Y = (fx[j][None, :] - fx) / np.where(np.isnan(self.b[j]), 1.0, self.b[j])[:, None]   # (K, n_obs)
+            S = np.einsum("kix,x->ik", np.log1p(THETAS[:, None, None] * Y[None, :, :]), cv) + LOGW   # (K, 12)
+            row = logsumexp(S, axis=1)
+            row[j] = np.inf
+            out[j] = row
+        return out
--- geo_lib.py:profile_eta
+++ vrs.py:profile_eta
@@ -1,23 +0,0 @@
-    def profile_eta(c0, B, Pm, iters=40):
-        Dm = Pm - B[None, :]
-        Kk = Pm.shape[0]
-
-        def score(eta):
-            den = B[None, :] + eta[:, None] * Dm
-            r = Dm / den
-            return (c0[None, :] * r).sum(1), -(c0[None, :] * r * r).sum(1)
-
-        lo, hi = np.zeros(Kk), np.ones(Kk)
-        g0, _ = score(lo)
-        g1, _ = score(hi)
-        eta = np.full(Kk, 0.5)
-        for _ in range(iters):
-            g, h = score(eta)
-            lo = np.where(g > 0, eta, lo)
-            hi = np.where(g <= 0, eta, hi)
-            new = eta - g / np.where(h < 0, h, -1e300)
-            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
-            eta = np.where(bad, 0.5 * (lo + hi), new)
-        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
-        ll = (c0[None, :] * np.log(B[None, :] + eta[:, None] * Dm)).sum(1)
-        return eta, ll
--- g5_null_passrate.py:draw
+++ v5_geo_nulls.py:draw
@@ -0,0 +1,7 @@
+def draw(law, N, eps, rng):
+    u = rng.integers(0, M, N)
+    v = rng.integers(0, M, N)
+    if law in ("N4", "N5"):
+        m = rng.random(N) < eps
+        v = np.where(m, u if law == "N4" else (M - u) % M, v)
+    return u, v
--- g5_null_passrate.py:hnp_success_rate
+++ v5_geo_nulls.py:hnp_success_rate
@@ -1,9 +0,0 @@
-def hnp_success_rate(n, t, N, reps, rng, d_true):
-    hits = 0
-    M = 1 << t
-    for _ in range(reps):
-        u = rng.integers(0, M, N)
-        v = rng.integers(0, M, N)
-        ok, _ = L.hnp_recover_top_k(u % n, v % n, n, t, d_true, top_k=10)
-        hits += ok
-    return hits
--- g5_null_passrate.py:main
+++ v5_geo_nulls.py:main
@@ -1,90 +1,61 @@
-def main(repo, out, reps=400, n_perm=999):
+def main(out, reps=400, n_perm=999, rs_reps=200, kf_reps=200):
+    t0 = time.time()
     rng = np.random.default_rng(777)
-    res = {"reps": reps, "n_perm": n_perm, "C_succ": {}, "their_gates": {}, "rule_s_index": {}, "applied_to_other_runs": {}}
-    # ---------------- C_succ
-    res["C_succ"]["n7_hnp_top10_analytic"] = "top_k = 10 >= n = 7, so every d in [0, 7) is verified; the true key always verifies -> success = 1 for ANY data (incl. the all-zero syntax-checker output, whose file records success = true)"
-    hs = hnp_success_rate(7, 6, 1024, 2000, rng, 6)
-    res["C_succ"]["n7_hnp_top10_uniform_N1024"] = {"success": hs, "reps": 2000}
-    hs31 = hnp_success_rate(31, 8, 1024, 2000, rng, 18)
-    res["C_succ"]["n31_hnp_top10_uniform_N1024"] = {"success": hs31, "reps": 2000, "rate": hs31 / 2000, "wilson95": L.wilson(hs31, 2000)}
-    p0 = p0_direct_success(4096, 2000, rng)
-    res["C_succ"]["p0_t3_direct_verify_uniform_N4096"] = {"success": p0, "reps": 2000}
-    res["C_succ"]["p0_22bit_from_their_numbers"] = {"expected_random_hits": 10.0, "source": "results/shor_22bit_t12_analysis.md ('expected 10.0 from random alone')",
-                                                     "P_at_least_one_hit_poisson": 1 - float(np.exp(-10.0))}
-    res["C_succ"]["p0_19bit_t12_from_their_numbers"] = {"observed_hits": 1, "expected_random_hits": [0.076, 0.095],
-                                                         "source": "results/shor_19bit_t12_step1_analysis.md, shor_19bit_t14_step2_analysis.md",
-                                                         "P_at_least_one_hit_poisson": [1 - float(np.exp(-0.076)), 1 - float(np.exp(-0.095))]}
-    print("C_succ:", res["C_succ"])
-    # ---------------- their gates under key-free laws
-    _, c = None, None
-    ibm_u, ibm_v = [], []
-    for f in ["shor_4bit_t6_1024shots_hnp_ibm_phase1.json", "shor_4bit_t6_1024shots_hnp_ibm_rep1.json",
-              "shor_4bit_t6_1024shots_hnp_ibm_rep2.json", "shor_4bit_t6_1024shots_hnp_ibm_rep3.json"]:
-        _, cc = L.load_counts(os.path.join(repo, "results", f))
-        u, v, _ = L.expand_shots(cc, 6, 3)
-        ibm_u.append(u); ibm_v.append(v)
-    ibm_uv = (np.concatenate(ibm_u), np.concatenate(ibm_v))
-    keys, Pidx, _ = index_laws(7, 6)
-    b1, b2, a = budget(7)
-    rs = L.RuleSGeo(Pidx, keys, 7, 7, a, a)
-    plan = [("N1", 294, None), ("N1", 512, None), ("N1", 4096, None), ("N2", 4096, None), ("N3", 736, None),
-            ("N4", 294, 0.05), ("N4", 512, 0.05), ("N4", 512, 0.10), ("N4", 512, 0.20),
+    sq, nll = L.s1_tables(n, t)
+    Pj = np.array([L.exact_law_uvr(n, j, t).sum(axis=2) for j in range(1, n)])
+    PjB = np.array([L.pushforward_index(Pj[i], n, M) for i in range(n - 1)])
+    rsB = vrs.RuleS(PjB.reshape(6, 49), 7, 7, keys=list(range(1, 7)), alpha1=5e-8, alpha2=5e-8,
+                    ref_marg=(PjB[0].sum(axis=1), PjB[0].sum(axis=0)))
+    thr2 = math.log(1 / 5e-8)
+    O = {"reps": reps, "n_perm": n_perm, "rs_reps": rs_reps, "their_rule": {}, "rule_s_B": {}, "target_plus_KF": {}}
+    plan = [("N1", 294, None), ("N1", 512, None), ("N4", 512, 0.05), ("N4", 512, 0.10), ("N4", 512, 0.20),
             ("N5", 294, 0.05), ("N5", 512, 0.10), ("N5", 512, 0.20)]
-    for (sc, N, eps) in plan:
-        key = f"{sc}_N{N}" + (f"_eps{eps}" if eps is not None else "")
-        rr = reps if N <= 1024 else max(100, reps // 2)
-        cnt = {"S1_LR": 0, "S1_sq": 0, "S2": 0, "S1LR_and_S2": 0}
-        rs_cnt = {"certified_any": 0, "certified_6": 0, "certified_other": 0}
-        rs_reps = min(rr, 200)
-        for q in range(rr):
-            u, v, st = scenario(sc, N, rng, ibm_uv=ibm_uv, eps=eps)
-            p_lr, p_sq, p2 = their_tests(u, v, n_perm, rng)
-            cnt["S1_LR"] += p_lr < 0.05
-            cnt["S1_sq"] += p_sq < 0.05
-            cnt["S2"] += p2 < 0.05
-            cnt["S1LR_and_S2"] += (p_lr < 0.05) and (p2 < 0.05)
-            if q < rs_reps:
-                cells = S_IDX[u] * 7 + S_IDX[v]
-                if st is None:
-                    dec, _, _ = rs.decide(cells, 50_000 + q)
-                else:  # per-run E_I product, pair tests on all shots (our pooled rule)
-                    LE = rs.pair_log_e(np.bincount(cells, minlength=49).astype(float))
-                    LI = 0.0
-                    for s_ in np.unique(st):
-                        d_, _, li = rs.decide(cells[st == s_], 60_000 + 10 * q + int(s_))
-                        LI += li
-                    dec = rs.decide_from(LE, LI)
-                if dec["certified"]:
-                    rs_cnt["certified_any"] += 1
-                    rs_cnt["certified_6" if dec["certified_key"] == 6 else "certified_other"] += 1
-        res["their_gates"][key] = {k: {"count": int(x), "reps": rr, "rate": x / rr, "wilson95": L.wilson(int(x), rr)} for k, x in cnt.items()}
-        res["rule_s_index"][key] = {k: {"count": int(x), "reps": rs_reps, "rate": x / rs_reps,
-                                        "clopper95_upper": L.clopper_upper(int(x), rs_reps)} for k, x in rs_cnt.items()}
-        print(f"{key:18s} their: S1_LR {cnt['S1_LR']}/{rr}  S1_sq {cnt['S1_sq']}/{rr}  S2 {cnt['S2']}/{rr}  both {cnt['S1LR_and_S2']}/{rr} | "
-              f"ruleS(index) cert any {rs_cnt['certified_any']}/{rs_reps} (6: {rs_cnt['certified_6']}, other: {rs_cnt['certified_other']})")
-    # ---------------- their S1/S2 gates applied (by us) to the Phase-0 t = 3 hardware run
-    _, cc = L.load_counts(os.path.join(repo, "results/_ibm_4bit_counts.json"))
-    u, v, _ = L.expand_shots(cc, 3, 3)
-    Rsq3, Rnll3 = L.s1_residual_tables(7, 3)
-    s3 = L.s2_index(np.arange(8), 7, 3)
-    jr, kr = u % 7, v % 7
-    out_p = {}
-    for name, R in (("S1_LR", Rnll3), ("S1_sq", Rsq3)):
-        obs = L.s1_stat_from_tables(L.table(jr, kr, 7, 7), R, DC)
-        null = np.concatenate([L.s1_stat_from_tables(T, R, DC) for T in L.perm_tables(jr, kr, 7, 7, 2999, np.random.default_rng(31))])
-        out_p[name] = (1 + int((null <= obs).sum())) / 3000
-    obs2 = L.s2_table_frac(L.table(s3[u], s3[v], 7, 7), 7, DC)
-    null2 = np.concatenate([L.s2_table_frac(T, 7, DC) for T in L.perm_tables(s3[u], s3[v], 7, 7, 2999, np.random.default_rng(32))])
-    out_p["S2"] = (1 + int((null2 >= obs2).sum())) / 3000
-    out_p["S2_dclass"] = float(obs2)
-    # all classes for S2 on this run
-    cls_p = {}
-    for drep in range(1, 4):
-        cls = (drep, 7 - drep)
-        o = L.s2_table_frac(L.table(s3[u], s3[v], 7, 7), 7, cls)
-        nl = np.concatenate([L.s2_table_frac(T, 7, cls) for T in L.perm_tables(s3[u], s3[v], 7, 7, 2999, np.random.default_rng(40 + drep))])
-        cls_p[f"{drep},{7 - drep}"] = {"frac": float(o), "p": (1 + int((nl >= o).sum())) / 3000}
-    out_p["S2_all_classes"] = cls_p
-    res["applied_to_other_runs"]["P0-IBM-fez-4bit-t3"] = out_p
-    print("their gates applied to P0 t=3 run:", out_p)
-    json.dump(res, open(out, "w"), indent=1)
+    for law, N, eps in plan:
+        key = f"{law}_N{N}" + (f"_eps{eps}" if eps else "")
+        cnt = {"S1_LR": 0, "S1_sq": 0, "S2": 0, "S1_LR_and_S2": 0}
+        rs_cnt = {"cert_6": 0, "cert_other": 0, "cert_other_keys": {}}
+        for r in range(reps):
+            u, v = draw(law, N, eps, rng)
+            p = their_tests(u, v, sq, nll, rng, n_perm)
+            cnt["S1_LR"] += p["S1_LR"] < 0.05
+            cnt["S1_sq"] += p["S1_sq"] < 0.05
+            cnt["S2"] += p["S2"] < 0.05
+            cnt["S1_LR_and_S2"] += (p["S1_LR"] < 0.05) and (p["S2"] < 0.05)
+            if r < rs_reps:
+                cells = L.index_map(u, n, M) * 7 + L.index_map(v, n, M)
+                full, n0, n1 = vrs.split_counts_random(cells, 49, rng)
+                dec = rsB.decide(full, n0, n1)
+                c = dec["certified"]
+                if c == 6:
+                    rs_cnt["cert_6"] += 1
+                elif c is not None:
+                    rs_cnt["cert_other"] += 1
+                    rs_cnt["cert_other_keys"][c] = rs_cnt["cert_other_keys"].get(c, 0) + 1
+        O["their_rule"][key] = {k: {"count": int(v), "rate": v / reps, "wilson95": L.wilson(int(v), reps)} for k, v in cnt.items()}
+        O["rule_s_B"][key] = {**rs_cnt, "reps": min(reps, rs_reps)}
+        print(key, {k: round(v / reps, 3) for k, v in cnt.items()}, rs_cnt, flush=True)
+    # ---------------- target + KF gate, both 8192 shots from the same key-free law
+    for law, eps in (("N4", 0.05), ("N4", 0.10), ("N4", 0.02), ("N5", 0.05)):
+        key = f"{law}_N8192_eps{eps}"
+        wrong = kfpass = both = cert6 = 0
+        for _ in range(kf_reps):
+            u, v = draw(law, 8192, eps, rng)
+            cells = L.index_map(u, n, M) * 7 + L.index_map(v, n, M)
+            dec = rsB.decide(*vrs.split_counts_random(cells, 49, rng))
+            c = dec["certified"]
+            w = c is not None and c != 6
+            wrong += w
+            cert6 += c == 6
+            u2, v2 = draw(law, 8192, eps, rng)
+            cells2 = L.index_map(u2, n, M) * 7 + L.index_map(v2, n, M)
+            full, n0, n1 = vrs.split_counts_random(cells2, 49, rng)
+            kf_dec = rsB.decide(full, n0, n1)
+            stop = (kf_dec["certified"] is not None) or (kf_dec["log_e_indep"] >= thr2)
+            kfpass += not stop
+            both += w and (not stop)
+        O["target_plus_KF"][key] = {"reps": kf_reps, "target_wrong_cert": wrong, "target_cert_6": cert6, "KF_pass": kfpass,
+                                    "both_wrong_and_pass": both, "both_rate": both / kf_reps, "both_wilson95": L.wilson(both, kf_reps)}
+        print(key, O["target_plus_KF"][key], flush=True)
+    O["elapsed_sec"] = time.time() - t0
+    json.dump(O, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
+    print("elapsed", O["elapsed_sec"])
--- g5_null_passrate.py:p0_direct_success
+++ v5_geo_nulls.py:p0_direct_success
@@ -1,15 +0,0 @@
-def p0_direct_success(N, reps, rng, n=7, t=3, d_true=6):
-    """Phase-0 extract(): Pass 1 d=(r-j)k^-1, Pass 2 same-r pairs; success iff any candidate == d."""
-    M = 1 << t
-    hits = 0
-    for _ in range(reps):
-        j = rng.integers(0, M, N) % n
-        k = rng.integers(0, M, N) % n
-        r = rng.integers(0, 8, N) % n
-        ok = False
-        nz = k != 0
-        inv = np.array([0] + [pow(x, -1, n) for x in range(1, n)])
-        if np.any(((r[nz] - j[nz]) * inv[k[nz]]) % n == d_true):
-            ok = True
-        hits += ok
-    return hits
--- g5_null_passrate.py:sample_bits
+++ v5_geo_nulls.py:sample_bits
@@ -1,3 +0,0 @@
-def sample_bits(N, q, rng, nb=6):
-    bits = (rng.random((N, nb)) < q).astype(np.int64)
-    return (bits << np.arange(nb)[None, :]).sum(1)
--- g5_null_passrate.py:scenario
+++ v5_geo_nulls.py:scenario
@@ -1,24 +0,0 @@
-def scenario(name, N, rng, ibm_uv=None, eps=None):
-    if name == "N1":
-        return rng.integers(0, M6, N), rng.integers(0, M6, N), None
-    if name == "N2":
-        u, v = ibm_uv
-        iu = rng.integers(0, len(u), N)
-        iv = rng.integers(0, len(v), N)
-        return u[iu], v[iv], None
-    if name == "N3":
-        sizes = [32, 64, 128, 256, 256]
-        qs = [0.50, 0.44, 0.38, 0.32, 0.26]
-        us, vs, st = [], [], []
-        for i, (s, q) in enumerate(zip(sizes, qs)):
-            us.append(sample_bits(s, q, rng))
-            vs.append(sample_bits(s, q, rng))
-            st.append(np.full(s, i))
-        return np.concatenate(us), np.concatenate(vs), np.concatenate(st)
-    if name in ("N4", "N5"):
-        u = rng.integers(0, M6, N)
-        v = rng.integers(0, M6, N)
-        m = rng.random(N) < eps
-        v = np.where(m, u if name == "N4" else (M6 - u) % M6, v)
-        return u, v, None
-    raise ValueError(name)
--- g5_null_passrate.py:their_tests
+++ v5_geo_nulls.py:their_tests
@@ -1,26 +1,20 @@
-def their_tests(u, v, n_perm, rng):
-    """p-values of S1 (LR and sq) and S2 for one dataset (pooled, plain shuffle)."""
-    jr, kr = u % N7, v % N7
-    T1 = L.table(jr, kr, N7, N7)
-    o_lr = L.s1_stat_from_tables(T1, RNLL, DC)
-    o_sq = L.s1_stat_from_tables(T1, RSQ, DC)
-    sj, sk = S_IDX[u], S_IDX[v]
-    o2 = L.s2_table_frac(L.table(sj, sk, N7, N7), N7, DC)
-    # one shared permutation stream: permute shot order of v, derive both tables
-    ge_lr = ge_sq = ge2 = 0
+def their_tests(u, v, sq, nll, rng, n_perm):
+    a, b = u % n, v % n
+    sj, sk = L.index_map(u, n, M), L.index_map(v, n, M)
     N = len(u)
-    B0 = 0
-    while B0 < n_perm:
-        B = min(333, n_perm - B0)
-        P = rng.permuted(np.tile(np.arange(N), (B, 1)), axis=1)
-        vp = v[P]
-        codes1 = jr[None, :] * N7 + (vp % N7) + (np.arange(B)[:, None] * 49)
-        Tp1 = np.bincount(codes1.ravel(), minlength=B * 49).reshape(B, N7, N7)
-        codes2 = sj[None, :] * N7 + S_IDX[vp] + (np.arange(B)[:, None] * 49)
-        Tp2 = np.bincount(codes2.ravel(), minlength=B * 49).reshape(B, N7, N7)
-        ge_lr += int(np.count_nonzero(L.s1_stat_from_tables(Tp1, RNLL, DC) <= o_lr))
-        ge_sq += int(np.count_nonzero(L.s1_stat_from_tables(Tp1, RSQ, DC) <= o_sq))
-        ge2 += int(np.count_nonzero(L.s2_table_frac(Tp2, N7, DC) >= o2))
-        B0 += B
-    f = lambda g: (1 + g) / (1 + n_perm)
-    return f(ge_lr), f(ge_sq), f(ge2)
+    P = np.argsort(rng.random((n_perm, N)), axis=1)
+    off = (np.arange(n_perm) * 49)[:, None]
+    T1 = np.bincount((off + a[None, :] * 7 + b[P]).ravel(), minlength=n_perm * 49).reshape(n_perm, 49).astype(float)
+    T2 = np.bincount((off + sj[None, :] * 7 + sk[P]).ravel(), minlength=n_perm * 49).reshape(n_perm, 7, 7).astype(float)
+    T1o = np.bincount(a * 7 + b, minlength=49).astype(float)
+    T2o = np.bincount(sj * 7 + sk, minlength=49).reshape(7, 7).astype(float)
+    dc = {6, 1}
+    out = {}
+    for name, tab in (("S1_sq", sq), ("S1_LR", nll)):
+        obs = L.best_dc_z((tab @ T1o)[None, :] / N, dc)[0]
+        nul = L.best_dc_z((T1 @ tab.T) / N, dc)
+        out[name] = (1 + int(np.sum(nul <= obs + 1e-12))) / (1 + n_perm)
+    obs = L.s2_dclass_frac_from_table(T2o, n, 6)
+    nul = L.s2_dclass_frac_from_table(T2, n, 6)
+    out["S2"] = (1 + int(np.sum(nul >= obs - 1e-12))) / (1 + n_perm)
+    return out
```
