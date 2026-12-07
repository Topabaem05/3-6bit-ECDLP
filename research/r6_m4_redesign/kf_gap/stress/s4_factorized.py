"""s4_factorized.py -- factorised (per-PUB) estimate and upper bound of P(FALSE_CERTIFICATION reaching the referee).

SIMULATION ONLY.  Why a factorisation is exact: under every family of this study the rows of every PUB are i.i.d. from
that PUB's noisy law and the PUBs are independent (separate circuits / shots).  The registered decision path is
  run_B  = AND over Job-A PUBs of a per-PUB event (KAT k PASS, KF no alarm, canary modal cell, no order-guard flag);
  valid_B = AND over the non-target PUBs of Job B of per-PUB events (replica KAT PASS -- strict rule --, KF replica no
            alarm, canaries, order guard);
  false  = OR over the 10 targets of {certified, not order-guard flagged, certified key != true key}.
Hence  P(FC reaching referee) = P(run_B) * P(valid_B) * P(any false)
                              <= p_PASS(2)^2 * p_PASS(3)^2 * p_noalarm(KF)^2 * p_canary * q_anyfalse
(KAT and KF appear with 8,192 shots in both jobs; dropping the order guard only enlarges each pass probability, so
every factor below is an upper bound of the registered one).  Each factor is estimated with many more samples than a
whole-campaign Monte Carlo can afford (D0 ~ Mult(n0, P), D1 ~ Mult(n1, P) independent: exactly the index split of
i.i.d. rows).  q_anyfalse <= sum_{d in W} q_d + (10 - |W|) * 9 alpha1, W = targets whose f-maximiser is a wrong key
(the others keep their true key as f-maximiser, class (ii): <= 9 alpha1 each by THEOREM_v4 Lemma 0), so only the
targets in W are sampled.  Bound: one-sided Clopper-Pearson upper limits at level 1 - 0.05/(3 + |W|) for p_PASS(2),
p_PASS(3), p_noalarm(KF) and every q_d, d in W (Bonferroni, joint 95 %); canary factor set to 1.  Analytic alternatives
(Ville, i.i.d.):
  * a KAT key that is not the f-maximiser of its law has p_PASS <= alpha1 -> P(FC) <= alpha1^2 = 1e-14;
  * if every target keeps its true key as f-maximiser (class (ii)), P(any false) <= 10 * 9 alpha1 = 9e-6 (THEOREM_v4).
Output: out/s4_factorized.json (aggregated; per-key in KEY order; no file IDs).
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B s4_factorized.py run <cells.json> [workers] [T]
         [max_sec] [outdir]      (one JSON per finished cell in outdir; resumable; stops starting batches after max_sec)
     then: ... s4_factorized.py merge [outdir]     cells.json: list of {"setting", "variant", "eps"}.
"""
import glob
import math
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402

CH = 1000


def tables(rs, P, N, T, rng):
    n0, n1 = rs.split_sizes(N)
    d0 = rng.multinomial(n0, P, size=T)
    d1 = rng.multinomial(n1, P, size=T)
    return d0 + d1, d0, d1


def pub_task(args):
    setting, variant, eps, role, ident, T, tag = args
    rs = S.rule()
    nl = S.NoisyLaws(S.spec_by_variant(variant), eps, setting)
    rng = np.random.default_rng(S.seed_of(tag))
    if role == "target":
        full, d0, d1 = tables(rs, nl.law("target", ident), S.N_T, T, rng)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        w = r["certified"] & (r["d_hat"] != ident)
        hist = np.bincount(r["d_hat"][w], minlength=11)
        return (setting, variant, eps, role, ident), dict(T=T, wrong=int(w.sum()), wrong_key_hist=hist.tolist(),
                                                          cert=int(r["certified"].sum()))
    if role == "kat":
        P = nl.law("kat", ident)
    else:
        P = nl.law("kf", None)
    full, d0, d1 = tables(rs, P, S.N_T, T, rng)
    r = rs.decide_batch(full, d0, d1, return_pairs=False)
    if role == "kat":
        return (setting, variant, eps, role, ident), dict(T=T, pass_=int((r["certified"] & (r["d_hat"] == ident)).sum()),
                                                          cert=int(r["certified"].sum()))
    no_alarm = ~r["certified"] & ~r["indep_reject"]
    return (setting, variant, eps, role, ident), dict(T=T, no_alarm=int(no_alarm.sum()),
                                                      indep=int(r["indep_reject"].sum()),
                                                      log_EI_max=float(np.max(r["log_EI"])),
                                                      log_EI_q50=float(np.median(r["log_EI"])))


