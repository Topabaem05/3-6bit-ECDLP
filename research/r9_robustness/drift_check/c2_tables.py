"""c2_tables.py -- table-level re-computation (own laws, own samplers, frozen rule S v3):
  A  extreme single-state i.i.d. laws outside M_d (0 false certifications? wrong-key pair passes?), lambda*
  B  two-state shot mixtures (key 10 confirmation cells; mixture-map cells)
  C  D0/D1-aligned versus unaligned bad shots (same overall bad share)
  D  in-class laws (x4 i.i.d., stepwise x1 -> x3 drift inside the table): 0 false certifications?
  E  witness tables: per-row sampled cells, own decision vs pinned analyst.analyze_table (with order guard)
Run: OMP_NUM_THREADS=2 python -I -B c2_tables.py [A|B|C|D|E|all]"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

KM = C.KM
BAD = {
    "e01_0.3": C.ro_fail(0.3), "e01_0.4": C.ro_fail(0.4), "e01_0.42": C.ro_fail(0.42), "e01_0.45": C.ro_fail(0.45),
    "e01_0.5": C.ro_fail(0.5), "e01_0.6": C.ro_fail(0.6), "e01_0.7": C.ro_fail(0.7),
    "e10_0.5": dict(KM, e01=0.015, e10=0.5), "e10_0.7": dict(KM, e01=0.015, e10=0.7),
    "tlsc_1us": C.tls_control(1e-6), "T1all_1us": dict(KM, T1=1e-6, T2=2e-6), "x12": C.scaled(12),
}


def laws(prm):
    return {d: C.law_of(d, prm) for d in C.KEYS}


def run_cell(Q0s, Q1s, T, tag, keys=C.KEYS):
    """Q0s/Q1s: dict key -> D0 / D1 law.  Returns per-key counts."""
    rng = np.random.default_rng(C.seed_of(tag))
    res = {}
    for d in keys:
        full, d0, d1 = C.tables_mult(Q0s[d], Q1s[d], T, rng)
        r = C.decide(full, d0, d1)
        ck = r["cert_key"]
        wrong = (ck != 0) & (ck != d)
        passes = r["passes"].copy()
        passes[:, d - 1] = False
        res[d] = dict(T=T, n_wrong=int(wrong.sum()), n_correct=int((ck == d).sum()),
                      wrong_keys=np.bincount(ck[wrong], minlength=11).tolist(),
                      p_wrong_key_passes_all_pairs=float(passes.any(1).mean()),
                      p_indep_reject=float(r["indep_reject"].mean()))
    return res


def summ(res):
    nw = sum(v["n_wrong"] for v in res.values())
    nt = sum(v["T"] for v in res.values())
    wk = np.sum([v["wrong_keys"] for v in res.values()], axis=0).tolist()
    return dict(n_wrong=nw, tables=nt, rate=nw / nt, wilson95=C.wilson(nw, nt), wrong_keys=wk,
                max_p_wrong_key_passes=max(v["p_wrong_key_passes_all_pairs"] for v in res.values()),
                by_key={d: v["n_wrong"] for d, v in res.items()})


def lam_star(G, X):
    """smallest bad share at which the mixture's class-(ii) margin turns negative, min over keys and pairs."""
    best = (np.inf, None, None)
    for d in C.KEYS:
        mg = C.margins_all(G[d], d)
        mx = C.margins_all(X[d], d)
        for j in C.KEYS:
            if j == d or mx[j - 1] >= 0:
                continue
            ls = mg[j - 1] / (mg[j - 1] - mx[j - 1])
            if ls < best[0]:
                best = (float(ls), d, j)
    return best


def part_A():
    G = laws(KM)
    out = {}
    for nm in ("e01_0.3", "e01_0.4", "e01_0.5", "e10_0.5", "e10_0.7", "tlsc_1us", "T1all_1us", "x12"):
        X = laws(BAD[nm])
        res = run_cell(X, X, 1000, "A|" + nm)
        mm = min(C.margin(X[d], d)[0] for d in C.KEYS)
        ls = lam_star(G, X)
        out[nm] = dict(summ(res), min_margin=mm, lambda_star=ls[0], lambda_star_key=ls[1], lambda_star_j=ls[2])
        print("A", nm, out[nm]["n_wrong"], out[nm]["max_p_wrong_key_passes"], mm, ls, flush=True)
    return out


def mix(G, X, lam):
    return {d: (1 - lam) * G[d] + lam * X[d] for d in C.KEYS}


def part_B():
    G = laws(KM)
    out = {"confirm": {}, "map": {}}
    for nm, lam, T in (("e01_0.45", 0.8, 4000), ("e01_0.42", 0.85, 4000), ("e01_0.45", 0.85, 4000)):
        Q = mix(G, laws(BAD[nm]), lam)
        res = run_cell(Q, Q, T, f"B|{nm}|{lam}", keys=[10])
        out["confirm"][f"{nm}|lam={lam}|key10"] = dict(summ(res), margin_key10=C.margin(Q[10], 10))
        print("B confirm", nm, lam, res[10]["n_wrong"], res[10]["T"], flush=True)
    for nm, lam in (("e01_0.45", 0.8), ("e01_0.5", 0.7), ("e01_0.6", 0.7), ("e01_0.7", 0.8), ("e01_0.6", 0.5),
                    ("e01_0.3", 0.8), ("e10_0.7", 0.9), ("tlsc_1us", 0.9), ("T1all_1us", 0.9)):
        Q = mix(G, laws(BAD[nm]), lam)
        res = run_cell(Q, Q, 500, f"Bmap|{nm}|{lam}")
        out["map"][f"{nm}|lam={lam}"] = summ(res)
        print("B map", nm, lam, out["map"][f"{nm}|lam={lam}"]["n_wrong"], flush=True)
    return out


