"""d1_margins.py -- class-(ii) margin landscape of the target laws over the parameter space that drift can visit.

Why: in acquisition order, if the conditional law of every shot (given everything before it) lies in
  M_d = { q : E_q[f_d - f_j] >= 0 for all j != d }            (class-(ii) set of THEOREM_v4_2 (A0.23)),
then (A0.23) holds whatever the drift pattern is (slow, jumps, A/B differences, D0/D1-aligned, even outcome-adaptive),
and Lemma A3.2 (class (ii)) gives P(FC_tau) <= 9 alpha1 = 9e-7 per key.  M_d is convex, so every mixture of laws in
M_d (e.g. a shot whose noise level is itself random) stays in M_d.  The question "can drift violate the per-key
bound" therefore reduces, inside a noise family, to "does the family leave M_d anywhere".

Parts (each writes out/d1_<part>.json; resumable by part):
  families : one-parameter scans of the SPEC model and of per-qubit TLS-type T1 drops, readout asymmetry, gate error
  random   : log-uniform random search over incoherent boxes (per-qubit T1 / T2, e1, e2, e01, e10, t_meas, t_ff):
             random_wide_0, random_plausible_0, random_tls_0 (1,000 points each, seed fixed; boxes in random_prm)
  refine   : random-perturbation hill climb (minimise the worst margin) from the 4 worst 'plausible' points,
             10 rounds x 12 candidates, kept inside the plausible box
  detuning : coherent Z detuning of one qubit (OUTSIDE the SPEC model: TLS frequency jumps), K-median otherwise
Margin = min_{j != d} E_P[f_d - f_j] with the frozen rule-S-v3 statistic f (raw units, as THEOREM_v4_2 / V-proof2).
Run: OMP_NUM_THREADS=1 python -I -B d1_margins.py <part>      (2 worker processes)
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402

TARGETS = [f"d{d}" for d in D.KEYS]
US = 1e-6


def summarise_point(label, prm, laws):
    m = D.margins_all(laws)
    worst_d = min(m, key=lambda d: m[d][0])
    rs = D.rule()
    kf = None
    if "KF" in laws:
        Ef = rs.f @ laws["KF"]
        adv = [min(float(Ef[j] - Ef[i]) for i in range(10) if i != j) for j in range(10)]
        kf = dict(max_key_adv=max(adv), key=int(np.argmax(adv)) + 1)
    eta = {}
    return dict(label=label, prm=_prm_public(prm), min_margin=m[worst_d][0], worst_key=worst_d,
                worst_j=m[worst_d][1], margins_by_key=[m[d][0] for d in D.KEYS], kf=kf, **eta)


def _prm_public(prm):
    out = {}
    for k, v in prm.items():
        if isinstance(v, dict):
            out[k] = {str(q): float(x) for q, x in v.items()}
        else:
            out[k] = float(v)
    return out


def families():
    B = D.BASE
    fam = {}
    fam["global_x_f"] = [(f"x{f:g}", D.scaled(f)) for f in
                         (1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 50, 100)]
    fam["T1_all"] = [(f"T1={t:g}us", dict(B, T1=t * US, T2=min(B["T2"], 2 * t * US))) for t in
                     (265, 200, 150, 100, 70, 50, 35, 25, 18, 12, 8, 5, 3, 2, 1)]
    fam["T2_all"] = [(f"T2={t:g}us", dict(B, T2=t * US)) for t in
                     (136, 100, 70, 50, 35, 25, 18, 12, 8, 5, 3, 2, 1, 0.5)]
    fam["e_ro_sym"] = [(f"e_ro={e:g}", dict(B, e_ro=e)) for e in
                       (0.0, 0.005, 0.015, 0.03, 0.05, 0.08, 0.12, 0.18, 0.25, 0.32, 0.4, 0.45, 0.5)]
    fam["e10_asym"] = [(f"e01={a:g},e10={e:g}", dict(B, e01=a, e10=e)) for a in (0.002, 0.015) for e in
                       (0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 0.9)]
    fam["e01_asym"] = [(f"e01={e:g},e10={a:g}", dict(B, e01=e, e10=a)) for a in (0.002, 0.015) for e in
                       (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 0.9)]
    fam["e2"] = [(f"e2={e:g}", dict(B, e2=e)) for e in (5e-4, 1e-3, 2e-3, 4e-3, 8e-3, 1.5e-2, 3e-2, 6e-2, 0.1, 0.2)]
    fam["e1"] = [(f"e1={e:g}", dict(B, e1=e)) for e in (1e-4, 2.5e-4, 1e-3, 3e-3, 1e-2, 3e-2, 0.1)]
    fam["t_meas_ff"] = [(f"tm={a:g},tff={b:g}", dict(B, t_meas=a * US, t_ff=b * US)) for a, b in
                        ((0.6, 0.6), (1.0, 1.0), (1.6, 2.0), (2.5, 3.0), (4.0, 5.0))]
    for q in range(5):
        fam[f"TLS_T1_q{q}"] = [(f"q{q}:T1={t:g}us", dict(B, T1q={q: t * US}, T2q={q: min(B["T2"], 2 * t * US)}))
                               for t in (100, 50, 30, 20, 12, 8, 5, 3, 2, 1)]
    # TLS on the control while the whole device is also degraded (x2)
    fam["TLS_T1_q1_on_x2"] = [(f"x2,q1:T1={t:g}us", dict(D.scaled(2.0), T1q={1: t * US},
                                                         T2q={1: min(D.scaled(2.0)["T2"], 2 * t * US)}))
                              for t in (50, 20, 8, 3, 1)]
    return fam


def run_families():
    fam = families()
    flat = [(f, lab, prm) for f, lst in fam.items() for lab, prm in lst]
    laws = D.law_grid([p for _, _, p in flat], TARGETS + ["KF"], procs=2)
    out = {}
    for (f, lab, prm), L in zip(flat, laws):
        out.setdefault(f, []).append(summarise_point(lab, prm, L))
    summ = {f: dict(n=len(v), min_margin=min(r["min_margin"] for r in v),
                    worst=min(v, key=lambda r: r["min_margin"])["label"],
                    n_negative=sum(r["min_margin"] < 0 for r in v)) for f, v in out.items()}
    return dict(points=out, summary=summ, n_points=len(flat))


def random_prm(rng, box="wide"):
    """Random incoherent noise point.  Boxes (ASSUMPTIONS):
      wide       per-qubit T1 2-400 us, T2 1 us-2T1, e1 1e-4-1e-2, e2 5e-4-5e-2, e01 1e-3-0.2, e10 1e-3-0.5,
                 t_meas 0.5-2 us, t_ff 0.5-2.5 us (log-uniform; mostly far outside any calibrated device)
      plausible  per-qubit T1 60-400 us, T2 40 us-min(300 us, 2 T1), e1 1e-4-1e-3, e2 1e-3-1e-2,
                 e01 0.003-0.05, e10 0.005-0.1, t_meas 0.5-1.6 us, t_ff 0.5-2.0 us (drift of up to ~x3-x4
                 around K-median, every qubit independently)
      tls        'plausible' plus ONE uniformly chosen qubit with T1 1-20 us (T2 <= 2 T1); if it is the control,
                 e10 gets the coupled readout term of d2_extreme.tls_control"""
    lu = lambda a, b: float(math.exp(rng.uniform(math.log(a), math.log(b))))  # noqa: E731
    if box == "wide":
        T1q = {q: lu(2 * US, 400 * US) for q in range(5)}
        T2q = {q: lu(1 * US, 2 * T1q[q]) for q in range(5)}
        return dict(D.BASE, e1=lu(1e-4, 1e-2), e2=lu(5e-4, 5e-2), e_ro=0.015, e01=lu(1e-3, 0.2),
                    e10=lu(1e-3, 0.5), T1q=T1q, T2q=T2q, t_meas=rng.uniform(0.5, 2.0) * US,
                    t_ff=rng.uniform(0.5, 2.5) * US)
    T1q = {q: lu(60 * US, 400 * US) for q in range(5)}
    T2q = {q: lu(40 * US, min(300 * US, 2 * T1q[q])) for q in range(5)}
    prm = dict(D.BASE, e1=lu(1e-4, 1e-3), e2=lu(1e-3, 1e-2), e_ro=0.015, e01=lu(0.003, 0.05), e10=lu(0.005, 0.1),
               T1q=T1q, T2q=T2q, t_meas=rng.uniform(0.5, 1.6) * US, t_ff=rng.uniform(0.5, 2.0) * US)
    if box == "tls":
        q = int(rng.integers(0, 5))
        t1 = lu(1 * US, 20 * US)
        prm["T1q"][q] = t1
        prm["T2q"][q] = min(prm["T2q"][q], 2 * t1)
        if q == 1:
            prm["e10"] = min(0.99, prm["e10"] + (1 - prm["e10"]) * (math.exp(-0.3e-6 / 265e-6) - math.exp(-0.3e-6 / t1)))
    return prm


def run_random(n=1000, chunk=0, box="wide"):
    rng = np.random.default_rng(D.seed_of(f"d1-random-{chunk}" if box == "wide" else f"d1-random-{box}-{chunk}"))
    prms = [random_prm(rng, box) for _ in range(n)]
    laws = D.law_grid(prms, TARGETS, procs=2)
    pts = [summarise_point(f"rand-{box}{chunk}-{i}", p, L) for i, (p, L) in enumerate(zip(prms, laws))]
    mm = np.array([r["min_margin"] for r in pts])
    worst = sorted(pts, key=lambda r: r["min_margin"])[:10]
    return dict(n=n, chunk=chunk, box=box, min_margin=float(mm.min()), n_negative=int((mm < 0).sum()),
                quantiles=dict(zip(["0", "0.01", "0.1", "0.5"], np.quantile(mm, [0, 0.01, 0.1, 0.5]).tolist())),
                worst10=worst, all_min_margins=mm.tolist())


def _perturb(prm, rng, scale):
    """Log-normal perturbation clipped to the 'plausible' box; a qubit with T1 < 60 us is the TLS qubit of the
    'tls' box and stays in [1, 20] us (its coupled readout term is recomputed if it is the control)."""
    p = dict(prm)
    tq = [q for q, v in prm["T1q"].items() if v < 60 * US]
    p["T1q"], p["T2q"] = {}, {}
    for q, v in prm["T1q"].items():
        lo, hi = (1 * US, 20 * US) if q in tq else (60 * US, 400 * US)
        p["T1q"][q] = float(np.clip(v * math.exp(rng.normal(0, scale)), lo, hi))
        t2lo = min(40 * US, 2 * p["T1q"][q])
        t2hi = min(300 * US, 2 * p["T1q"][q])
        p["T2q"][q] = float(np.clip(prm["T2q"][q] * math.exp(rng.normal(0, scale)), t2lo, t2hi))
    for k, lo, hi in (("e1", 1e-4, 1e-3), ("e2", 1e-3, 1e-2), ("e01", 0.003, 0.05)):
        p[k] = float(np.clip(prm[k] * math.exp(rng.normal(0, scale)), lo, hi))
    base10 = prm.get("_e10_base", prm["e10"])
    p["_e10_base"] = float(np.clip(base10 * math.exp(rng.normal(0, scale)), 0.005, 0.1))
    p["e10"] = p["_e10_base"]
    if 1 in tq:
        t1 = p["T1q"][1]
        p["e10"] = min(0.99, p["e10"] + (1 - p["e10"]) * (math.exp(-0.3e-6 / 265e-6) - math.exp(-0.3e-6 / t1)))
    p["t_meas"] = float(np.clip(prm["t_meas"] * math.exp(rng.normal(0, scale / 2)), 0.5 * US, 1.6 * US))
    p["t_ff"] = float(np.clip(prm["t_ff"] * math.exp(rng.normal(0, scale / 2)), 0.5 * US, 2.0 * US))
    return p


def _restore(prm_pub):
    p = {}
    for k, v in prm_pub.items():
        p[k] = {int(q): x for q, x in v.items()} if isinstance(v, dict) else v
    return p


def run_refine(rounds=10, pop=12):
    """Hill climb inside the PLAUSIBLE box only (no TLS qubit), from its 4 worst random points."""
    starts = []
    for ch in ("plausible_0",):
        path = os.path.join(D.OUT, f"d1_random_{ch}.json")
        if os.path.exists(path):
            starts += D.loadj(path)["worst10"]
    starts = sorted(starts, key=lambda r: r["min_margin"])[:4]
    rng = np.random.default_rng(D.seed_of("d1-refine"))
    trace = []
    best_all = None
    for s in starts:
        cur = _restore(s["prm"])
        if any(v < 60 * US for v in cur["T1q"].values()) and min(cur["T1q"], key=cur["T1q"].get) == 1:
            t1 = cur["T1q"][1]
            c = math.exp(-0.3e-6 / 265e-6) - math.exp(-0.3e-6 / t1)
            cur["_e10_base"] = max(0.005, (cur["e10"] - c) / (1 - c))
        cur_m = s["min_margin"]
        hist = [cur_m]
        for r in range(rounds):
            cands = [_perturb(cur, rng, 0.5 * 0.85 ** r) for _ in range(pop)]
            laws = D.law_grid(cands, TARGETS, procs=2)
            vals = [summarise_point("c", p, L) for p, L in zip(cands, laws)]
            k = int(np.argmin([v["min_margin"] for v in vals]))
            if vals[k]["min_margin"] < cur_m:
                cur, cur_m = cands[k], vals[k]["min_margin"]
            hist.append(cur_m)
        rec = summarise_point(s["label"] + "-refined", cur, D.law_set(cur, TARGETS))
        rec["history"] = hist
        trace.append(rec)
        if best_all is None or rec["min_margin"] < best_all["min_margin"]:
            best_all = rec
    return dict(starts=[s["label"] for s in starts], refined=trace, best=best_all,
                min_margin=best_all["min_margin"] if best_all else None)


def run_detuning():
    B = D.BASE
    out = {}
    dets = (1e3, 3e3, 1e4, 2e4, 4e4, 6e4, 1e5, 1.5e5, 2e5, 3e5, 5e5)
    flat = []
    for q in range(5):
        for s in (1, -1):
            for dv in dets:
                flat.append((f"q{q}", f"q{q}:det={s * dv:+g}Hz", dict(B, det={q: s * dv})))
    laws = D.law_grid([p for _, _, p in flat], TARGETS + ["KF"], procs=2)
    for (f, lab, prm), L in zip(flat, laws):
        r = summarise_point(lab, prm, L)
        # also: is the f-maximiser still d?  and TVD to K-median law
        out.setdefault(f, []).append(r)
    summ = {}
    for f, v in out.items():
        neg = [r for r in v if r["min_margin"] < 0]
        first_neg = min((abs(list(r["prm"]["det"].values())[0]) for r in neg), default=None)
        summ[f] = dict(min_margin=min(r["min_margin"] for r in v), n_negative=len(neg),
                       smallest_abs_detuning_with_negative_margin_Hz=first_neg)
    return dict(points=out, summary=summ, note="coherent detuning is OUTSIDE SPEC section 6 (TLS frequency jumps)")


def main():
    part = sys.argv[1]
    t0 = time.time()
    if part == "families":
        res = run_families()
    elif part.startswith("random"):
        _, box, ch = part.split("_")          # random_<wide|plausible|tls>_<chunk>
        res = run_random(1000, int(ch), box)
    elif part == "refine":
        res = run_refine()
    elif part == "detuning":
        res = run_detuning()
    else:
        raise SystemExit("part: families | random_<wide|plausible|tls>_<k> | refine | detuning")
    res["seconds"] = time.time() - t0
    D.dumpj(res, os.path.join(D.OUT, f"d1_{part}.json"))
    if "summary" in res:
        for k, v in res["summary"].items():
            print(k, v)
    else:
        print({k: v for k, v in res.items() if k in ("min_margin", "n_negative", "quantiles", "seconds")})
    print("seconds", round(res["seconds"], 1))


if __name__ == "__main__":
    main()
