"""c6_kfg_honest.py -- KF-G (alpha_KF = 1e-3) and frozen-KF alarm rates on the HONEST KF law in every W8 noise setting,
plus the KF law's mutual information (nats/shot).  Usage: python -I -B c6_kfg_honest.py out/c6_kfg_honest.json"""
import json, math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import clib as C  # noqa: E402

rs = C.MyRuleS()
camp = C.load_campaign()
z8 = C._w8()
kf = C.role_id(camp, "kf")[0]
rng = np.random.default_rng(C.seed_of("c6"))
out = {}
for s in ("K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5"):
    Q = z8[f"{kf}|{s}"].ravel()
    Q = Q / Q.sum()
    J = Q.reshape(16, 16)
    pa, pb = J.sum(1), J.sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        mi = float(np.nansum(np.where(J > 0, J * np.log(J / np.outer(pa, pb)), 0.0)))
    T = 10000
    d0, d1 = C.sample_counts(Q, 8192, T, rng)
    g = C.kfg_log_e(d0, d1)
    li = rs.log_EI(d0, d1)
    out[s] = dict(MI_nats_per_shot=mi, n1_MI=mi * 6144, P_u0=float(pa[0]), tables=T,
                  kfg_alarms=int((g >= math.log(1e3)).sum()), kfg_max_logE=float(g.max()), kfg_median_logE=float(np.median(g)),
                  frozen_kf_alarms=int((li >= rs.t2).sum()), frozen_max_logEI=float(li.max()),
                  kfg_alarm_wilson=C.wilson(int((g >= math.log(1e3)).sum()), T))
    print(s, {k: (round(v, 6) if isinstance(v, float) else v) for k, v in out[s].items()})
with open(sys.argv[1], "w") as fh:
    json.dump(out, fh, indent=1)
