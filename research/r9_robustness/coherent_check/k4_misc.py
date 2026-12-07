"""k4_misc.py -- small independent checks of producer findings F8 / F9 and gate counts (simulation only).

F9  call the PINNED prejob_v41.report() (sha256 checked) on count vectors that contain CALZ and CALZXT and check
    whether 'CALZXT_minus_CALZ_err' is produced
F8  KF law mutual information I(u;v) (nats/shot) under OR on K-median from my CkDM laws (eps = 0, 0.03, 0.05, 0.08),
    and the KF-G log E distribution at eps = 0.03 (2,000 KF tables, pinned kfg_v41.kfg_log_e)
G   gate counts per circuit (sx, x, cz) for targets, KF, KF0
Output: out/k4_misc.json
"""
import hashlib
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cklib as K  # noqa: E402

PRE = os.path.join(K.R6, "w13_campaign_v4_1", "protocol", "prejob_v41.py")
PRE_SHA = "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1"


def mi(P):
    P = np.asarray(P, float).reshape(16, 16)
    P = P / P.sum()
    a, b = P.sum(1), P.sum(0)
    m = P > 0
    return float((P[m] * np.log(P[m] / np.outer(a, b)[m])).sum())


def count_ops(ops, acc=None):
    acc = acc if acc is not None else dict(sx=0, x=0, cz=0, rz=0, measure=0)
    for o in ops:
        if o[0] == "if":
            count_ops(o[2], acc)
        else:
            acc[o[0]] = acc.get(o[0], 0) + 1
    return acc


def main():
    out = {}
    raw = open(PRE, "rb").read()
    assert hashlib.sha256(raw).hexdigest() == PRE_SHA
    spec = importlib.util.spec_from_file_location("prejob_v41_pinned", PRE)
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    c = {"CALZ": np.zeros(256, np.int64), "CALZXT": np.zeros(256, np.int64)}
    c["CALZ"][0], c["CALZ"][1] = 2000, 48
    c["CALZXT"][0], c["CALZXT"][1] = 1990, 58
    rep = M.report(c)
    out["F9"] = dict(keys=sorted(rep), has_CALZXT_minus_CALZ_err="CALZXT_minus_CALZ_err" in rep,
                     manual_difference=rep["CALZXT_err_rate"] - rep["CALZ_err_rate"])
    print("F9", out["F9"])
    C = K.circuits()
    s = K.setting("K-median")
    f8 = {}
    for e in (0.0, 0.03, 0.05, 0.08):
        f8[str(e)] = mi(K.law(C["KF"], s, eps=e))
    out["F8_KF_mi_nats_per_shot_by_eps"] = f8
    sys.path.insert(0, os.path.join(K.R6, "w13_campaign_v4_1", "protocol"))
    import kfg_v41 as KG  # noqa: E402
    P = K.law(C["KF"], s, eps=0.03)
    rng = np.random.default_rng(20261208)
    d0 = rng.multinomial(2048, P, size=2000)
    d1 = rng.multinomial(6144, P, size=2000)
    le = KG.kfg_log_e(d0, d1)
    out["F8_kfg_logE_at_eps_0p03"] = dict(median=float(np.median(le)), q99=float(np.quantile(le, 0.99)),
                                          max=float(le.max()), alarms=int((le >= KG.threshold()).sum()), T=2000)
    print("F8", out["F8_KF_mi_nats_per_shot_by_eps"], out["F8_kfg_logE_at_eps_0p03"])
    g = {nm: count_ops(C[nm]) for nm in ["T%d" % d for d in range(1, 11)] + ["KF", "KF0"]}
    out["gate_counts"] = dict(targets_sx=[min(g[f"T{d}"]["sx"] for d in range(1, 11)),
                                          max(g[f"T{d}"]["sx"] for d in range(1, 11))],
                              targets_x=[min(g[f"T{d}"]["x"] for d in range(1, 11)),
                                         max(g[f"T{d}"]["x"] for d in range(1, 11))],
                              targets_cz=[min(g[f"T{d}"]["cz"] for d in range(1, 11)),
                                          max(g[f"T{d}"]["cz"] for d in range(1, 11))],
                              KF=g["KF"], KF0=g["KF0"])
    print("G", out["gate_counts"])
    K.dumpj(out, os.path.join(HERE, "out", "k4_misc.json"))


if __name__ == "__main__":
    main()
