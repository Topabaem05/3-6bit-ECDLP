#!/usr/bin/env python3
"""s2_suite_decoder_on_correct_data.py - Goal 2.

A COPY of the suite_v4 decoder (qpe_born_probs, circular_subbin_phase, lll_4d,
schnorr_euchner_cvp_4d and the decode loop body of verify_m8_m9_all_keys), adapted only so that
the input histograms are a parameter.  The original file is not imported or modified.

Inputs fed to the copied 3-run (s = 1, 8, 64) 4D decoder, over ALL keys d in [1, r-1], r = 499, 983:
  V0  suite's own input (exact single-phase s*d/r, k = 1)                -> sanity: must give r-1 hits
  V1  correct-model infinite-shot b-register marginals                    (d-independent by theorem)
  V2  correct-model finite-shot b-register histograms, 1,472 shots/run   (JOB-10: 70,656 shots / 48 PUBs)
  V3  correct-model finite-shot, 11,776 shots/run                         (70,656 / (2 curves x 3 runs))
  V4  suite single-phase model with finite shots, 1,472 shots/run         (contrast)

2-run (s = 1, 16; l = 4 bits/run) ceiling claims (49.4 % at r=499, 24.1 % at r=983) are checked by:
  C1  hard-decision count: #distinct (argmax-bin_1, argmax-bin_2) pairs / (r-1)
  C2  3D adaptation of the suite lattice decoder (same construction, n = 3) on exact k=1 inputs
  C3  1-run exact-input maximum likelihood over all d (k=1 model)  -> no ceiling in the suite's own model
  C4  1-run k=1 model with finite shots N: ML success vs N
  C5  correct model: 2-run b-register histograms carry zero information -> ceiling 1/(r-1)
  C6  3D lattice decoder fed hard-decision (one-hot argmax-bin) inputs
Writes results_s2.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_model as R  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_s2.json")


# ============================ verbatim copy (suite_v4) ============================
def qpe_born_probs(phi: float, L: int = 16) -> list[float]:
    probs = [0.0] * L
    for b in range(L):
        diff = (phi - b / L) % 1.0
        if diff > 0.5: diff -= 1.0
        probs[b] = 1.0 if abs(diff) < 1e-12 else (math.sin(math.pi * L * diff) / (L * math.sin(math.pi * diff))) ** 2
    return probs


def circular_subbin_phase(weights, L: int = 16) -> float:
    b_max = max(range(L), key=lambda b: weights[b])
    re_s, im_s = 0.0, 0.0
    for db in (-2, -1, 0, 1, 2):
        b = (b_max + db) % L
        ang = 2.0 * math.pi * b / L
        re_s += weights[b] * math.cos(ang)
        im_s += weights[b] * math.sin(ang)
    return (math.atan2(im_s, re_s) / (2.0 * math.pi)) % 1.0


def lll_nd(basis, delta: float = 0.99):
    """lll_4d of the suite with n = len(basis) instead of the hard-coded 4 (algorithm unchanged)."""
    n = len(basis)
    B = [row[:] for row in basis]
    def gs():
        Bs = [[0.0] * n for _ in range(n)]
        mu = [[0.0] * n for _ in range(n)]
        bn2 = [0.0] * n
        for i in range(n):
            v = B[i][:]
            for j in range(i):
                m_ij = sum(B[i][c] * Bs[j][c] for c in range(n)) / bn2[j] if bn2[j] > 1e-15 else 0.0
                mu[i][j] = m_ij
                for c in range(n): v[c] -= m_ij * Bs[j][c]
            Bs[i] = v
            bn2[i] = sum(x * x for x in v)
        return Bs, mu, bn2
    Bs, mu, bn2 = gs()
    k = 1
    while k < n:
        for j in range(k - 1, -1, -1):
            if abs(mu[k][j]) > 0.5:
                q = round(mu[k][j])
                for c in range(n): B[k][c] -= q * B[j][c]
                Bs, mu, bn2 = gs()
        if bn2[k] >= (delta - mu[k][k - 1] ** 2) * bn2[k - 1]: k += 1
        else:
            B[k], B[k - 1] = B[k - 1], B[k]
            Bs, mu, bn2 = gs()
            k = max(k - 1, 1)
    return B, Bs, mu, bn2


def schnorr_euchner_cvp_nd(B, Bs, mu, bn2, target, radius2: float):
    """schnorr_euchner_cvp_4d of the suite with n = len(B) (algorithm unchanged)."""
    n = len(B)
    t_hat = [sum(target[c] * Bs[j][c] for c in range(n)) / bn2[j] for j in range(n)]
    u = [0] * n
    found = []
    def enum_lv(k: int, part_d2: float) -> None:
        center = t_hat[k] - sum(mu[i][k] * u[i] for i in range(k + 1, n))
        u0 = round(center)
        sgn = 1 if center >= u0 else -1
        m = 0
        while True:
            cands = (u0,) if m == 0 else (u0 + m * sgn, u0 - m * sgn)
            any_in = False
            for uk in cands:
                nd2 = part_d2 + ((uk - center) ** 2) * bn2[k]
                if nd2 <= radius2:
                    any_in = True
                    u[k] = uk
                    if k == 0:
                        found.append((nd2, [sum(u[r_i] * B[r_i][c] for r_i in range(n)) for c in range(n)]))
                    else:
                        enum_lv(k - 1, nd2)
            if not any_in: break
            m += 1
    enum_lv(n - 1, 0.0)
    found.sort(key=lambda x: x[0])
    return found


def make_lattice(r: int, mults):
    n = len(mults) + 1
    rows = []
    for j in range(len(mults)):
        row = [0.0] * n
        row[j] = 16.0 * r
        rows.append(row)
    rows.append([16.0 * s for s in mults] + [1.0])
    return lll_nd(rows, 0.99)


def suite_decode(hists, r: int, mults, lat, radius_factor: float = 1.15) -> int:
    """Loop body of verify_m8_m9_all_keys (blind: sees only hists, r, public multipliers)."""
    B, Bs, mu, bn2 = lat
    nr = len(mults)
    target = [16.0 * r * circular_subbin_phase(h, 16) for h in hists] + [0.5 * r]
    pts = schnorr_euchner_cvp_nd(B, Bs, mu, bn2, target, (radius_factor * r) ** 2)
    seen, best_d, best_ll = set(), -1, -1e300
    for _, vec in pts:
        dc = round(vec[nr]) % r
        if 1 <= dc < r and dc not in seen:
            seen.add(dc)
            ll = sum(
                hists[k][b] * math.log(max(1e-15, qpe_born_probs(((mults[k] * dc) % r) / r, 16)[b]))
                for k in range(nr) for b in range(16)
            )
            if ll > best_ll: best_ll, best_d = ll, dc
    return best_d
# ==================================================================================


def binom_ci(k, n, z=1.96):
    """Wilson interval."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def run_3run(r: int, rng) -> dict:
    mults = (1, 8, 64)
    lat = make_lattice(r, mults)
    S = R.KSampler(r, 16, 16)
    marg_inf = [R.b_marginal(r, 1, 16, s).tolist() for s in mults]  # identical for every d (s1 proves it)
    out = {}
    # V0 sanity, V1 infinite-shot correct marginals
    for name in ("V0_suite_own_input", "V1_correct_infinite_shot_marginal"):
        t = time.time()
        hits = 0
        outputs = []
        for d in range(1, r):
            if name.startswith("V0"):
                hists = [qpe_born_probs(((s * d) % r) / r, 16) for s in mults]
            else:
                hists = [R.b_marginal(r, d, 16, s).tolist() for s in mults]  # recomputed per d, brute force
            dh = suite_decode(hists, r, mults, lat)
            outputs.append(dh)
            hits += (dh == d)
        out[name] = {"hits": hits, "keys": r - 1, "rate": hits / (r - 1),
                     "distinct_outputs": len(set(outputs)), "elapsed_s": time.time() - t}
    # V2, V3 correct finite-shot; V4 suite model finite shot
    for name, N, model in (("V2_correct_1472_shots_per_run", 1472, "joint"),
                           ("V3_correct_11776_shots_per_run", 11776, "joint"),
                           ("V4_suite_k1_model_1472_shots_per_run", 1472, "k1")):
        t = time.time()
        hits = 0
        outputs = []
        for d in range(1, r):
            hists = []
            for s in mults:
                if model == "joint":
                    v = S.sample_marginal_b(d, N, rng, s)
                    h = np.bincount(v, minlength=16) / N
                else:
                    p = np.array(qpe_born_probs(((s * d) % r) / r, 16))
                    h = rng.multinomial(N, p / p.sum()) / N
                hists.append(h.tolist())
            dh = suite_decode(hists, r, mults, lat)
            outputs.append(dh)
            hits += (dh == d)
        lo, hi = binom_ci(hits, r - 1)
        out[name] = {"hits": hits, "keys": r - 1, "rate": hits / (r - 1), "wilson95": [lo, hi],
                     "chance_rate_1/(r-1)": 1 / (r - 1), "distinct_outputs": len(set(outputs)),
                     "elapsed_s": time.time() - t}
    out["V1_note"] = ("infinite-shot correct marginals are identical for all d up to ~1e-16 rounding (at M=16 they are "
                      "uniform 1/16), so the decoder output is driven only by floating-point noise")
    out["marg_inf_run1_minmax"] = [min(marg_inf[0]), max(marg_inf[0])]
    return out


