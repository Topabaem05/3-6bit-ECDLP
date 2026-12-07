"""d3_campaign.py -- end-to-end campaign v4.1 under drift and non-stationarity (simulation only).

Groups (each writes out/d3_<group>.json; scenarios already present are skipped, so a group can be resumed):
  within   in-class (ii) drift inside one job: slow linear drift of the whole SPEC model, readout-only and T1-only
           drift, TLS jumps / windows / telegraph switching on the control or on a register qubit
  ab       different noise between Job A and Job B (A/B mismatch, both directions)
  extreme  drift into the region OUTSIDE class (ii) (found by d1 / d2) for a window of one PUB length, or the
           whole Job B
  adv      adversarial row patterns: noise that changes exactly at the D0/D1 split rows (t mod 8 < 2), in-family
           and outside the family, on all PUBs, on targets only, or on the KF only
Every scenario: T campaigns (default 1,000), Job B counterfactual for every campaign, Job B PUB order uniformly
random per campaign (v4.1), execution model 'seq' unless stated ('inter' = shot-major interleaving).
TLS-on-control model and every magnitude here are ASSUMPTIONS (see d2_extreme.tls_control).
Run: OMP_NUM_THREADS=1 python -I -B d3_campaign.py <group> [T]
"""
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import campsim as CS  # noqa: E402
import driftlib as D  # noqa: E402
from d2_extreme import tls_control  # noqa: E402

US = 1e-6
_CACHE = {}
W_PUB = 8192 / 114688.0          # one 8,192-shot PUB as a fraction of Job B (sequential model)
GX = [1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4]


def _key(prm):
    return json.dumps(prm, sort_keys=True, default=str)


def lawsets(prms):
    miss = [p for p in prms if _key(p) not in _CACHE]
    if miss:
        res = D.law_grid(miss, None, procs=1)
        for p, L in zip(miss, res):
            _CACHE[_key(p)] = L
    return [_CACHE[_key(p)] for p in prms]


def gx_laws():
    return lawsets([D.scaled(f) for f in GX])


def two_laws(bad):
    return lawsets([D.BASE, bad])


# ------------------------------------------------------------------ severity helpers
def const(v):
    return lambda job, pub, tau, rows, P: np.full((1, len(rows)), float(v))


def by_job(a, b):
    return lambda job, pub, tau, rows, P: (a if job == "A" else b)(job, pub, tau, rows, P)


def lin(s0, s1):
    return lambda job, pub, tau, rows, P: s0 + (s1 - s0) * tau


def jump_from(tkey):
    return lambda job, pub, tau, rows, P: (tau >= P[tkey][:, None]).astype(float)


def window(tkey, w):
    return lambda job, pub, tau, rows, P: ((tau >= P[tkey][:, None]) & (tau < P[tkey][:, None] + w)).astype(float)


def telegraph(job, pub, tau, rows, P):
    sw = P["switch"]                     # (T, K) sorted switching times
    st = P["state0"]                     # (T,)
    n_before = np.zeros(tau.shape, int)
    for k in range(sw.shape[1]):
        n_before += (tau >= sw[:, k][:, None])
    return ((st[:, None] + n_before) % 2).astype(float)


def rows_d0(v0, v1):
    """severity v0 on D0 rows (t mod 8 < 2), v1 on D1 rows."""
    return lambda job, pub, tau, rows, P: np.where((rows % 8) < 2, float(v0), float(v1))[None, :]


def only_pubs(pred, inner, other=0.0):
    def f(job, pub, tau, rows, P):
        if pred(job, pub):
            return inner(job, pub, tau, rows, P)
        return np.full((1, len(rows)), float(other))
    return f


def tp_uniform(*names, hi=1.0):
    return lambda rng, T: {n: rng.uniform(0, hi, T) for n in names}


def tp_telegraph(rate=20.0):
    def f(rng, T):
        K = 60
        gaps = rng.exponential(1.0 / rate, (T, K))
        sw = np.cumsum(gaps, axis=1)
        return {"switch": sw, "state0": rng.integers(0, 2, T)}
    return f


