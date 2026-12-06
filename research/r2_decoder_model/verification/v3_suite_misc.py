#!/usr/bin/env python3
"""v3_suite_misc.py - adversarial verifier checks for R2-F1, R2-F4, R2-F5 (curve/threshold part), R2-F9 (F table).

  1. Verbatim check: function bodies copied into ../s2_suite_decoder_on_correct_data.py vs the original
     suite_v4 file (read as TEXT only; nothing from original/ is imported or executed here).
  2. suite input vs. correct-model input: the suite's 16-bin input for key d depends on d (pairwise TVD),
     the correct b-marginal does not (from v1); the suite's exact input is ALREADY decodable by
     brute-force 1-run ML (independent re-implementation, no lattice).
  3. Search for an interpretation reproducing the roadmap's 2-run l=4 ceilings 49.4 % / 24.1 %.
  4. M5 curve (workbench preset p=61: y^2 = x^3 + 2x + 5), tau_cert values, F = (1-e2)^N_CZ table.
Writes v3_results.json.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "v3_results.json")
ORIG = "/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py"
COPY = os.path.join(os.path.dirname(HERE), "s2_suite_decoder_on_correct_data.py")


def func_src(text, name):
    m = re.search(rf"^def {name}\(.*?(?=^def |^# =|^if __name__)", text, re.S | re.M)
    return m.group(0).rstrip() if m else ""


def fejer16(phi_minus_b):
    f = (phi_minus_b + 0.5) % 1.0 - 0.5
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-12
    out[nz] = (np.sin(np.pi * 16 * f[nz]) / (16 * np.sin(np.pi * f[nz]))) ** 2
    return out


def suite_input(r, key):
    """Suite model (k = 1): P(b | phase key/r), 16 bins (own implementation)."""
    return fejer16((key % r) / r - np.arange(16) / 16)


def ec_add(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        l = (3 * P[0] * P[0] + a) * pow(2 * P[1], -1, p) % p
    else:
        l = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x = (l * l - P[0] - Q[0]) % p
    return (x, (l * (P[0] - x) - P[1]) % p)


def main():
    res = {"script": "v3_suite_misc.py"}
    # ---------- 1 verbatim ----------
    o, c = open(ORIG, encoding="utf-8").read(), open(COPY, encoding="utf-8").read()
    ver = {}
    for name_o, name_c in (("qpe_born_probs", "qpe_born_probs"), ("circular_subbin_phase", "circular_subbin_phase"),
                           ("lll_4d", "lll_nd"), ("schnorr_euchner_cvp_4d", "schnorr_euchner_cvp_nd")):
        a, b = func_src(o, name_o).splitlines(), func_src(c, name_c).splitlines()
        b = [ln for ln in b if not ln.strip().startswith('"""')]
        diff = [ln for ln in difflib.unified_diff(a, b, lineterm="", n=0) if ln[:1] in "+-" and ln[:3] not in ("+++", "---")]
        ver[f"{name_o} vs {name_c}"] = diff
    # decode loop: the inner body of verify_m8_m9_all_keys vs suite_decode
    ver["note"] = "lll/SE diffs should only be n=4 -> n=len(...) generalisations; qpe/subbin diffs only type hints"
    res["1_verbatim_diffs"] = ver
    # ---------- 2 suite input dependence and 1-run ML ----------
    s2 = {}
    for r in (499, 983):
        S = np.stack([suite_input(r, d) for d in range(1, r)])          # (r-1, 16)
        # TVD between suite inputs of consecutive keys and min over all pairs (subsample)
        tv = 0.5 * np.abs(S[:, None, :] - S[None, :, :]).sum(axis=2)
        np.fill_diagonal(tv, np.inf)
        s2[f"r={r}_min_pairwise_TVD_suite_inputs"] = float(tv.min())
        LT = np.log(np.maximum(S, 1e-300))
        sc = S @ LT.T
        am = np.argmax(sc, axis=1)
        s2[f"r={r}_1run_exact_input_ML_hits"] = int(np.sum(am == np.arange(r - 1)))
        # 3-run exact-input ML (no lattice)
        sc3 = np.zeros((r - 1, r - 1))
        for s in (1, 8, 64):
            Ss = np.stack([suite_input(r, s * d) for d in range(1, r)])
            sc3 += Ss @ np.log(np.maximum(Ss, 1e-300)).T
        s2[f"r={r}_3run_exact_input_ML_hits"] = int(np.sum(np.argmax(sc3, axis=1) == np.arange(r - 1)))
        # information per shot in the suite model, I(d; b), uniform prior; and TVD(suite input of d*, uniform 1/16)
        Pm = S.mean(axis=0)
        Hrow = -(S * np.log(np.maximum(S, 1e-300))).sum(axis=1)
        s2[f"r={r}_I_suite_nats_per_shot"] = float(-(Pm * np.log(Pm)).sum() - Hrow.mean())
        ds = {499: 317, 983: 619}[r]
        s2[f"r={r}_TVD_suite_input_dstar_vs_uniform_runs_1_8_64"] = [
            float(0.5 * np.abs(suite_input(r, s * ds) - 1 / 16).sum()) for s in (1, 8, 64)]
    res["2_suite_input"] = s2
    # ---------- 3 ceiling interpretations ----------
    c3 = {}
    for r in (241, 499, 983):
        ent = {}
        for mults in ((1, 16), (1, 8)):
            P = [np.stack([suite_input(r, s * d) for d in range(1, r)]) for s in mults]   # (r-1,16) each
            J = (P[0][:, :, None] * P[1][:, None, :]).reshape(r - 1, 256)                 # one shot per run
            ent[f"{mults}_bayes_1shot_per_run"] = float(J.max(axis=0).sum() / (r - 1))
            hard = [tuple(int(np.argmax(P[i][d])) for i in range(2)) for d in range(r - 1)]
            ent[f"{mults}_distinct_round_pairs/(r-1)"] = len(set(hard)) / (r - 1)
            from collections import Counter
            cnt = Counter(hard)
            ent[f"{mults}_keys_with_unique_round_pair/(r-1)"] = sum(1 for h in hard if cnt[h] == 1) / (r - 1)
            fl = [tuple(int(math.floor(16 * ((s * d) % r) / r)) for s in mults) for d in range(1, r)]
            ent[f"{mults}_distinct_floor_pairs/(r-1)"] = len(set(fl)) / (r - 1)
            cntf = Counter(fl)
            ent[f"{mults}_keys_unique_floor_pair/(r-1)"] = sum(1 for h in fl if cntf[h] == 1) / (r - 1)
        ent["256/(r-1)"] = 256 / (r - 1)
        ent["256/r"] = 256 / r
        ent["occupancy_random_256(1-(255/256)^r)/(r-1)"] = 256 * (1 - (255 / 256) ** r) / (r - 1)
        c3[str(r)] = ent
    res["3_ceiling_interpretations"] = c3
    res["3_roadmap_targets"] = {"499": 0.494, "983": 0.241}
    # ---------- 4 curve, tau, F ----------
    a, b, p, G = 2, 5, 61, (0, 26)
    npts = 1 + sum(1 for x in range(p) for y in range(p) if (y * y - x ** 3 - a * x - b) % p == 0)
    P, k = G, 1
    mult = {1: G}
    while P is not None:
        P = ec_add(P, G, a, p)
        k += 1
        mult[k] = P
    res["4_M5_curve"] = {"on_curve": (G[1] ** 2 - G[0] ** 3 - a * G[0] - b) % p == 0, "#E": npts, "ord_G": k,
                         "37G": mult[37]}
    res["4_tau_cert"] = {str(r): math.log(1e6) + math.log(r - 1) for r in (11, 59, 113, 241, 499, 983)}
    res["4_F_table"] = {str(n): {"e2=2e-3": (1 - 2e-3) ** n, "e2=3e-3": (1 - 3e-3) ** n}
                        for n in (145, 918, 1301, 1320, 1596, 1811, 2412, 10 ** 4)}
    print(json.dumps(res, indent=1, default=str))
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1, default=str)


if __name__ == "__main__":
    main()
