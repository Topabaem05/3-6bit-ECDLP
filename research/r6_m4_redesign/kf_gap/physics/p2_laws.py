"""p2_laws.py -- exact laws (physlib.PhysBranchDM) of the 10 H-direct targets (KATs = keys 2, 3 among them), the
delivered KF and the diagnostic KF0 under hardware mechanisms that SPEC section 6 / dmsim do not contain, and their
class-(ii) margins under rule S v3 (frozen statistic f, design H-direct/T5/(4,4)).

ALL mechanism magnitudes are ASSUMPTIONS / estimates (RESULTS.md section 2 explains the ranges).  Laws are keyed by
the TRUE KEY of the simulated circuit (compiled here from public coordinates through w8's compile_public); no
delivered file and no file ID is used.  Per-key outputs are written in key order 1..10 only.

Usage: python -I p2_laws.py <family> [<family> ...]     (families: see FAMILIES; 'all' runs everything)
Outputs: out/p2_<family>.json (metrics), out/p2_<family>_laws.npz (laws: '<config>|<circuit>' -> 16x16)
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402

N_T = 8192
N1 = 6144          # D1 size of the registered split t mod 8 < 2 -> D0 at N = 8,192
THR = math.log(1e7)
INF = math.inf

E = P.PhysExtra
SETTINGS9 = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
P.SETTINGS["K-mcm5"] = dict(P.SETTINGS["K-median"], e_ro=5e-2)
SETTINGS9.insert(5, "K-mcm5")


def fam_base():
    return [(f"base|{s}", s, E(), "baseline (SPEC section 6 model, dmsim)") for s in SETTINGS9]


def fam_nq_all():
    lv = [((0.002, 0.005), "P-low"), ((0.005, 0.01), "P-mid"), ((0.01, 0.02), "P-high"),
          ((0.033, 0.063), "stress: Rudinger 2022 post-measurement infidelity"), ((0.1, 0.1), "stress"),
          ((0.2, 0.2), "stress")]
    return [(f"nq_all|q0={a:g},q1={b:g}", "K-median", E(q0=a, q1=b), lab) for (a, b), lab in lv]


def fam_nq_ab():
    out = []
    for (a, b), lab in [((0.01, 0.02), "P-high"), ((0.033, 0.063), "stress"), ((0.2, 0.2), "stress"),
                        ((0.5, 0.5), "extreme")]:
        out.append((f"nq_ab|q0={a:g},q1={b:g}", "K-median", E(q0=a, q1=b, qnd_bits=(3,)), lab))
    for q in (0.02, 0.063, 0.2, 0.5):
        out.append((f"nq1_ab|q1={q:g}", "K-median", E(q1=q, qnd_bits=(3,)), "one-sided relaxation, a->b only"))
    for q in (0.01, 0.033, 0.2, 0.5):
        out.append((f"nq0_ab|q0={q:g}", "K-median", E(q0=q, qnd_bits=(3,)), "one-sided excitation, a->b only"))
    return out


def fam_ro():
    return [(f"ro_asym|e01={a:g},e10={b:g}", "K-median", E(e01=a, e10=b), lab)
            for (a, b), lab in [((0.005, 0.02), "P-mid"), ((0.01, 0.03), "P-high (Corcoles-like)"),
                                ((0.02, 0.06), "stress"), ((0.03, 0.10), "stress")]]


def fam_leak():
    out = []
    for pl in (1e-4, 3e-4, 1e-3, 3e-3, 5e-3, 7e-3, 1e-2, 1.5e-2):
        out.append((f"leak_cz_def|pL={pl:g}", "K-median", E(pL_cz=pl), "decay T1/2, p21 0.9, dephase"))
    for pl in (1e-4, 3e-4, 1e-3, 3e-3, 5e-3, 7e-3, 1e-2, 1.5e-2):
        out.append((f"leak_cz_worst|pL={pl:g}", "K-median", E(pL_cz=pl, p21=1.0, T_L=INF),
                    "no decay, p21 1, dephase"))
    for pm in (1e-3, 1e-2, 3e-2, 1e-1):
        out.append((f"leak_meas_worst|pLm={pm:g}", "K-median", E(pL_meas=pm, p21=1.0, T_L=INF),
                    "measurement leakage, no decay, p21 1"))
    for mode, lab in (("none", "partner untouched"), (("phase", math.pi / 2), "partner phase pi/2")):
        out.append((f"leak_cz_worst_mode|pL=3e-3|{lab}", "K-median", E(pL_cz=3e-3, p21=1.0, T_L=INF, leak_cz=mode),
                    "CZ-with-|2> model variant"))
    out.append(("leak_cz_worst|pL=3e-3|p21=0.5", "K-median", E(pL_cz=3e-3, p21=0.5, T_L=INF), "p21 variant"))
    return out


def fam_xt():
    return [(f"xt|kappa={k:g}", "K-median", E(kappa=k), lab)
            for k, lab in [(1e-3, "P-mid"), (3e-3, "P-high"), (1e-2, "stress"), (3e-2, "stress")]]


def fam_stark():
    return [(f"stark|theta={t:g}", "K-median", E(stark=t), lab)
            for t, lab in [(0.02, "P-low"), (0.05, "P-mid"), (0.1, "P-high"), (0.2, "stress (Govia-scale)"),
                           (0.3, "stress")]]


def fam_init():
    return [(f"init|p={p:g}", "K-median", E(p_init_c=p, p_init_r=p), lab)
            for p, lab in [(0.005, "P-low"), (0.01, "P-mid"), (0.02, "P-high"), (0.05, "stress")]]


COMBO = {
    "plausible": dict(q0=0.005, q1=0.01, pL_cz=3e-4, pL_meas=1e-3, kappa=1e-3, stark=0.05, p_init_c=0.01,
                      p_init_r=0.01),
    "pessimistic": dict(q0=0.01, q1=0.02, pL_cz=1e-3, pL_meas=3e-3, kappa=3e-3, stark=0.1, p_init_c=0.02,
                        p_init_r=0.02),
    "extreme": dict(q0=0.033, q1=0.063, pL_cz=3e-3, pL_meas=1e-2, p21=1.0, T_L=INF, kappa=1e-2, stark=0.2,
                    p_init_c=0.05, p_init_r=0.05),
}


def fam_combo():
    out = []
    for name, kw in COMBO.items():
        for s in ("K-median", "K-mcm3", "K-median-x2"):
            out.append((f"combo_{name}|{s}", s, E(**kw), f"combined estimate set '{name}'"))
    return out


def fam_robust():
    """strongest mechanisms at their upper plausible level on every SPEC setting"""
    out = []
    for s in SETTINGS9:
        out.append((f"robust_leak1e-3|{s}", s, E(pL_cz=1e-3), "leak_cz_def pL 1e-3"))
        out.append((f"robust_leak3e-3w|{s}", s, E(pL_cz=3e-3, p21=1.0, T_L=INF), "leak_cz_worst pL 3e-3"))
        out.append((f"robust_nq_high|{s}", s, E(q0=0.01, q1=0.02), "nq_all P-high"))
    return out


FAMILIES = dict(base=fam_base, nq_all=fam_nq_all, nq_ab=fam_nq_ab, ro=fam_ro, leak=fam_leak, xt=fam_xt,
                stark=fam_stark, init=fam_init, combo=fam_combo, robust=fam_robust)


# ------------------------------------------------------------------------------------------------ metrics
def wrong_adv(rs, L, d):
    Ef = rs.f @ np.asarray(L, float).ravel()
    best = (-np.inf, None)
    for j in range(10):
        if j == d - 1:
            continue
        v = min(Ef[j] - Ef[i] for i in range(10) if i != j)
        if v > best[0]:
            best = (float(v), j + 1)
    return best


def kf_metrics(rs, L, leaked):
    adv, k = P.key_advantage(rs, L)
    Lm = L.reshape(16, 16)
    sticky = float(Lm[[8, 12, 14, 15], 15].sum())
    return dict(MI=P.mi(L), n1_MI=N1 * P.mi(L), N_MI=N_T * P.mi(L), TVD_product=P.tvd_product(L), key_adv=adv,
                key_adv_key=k, leaked_end=leaked, P_u_nonzero=float(1 - Lm[0].sum()), P_sticky_u_v15=sticky,
                f_maximiser=P.f_maximiser(rs, L))


def run_config(rs, circ, name, setting, extra, base_laws=None):
    per = []
    laws = {}
    for d in range(1, 11):
        L, sim = P.law(circ[d], setting, extra, return_sim=True)
        laws[f"{name}|key{d}"] = L
        m, j = rs.margins(L.ravel(), d)
        wa, wk = wrong_adv(rs, L, d)
        r = dict(key=d, margin=m, competitor=j, f_maximiser=P.f_maximiser(rs, L), wrong_adv=wa, wrong_adv_key=wk,
                 growth_true=rs.growth(L.ravel(), d), MI=P.mi(L), leaked_end=sim.leaked_mass())
        if base_laws is not None:
            r["TVD_vs_base"] = 0.5 * float(np.abs(L - base_laws[d]).sum())
        per.append(r)
    out = {}
    for v in ("KF", "KF0"):
        L, sim = P.law(circ[v], setting, extra, return_sim=True)
        laws[f"{name}|{v}"] = L
        out[v] = kf_metrics(rs, L, sim.leaked_mass())
    w = min(per, key=lambda r: r["margin"])
    wa = max(per, key=lambda r: r["wrong_adv"])
    summ = dict(min_margin=w["margin"], min_margin_key=w["key"], min_margin_competitor=w["competitor"],
                n_negative=int(sum(r["margin"] < 0 for r in per)), max_wrong_adv=wa["wrong_adv"],
                max_wrong_adv_true_key=wa["key"], max_wrong_adv_wrong_key=wa["wrong_adv_key"],
                KAT2_margin=per[1]["margin"], KAT3_margin=per[2]["margin"],
                min_growth_true=min(r["growth_true"] for r in per), MI_target_min=min(r["MI"] for r in per),
                MI_target_max=max(r["MI"] for r in per), leaked_end_target_mean=float(np.mean([r["leaked_end"] for r in per])))
    return dict(summary=summ, KF=out["KF"], KF0=out["KF0"], per_key_in_key_order=per), laws


def main(fams):
    if fams == ["all"]:
        fams = list(FAMILIES)
    rs, S3 = P.import_rule()
    circ = {d: P.target_ops(d) for d in range(1, 11)}
    circ["KF"] = P.kf_ops("KF")
    circ["KF0"] = P.kf_ops("KF0")
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    base_cache = {}
    for fam in fams:
        t0 = time.time()
        res = dict(family=fam, rule_prereg_sha256=rs.prereg_sha256, design=rs.design, thr=THR, N_T=N_T, N1=N1,
                   configs=[])
        laws_all = {}
        for name, setting, extra, label in FAMILIES[fam]():
            if setting not in base_cache:
                base_cache[setting] = {d: P.law(circ[d], setting) for d in range(1, 11)}
            t1 = time.time()
            r, laws = run_config(rs, circ, name, setting, extra, base_cache[setting])
            r.update(name=name, setting=setting, label=label,
                     extra={k: (v if not (isinstance(v, float) and math.isinf(v)) else "inf")
                            for k, v in extra.__dict__.items()}, seconds=time.time() - t1)
            res["configs"].append(r)
            laws_all.update(laws)
            s = r["summary"]
            print(f"{name:48s} min {s['min_margin']:+.4f} (k{s['min_margin_key']}->{s['min_margin_competitor']}) "
                  f"neg {s['n_negative']} wadv {s['max_wrong_adv']:+.4f} | KAT2 {s['KAT2_margin']:+.4f} "
                  f"KAT3 {s['KAT3_margin']:+.4f} | KF MI {r['KF']['MI']:.2e} n1I {r['KF']['n1_MI']:.1f} "
                  f"adv {r['KF']['key_adv']:+.2e}/{r['KF']['key_adv_key']} | KF0 MI {r['KF0']['MI']:.2e} "
                  f"| {r['seconds']:.1f}s", flush=True)
        res["seconds"] = time.time() - t0
        with open(os.path.join(HERE, "out", f"p2_{fam}.json"), "w") as f:
            json.dump(res, f, indent=1, default=lambda o: o if not isinstance(o, tuple) else list(o))
        np.savez_compressed(os.path.join(HERE, "out", f"p2_{fam}_laws.npz"), **laws_all)


if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