def run_2run(r: int, rng) -> dict:
    mults = (1, 16)
    out = {}
    # C1 hard decision count
    pairs = {}
    for d in range(1, r):
        key = tuple(int(np.argmax(qpe_born_probs(((s * d) % r) / r, 16))) for s in mults)
        pairs.setdefault(key, []).append(d)
    out["C1_hard_decision_distinct_pairs"] = len(pairs)
    out["C1_ceiling_distinct/(r-1)"] = len(pairs) / (r - 1)
    out["C1_naive_256/(r-1)"] = min(1.0, 256 / (r - 1))
    # C2 3D adaptation with exact inputs
    for rf in (1.15, 1.35):
        lat = make_lattice(r, mults)
        hits = 0
        for d in range(1, r):
            hists = [qpe_born_probs(((s * d) % r) / r, 16) for s in mults]
            hits += (suite_decode(hists, r, mults, lat, rf) == d)
        out[f"C2_3D_lattice_exact_input_radius{rf}r"] = {"hits": hits, "rate": hits / (r - 1)}
    # C3 1-run exact-input ML over all d (k=1 model)
    T = np.array([qpe_born_probs((d % r) / r, 16) for d in range(1, r)])  # (r-1, 16)
    LT = np.log(np.maximum(T, 1e-300))
    scores = T @ LT.T  # row: data of true d, column: candidate
    am = np.argmax(scores, axis=1)
    out["C3_1run_exact_input_ML_hits"] = int(np.sum(am == np.arange(r - 1)))
    # C4 1-run k=1 model finite shots
    c4 = {}
    for N in (1, 4, 16, 64, 256, 1024):
        hits = 0
        for i in range(r - 1):
            cnt = rng.multinomial(N, T[i] / T[i].sum())
            ll = LT @ cnt
            hits += R.unique_argmax_is(ll, i)
        c4[str(N)] = hits / (r - 1)
    out["C4_1run_k1_model_finite_shots_ML_rate"] = c4
    # C6 hard-decision (one-hot argmax-bin) inputs through the 3D lattice decoder
    lat = make_lattice(r, mults)
    hits = 0
    for d in range(1, r):
        hists = []
        for s in mults:
            h = [0.0] * 16
            h[int(np.argmax(qpe_born_probs(((s * d) % r) / r, 16)))] = 1.0
            hists.append(h)
        hits += (suite_decode(hists, r, mults, lat) == d)
    out["C6_3D_lattice_hard_decision_input"] = {"hits": hits, "rate": hits / (r - 1)}
    out["C5_correct_model_2run_b_histograms"] = "zero information (s1): best possible success = 1/(r-1) = %.5f" % (1 / (r - 1))
    return out


def main():
    t0 = time.time()
    rng = np.random.default_rng(1206)
    res = {"script": "s2_suite_decoder_on_correct_data.py", "three_run": {}, "two_run": {}}
    for r in (499, 983):
        res["three_run"][f"r={r}"] = run_3run(r, rng)
        print(f"3-run r={r}:", json.dumps(res["three_run"][f"r={r}"]), flush=True)
    for r in (241, 499, 983):
        res["two_run"][f"r={r}"] = run_2run(r, rng)
        print(f"2-run r={r}:", json.dumps(res["two_run"][f"r={r}"]), flush=True)
    res["roadmap_claims"] = {"2run_ceiling_r499": 0.494, "2run_ceiling_r983": 0.241}
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2)


if __name__ == "__main__":
    main()