def analytic(setting, variant, eps):
    nl = S.NoisyLaws(S.spec_by_variant(variant), eps, setting)
    fm = {d: S.margin_profile(nl.law("target", d), d) for d in S.KEYS}
    kat_lost = [k for k in S.KAT_KEYS if fm[k]["fmax"] != k]
    wrong = [d for d in S.KEYS if fm[d]["fmax"] != d]
    out = dict(kat_keys_not_fmax=kat_lost, wrong_fmax_targets=wrong,
               wrong_fmax_keys=[fm[d]["fmax"] for d in wrong],
               kat_true_margin=[fm[k]["true_margin"] for k in S.KAT_KEYS])
    if kat_lost:
        out["analytic_bound"] = 1e-14
        out["analytic_reason"] = "a KAT key is not the f-maximiser of its own i.i.d. law -> p_PASS <= alpha1 in A and B"
    elif not wrong:
        out["analytic_bound"] = 9e-6
        out["analytic_reason"] = "every target keeps its true key as f-maximiser (class (ii)) -> <= 10 x 9 alpha1"
    else:
        out["analytic_bound"] = None
        out["analytic_reason"] = "danger region: wrong f-maximiser on some target while both KAT keys keep theirs"
    return out


def cell_name(st, v, e):
    return f"{st}__{v}__{S.eps_tag(e)}"


def finish_cell(cl, an, agg, T):
    st, v, e = cl["setting"], cl["variant"], float(cl["eps"])
    W = an["wrong_fmax_targets"]
    conf = 1 - 0.05 / (3 + len(W))
    k2, k3 = agg[(st, v, e, "kat", 2)], agg[(st, v, e, "kat", 3)]
    kf = agg[(st, v, e, "kf", None)]
    kf.pop("_q50", None)
    p2, p3 = k2["pass_"] / k2["T"], k3["pass_"] / k3["T"]
    pk = kf["no_alarm"] / kf["T"]
    u2 = S.clopper_pearson_upper(k2["pass_"], k2["T"], conf)
    u3 = S.clopper_pearson_upper(k3["pass_"], k3["T"], conf)
    uk = S.clopper_pearson_upper(kf["no_alarm"], kf["T"], conf)
    tg = {d: agg[(st, v, e, "target", d)] for d in W}
    qd = {d: tg[d]["wrong"] / tg[d]["T"] for d in W}
    q_point = 1.0 - math.prod(1.0 - x for x in qd.values()) if W else 0.0
    q_upper = min(1.0, sum(S.clopper_pearson_upper(tg[d]["wrong"], tg[d]["T"], conf) for d in W)
                  + (10 - len(W)) * 9e-7)
    point = p2 ** 2 * p3 ** 2 * pk ** 2 * q_point
    ub = u2 ** 2 * u3 ** 2 * uk ** 2 * q_upper
    best = min(ub, an["analytic_bound"]) if an["analytic_bound"] is not None else ub
    return dict(setting=st, variant=v, eps=e, score=cl.get("score"), why=cl.get("why"), T_per_factor=T,
                conf_per_factor=conf, p_pass_kat2=p2, p_pass_kat3=p3, p_kf_no_alarm=pk, q_any_false_point=q_point,
                wrong_fmax_targets_in_key_order=sorted(W), q_wrong_by_target_in_key_order=[qd[d] for d in sorted(W)],
                wrong_key_hist_by_target_in_key_order=[tg[d]["wrong_key_hist"] for d in sorted(W)],
                kf_indep_reject=kf["indep"], kf_log_EI_max=kf["log_EI_max"],
                point_estimate=point, upper95_bonferroni=ub, analytic=an, best_upper_bound=best,
                factors_upper=dict(kat2=u2, kat3=u3, kf=uk, q=q_upper))


