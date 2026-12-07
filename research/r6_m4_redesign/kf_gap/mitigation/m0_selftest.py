"""m0_selftest.py -- self tests and loose-alpha checks of THEOREM_FRAME.md (simulation only).

1. vendored rule files equal the campaign_v4 pins; stress kernels are Markov; W4 key laws equal the delivered W8 laws
   (aggregate statement only: max over target IDs of the minimum TVD to a W4 key law; no ID -> key pairing is output);
2. Lemma A (label maximiser) and Theorem F (frame consistency) at a LOOSE alpha (alpha1 = alpha2 = 0.05, N = 1024,
   unpinned research copy of the rule; only alpha changes) in three cases:
   (C) correct case  : key-free label-constant law (N1, eps = 0.3; every frame's maximiser is label 1): the frame
                       procedure's wrong-key rate must be <= 9 alpha1 (it should be ~0);
   (B) boundary case : frame 2's law is a mixture in which label c*lambda TIES exactly with the maximiser lambda:
                       P(frame 2 certifies c*lambda) <= alpha1 by Lemma A, so the frame wrong-key rate <= alpha1;
   (X) incorrect case: equivariant device (every circuit e behaves like the honest circuit of key rho*e, rho = 2,
                       i.e. a constant-multiplier compile error): the NCW condition fails and the frame procedure
                       certifies the wrong key rho*d at about P(both frames certify) >> 9 alpha1 -> the theorem's
                       condition is necessary.
Usage: python -I -B m0_selftest.py out/m0_selftest.json
"""
from __future__ import annotations

import copy
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402


def loose_rule(S, alpha):
    pre = json.load(open(os.path.join(M.VENDOR, "prereg_rule_s_v3.json")))
    pre = copy.deepcopy(pre)
    pre["rule"]["alpha1"] = alpha
    pre["rule"]["alpha2"] = alpha
    return S.RuleS(pre, design="H-direct/T5/(4,4)", allow_unpinned=True)


def labels(rs, S, Q, N, T, rng):
    full, d0, d1 = S.sample_split(M.norm(Q), N, T, rng, 2, 8)
    return rs.decide_batch(full, d0, d1, return_pairs=False)["cert_key"]


def main(out):
    S, rs = M.load_rule()
    res = {}
    # ---- 1. fixtures
    res["vendored_rule_sha256_ok"] = M.sha256_file(os.path.join(M.VENDOR, "rule_s_v3.py")) == M.RULE_SHA
    res["vendored_prereg_sha256_ok"] = M.sha256_file(os.path.join(M.VENDOR, "prereg_rule_s_v3.json")) == M.PREREG_SHA
    K = M.map_kernel(M.family_pi("N2"))
    res["kernels_markov"] = bool(np.allclose(K.sum(1), 1) and np.allclose(M.bitcopy_kernel(0.3).sum(1), 1))
    z8 = np.load(M.W8_LAWS)
    camp = json.load(open(M.CAMPAIGN))
    ids = sorted({p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat")})
    for setting in ("K-median", "K-layered"):
        mins = [min(0.5 * np.abs(M.norm(z8[f"{i}|{setting}"]) - M.target_law(d, setting)).sum() for d in M.KEYS)
                for i in ids]
        res[f"w8_equals_w4_{setting}_max_min_tvd"] = float(max(mins))
    lab = {fam: [M.fmax_labels(rs, M.stress(M.target_law(d), fam, 1.0)) for d in M.KEYS] for fam in ("N1", "N2")}
    res["keyfree_component_maximiser"] = {fam: sorted({x for l in v for x in l}) for fam, v in lab.items()}
    # ---- 2. loose-alpha checks
    a = 0.05
    rl = loose_rule(S, a)
    N, T = 1024, 6000
    rng = np.random.default_rng(20261207)
    d, c = 5, 3
    e = (c * d) % 11
    # (C) correct case
    eps = 0.3
    Q1, Q2 = M.stress(M.target_law(d), "N1", eps), M.stress(M.target_law(e), "N1", eps)
    l1, l2 = labels(rl, S, Q1, N, T, rng), labels(rl, S, Q2, N, T, rng)
    fc = (l1 != 0) & (l1 != d) & (l2 == (c * l1) % 11)
    res["C_correct_case"] = dict(d=d, c=c, eps=eps, max_frame1=M.fmax_labels(rl, Q1), max_frame2=M.fmax_labels(rl, Q2),
                                 frame1_wrong_rate=float(((l1 != 0) & (l1 != d)).mean()),
                                 frame_fc=int(fc.sum()), T=T, bound_9alpha1=9 * a, wilson=M.wilson(int(fc.sum()), T))
    # (B) boundary: frame-2 law = w * Q2 (max label 1) + (1 - w) * honest circuit of label c*1 = 3, exact tie 1 vs 3
    lam = 1
    tgt = (c * lam) % 11
    QA, QB = Q2, M.target_law(tgt)
    fA, fB = rl.f @ QA, rl.f @ QB
    # E f_lam - E f_tgt = w (fA[l]-fA[t]) + (1-w)(fB[l]-fB[t]) = 0
    gA, gB = fA[lam - 1] - fA[tgt - 1], fB[lam - 1] - fB[tgt - 1]
    w = gB / (gB - gA)
    QT = M.norm(w * QA + (1 - w) * QB)
    eft = rl.f @ QT
    top = np.argsort(-eft)[:3] + 1
    T2 = 20000
    l2b = labels(rl, S, QT, N, T2, rng)
    p_tgt = float((l2b == tgt).mean())
    l1b = labels(rl, S, Q1, N, T2, rng)
    fcb = (l1b == lam) & (l2b == tgt)
    res["B_boundary_case"] = dict(w=float(w), tie_gap=float(eft[lam - 1] - eft[tgt - 1]), top3_labels=top.tolist(),
                                  p_frame2_certifies_c_lambda=p_tgt, wilson=M.wilson(int((l2b == tgt).sum()), T2),
                                  frame_fc_rate=float(fcb.mean()), wilson_fc=M.wilson(int(fcb.sum()), T2), alpha1=a,
                                  T=T2)
    # (X) incorrect case: equivariant device, rho = 2
    rho = 2
    QX1, QX2 = M.target_law((rho * d) % 11), M.target_law((rho * e) % 11)
    x1, x2 = labels(rl, S, QX1, N, T, rng), labels(rl, S, QX2, N, T, rng)
    fcx = (x1 != 0) & (x1 != d) & (x2 == (c * x1) % 11)
    res["X_incorrect_case"] = dict(rho=rho, frame_fc_rate=float(fcx.mean()), wilson=M.wilson(int(fcx.sum()), T),
                                   bound_if_condition_held=9 * a, note="NCW fails: m_1 = 2d, m_2 = c*2d")
    res["checks"] = dict(
        C_le_9alpha1=res["C_correct_case"]["wilson"][1] <= 9 * a,
        B_le_alpha1=res["B_boundary_case"]["wilson"][0] <= a and res["B_boundary_case"]["wilson_fc"][0] <= a,
        X_exceeds_bound=res["X_incorrect_case"]["wilson"][0] > 9 * a)
    M.dumpj(res, out)
    print(json.dumps(res, indent=1, default=M._np_default))


if __name__ == "__main__":
    main(sys.argv[1])
