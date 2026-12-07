"""s2_margins.py -- exact population margins of every key-free dependence family under the FROZEN rule-S v3 statistic.

SIMULATION ONLY (exact laws, no sampling).  For each (setting, family variant, eps) and every circuit role:
  targets d = 1..10 (the KAT circuit of key k has the target-k law, so KAT status = target-k status):
      fmax = argmax_j E_Q f_j, fmax margin, true-key margin min_j E_Q[f_d - f_j] (>= 0 <=> class (ii) for an i.i.d.
      law, so THEOREM_v4's bound covers the target), weakest-pair expected log-growth of fmax and of the true key.
  KF: mutual information I(u;v) per shot, N_T * I (upper bound of the expected log-growth of ANY independence
      numerator over the product ML law at N_T shots), f-max key and margin of the KF law.
Classification at each eps (rows are i.i.d., so Ville's inequality applies to each pair e-process):
  * if a key j is NOT a weak f-maximiser of an i.i.d. law (E[f_j - f_i] < 0 for some i), P(rule S certifies j) <= alpha1
    (= 1e-7): the pair e-process E_{j,i} is a nonnegative supermartingale.  Hence
      - a target whose true key keeps the f-max (class (ii)) has P(false cert) <= 9 alpha1 (THEOREM_v4 Lemma 0);
      - a wrong key can be certified with non-negligible probability only if it IS the f-maximiser;
      - if a KAT key k loses the f-max of its own law, P(KAT k PASS) <= alpha1 in Job A AND in the Job B replica, so
        P(any false certification reaching the referee) <= alpha1^2 = 1e-14 (A and B data independent).
  * danger(eps) = some target d not in {2, 3} has a wrong f-maximiser AND both KAT keys keep their own f-max.  Only
    there the protection rests on the power of the gates (KAT power, KF, canary, replicas) -> simulated in s3 / s4.
  "certifiable" diagnostics: N_T * growth >= ln(1/alpha1) (the weakest pair test of that key reaches the threshold in
  expectation at N_T shots, before the theta-mixture weight cost ln 12).
Output: out/s2_margins.json (main eps grid detail + fine-grid thresholds; per-key values in KEY order) and
        out/s2_margins_fine.npz (fine-grid arrays).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s2_margins.py
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402

SETTINGS = ["K-median", "K-layered", "K-median-x1.5", "K-good"]
FINE = [round(x, 4) for x in np.arange(0.0025, 0.5001, 0.0025)]
EXACT_EPS = None   # read from s1


def variants():
    v = []
    for m in S.MAPS_SCAN:
        v.append(dict(family="N1", variant=f"copy_{m}", kind="n1", map=m))
    v.append(dict(family="N2", variant="carry_record_all", kind="n2r", links="all"))
    v.append(dict(family="N2", variant="carry_record_cross", kind="n2r", links="cross"))
    v.append(dict(family="N2", variant="carry_ff_all", kind="exact", exact="n2f_all"))
    v.append(dict(family="N2", variant="carry_ff_cross", kind="exact", exact="n2f_cross"))
    v.append(dict(family="N3", variant="reset_fail_all", kind="exact", exact="n3_all"))
    v.append(dict(family="N3", variant="reset_fail_cross", kind="exact", exact="n3_cross"))
    for mu in ("kfu", "shor"):
        for m in S.MAPS_SCAN:
            v.append(dict(family="N4", variant=f"mix_{mu}_{m}", kind="n4", mu=mu, map=m))
    return v


def profile(spec, eps, setting):
    rs = S.rule()
    nl = S.NoisyLaws(spec, eps, setting)
    rows = dict(fmax=[], fmax_margin=[], true_margin=[], growth_fmax=[], growth_true=[])
    for d in S.KEYS:
        mp = S.margin_profile(nl.law("target", d), d)
        for k in rows:
            rows[k].append(mp[k])
    kf = nl.law("kf", None)
    mk = S.margin_profile(kf)
    mi = S.mutual_information(kf)
    rows["kf"] = dict(mi=mi, n_mi=S.N_T * mi, fmax=mk["fmax"], fmax_margin=mk["fmax_margin"],
                      growth_fmax=mk["growth_fmax"], p_u0=float(S.marg_u(kf)[0]))
    thr = rs.thr1
    wrong = [d for d in S.KEYS if rows["fmax"][d - 1] != d]
    wrong_cert = [d for d in wrong if S.N_T * rows["growth_fmax"][d - 1] >= thr]
    kat_fmax_ok = all(rows["fmax"][k - 1] == k for k in S.KAT_KEYS)
    kat_strong = all(S.N_T * rows["growth_true"][k - 1] >= thr for k in S.KAT_KEYS)
    danger = [d for d in wrong if d not in S.KAT_KEYS] if kat_fmax_ok else []
    danger_cert = [d for d in wrong_cert if d not in S.KAT_KEYS] if (kat_fmax_ok and kat_strong) else []
    rows.update(wrong_fmax_targets=wrong, wrong_fmax_certifiable=wrong_cert, kat_fmax_ok=kat_fmax_ok,
                kat_certifiable=kat_strong, danger_targets=danger, danger_certifiable=danger_cert,
                wrong_keys=sorted({rows["fmax"][d - 1] for d in wrong}),
                class_ii_all=all(m >= 0 for m in rows["true_margin"]))
    return rows


def first(eps_list, flags):
    for e, f in zip(eps_list, flags):
        if f:
            return e
    return None


def main():
    t0 = time.time()
    s1 = S.loadj(os.path.join(S.OUT, "s1_exact_laws.json"))
    exact_eps = [e for e in s1["eps"] if e > 0]
    rs = S.rule()
    res = dict(rule=dict(thr1=rs.thr1, thr2=rs.thr2, N_T=S.N_T, statistic="frozen rule S v3 (H-direct/T5/(4,4)) f"),
               settings={}, note="per-key lists are in KEY order 1..10; KAT key k status = target key k status")
    fine_arr = {}
    for st in SETTINGS:
        base = {d: S.margin_profile(S.base_laws(st)["target"][d], d) for d in S.KEYS}
        rs_set = dict(base_true_margin=[base[d]["true_margin"] for d in S.KEYS], variants={})
        for spec in variants():
            grid = exact_eps if spec["kind"] == "exact" else FINE
            prof = {e: profile(spec, e, st) for e in grid}
            main = {S.eps_tag(e): prof[e] for e in S.EPS_GRID if e in prof}
            thr = dict(
                eps_first_wrong_fmax=first(grid, [len(prof[e]["wrong_fmax_targets"]) > 0 for e in grid]),
                eps_first_kat_fmax_lost=first(grid, [not prof[e]["kat_fmax_ok"] for e in grid]),
                eps_first_kat_not_certifiable=first(grid, [not prof[e]["kat_certifiable"] for e in grid]),
                eps_first_wrong_certifiable=first(grid, [len(prof[e]["wrong_fmax_certifiable"]) > 0 for e in grid]),
                danger_eps=[e for e in grid if prof[e]["danger_targets"]],
                danger_certifiable_eps=[e for e in grid if prof[e]["danger_certifiable"]],
                per_target_eps_flip=[first(grid, [prof[e]["fmax"][d - 1] != d for e in grid]) for d in S.KEYS],
                per_target_flip_key=[next((prof[e]["fmax"][d - 1] for e in grid if prof[e]["fmax"][d - 1] != d), None)
                                     for d in S.KEYS],
                kf_n_mi_at=dict((S.eps_tag(e), prof[e]["kf"]["n_mi"]) for e in S.EPS_GRID if e in prof),
            )
            de = thr["danger_eps"]
            thr["danger_interval"] = [min(de), max(de)] if de else None
            dc = thr["danger_certifiable_eps"]
            thr["danger_certifiable_interval"] = [min(dc), max(dc)] if dc else None
            thr["danger_certifiable_targets"] = sorted({d for e in dc for d in prof[e]["danger_certifiable"]})
            thr["danger_certifiable_wrong_keys"] = sorted({prof[e]["fmax"][d - 1] for e in dc
                                                           for d in prof[e]["danger_certifiable"]})
            thr["max_kf_n_mi_in_danger_certifiable"] = max((prof[e]["kf"]["n_mi"] for e in dc), default=None)
            thr["min_kf_n_mi_in_danger_certifiable"] = min((prof[e]["kf"]["n_mi"] for e in dc), default=None)
            rs_set["variants"][spec["variant"]] = dict(spec=spec, main_grid=main, thresholds=thr)
            fine_arr[f"{st}|{spec['variant']}|eps"] = np.array(grid)
            fine_arr[f"{st}|{spec['variant']}|fmax"] = np.array([prof[e]["fmax"] for e in grid])
            fine_arr[f"{st}|{spec['variant']}|true_margin"] = np.array([prof[e]["true_margin"] for e in grid])
            fine_arr[f"{st}|{spec['variant']}|growth_fmax"] = np.array([prof[e]["growth_fmax"] for e in grid])
            fine_arr[f"{st}|{spec['variant']}|growth_true"] = np.array([prof[e]["growth_true"] for e in grid])
            fine_arr[f"{st}|{spec['variant']}|kf_n_mi"] = np.array([prof[e]["kf"]["n_mi"] for e in grid])
            print(st, spec["variant"], "first wrong", thr["eps_first_wrong_fmax"], "kat lost",
                  thr["eps_first_kat_fmax_lost"], "danger", thr["danger_interval"], "danger-cert",
                  thr["danger_certifiable_interval"], thr["danger_certifiable_targets"],
                  thr["danger_certifiable_wrong_keys"], flush=True)
        res["settings"][st] = rs_set
    # ranking of variants by the size of the certifiable danger region (K-median)
    rank = []
    for st in SETTINGS:
        for v, r in res["settings"][st]["variants"].items():
            dc = r["thresholds"]["danger_certifiable_eps"]
            rank.append(dict(setting=st, variant=v, n_danger_certifiable_eps=len(dc),
                             interval=r["thresholds"]["danger_certifiable_interval"],
                             targets=r["thresholds"]["danger_certifiable_targets"],
                             wrong_keys=r["thresholds"]["danger_certifiable_wrong_keys"],
                             kf_n_mi_range=[r["thresholds"]["min_kf_n_mi_in_danger_certifiable"],
                                            r["thresholds"]["max_kf_n_mi_in_danger_certifiable"]]))
    rank.sort(key=lambda r: -r["n_danger_certifiable_eps"])
    res["danger_ranking"] = rank
    res["sec"] = round(time.time() - t0, 1)
    S.dumpj(res, os.path.join(S.OUT, "s2_margins.json"))
    np.savez_compressed(os.path.join(S.OUT, "s2_margins_fine.npz"), **fine_arr)
    print("top danger:", [(r["setting"], r["variant"], r["interval"], r["targets"]) for r in rank[:12]])
    print("sec", res["sec"])


if __name__ == "__main__":
    main()