# ------------------------------------------------------------------ scenario registry
def scenarios(group):
    S = []
    if group == "within":
        L = gx_laws()
        S.append(CS.Scenario("base_Kmedian_iid", GX, L, const(1.0), desc="K-median i.i.d. (reference)"))
        S.append(CS.Scenario("lin_B_x1_to_x1.5", GX, L, by_job(const(1), lin(1, 1.5)),
                             desc="Job A x1; Job B linear drift x1 -> x1.5 over the job (all SPEC parameters)"))
        S.append(CS.Scenario("lin_B_x1_to_x2", GX, L, by_job(const(1), lin(1, 2)), desc="Job B x1 -> x2"))
        S.append(CS.Scenario("lin_B_x1_to_x3", GX, L, by_job(const(1), lin(1, 3)), desc="Job B x1 -> x3"))
        S.append(CS.Scenario("lin_B_x1_to_x3_inter", GX, L, by_job(const(1), lin(1, 3)), mode="inter",
                             desc="Job B x1 -> x3, shot-major interleaved execution"))
        S.append(CS.Scenario("lin_AB_x1_to_x2_both", GX, L, lin(1, 2),
                             desc="both jobs drift x1 -> x2 within the job (A and B each)"))
        ro = [0.015, 0.03, 0.045, 0.06]
        Lr = lawsets([dict(D.BASE, e_ro=e) for e in ro])
        S.append(CS.Scenario("ro_B_1.5_to_6pct", ro, Lr, by_job(const(0.015), lin(0.015, 0.06)),
                             desc="readout-only drift e_ro 1.5 % -> 6 % over Job B"))
        inv = [1 / 265, 1 / 200, 1 / 133, 1 / 100, 1 / 80]
        Lt = lawsets([dict(D.BASE, T1=1e-6 / x, T2=min(D.BASE["T2"], 2e-6 / x)) for x in inv])
        S.append(CS.Scenario("T1_B_265_to_80us", inv, Lt, by_job(const(inv[0]), lin(inv[0], inv[-1])),
                             desc="T1-only drift (all qubits) 265 -> 80 us over Job B (linear in 1/T1)"))
        Lc20 = two_laws(tls_control(20 * US))
        S.append(CS.Scenario("tls_c20_jump_B", [0, 1], Lc20, by_job(const(0), jump_from("tstar")),
                             trial_params=tp_uniform("tstar"),
                             desc="TLS on the control: T1c 265 -> 20 us (+coupled e10) at a uniform time in Job B"))
        Lc5 = two_laws(tls_control(5 * US))
        S.append(CS.Scenario("tls_c5_window_B", [0, 1], Lc5, by_job(const(0), window("ws", 0.1)),
                             trial_params=tp_uniform("ws", hi=0.9),
                             desc="TLS on the control T1c = 5 us for 10 % of Job B (random window)"))
        Lq0 = two_laws(dict(D.BASE, T1q={0: 5 * US}, T2q={0: 10 * US}))
        S.append(CS.Scenario("tls_q0_5_jump_B", [0, 1], Lq0, by_job(const(0), jump_from("tstar")),
                             trial_params=tp_uniform("tstar"),
                             desc="TLS on register qubit q0 (T1 5 us) from a uniform time in Job B"))
        Lc10 = two_laws(tls_control(10 * US))
        S.append(CS.Scenario("tls_c10_telegraph_AB", [0, 1], Lc10, telegraph, trial_params=tp_telegraph(20.0),
                             desc="telegraph TLS on the control (T1c 10 us), mean dwell 5 % of a job, both jobs"))
    elif group == "ab":
        L = gx_laws()
        for f in (1.5, 2, 2.5, 3, 4):
            S.append(CS.Scenario(f"AB_A1_B{f:g}", GX, L, by_job(const(1), const(f)),
                                 desc=f"Job A at K-median, Job B at x{f:g} (constant)"))
        S.append(CS.Scenario("AB_A2_B1", GX, L, by_job(const(2), const(1)), desc="Job A at x2, Job B at K-median"))
        S.append(CS.Scenario("AB_A1.5_B1", GX, L, by_job(const(1.5), const(1)), desc="Job A x1.5, Job B K-median"))
    elif group == "extreme":
        for nm, bad in (("tlsc1", tls_control(1 * US)), ("e10_0.5", dict(D.BASE, e01=0.015, e10=0.5)),
                        ("x12", D.scaled(12)), ("e01_0.5", dict(D.BASE, e01=0.5, e10=0.015)),
                        ("e01_0.6", dict(D.BASE, e01=0.6, e10=0.015)), ("e01_0.7", dict(D.BASE, e01=0.7, e10=0.015))):
            Lb = two_laws(bad)
            S.append(CS.Scenario(f"X_{nm}_pubwin_B", [0, 1], Lb, by_job(const(0), window("ws", W_PUB)),
                                 trial_params=tp_uniform("ws", hi=1 - W_PUB),
                                 desc=f"{nm} during a window of one PUB length at a uniform start in Job B"))
        for nm, bad in (("tlsc1", tls_control(1 * US)), ("e01_0.6", dict(D.BASE, e01=0.6, e10=0.015))):
            Lb = two_laws(bad)
            S.append(CS.Scenario(f"X_{nm}_whole_B", [0, 1], Lb, by_job(const(0), const(1)),
                                 desc=f"{nm} for the whole Job B (between-job event)"))
        for e in (0.5, 0.6):
            Lb = two_laws(dict(D.BASE, e01=e, e10=0.015))
            S.append(CS.Scenario(f"X_e01_{e}_shotmix0.7_B", [0, 1], Lb, by_job(const(0), const(0.7)),
                                 desc=f"readout state flips shot by shot: every Job B shot (all PUBs) independently "
                                      f"at e01 = {e} with prob 0.7, else K-median"))
            S.append(CS.Scenario(f"X_e01_{e}_telegraph_B", [0, 1], Lb, by_job(const(0), telegraph),
                                 trial_params=tp_telegraph(20.0),
                                 desc=f"slow telegraph readout state in Job B (e01 = {e} vs K-median), mean dwell 5 % "
                                      f"of the job (~1.4 s), all PUBs"))
    elif group == "adv":
        L = gx_laws()
        S.append(CS.Scenario("ADV_D0x3_D1x1_all", GX, L, rows_d0(3, 1),
                             desc="in-family: D0 rows (t mod 8 < 2) at x3, D1 rows at x1, every PUB of both jobs"))
        S.append(CS.Scenario("ADV_D0x1_D1x3_all", GX, L, rows_d0(1, 3), desc="in-family: D0 x1, D1 x3, every PUB"))
        bad = dict(D.BASE, e01=0.4, e10=0.015)
        Lb = two_laws(bad)
        tgt = lambda job, pub: job == "B" and pub.startswith("t")  # noqa: E731
        kfo = lambda job, pub: pub in ("KF", "KFr")  # noqa: E731
        allB = lambda job, pub: job == "B"  # noqa: E731
        S.append(CS.Scenario("ADV_e01_0.4_D1rows_targets", [0, 1], Lb, only_pubs(tgt, rows_d0(0, 1)),
                             desc="outside family: e01 = 0.4 on the D1 rows of the 10 targets only (role-aware)"))
        S.append(CS.Scenario("ADV_e01_0.4_D0rows_targets", [0, 1], Lb, only_pubs(tgt, rows_d0(1, 0)),
                             desc="outside family: e01 = 0.4 on the D0 rows of the targets only"))
        S.append(CS.Scenario("ADV_e01_0.4_allrows_targets", [0, 1], Lb, only_pubs(tgt, const(1)),
                             desc="outside family: e01 = 0.4 on every row of the targets only (reference)"))
        S.append(CS.Scenario("ADV_e01_0.4_D1rows_allB", [0, 1], Lb, only_pubs(allB, rows_d0(0, 1)),
                             desc="outside family: e01 = 0.4 on the D1 rows of every Job B PUB"))
        Lm = two_laws(dict(D.BASE, e01=0.6, e10=0.015))
        S.append(CS.Scenario("ADV_e01_0.6_shotmix0.7_targets", [0, 1], Lm, only_pubs(tgt, const(0.7)),
                             desc="role-aware: every target shot independently at e01 = 0.6 w.p. 0.7 (others clean)"))
        S.append(CS.Scenario("ADV_e01_0.6_D1rows_mix_targets", [0, 1], Lm,
                             only_pubs(tgt, lambda job, pub, tau, rows, P: np.where((rows % 8) < 2, 0.0, 0.93)[None, :]),
                             desc="role- and split-aware: target D0 rows clean, D1 rows at e01 = 0.6 w.p. 0.93 "
                                  "(overall bad share 0.7, same as the unaligned mixture)"))
        Lc = two_laws(tls_control(1 * US))
        S.append(CS.Scenario("ADV_tlsc1_D1rows_targets", [0, 1], Lc, only_pubs(tgt, rows_d0(0, 1)),
                             desc="outside family: TLS T1c = 1 us on the D1 rows of the targets only"))
        S.append(CS.Scenario("ADV_tlsc1_allrows_targets", [0, 1], Lc, only_pubs(tgt, const(1)),
                             desc="outside family: TLS T1c = 1 us on every row of the targets only"))
        for nm, bb in (("tlsc1", tls_control(1 * US)), ("e01_0.4", bad)):
            Lk = two_laws(bb)
            S.append(CS.Scenario(f"ADV_KF_{nm}_D1rows", [0, 1], Lk, only_pubs(kfo, rows_d0(0, 1)),
                                 desc=f"{nm} on the D1 rows of the KF tables only (KF-G probe)"))
            S.append(CS.Scenario(f"ADV_KF_{nm}_D0rows", [0, 1], Lk, only_pubs(kfo, rows_d0(1, 0)),
                                 desc=f"{nm} on the D0 rows of the KF tables only (KF-G probe)"))
            S.append(CS.Scenario(f"ADV_KF_{nm}_halfrows", [0, 1], Lk,
                                 only_pubs(kfo, lambda job, pub, tau, rows, P: (rows >= 4096).astype(float)[None, :]),
                                 desc=f"{nm} on the second half (rows >= 4096) of the KF tables only (KF-G probe)"))
    else:
        raise SystemExit("group: within | ab | extreme | adv")
    return S


