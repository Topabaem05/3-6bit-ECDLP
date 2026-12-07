"""c4_guards.py -- order guard (A0.1) and KF-G sensitivity, own derivation and code.
  og   exact expected excess / slack of the order guard for a mid-table law change (max over the change row) and for
       D0/D1 alternation (rows t mod 8 < 2 at the other law), per role (targets, KF, CAL at 2,048 and 8,192 shots)
  mi   N1 * I(u;v) of the KF law for a 50/50 mixture of K-median and a second state (n1 = 6,144)
  kfg  KF-G Monte Carlo (pinned kfg_log_e) on KF count tables: shot mixture, D0-only, D1-only, second-half bad
Run: OMP_NUM_THREADS=2 python -I -B c4_guards.py"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

KM = C.KM
STATES = {"x2": C.scaled(2), "x3": C.scaled(3), "ro_6pct": dict(KM, e_ro=0.06),
          "tlsc_20us": C.tls_control(20e-6), "tlsc_5us": C.tls_control(5e-6),
          "tlsc_1us": C.tls_control(1e-6), "e10_0.5": dict(KM, e01=0.015, e10=0.5), "e01_0.4": C.ro_fail(0.4),
          "e01_0.6": C.ro_fail(0.6), "x12": C.scaled(12)}
IN_CLASS = ("x2", "x3", "ro_6pct", "tlsc_20us", "tlsc_5us")


def marg(P, y):
    P = P.reshape(16, 16)
    return {"x": P.ravel(), "u": P.sum(1), "v": P.sum(0)}[y]


def og_ratio_rows(prow_index, plaws, N, z=8.0, frac=0.01):
    """exact E[A] - E[E] over slack for independent rows; prow_index (N,) law index per row, plaws (L, k)."""
    Pr = plaws[prow_index]                                   # (N, k)
    EA = float(np.sum(Pr[1:] * Pr[:-1]))
    S = Pr.sum(0)
    EE = float((S @ S - np.sum(Pr * Pr)) / N)
    slack = z * math.sqrt(EE + 1.0) + frac * N
    return (EA - EE) / slack


def og_jump_max(p1, p2, N, z=8.0, frac=0.01):
    """max over the change row k of the exact ratio, rows < k at p1, rows >= k at p2 (closed form)."""
    a, b, c = p1 @ p1, p2 @ p2, p1 @ p2
    k = np.arange(1, N, dtype=float)
    EA = (k - 1) * a + (N - k - 1) * b + c
    EE = (k * k * a + (N - k) ** 2 * b + 2 * k * (N - k) * c - k * a - (N - k) * b) / N
    r = (EA - EE) / (z * np.sqrt(EE + 1.0) + frac * N)
    return float(r.max())


def og():
    out = {}
    roles = {"target": (list(C.KEYS), 8192), "KF": (["KF"], 8192), "CAL_2048": (["CALA", "CALB", "CALC", "CALD"], 2048),
             "CAL_8192": (["CALA", "CALB"], 8192)}
    for st, prm in STATES.items():
        row = {}
        for role, (names, N) in roles.items():
            jm = alt = 0.0
            for nm in names:
                P1 = C.law_of(nm, KM)
                P2 = C.law_of(nm, prm)
                for y in ("x", "u", "v"):
                    p1, p2 = marg(P1, y), marg(P2, y)
                    jm = max(jm, og_jump_max(p1, p2, N), og_jump_max(p2, p1, N))
                    idx = ((np.arange(N) % 8) < 2).astype(int)
                    alt = max(alt, og_ratio_rows(idx, np.stack([p1, p2]), N),
                              og_ratio_rows(1 - idx, np.stack([p1, p2]), N))
            row[role] = dict(jump=jm, d0d1_alternation=alt)
        out[st] = row
        print(st, {r: (round(v["jump"], 4), round(v["d0d1_alternation"], 4)) for r, v in row.items()}, flush=True)
    out["in_class_max"] = {role: max(out[s][role]["jump"] for s in IN_CLASS) for role in roles}
    # sanity: the closed form equals the generic row formula at one change row
    p1, p2 = marg(C.law_of(10, KM), "x"), marg(C.law_of(10, C.scaled(3)), "x")
    N = 8192
    idx = (np.arange(N) >= N // 2).astype(int)
    out["sanity_generic_vs_closed_mid"] = [og_ratio_rows(idx, np.stack([p1, p2]), N), None]
    a, b, c = p1 @ p1, p2 @ p2, p1 @ p2
    k = N // 2
    EA = (k - 1) * a + (N - k - 1) * b + c
    EE = (k * k * a + (N - k) ** 2 * b + 2 * k * (N - k) * c - k * a - (N - k) * b) / N
    out["sanity_generic_vs_closed_mid"][1] = (EA - EE) / (8 * math.sqrt(EE + 1) + 0.01 * N)
    return out


def mi_of(P):
    P = P.reshape(16, 16)
    pa, pb = P.sum(1), P.sum(0)
    m = P > 0
    return float(np.sum(P[m] * np.log(P[m] / np.outer(pa, pb)[m])))


def mi():
    G = C.law_of("KF", KM)
    out = {"KM_alone": 6144 * mi_of(G)}
    for st, prm in STATES.items():
        X = C.law_of("KF", prm)
        out[st] = dict(mix05=6144 * mi_of(0.5 * G + 0.5 * X), single=6144 * mi_of(X))
    print("mi", {k: (v if isinstance(v, float) else (round(v["mix05"], 3), round(v["single"], 4))) for k, v in out.items()},
          flush=True)
    return out


def kfg():
    G = C.law_of("KF", KM)
    n0, n1 = C.split_sizes()
    thr = C.KG.threshold()
    out = {}
    T = 1000
    cases = {}
    for e in (0.5, 0.6):
        X = C.law_of("KF", C.ro_fail(e))
        cases[f"e01_{e}_shotmix0.7"] = ("mix", X, 0.7)
    X4 = C.law_of("KF", C.ro_fail(0.4))
    cases["e01_0.4_D1only"] = ("d1", X4, None)
    cases["e01_0.4_D0only"] = ("d0", X4, None)
    cases["e01_0.4_secondhalf"] = ("half", X4, None)
    Xt = C.law_of("KF", C.tls_control(1e-6))
    cases["tlsc1_D1only"] = ("d1", Xt, None)
    cases["tlsc1_D0only"] = ("d0", Xt, None)
    cases["tlsc1_secondhalf"] = ("half", Xt, None)
    cases["KM_honest"] = ("mix", G, 0.0)
    for nm, (kind, X, lam) in cases.items():
        rng = np.random.default_rng(C.seed_of("kfg|" + nm))
        if kind == "mix":
            Q = (1 - lam) * G + lam * X
            d0 = rng.multinomial(n0, Q, size=T)
            d1 = rng.multinomial(n1, Q, size=T)
        elif kind == "d1":
            d0 = rng.multinomial(n0, G, size=T)
            d1 = rng.multinomial(n1, X, size=T)
        elif kind == "d0":
            d0 = rng.multinomial(n0, X, size=T)
            d1 = rng.multinomial(n1, G, size=T)
        else:   # rows >= 4096 bad: half of D0 and half of D1 rows bad, exactly
            d0 = rng.multinomial(n0 // 2, G, size=T) + rng.multinomial(n0 // 2, X, size=T)
            d1 = rng.multinomial(n1 // 2, G, size=T) + rng.multinomial(n1 // 2, X, size=T)
        le = C.KG.kfg_log_e(d0, d1)
        out[nm] = dict(T=T, alarms=int((le >= thr).sum()), median_logE=float(np.median(le)))
        print("kfg", nm, out[nm], flush=True)
    return out


if __name__ == "__main__":
    t0 = time.time()
    res = dict(order_guard=og(), kf_mi=mi(), kf_g=kfg())
    C.dumpj(dict(result=res, seconds=time.time() - t0), os.path.join(C.OUT, "c4_guards.json"))
    print("done", time.time() - t0)
