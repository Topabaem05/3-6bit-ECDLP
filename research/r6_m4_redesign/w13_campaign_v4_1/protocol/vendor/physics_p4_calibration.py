"""p4_calibration.py -- calibration circuits that could measure the key-free coupling mechanisms on hardware, their
expected signatures under the mechanisms of p2 (exact laws, physlib.PhysBranchDM, ASSUMED magnitudes), the
precision of simple estimators at the planned shot counts, and the QPU cost under the R5 model.

Circuits (all use only the control $3 = local 1 plus, where stated, its T5 neighbours; 8 record bits ca[0..3], cb[0..3]):
  CALA / CALB      existing campaign canaries (patterns 01001101 / 10110010; cycle = [x if p_i] measure, if(bit) x)
  CALZ             new: pattern 00000000 (no x): carry after a 0->1 record error, sticky 1s
  CALT             new: pattern 10101010: measurement leakage becomes visible (a leaked control reads 1 at the
                   0-positions; in CALO = 11111111 it would be invisible)
  CALZ-XT          new: CALZ with the three register neighbours prepared in |1> (x on locals 0, 2, 3): kappa
  KF (a-register)  existing campaign PUB: ideal u = 0, so its a-record measures the carry at the a-internal
                   boundaries and CZ-induced sticky 1s; its b0 kick hides the a->b carry
  KF0              existing W8 diagnostic circuit (not in the campaign): ideal (0,0); measures the a->b carry
                   (ca[3] -> cb[0]) and CZ leakage (u in {8,12,14,15} with v = 15)
Estimators (pooled over cycles i = 0..6 for the CAL circuits):
  err rate e (bit != pattern), carry  c = P(err_{i+1} | err_i), base b = P(err_{i+1} | no err_i),
  sticky s = P(three consecutive 1s where the pattern has a 0 in the 3rd), KF/KF0: c_ab = P(cb0=1 | ca3=1),
  c_aa = P(ca[i+1]=1 | ca[i]=1) pooled, sticky_kf = P(u in {8,12,14,15}, v = 15).
Output: out/p4_calibration.json.  Run: python -I p4_calibration.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402

C = P.CONTROL
E = P.PhysExtra
INF = math.inf
BUDGET = dict(base=dict(overhead=2.0, rep=250e-6), pess=dict(overhead=5.0, rep=500e-6))
DUR_US = dict(CAL=dict(base=10.0, pess=29.2), KF=dict(base=42.7, pess=86.2))

MECH = [
    ("base", "K-median", E()),
    ("ro_state_right_only (dmsim)", "K-median", E()),
    ("nq_all P-high", "K-median", E(q0=0.01, q1=0.02)),
    ("nq_all Rudinger", "K-median", E(q0=0.033, q1=0.063)),
    ("ro_asym P-high", "K-median", E(e01=0.01, e10=0.03)),
    ("leak_cz 3e-4", "K-median", E(pL_cz=3e-4)),
    ("leak_cz 1e-3", "K-median", E(pL_cz=1e-3)),
    ("leak_meas 1e-2 worst", "K-median", E(pL_meas=1e-2, p21=1.0, T_L=INF)),
    ("xt kappa 3e-3", "K-median", E(kappa=3e-3)),
    ("xt kappa 1e-2", "K-median", E(kappa=1e-2)),
]
MECH = [m for m in MECH if m[0] != "ro_state_right_only (dmsim)"]


def cal_ops(pattern, prep_neighbours=False):
    ops = [("x", q) for q in P.NEIGHBOURS] if prep_neighbours else []
    for i, ch in enumerate(pattern):
        reg, j = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", C))
        ops.append(("measure", C, (reg, j)))
        ops.append(("if", (reg, j), [("x", C)]))
    return ops


def bits_of(rec):
    return [(rec >> i) & 1 for i in range(8)]


def law_to_p256(L):
    p = np.zeros(256)
    for u in range(16):
        for v in range(16):
            p[u | (v << 4)] = L[u, v]
    return p


def cal_estimators(p256, pattern):
    pat = [int(c) for c in pattern]
    e = np.zeros(8)
    n_err = n_err_next = n_ok = n_ok_next = 0.0
    sticky = sticky_n = 0.0
    for rec in range(256):
        pr = p256[rec]
        if pr == 0:
            continue
        b = bits_of(rec)
        er = [int(b[i] != pat[i]) for i in range(8)]
        e += pr * np.array(er)
        for i in range(7):
            if er[i]:
                n_err += pr
                n_err_next += pr * er[i + 1]
            else:
                n_ok += pr
                n_ok_next += pr * er[i + 1]
        for i in range(6):
            if pat[i + 2] == 0:
                sticky_n += pr
                if b[i] == b[i + 1] == b[i + 2] == 1:
                    sticky += pr
    return dict(err_rate_mean=float(e.mean()), err_rate_by_bit=e.tolist(),
                carry=float(n_err_next / n_err) if n_err > 0 else None, P_err_pair_cond_mass=float(n_err),
                base_next=float(n_ok_next / n_ok) if n_ok > 0 else None,
                sticky=float(sticky / sticky_n) if sticky_n > 0 else None, sticky_cond_mass=float(sticky_n))


def kf_estimators(L):
    p = law_to_p256(L)
    ca3 = sum(p[r] for r in range(256) if (r >> 3) & 1)
    cb0_ca3 = sum(p[r] for r in range(256) if (r >> 3) & 1 and (r >> 4) & 1)
    cb0_nca3 = sum(p[r] for r in range(256) if not (r >> 3) & 1 and (r >> 4) & 1)
    n1 = n11 = 0.0
    for r in range(256):
        for i in range(3):
            if (r >> i) & 1:
                n1 += p[r]
                if (r >> (i + 1)) & 1:
                    n11 += p[r]
    return dict(P_ca3=float(ca3), c_ab=float(cb0_ca3 / ca3) if ca3 > 0 else None,
                P_cb0_given_not_ca3=float(cb0_nca3 / (1 - ca3)), c_aa=float(n11 / n1) if n1 > 0 else None,
                P_ca_i_1_mass=float(n1), sticky_kf=float(L[[8, 12, 14, 15], 15].sum()),
                P_u_nonzero=float(1 - L[0].sum()), MI=P.mi(L))


def se_binom(p, n):
    return math.sqrt(max(p * (1 - p), 1e-300) / n) if n > 0 else None


def cost(n_shots, dur_us, model):
    m = BUDGET[model]
    return m["overhead"] + n_shots * (m["rep"] + dur_us * 1e-6)


def main():
    circuits = {
        "CALA": (cal_ops("01001101"), "01001101", "CAL"), "CALB": (cal_ops("10110010"), "10110010", "CAL"),
        "CALZ": (cal_ops("00000000"), "00000000", "CAL"), "CALT": (cal_ops("10101010"), "10101010", "CAL"),
        "CALZ-XT": (cal_ops("00000000", True), "00000000", "CAL"),
    }
    kf = {"KF": P.kf_ops("KF"), "KF0": P.kf_ops("KF0")}
    res = dict(mechanisms=[m[0] for m in MECH], circuits={}, kf={}, costs={}, power={})
    for name, (ops, pat, _) in circuits.items():
        res["circuits"][name] = {}
        for mname, s, ex in MECH:
            L = P.law(ops, s, ex)
            res["circuits"][name][mname] = cal_estimators(law_to_p256(L), pat)
    for name, ops in kf.items():
        res["kf"][name] = {}
        for mname, s, ex in MECH:
            res["kf"][name][mname] = kf_estimators(P.law(ops, s, ex))
    # costs
    for name, n, kind in [("CALZ", 2048, "CAL"), ("CALT", 2048, "CAL"), ("CALZ-XT", 2048, "CAL"), ("KF0", 2048, "KF"),
                          ("KF0", 8192, "KF"), ("CALZ", 8192, "CAL")]:
        res["costs"][f"{name}x{n}"] = dict(base_s=cost(n, DUR_US[kind]["base"], "base"),
                                           pess_s=cost(n, DUR_US[kind]["pess"], "pess"))
    # power: discrimination of mechanisms from base with simple estimators at the planned shots
    pw = {}
    b_kf0 = res["kf"]["KF0"]["base"]
    b_kf = res["kf"]["KF"]["base"]
    b_z = res["circuits"]["CALZ"]["base"]
    b_t = res["circuits"]["CALT"]["base"]
    b_xt = res["circuits"]["CALZ-XT"]["base"]
    for mname, _, _ in MECH:
        r = {}
        for n in (2048, 8192):
            k0 = res["kf"]["KF0"][mname]
            n_ev = n * b_kf0["P_ca3"]
            r[f"KF0_c_ab_N{n}"] = dict(value=k0["c_ab"], base=b_kf0["c_ab"], se=se_binom(b_kf0["c_ab"], n_ev),
                                       events=n_ev)
            r[f"KF0_sticky_N{n}"] = dict(value=k0["sticky_kf"], base=b_kf0["sticky_kf"],
                                         z=(k0["sticky_kf"] - b_kf0["sticky_kf"]) / math.sqrt(b_kf0["sticky_kf"] / n))
            k1 = res["kf"]["KF"][mname]
            r[f"KF_sticky_N{n}"] = dict(value=k1["sticky_kf"], base=b_kf["sticky_kf"],
                                        z=(k1["sticky_kf"] - b_kf["sticky_kf"]) / math.sqrt(b_kf["sticky_kf"] / n))
            n_ev = n * b_kf["P_ca_i_1_mass"]
            r[f"KF_c_aa_N{n}"] = dict(value=k1["c_aa"], base=b_kf["c_aa"], se=se_binom(b_kf["c_aa"], n_ev), events=n_ev)
            z = res["circuits"]["CALZ"][mname]
            n_ev = n * b_z["P_err_pair_cond_mass"]
            r[f"CALZ_carry_N{n}"] = dict(value=z["carry"], base=b_z["carry"], se=se_binom(b_z["carry"], n_ev), events=n_ev)
            r[f"CALZ_base_next_N{n}"] = dict(value=z["base_next"], base=b_z["base_next"],
                                             se=se_binom(b_z["base_next"], 7 * n))
            t = res["circuits"]["CALT"][mname]
            r[f"CALT_sticky_N{n}"] = dict(value=t["sticky"], base=b_t["sticky"],
                                          z=(t["sticky"] - b_t["sticky"]) / math.sqrt(max(b_t["sticky"], 1e-12) /
                                                                                       (n * b_t["sticky_cond_mass"])))
            x = res["circuits"]["CALZ-XT"][mname]
            r[f"CALZXT_minus_CALZ_err_N{n}"] = dict(value=x["err_rate_mean"] - z["err_rate_mean"],
                                                   base=b_xt["err_rate_mean"] - b_z["err_rate_mean"],
                                                   se=math.sqrt(2 * b_z["err_rate_mean"] / (8 * n)))
        pw[mname] = r
    res["power"] = pw
    with open(os.path.join(HERE, "out", "p4_calibration.json"), "w") as f:
        json.dump(res, f, indent=1)
    # console summary
    for mname, _, _ in MECH:
        z = res["circuits"]["CALZ"][mname]
        t = res["circuits"]["CALT"][mname]
        k0 = res["kf"]["KF0"][mname]
        k1 = res["kf"]["KF"][mname]
        xt = res["circuits"]["CALZ-XT"][mname]
        print(f"{mname:24s} CALZ e {z['err_rate_mean']:.4f} carry {z['carry']:.3f} base {z['base_next']:.4f} | "
              f"CALT sticky {t['sticky']:.2e} | XT-Z err {xt['err_rate_mean'] - z['err_rate_mean']:+.4f} | "
              f"KF0 c_ab {k0['c_ab']:.3f} sticky {k0['sticky_kf']:.2e} | KF c_aa {k1['c_aa']:.3f} "
              f"sticky {k1['sticky_kf']:.2e} P(u!=0) {k1['P_u_nonzero']:.3f}")
    print(json.dumps(res["costs"], indent=1))


if __name__ == "__main__":
    main()