def main():
    group = sys.argv[1]
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    path = os.path.join(D.OUT, f"d3_{group}.json")
    done = D.loadj(path) if os.path.exists(path) else dict(group=group, scenarios={})
    t0 = time.time()
    for sc in scenarios(group):
        if sc.name in done["scenarios"] and done["scenarios"][sc.name].get("trials") == T:
            continue
        r = CS.run(sc, T, f"d3|{group}|{sc.name}", markov_M=200)
        done["scenarios"][sc.name] = r
        D.dumpj(done, path)
        mk = r.get("markov", {})
        print(f"{sc.name:32s} run_b {r['p_run_b']:.3f} succ {r['p_success']:.3f} raw_false {r['false_tables_rule_S_raw']}"
              f" rep_false {r['false_cert_tables_reported']} Binv {r['invalid_reasons_B_all_trials']['invalid']}"
              f" OG(tg) {r['target_og_flags']} KFG A/B {r['stop_reasons_A']['kf_g']}/{r['invalid_reasons_B_all_trials']['kf_g']}"
              f" markov {mk.get('worst_markov_bound_per_key', float('nan')):.2e} mmin {r['min_margin_over_grid']:+.1e}"
              f" {r['seconds']:.0f}s", flush=True)
    done["seconds_last_call"] = time.time() - t0
    D.dumpj(done, path)


if __name__ == "__main__":
    main()