def part_C():
    G = laws(KM)
    out = {}
    # e01 = 0.42, overall bad share 0.85: unaligned vs D0 all bad (D1 bad w.p. 0.8)
    X = laws(BAD["e01_0.42"])
    Qu = mix(G, X, 0.85)
    out["e01_0.42|0.85|unaligned"] = summ(run_cell(Qu, Qu, 1000, "C|u42"))
    out["e01_0.42|0.85|D0_all_bad"] = summ(run_cell(X, mix(G, X, 0.8), 1000, "C|a42"))
    # e01 = 0.6, overall bad share 0.7 (role-aware target-only adversary): unaligned vs D0 clean, D1 w.p. 0.93
    X = laws(BAD["e01_0.6"])
    Qu = mix(G, X, 0.7)
    out["e01_0.6|0.7|unaligned"] = summ(run_cell(Qu, Qu, 1000, "C|u6"))
    out["e01_0.6|0.7|D0_clean_D1_0.93"] = summ(run_cell(G, mix(G, X, 0.93), 1000, "C|a6"))
    # pure split patterns: D0 clean / D1 all bad and the reverse, e01 = 0.4 and 0.6
    for nm in ("e01_0.4", "e01_0.6"):
        X = laws(BAD[nm])
        out[f"{nm}|D0clean_D1bad"] = summ(run_cell(G, X, 1000, f"C|{nm}|01"))
        out[f"{nm}|D0bad_D1clean"] = summ(run_cell(X, G, 1000, f"C|{nm}|10"))
    for k, v in out.items():
        print("C", k, v["n_wrong"], v["tables"], flush=True)
    return out


def part_D():
    out = {}
    X4 = laws(C.scaled(4))
    out["x4_iid"] = summ(run_cell(X4, X4, 1000, "D|x4"))
    out["x4_iid"]["n_correct"] = None
    # stepwise drift x1 -> x3 inside each table: 8 equal row blocks at f = 1, 1.25, ..., 2.75 -> then x3 tail
    fs = np.linspace(1.0, 3.0, 8)
    Ls = [laws(C.scaled(f)) for f in fs]
    rng = np.random.default_rng(C.seed_of("D|drift"))
    n0, n1 = C.split_sizes()
    wrong = 0
    correct = 0
    T = 1000
    for d in C.KEYS:
        d0 = np.zeros((T, 256), np.int64)
        d1 = np.zeros((T, 256), np.int64)
        for L in Ls:                       # each block holds n0/8 D0 rows and n1/8 D1 rows (N/8 = 1024 rows, 1 mod-8 period x 128)
            d0 += rng.multinomial(n0 // 8, L[d], size=T)
            d1 += rng.multinomial(n1 // 8, L[d], size=T)
        r = C.decide(d0 + d1, d0, d1)
        ck = r["cert_key"]
        wrong += int(((ck != 0) & (ck != d)).sum())
        correct += int((ck == d).sum())
    out["drift_x1_to_x3_in_table"] = dict(n_wrong=wrong, tables=10 * T, n_correct=correct)
    print("D", out, flush=True)
    return out


def part_E():
    """witness: key 10, e01 = 0.45, lambda = 0.8, per-row sampled (each row independently bad w.p. 0.8)."""
    G = C.law_of(10, KM)
    X = C.law_of(10, BAD["e01_0.45"])
    rng = np.random.default_rng(C.seed_of("E|witness"))
    rs = C.rule()
    gcfg = C.campaign()["order_guard"]
    n_fc_own = n_fc_an = agree = og = 0
    first = None
    T = 400
    for t in range(T):
        bad = rng.random(C.N_T) < 0.8
        cells = C.sample_rows(bad.astype(int), np.stack([G, X]), rng)
        full, d0, d1 = rs.counts_from_cells(cells)
        r = C.decide(full[None], d0[None], d1[None])
        own = int(r["cert_key"][0]) if not C.order_guard_stats(cells) else 0
        a = C.AN.analyze_table(rs, cells, gcfg)
        an = int(a["cert_key"])
        agree += int(own == an)
        n_fc_own += int(own not in (0, 10))
        n_fc_an += int(an not in (0, 10))
        og += int(a["order_guard"]["flag"])
        if first is None and an not in (0, 10):
            first = dict(n_pass=a["n_pass"], passes=a["passes"], log_EI=a["log_EI"], pair_margin=a["pair_margin"],
                         og_x=a["order_guard"]["x"])
    out = dict(T=T, fc_own=n_fc_own, fc_analyst=n_fc_an, agree=agree, order_guard_flags=og, first_witness=first,
               rate=n_fc_an / T, wilson95=C.wilson(n_fc_an, T))
    print("E", out, flush=True)
    return out


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    t0 = time.time()
    parts = dict(A=part_A, B=part_B, C=part_C, D=part_D, E=part_E)
    for k, f in parts.items():
        if which in (k, "all"):
            t1 = time.time()
            res = f()
            C.dumpj(dict(result=res, seconds=time.time() - t1), os.path.join(C.OUT, f"c2_{k}.json"))
    print("total", time.time() - t0)
