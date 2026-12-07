"""p3b_mc.py -- V-proof2 task 3 (Monte Carlo part): loose-alpha calibration (alpha1 = alpha2 = alpha in {0.1, 0.01}) of
the FULL v4 decision, including the KF gate, at the campaign N = 8,192.

The continuous statistics (min pair log E per key, log E_I) come from the frozen rule_s_v3.py (the code the analyst
runs); the decisions at loose alpha are re-derived from them by this script's own decision function (certify j iff
j is the only key whose 9 pair tests pass, and log E_I >= log 1/alpha).  Every 8th batch is recomputed with the
independent implementation vp2lib.Rule and the loose-alpha decisions are compared (must be identical).

Parts
 M1 per-target false certification of rule S v3 on
    (a) class-(ii) BOUNDARY laws: Q = w Q_d + (1-w) Q_j (noisy key laws) with E_Q[f_d] = E_Q[f_j] exactly and d, j the
        two weak maximisers (labels d and j both checked);  (b) the ALL-TIED law (LP mixture of the 10 key laws with
        E[f_1] = ... = E[f_10]);  (c) class-(i) PRODUCT laws (marginal products of key / KF laws, uniform), including
        product laws whose f-maximiser passes the pair tests (only the independence test protects).
 M2 the full v4 protocol (Job A gate: canaries, KAT k = 2, 3, KF; Job B: 10 targets, 2 KAT replicas, canary;
    invalidation) at loose alpha; targets from boundary laws, product laws, a gate-dependent adversary (chooses the
    target law class from the KF statistic, i.e. from F_0) and honest laws.  FC^v4 per target is counted.
 M3 KF gate STOP rate on product laws (class (i): must be <= alpha2) and on the X1 KF / KF0 / KF-sym noisy laws.
Output: out/p3b_mc_<part>.json (aggregates only; laws indexed by key or kind; no file IDs).
usage: python -I p3b_mc.py M1H|M1L|M2|M3 [scale]   (M1 = M1H + M1L in one process)
"""
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(V.ROOT, "w9_rules3", "rule_s_v3.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

ALPHAS = [0.1, 0.01]
N_T = 8192
INV = {k: pow(k, -1, 11) for k in range(1, 11)}
CAL_PATTERNS = {"CALA": "01001101", "CALB": "10110010"}     # order ca[0..3], cb[0..3] (analyst_view.json)


class Engine:
    """continuous statistics from rule_s_v3 + own loose-alpha decision; cross-check with vp2lib.Rule."""

    def __init__(self, design):
        self.th = S.RuleS(design=design)
        self.mine = V.Rule(design)
        self.nbatch = 0
        self.xcheck = dict(batches=0, tables=0, decision_mismatch=0, LI_maxabs=0.0, Lm_maxabs=0.0)

    @staticmethod
    def decide(Lm, LI, a):
        thr = -math.log(a)
        passes = Lm >= thr
        npass = passes.sum(1)
        dhat = np.argmax(Lm, 1) + 1
        cert = (npass == 1) & (LI >= thr)
        return np.where(cert, dhat, 0), npass, LI >= thr

    def stats(self, full, d0, d1):
        r = self.th.decide_batch(full, d0, d1, return_pairs=False)
        Lm, LI = r["pair_min_log_e"], r["log_EI"]
        self.nbatch += 1
        if self.nbatch % 8 == 1:
            m = self.mine.decide(full, d0, d1)
            self.xcheck["batches"] += 1
            self.xcheck["tables"] += int(full.shape[0])
            self.xcheck["LI_maxabs"] = max(self.xcheck["LI_maxabs"], float(np.max(np.abs(m["LI"] - LI))))
            self.xcheck["Lm_maxabs"] = max(self.xcheck["Lm_maxabs"], float(np.max(np.abs(m["Lm"] - Lm))))
            for a in ALPHAS:
                c1, n1, i1 = self.decide(Lm, LI, a)
                c2, n2, i2 = self.decide(m["Lm"], m["LI"], a)
                self.xcheck["decision_mismatch"] += int(np.sum((c1 != c2) | (n1 != n2) | (i1 != i2)))
        return Lm, LI


def boundary_mixtures(f, A):
    """for each true key d: Q = w Q_d + (1-w) Q_j with E_Q[f_d - f_j] = 0 and d, j weak maximisers (all others strictly
    below).  j = the valid competitor with the smallest margin of d under Q_d.  Returns list of dicts."""
    E = A @ f.T                                   # E[k, j] = E_{Q_k}[f_j]  (k = law of key k+1)
    out = []
    for d in range(10):
        cands = []
        for j in range(10):
            if j == d:
                continue
            a = E[d, d] - E[d, j]
            c = E[j, d] - E[j, j]
            if not (a > 0 and c < 0):
                continue
            w = -c / (a - c)
            q = w * A[d] + (1 - w) * A[j]
            Eq = f @ q
            others = [i for i in range(10) if i not in (d, j)]
            gap = Eq[d] - Eq[others].max()
            if gap > 0:
                cands.append((a, j, w, q, float(Eq[d] - Eq[j]), float(gap)))
        if not cands:
            out.append(dict(d=d + 1, j=None))
            continue
        a, j, w, q, tie, gap = min(cands, key=lambda z: z[0])
        out.append(dict(d=d + 1, j=j + 1, w=float(w), q=q, tie_residual=tie, gap_to_third=gap, n_valid=len(cands)))
    return out


def all_tied(f, A):
    """LP: lambda >= 0, sum 1, E_lambda[f_j] equal for all j; maximise the smallest weight (interior point)."""
    E = A @ f.T                                   # (10 laws, 10 keys)
    # variables: lambda (10), t ;  maximise t  s.t.  lambda_k >= t,  sum_k lambda_k (E[k, j] - E[k, 0]) = 0
    c = np.zeros(11)
    c[-1] = -1.0
    Aeq = np.zeros((10, 11))
    for j in range(1, 10):
        Aeq[j - 1, :10] = E[:, j] - E[:, 0]
    Aeq[9, :10] = 1.0
    beq = np.zeros(10)
    beq[9] = 1.0
    Aub = np.zeros((10, 11))
    for k in range(10):
        Aub[k, k] = -1.0
        Aub[k, 10] = 1.0
    r = linprog(c, A_ub=Aub, b_ub=np.zeros(10), A_eq=Aeq, b_eq=beq, bounds=[(0, 1)] * 10 + [(None, None)],
                method="highs")
    if not r.success:
        return None
    lam = np.clip(r.x[:10], 0, None)
    lam /= lam.sum()
    q = lam @ A
    Eq = f @ q
    return dict(lam=lam.tolist(), q=q, spread=float(Eq.max() - Eq.min()))


def mutual_info(q):
    Q = np.asarray(q, float).reshape(16, 16)
    pa, pb = Q.sum(1), Q.sum(0)
    P = np.outer(pa, pb)
    m = Q > 0
    return float(np.sum(Q[m] * np.log(Q[m] / P[m])))


def cal_law(pattern, e):
    bits = [int(ch) for ch in pattern]
    q = np.zeros(256)
    for x in range(256):
        u, v = divmod(x, 16)
        rb = [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]
        q[x] = np.prod([(1 - e) if rb[i] == bits[i] else e for i in range(8)])
    return q / q.sum()


def pattern_cell(pattern):
    b = [int(ch) for ch in pattern]
    return sum(b[i] << i for i in range(4)) * 16 + sum(b[4 + i] << i for i in range(4))


def run_law(eng, q, T, rng, chunk=500):
    """T i.i.d. tables of N_T shots from q -> (Lm (T, 10), LI (T,))."""
    Ls, Is = [], []
    for s in range(0, T, chunk):
        full, d0, d1 = V.sample_tables(q, N_T, min(chunk, T - s), rng)
        Lm, LI = eng.stats(full, d0, d1)
        Ls.append(Lm)
        Is.append(LI)
    return np.concatenate(Ls), np.concatenate(Is)


def part_M1(scale, only=None):
    KL = V.load_key_laws()
    KF = V.load_kf_laws()
    res = dict(N=N_T, alphas=ALPHAS)
    for tag, des, settings in [("H", V.DESIGN_H, ["K-median", "K-layered", "K-median-x1.5", "K-median-x2"]),
                               ("L", V.DESIGN_L, ["K-median", "K-median-x2"])]:
        if only is not None and tag != only:
            continue
        eng = Engine(des)
        f = eng.mine.f
        rng = V.rng_of(f"p3b|M1|{tag}")
        rd = {}
        # (a) boundary mixtures
        for s in settings:
            A = KL[(tag, s)]
            bms = boundary_mixtures(f, A)
            agg = {str(a): dict(tables=0, fc_label_d=0, fc_label_j=0, cert_d=0, cert_j=0, cert_other=0, indep=0,
                                max_rate_label_d=0.0, max_rate_label_j=0.0) for a in ALPHAS}
            info = []
            T = int(4000 * scale)
            for bm in bms:
                if bm["j"] is None:
                    info.append(dict(d=bm["d"], j=None))
                    continue
                Lm, LI = run_law(eng, bm["q"], T, rng)
                d, j = bm["d"], bm["j"]
                info.append(dict(d=d, j=j, w=bm["w"], tie_residual=bm["tie_residual"], gap_to_third=bm["gap_to_third"],
                                 I_uv=mutual_info(bm["q"]), median_LI=float(np.median(LI))))
                for a in ALPHAS:
                    ck, npass, ind = eng.decide(Lm, LI, a)
                    g = agg[str(a)]
                    g["tables"] += T
                    g["cert_d"] += int(np.sum(ck == d))
                    g["cert_j"] += int(np.sum(ck == j))
                    g["cert_other"] += int(np.sum((ck != 0) & (ck != d) & (ck != j)))
                    g["fc_label_d"] += int(np.sum((ck != 0) & (ck != d)))
                    g["fc_label_j"] += int(np.sum((ck != 0) & (ck != j)))
                    g["indep"] += int(np.sum(ind))
                    g["max_rate_label_d"] = max(g["max_rate_label_d"], float(np.mean((ck != 0) & (ck != d))))
                    g["max_rate_label_j"] = max(g["max_rate_label_j"], float(np.mean((ck != 0) & (ck != j))))
            for a in ALPHAS:
                g = agg[str(a)]
                if g["tables"]:
                    g["rate_fc_label_d"] = g["fc_label_d"] / g["tables"]
                    g["wilson_fc_label_d"] = V.wilson(g["fc_label_d"], g["tables"])
                    g["rate_fc_label_j"] = g["fc_label_j"] / g["tables"]
                    g["wilson_fc_label_j"] = V.wilson(g["fc_label_j"], g["tables"])
                    g["bound_per_pair"] = a
                    g["bound_any_wrong"] = 9 * a
            rd[f"boundary|{s}"] = dict(laws=info, agg=agg, tables_per_law=T)
        # (b) all-tied law (K-median key laws)
        at = all_tied(f, KL[(tag, "K-median")])
        if at is not None:
            T = int(20000 * scale)
            Lm, LI = run_law(eng, at["q"], T, rng)
            rec = dict(lam=at["lam"], spread=at["spread"], I_uv=mutual_info(at["q"]), tables=T,
                       median_LI=float(np.median(LI)))
            for a in ALPHAS:
                ck, npass, ind = eng.decide(Lm, LI, a)
                per_key = [int(np.sum(ck == k)) for k in range(1, 11)]
                rec[str(a)] = dict(cert_by_key=per_key, any_cert=int(np.sum(ck != 0)), max_key_rate=max(per_key) / T,
                                   wilson_max_key=V.wilson(max(per_key), T), indep=int(np.sum(ind)),
                                   npass_ge1=int(np.sum(npass >= 1)), bound_per_key=a, bound_any=10 * a)
            rd["all_tied|K-median"] = rec
        else:
            rd["all_tied|K-median"] = None
        # (c) product laws
        prods = [("uniform", np.full(256, 1 / 256))]
        for s in ["K-median", "K-median-x2"]:
            for d in range(1, 11):
                prods.append((f"margprod|{s}|key{d}", V.marg_product(KL[(tag, s)][d - 1])))
        for nm in ["KF|K-median", "KFsym|K-median", "KF0|K-median"]:
            prods.append((f"margprod|{nm}", V.marg_product(KF[nm])))
        agg = {str(a): dict(tables=0, any_cert=0, indep=0, some_key_passes=0) for a in ALPHAS}
        plist = []
        T = int(2000 * scale)
        for nm, q in prods:
            Ef = f @ q
            top = np.sort(Ef)[::-1]
            Lm, LI = run_law(eng, q, T, rng)
            plist.append(dict(law=nm, f_top_margin=float(top[0] - top[1]), max_LI=float(LI.max()),
                              frac_some_key_passes_alpha01=float(np.mean((Lm >= -math.log(0.1)).sum(1) >= 1))))
            for a in ALPHAS:
                ck, npass, ind = eng.decide(Lm, LI, a)
                g = agg[str(a)]
                g["tables"] += T
                g["any_cert"] += int(np.sum(ck != 0))
                g["indep"] += int(np.sum(ind))
                g["some_key_passes"] += int(np.sum(npass >= 1))
        for a in ALPHAS:
            g = agg[str(a)]
            g["wilson_any_cert"] = V.wilson(g["any_cert"], g["tables"])
            g["bound"] = a
        rd["product"] = dict(laws=plist, agg=agg, tables_per_law=T)
        rd["xcheck_vs_independent_impl"] = eng.xcheck
        res[des] = rd
        print(tag, "M1 done", flush=True)
    return res


def gate_and_cal(eng_by, KL, KF, rng, ntrial, setting_gate, e_ro):
    """Job A + Job B nuisance tables (KAT, KF, replicas, canaries) for ntrial trials (H-direct)."""
    eng = eng_by
    kat = {k: KL[("H", setting_gate)][k - 1] for k in (2, 3)}
    kf = KF[f"KF|{setting_gate}"]
    cal = {nm: cal_law(p, e_ro) for nm, p in CAL_PATTERNS.items()}
    cell = {nm: pattern_cell(p) for nm, p in CAL_PATTERNS.items()}
    out = {}
    for nm, q in [("KAT2", kat[2]), ("KAT3", kat[3]), ("KF", kf), ("REP2", kat[2]), ("REP3", kat[3])]:
        out[nm] = run_law(eng, q, ntrial, rng)
    can = np.ones(ntrial, bool)
    for nm in CAL_PATTERNS:
        for n in (8192, 2048):
            c = rng.multinomial(n, cal[nm], size=ntrial)
            can &= (np.argmax(c, 1) == cell[nm])
    out["canary_ok"] = can
    return out


def part_M2(scale):
    KL = V.load_key_laws()
    KF = V.load_kf_laws()
    eng = Engine(V.DESIGN_H)
    f = eng.mine.f
    rng = V.rng_of("p3b|M2")
    ntrial = int(3000 * scale)
    res = dict(N=N_T, alphas=ALPHAS, trials=ntrial, design=V.DESIGN_H,
               note="KAT/target laws: W4 key-indexed H-direct dmsim laws (same ops as the X1 v4 circuits per X1); "
                    "KF: X1 KF law; canary: CAL pattern with independent bit flips e_ro; order guard not modelled "
                    "(blocking only, i.i.d. data)")
    for setting, e_ro in [("K-median", 0.015)]:
        A = KL[("H", setting)]
        bms = boundary_mixtures(f, A)
        bnd = {bm["d"]: bm for bm in bms}
        nuis = gate_and_cal(eng, KL, KF, rng, ntrial, setting, e_ro)
        # target tables per scenario: honest, boundary, product
        tgt = {"honest": {}, "boundary": {}, "product": {}}
        for d in range(1, 11):
            tgt["honest"][d] = run_law(eng, A[d - 1], ntrial, rng)
            q = bnd[d]["q"] if bnd[d]["j"] is not None else A[d - 1]
            tgt["boundary"][d] = run_law(eng, q, ntrial, rng)
            tgt["product"][d] = run_law(eng, V.marg_product(A[d - 1]), ntrial, rng)
        kf_LI = nuis["KF"][1]
        kf_med = float(np.median(kf_LI))
        sc_res = {}
        for a in ALPHAS:
            thr = -math.log(a)
            ck2, _, _ = eng.decide(*nuis["KAT2"], a)
            ck3, _, _ = eng.decide(*nuis["KAT3"], a)
            ckf, _, ikf = eng.decide(*nuis["KF"], a)
            alarm = (ck2 == INV[2]) | (ck3 == INV[3]) | ((ck2 != 0) & (ck2 != 2) & (ck2 != INV[2])) | \
                    ((ck3 != 0) & (ck3 != 3) & (ck3 != INV[3]))
            kf_stop = (ckf != 0) | ikf
            gate = nuis["canary_ok"] & (ck2 == 2) & (ck3 == 3) & ~alarm & ~kf_stop
            r2, _, _ = eng.decide(*nuis["REP2"], a)
            r3, _, _ = eng.decide(*nuis["REP3"], a)
            invalid = ((r2 != 0) & (r2 != 2)) | ((r3 != 0) & (r3 != 3)) | ~nuis["canary_ok"]
            run_b = gate & ~invalid
            rec = dict(P_gate=float(gate.mean()), P_kat2_pass=float(np.mean(ck2 == 2)), P_kat3_pass=float(np.mean(ck3 == 3)),
                       P_alarm=float(alarm.mean()), P_kf_stop=float(kf_stop.mean()), P_canary_ok=float(nuis["canary_ok"].mean()),
                       P_invalid=float(invalid.mean()), max_kf_LI=float(kf_LI.max()), kf_LI_median=kf_med)
            for scen in ["honest", "boundary", "product", "adversary"]:
                fc = np.zeros(10, int)
                fc_s = np.zeros(10, int)
                corr = np.zeros(ntrial, int)
                anyfc = np.zeros(ntrial, bool)
                for d in range(1, 11):
                    if scen == "adversary":
                        # F_0-dependent choice (KF statistic of Job A): boundary law if KF log E_I above its median,
                        # product law otherwise.  Conditional on F_0 the target law is class (ii)-boundary or class (i).
                        hi = kf_LI > kf_med
                        Lm = np.where(hi[:, None], tgt["boundary"][d][0], tgt["product"][d][0])
                        LI = np.where(hi, tgt["boundary"][d][1], tgt["product"][d][1])
                    else:
                        Lm, LI = tgt[scen][d]
                    ck, _, _ = eng.decide(Lm, LI, a)
                    wrong = (ck != 0) & (ck != d)
                    fc[d - 1] = int(np.sum(run_b & wrong))
                    fc_s[d - 1] = int(np.sum(wrong))
                    corr += (run_b & (ck == d)).astype(int)
                    anyfc |= run_b & wrong
                rec[scen] = dict(fc_v4_by_key=fc.tolist(), fc_v4_max_key_rate=float(fc.max() / ntrial),
                                 wilson_max=V.wilson(int(fc.max()), ntrial), fc_ruleS_by_key=fc_s.tolist(),
                                 P_all10_correct=float(np.mean((corr == 10) & ~anyfc)), P_any_fc=float(anyfc.mean()),
                                 bound_per_key=(max(a, 9 * a) if scen != "product" else a))
            sc_res[str(a)] = rec
        res[setting] = dict(boundary_laws=[dict(d=b["d"], j=b["j"], w=b.get("w")) for b in bms], by_alpha=sc_res)
    res["xcheck_vs_independent_impl"] = eng.xcheck
    return res


def part_M3(scale):
    KF = V.load_kf_laws()
    res = dict(N=N_T, alphas=ALPHAS)
    eng = Engine(V.DESIGN_H)
    rng = V.rng_of("p3b|M3")
    T = int(4000 * scale)
    laws = []
    for nm in sorted(KF):
        laws.append((nm, KF[nm], False))
        laws.append(("margprod|" + nm, V.marg_product(KF[nm]), True))
    laws.append(("uniform", np.full(256, 1 / 256), True))
    out = []
    agg = {str(a): dict(product_tables=0, product_stops=0) for a in ALPHAS}
    for nm, q, is_prod in laws:
        Lm, LI = run_law(eng, q, T, rng)
        Ef = eng.mine.f @ q
        top = np.sort(Ef)[::-1]
        rec = dict(law=nm, product=is_prod, I_uv=mutual_info(q), f_top_margin=float(top[0] - top[1]), tables=T,
                   max_LI=float(LI.max()), median_LI=float(np.median(LI)))
        for a in ALPHAS:
            ck, npass, ind = eng.decide(Lm, LI, a)
            stop = (ck != 0) | ind
            rec[str(a)] = dict(stop=int(stop.sum()), kf_cert=int(np.sum(ck != 0)), indep=int(ind.sum()),
                               some_key_passes=int(np.sum(npass >= 1)))
            if is_prod:
                agg[str(a)]["product_tables"] += T
                agg[str(a)]["product_stops"] += int(stop.sum())
        out.append(rec)
    for a in ALPHAS:
        g = agg[str(a)]
        g["wilson"] = V.wilson(g["product_stops"], g["product_tables"])
        g["bound"] = a
    res["laws"] = out
    res["agg"] = agg
    res["xcheck_vs_independent_impl"] = eng.xcheck
    return res


def main():
    part = sys.argv[1]
    scale = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    t0 = time.time()
    fn = {"M1": part_M1, "M1H": lambda sc: part_M1(sc, "H"), "M1L": lambda sc: part_M1(sc, "L"),
          "M2": part_M2, "M3": part_M3}[part]
    res = fn(scale)
    res["seconds"] = round(time.time() - t0, 1)
    res["scale"] = scale

    def conv(o):
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        raise TypeError(type(o))
    with open(os.path.join(HERE, "out", f"p3b_mc_{part}.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=conv)
    print(json.dumps(res, default=conv)[:5000])
    print("seconds", res["seconds"])


if __name__ == "__main__":
    main()
