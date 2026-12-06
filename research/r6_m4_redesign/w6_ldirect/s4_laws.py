"""s4_laws.py -- exact noisy laws of the 12 delivered files.

dmsim.BranchDM (R1, exact branch density matrix, additive SPEC section 6 model) on the ops read back from the
delivered ops JSON, settings: K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5 (SPEC 6/8) and K-median x1.5, x2,
x2.5 (W5 definition: e1, e2, e_ro x f, e_ro capped at 0.5; T1, T2 / f).  ALL ASSUMPTIONS.
Saves out/laws_dmsim.npz keyed '<opaque id>|<setting>' (16x16 [u, v] arrays) -- no key in this file.
Referee-side comparisons (key needed, mapping read from referee_sealed/):
  * W4 laws of the identical ops (w4_eval/out/s2_noise.npz 'L-direct|T5|4,4|<d>|<setting>', 6 SPEC settings)
  * V-eval's own exact DM (vlib.dm_branches, NOT dmsim) for all 9 settings
  * diagnostics: oracle eta (uniform background), W2 projection (eta*, limit decision, margin/shot),
    rule-S g-margin min_j E_Q[g_d - g_j] (SPEC section 9, class (ii) membership), duration (dmsim ASAP).
Outputs: out/laws_dmsim.npz, out/s4_laws.json (key-free summary by ID), referee_sealed/s4_laws_referee.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_laws.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
sys.path.insert(0, os.path.join(L.R6, "verification", "v_eval"))
import dmsim  # noqa: E402
import decoder as D  # noqa: E402
import vlib as VL  # noqa: E402  (V-eval independent exact DM; import only)

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
W4LAWS = np.load(os.path.join(L.R6, "w4_eval", "out", "s2_noise.npz"))
W4SET = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
GMAT = None


def g_family():
    P = np.stack([D.ideal_joint(j, 4, 4) for j in range(1, 11)])     # (10, 16, 16)
    return P / P.sum(0, keepdims=True)


def g_margin(Q, d, G):
    m = np.array([(Q * G[j - 1]).sum() for j in range(1, 11)])
    return float(min(m[d - 1] - m[j - 1] for j in range(1, 11) if j != d)), int(np.argmax(m) + 1)


def fit_eta_uniform(Q, P):
    from scipy.optimize import minimize_scalar
    q = Q.ravel() / Q.sum()
    p = P.ravel()

    def f(eta):
        m = eta * p + (1 - eta) / p.size
        return float(np.sum(q * (np.log(np.maximum(q, 1e-300)) - np.log(m))))
    return float(minimize_scalar(f, bounds=(0.0, 1.0), method="bounded", options=dict(xatol=1e-10)).x)


def noise(s):
    p = L.SETTINGS[s]
    return dmsim.Noise(e1=p["e1"], e2=p["e2"], e_ro=p["e_ro"], T1=p["T1"], T2=p["T2"], t1q=p["t1q"], t2q=p["t2q"],
                       t_meas=p["t_meas"], t_ff=p["t_ff"])


def main():
    t0 = time.time()
    G = g_family()
    laws = {}
    ref = {}
    pub = {}
    worst_w4 = worst_vl = 0.0
    for cid, info in sorted(SEALED["circuits"].items()):
        d = info["key"]
        ops = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        ops_vl, _, _ = VL.load_qasm(os.path.join(HERE, info["qasm"]))
        for s in L.SETTING_ORDER:
            sim = dmsim.BranchDM(noise(s)).run_ops(ops)
            p256 = sim.probs256()
            Q = D.records_to_uv(p256, 4, 4, strict=True, tol=1e-9)
            dur = max(sim.time)
            laws[f"{cid}|{s}"] = Q
            r = dict(duration_us=dur * 1e6, total_prob=float(Q.sum()))
            if s in W4SET:
                W = W4LAWS[f"L-direct|T5|4,4|{d}|{s}"]
                r["maxdiff_vs_W4"] = float(np.abs(Q - W).max())
                worst_w4 = max(worst_w4, r["maxdiff_vs_W4"])
            pv, dv = VL.dm_branches(ops_vl, L.SETTINGS[s])
            Qv = VL.rec_to_uv(pv, 4, 4)
            r["maxdiff_vs_vlib_dm"] = float(np.abs(Q - Qv).max())
            r["duration_vlib_us"] = dv * 1e6
            worst_vl = max(worst_vl, r["maxdiff_vs_vlib_dm"])
            pr = D.projection(Q, 4, 4)
            r["eta_uniform_oracle"] = fit_eta_uniform(Q, D.ideal_joint(d, 4, 4))
            r["eta_star_true"] = float(pr["eta_star"][d])
            r["limit_decision"] = int(pr["limit_decision"])
            r["limit_correct"] = bool(int(pr["limit_decision"]) == d)
            r["margin_per_shot"] = float(pr["margin_per_shot"])
            gm, garg = g_margin(Q, d, G)
            r["ruleS_g_margin"] = gm
            r["ruleS_g_argmax_correct"] = bool(garg == d)
            ref[f"{cid}|{s}"] = dict(r, key=d, role=info["role"])
            pub[f"{cid}|{s}"] = dict(duration_us=r["duration_us"], total_prob=r["total_prob"])
        print(cid, f"{time.time() - t0:.0f}s", "W4", f"{max(ref[f'{cid}|{s}'].get('maxdiff_vs_W4', 0) for s in W4SET):.1e}",
              "vlib", f"{max(ref[f'{cid}|{s}']['maxdiff_vs_vlib_dm'] for s in L.SETTING_ORDER):.1e}",
              "eta*", f"{ref[f'{cid}|K-median']['eta_star_true']:.4f}", "gm", f"{ref[f'{cid}|K-median']['ruleS_g_margin']:.4f}",
              flush=True)
    np.savez(os.path.join(HERE, "out", "laws_dmsim.npz"), **laws)
    by_set = {}
    for s in L.SETTING_ORDER:
        rr = [v for k, v in ref.items() if k.endswith("|" + s) and v["role"] == "target"]
        by_set[s] = dict(duration_us=[min(x["duration_us"] for x in rr), max(x["duration_us"] for x in rr)],
                         eta_star_min=min(x["eta_star_true"] for x in rr),
                         eta_uniform_min=min(x["eta_uniform_oracle"] for x in rr),
                         margin_per_shot_min=min(x["margin_per_shot"] for x in rr),
                         all_limit_correct=all(x["limit_correct"] for x in rr),
                         ruleS_g_margin_min=min(x["ruleS_g_margin"] for x in rr),
                         ruleS_all_class_ii=all(x["ruleS_g_margin"] > 0 for x in rr))
    summ = dict(n_laws=len(laws), max_diff_vs_W4_identical_ops=worst_w4, max_diff_vs_vlib_dm=worst_vl,
                settings=L.SETTING_ORDER, targets_by_setting=by_set, elapsed_s=time.time() - t0,
                settings_definition={k: L.SETTINGS[k] for k in L.SETTING_ORDER})
    L.dumpj(dict(summary=summ, laws_meta=pub), os.path.join(HERE, "out", "s4_laws.json"))
    L.dumpj(dict(warning="REFEREE ONLY (contains the key of each ID)", summary=summ, laws=ref),
            os.path.join(HERE, "referee_sealed", "s4_laws_referee.json"))
    print(json.dumps(summ, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
