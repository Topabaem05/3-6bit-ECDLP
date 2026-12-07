"""s5_laws.py -- exact noisy laws (R1 dmsim.BranchDM, additive SPEC section 6 model) of all 13 delivered files and of
CALA / CALB under the 9 settings K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5, K-median-x1.5, -x2, -x2.5
(x_f: e1, e2, e_ro times f, T1, T2 divided by f).  ALL ASSUMPTIONS.

Outputs
  out/laws_dmsim.npz        keys '<ID>|<setting>' and 'CALA|<setting>', 'CALB|<setting>' -> 16x16 P[u, v]
                            (OPERATOR / REFEREE-SIDE DATA: the key of a file can be computed from its law; never give
                            out/ to the analyst)
  out/kf0_laws_dmsim.npz    diagnostic only: KF0 (pure identity blocks, no kick) -> 'KF0|<setting>' and
                            KF-sym (kick 1/32 in both registers) -> 'KFsym|<setting>'
  out/s5_laws.json          key-free aggregates (targets / KATs: min/max over files; per-key rows in KEY order)
  referee_sealed/s5_laws_by_id.json   per-ID diagnostics (with key)
Diagnostics: W2 projection (eta*, limit decision, margin/shot); frozen rule-S v2 class-(ii) margin
min_j E_Q[f_d - f_j] for design H-direct/T5/(4,4) (w6_rigorous/rule_s.py + prereg, imported read-only);
KF: mutual information per shot I(u;v), TVD to the product of its marginals, N * I at N = 8,192 (upper bound on
the expected log-likelihood-ratio gain of ANY numerator over the product law), the largest key "advantage"
max_j min_i E_KF[f_j - f_i] of the pair statistic; cross-checks against W4 / W5 / V-eval laws of the same ops.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_laws.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kf_build as K  # noqa: E402
import w8lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
sys.path.insert(0, os.path.join(L.R6, "w6_rigorous"))
import decoder as D  # noqa: E402
import rule_s as RS  # noqa: E402

W4 = np.load(os.path.join(L.R6, "w4_eval", "out", "s2_noise.npz"))
W5 = np.load(os.path.join(L.R6, "w5_campaign", "out", "s2_dists.npz"))
VE = np.load(os.path.join(L.R6, "verification", "v_eval", "out", "v2_exact.npz"))
N_KF = 8192


def main():
    t0 = time.time()
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    rule = RS.RuleS(design="H-direct/T5/(4,4)")
    laws, laws0 = {}, {}
    by_id = {}
    xcheck = dict(w4=0.0, w5=0.0, veval=0.0, n_w4=0, n_w5=0, n_veval=0)
    for cid in sorted(sealed["circuits"]):
        info = sealed["circuits"][cid]
        ops = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        rows = {}
        for s in L.SETTING_ORDER:
            P, dur = L.dm_law(ops, s)
            assert abs(P.sum() - 1) < 1e-9 and P.min() > -1e-12
            laws[f"{cid}|{s}"] = P
            r = dict(duration_us=dur * 1e6, total=float(P.sum()))
            if info["role"] == "kf":
                Ef = rule.f @ P.ravel()
                advs = [min(float(Ef[j] - Ef[i]) for i in range(10) if i != j) for j in range(10)]
                adv = max(advs)
                adv_key = int(np.argmax(advs)) + 1
                mi = L.mutual_information(P)
                r.update(mi_nats_per_shot=mi, tvd_to_product=L.product_tvd(P), n_times_mi_at_8192=N_KF * mi,
                         max_key_advantage_pair_stat=adv, max_key_advantage_key=adv_key, p00=float(P[0, 0]))
            else:
                d = info["key"]
                pr = D.projection(P, 4, 4)
                m, j = rule.margins(P.ravel(), d)
                r.update(eta_star=float(pr["eta_star"][d]), limit_decision=int(pr["limit_decision"]),
                         limit_correct=int(pr["limit_decision"]) == d, margin_per_shot_W2=float(pr["margin_per_shot"]),
                         rule_s_v2_margin=m, rule_s_v2_margin_argmin=j)
                k4 = f"H-direct|T5|4,4|{d}|{s}"
                if k4 in W4.files:
                    xcheck["w4"] = max(xcheck["w4"], L.tvd(P, W4[k4]))
                    xcheck["n_w4"] += 1
                k5 = f"primary_m44|{d}|{s}"
                if k5 in W5.files:
                    xcheck["w5"] = max(xcheck["w5"], L.tvd(P, W5[k5]))
                    xcheck["n_w5"] += 1
                kv = f"H-direct|T5|4,4|{d}|{s}"
                if kv in VE.files:
                    xcheck["veval"] = max(xcheck["veval"], L.tvd(P, VE[kv]))
                    xcheck["n_veval"] += 1
            rows[s] = r
        by_id[cid] = dict(role=info["role"], key=info.get("key"), settings=rows)
        print(info["role"], "laws done", flush=True)
    # KF0 diagnostic
    ops0, _ = K.build_kf(0.0, 0.0)
    opss, _ = K.build_kf(1.0 / 32, 1.0 / 32)
    kf0, kfsym = {}, {}
    for s in L.SETTING_ORDER:
        P, _ = L.dm_law(ops0, s)
        laws0[f"KF0|{s}"] = P
        kf0[s] = dict(mi_nats_per_shot=L.mutual_information(P), tvd_to_product=L.product_tvd(P),
                      n_times_mi_at_8192=N_KF * L.mutual_information(P), p00=float(P[0, 0]))
        P, _ = L.dm_law(opss, s)
        laws0[f"KFsym|{s}"] = P
        Ef = rule.f @ P.ravel()
        advs = [min(float(Ef[j] - Ef[i]) for i in range(10) if i != j) for j in range(10)]
        kfsym[s] = dict(mi_nats_per_shot=L.mutual_information(P), tvd_to_product=L.product_tvd(P),
                        max_key_advantage_pair_stat=max(advs), max_key_advantage_key=int(np.argmax(advs)) + 1)
    # CALA / CALB
    cal = {}
    for nm in ("CALA", "CALB"):
        ops, _ = L.load_qasm_ops(os.path.join(L.R6, "w7_campaign", "circuits", nm + ".qasm"))
        for s in L.SETTING_ORDER:
            P, dur = L.dm_law(ops, s)
            laws[f"{nm}|{s}"] = P
            pat = "01001101" if nm == "CALA" else "10110010"
            u = sum(int(pat[i]) << i for i in range(4))
            v = sum(int(pat[4 + i]) << i for i in range(4))
            cal.setdefault(nm, {})[s] = dict(expected_cell_uv=[u, v], p_expected_cell=float(P[u, v]),
                                             mode_is_expected=bool(np.unravel_index(P.argmax(), P.shape) == (u, v)),
                                             duration_us=dur * 1e6)
    np.savez_compressed(os.path.join(HERE, "out", "laws_dmsim.npz"), **laws)
    np.savez_compressed(os.path.join(HERE, "out", "kf0_laws_dmsim.npz"), **laws0)
    # aggregates (key-free)
    agg = {}
    for s in L.SETTING_ORDER:
        tr = [by_id[c]["settings"][s] for c in by_id if by_id[c]["role"] in ("target", "kat")]
        trt = {by_id[c]["key"]: by_id[c]["settings"][s] for c in by_id if by_id[c]["role"] == "target"}
        kf = [by_id[c]["settings"][s] for c in by_id if by_id[c]["role"] == "kf"][0]
        agg[s] = dict(
            eta_star_min=min(r["eta_star"] for r in tr), eta_star_max=max(r["eta_star"] for r in tr),
            limit_correct_all=all(r["limit_correct"] for r in tr),
            margin_per_shot_W2_min=min(r["margin_per_shot_W2"] for r in tr),
            rule_s_v2_margin_min=min(r["rule_s_v2_margin"] for r in tr),
            rule_s_v2_class_ii_all=all(r["rule_s_v2_margin"] >= 0 for r in tr),
            duration_us_min=min(r["duration_us"] for r in tr), duration_us_max=max(r["duration_us"] for r in tr),
            eta_star_by_key_in_key_order=[trt[d]["eta_star"] for d in sorted(trt)],
            rule_s_v2_margin_by_key_in_key_order=[trt[d]["rule_s_v2_margin"] for d in sorted(trt)],
            kf=kf, kf0=kf0[s], kfsym=kfsym[s],
            cal={nm: cal[nm][s] for nm in cal})
    out = dict(settings=L.SETTING_ORDER, setting_parameters=L.SETTINGS, n_laws=len(laws), n_kf0_laws=len(laws0),
               per_setting=agg, crosscheck_same_ops_max_tvd=xcheck,
               kf_mi_max_over_settings=max(agg[s]["kf"]["mi_nats_per_shot"] for s in agg),
               kf_tvd_to_product_max=max(agg[s]["kf"]["tvd_to_product"] for s in agg),
               kf0_mi_range=[min(kf0[s]["mi_nats_per_shot"] for s in kf0), max(kf0[s]["mi_nats_per_shot"] for s in kf0)],
               laws_file_sha256=L.sha256_file(os.path.join(HERE, "out", "laws_dmsim.npz")),
               note="out/laws_dmsim.npz is operator/referee-side: file keys can be recovered from the laws.",
               seconds=time.time() - t0)
    L.dumpj(out, os.path.join(HERE, "out", "s5_laws.json"))
    L.dumpj(dict(note="REFEREE ONLY (per-ID diagnostics with key)", rows=by_id),
            os.path.join(HERE, "referee_sealed", "s5_laws_by_id.json"))
    for s in L.SETTING_ORDER:
        a = agg[s]
        print(f"{s:14s} eta* [{a['eta_star_min']:.4f}, {a['eta_star_max']:.4f}] limit ok {a['limit_correct_all']} "
              f"S-margin min {a['rule_s_v2_margin_min']:.4f} | KF MI {a['kf']['mi_nats_per_shot']:.2e} "
              f"N*MI {a['kf']['n_times_mi_at_8192']:.3f} | KF0 MI {a['kf0']['mi_nats_per_shot']:.2e} "
              f"N*MI {a['kf0']['n_times_mi_at_8192']:.1f} | CALA mode ok {a['cal']['CALA']['mode_is_expected']}")
    print("crosscheck", xcheck, "sec", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