def run_cells(cells, nw, T, max_sec, outdir):
    """process cells in batches; one JSON per finished cell (resumable); stop starting batches after max_sec."""
    t0 = time.time()
    todo = [cl for cl in cells if not os.path.exists(os.path.join(outdir, cell_name(cl["setting"], cl["variant"],
                                                                                   float(cl["eps"])) + ".json"))]
    print(len(cells), "cells,", len(todo), "to do", flush=True)
    B = max(1, nw * 2)
    with Pool(nw) as pool:
        for b in range(0, len(todo), B):
            if time.time() - t0 > max_sec:
                print("time cap reached; rerun to resume", flush=True)
                break
            batch = todo[b:b + B]
            jobs, ana = [], {}
            for cl in batch:
                st, v, e = cl["setting"], cl["variant"], float(cl["eps"])
                ana[(st, v, e)] = analytic(st, v, e)
                roles = [("kat", 2), ("kat", 3), ("kf", None)] + [("target", d) for d in
                                                                  ana[(st, v, e)]["wrong_fmax_targets"]]
                for role, ident in roles:
                    for i in range(0, T, CH):
                        jobs.append((st, v, e, role, ident, min(CH, T - i),
                                     f"s4|{st}|{v}|{S.eps_tag(e)}|{role}|{ident}|{i}"))
            agg = {}
            for key, o in pool.imap_unordered(pub_task, jobs, chunksize=1):
                a = agg.setdefault(key, {})
                for k, v in o.items():
                    if isinstance(v, list):
                        a[k] = [x + y for x, y in zip(a.get(k, [0] * len(v)), v)]
                    elif k == "log_EI_max":
                        a[k] = max(a.get(k, -np.inf), v)
                    elif k == "log_EI_q50":
                        a.setdefault("_q50", []).append(v)
                    else:
                        a[k] = a.get(k, 0) + v
            for cl in batch:
                st, v, e = cl["setting"], cl["variant"], float(cl["eps"])
                r = finish_cell(cl, ana[(st, v, e)], agg, T)
                S.dumpj(r, os.path.join(outdir, cell_name(st, v, e) + ".json"))
                print(st, v, e, "pass2", r["p_pass_kat2"], "pass3", r["p_pass_kat3"], "kf_ok", r["p_kf_no_alarm"],
                      "q", round(r["q_any_false_point"], 6), "point", f"{r['point_estimate']:.3g}",
                      "UB", f"{r['upper95_bonferroni']:.3g}", "analytic", r["analytic"]["analytic_bound"],
                      f"t={time.time() - t0:.0f}s", flush=True)


def merge(outdir, outp):
    cells = [S.loadj(f) for f in sorted(glob.glob(os.path.join(outdir, "*.json")))]
    S.dumpj(dict(cells=cells, n_cells=len(cells),
                 note="per-PUB factorisation of the frozen v4 decision path (order guard and canary factors dropped "
                      "= upper bound); per-key lists in KEY order; no file IDs"), outp)
    print("merged", len(cells), "cells ->", outp)


def main():
    """usage: s4_factorized.py run <cells.json> [workers] [T] [max_sec] [outdir]  |  s4_factorized.py merge [outdir]"""
    mode = sys.argv[1]
    if mode == "merge":
        outdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(S.OUT, "s4")
        merge(outdir, os.path.join(S.OUT, "s4_factorized.json" if outdir.endswith("s4") else
                                   os.path.basename(outdir.rstrip("/")) + ".json"))
        return
    cells = S.loadj(sys.argv[2])
    nw = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    T = int(sys.argv[4]) if len(sys.argv) > 4 else 10000
    max_sec = float(sys.argv[5]) if len(sys.argv) > 5 else 780.0
    outdir = sys.argv[6] if len(sys.argv) > 6 else os.path.join(S.OUT, "s4")
    os.makedirs(outdir, exist_ok=True)
    # priority: main-grid range first (eps <= 0.2), then by decreasing score
    cells = sorted(cells, key=lambda c: (float(c["eps"]) > 0.2 + 1e-12, -(c.get("score") or 0.0)))
    run_cells(cells, nw, T, max_sec, outdir)


if __name__ == "__main__":
    main()
