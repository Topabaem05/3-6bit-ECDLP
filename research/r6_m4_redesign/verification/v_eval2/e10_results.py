"""e10_results.py -- assemble results.json (verdict table A-G) from out/*.json of this directory and V-proof's results.json."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def J(name):
    return json.load(open(os.path.join(HERE, "out", name)))


def rule_nt_check():
    """recompute the registered eta thresholds from the registered power law + sd interpolation."""
    c = json.load(open(L.ROOT + "/w7_campaign/campaign_v3.json"))["protocol"]["rule_NT"]
    import numpy as np
    A, p, fac, sm = c["powerlaw"]["A"], c["powerlaw"]["p"], c["factor"], c["sd_multiplier"]
    xs, ys = c["sd_interpolation"]["eta"], c["sd_interpolation"]["sd"]

    def need(eta):
        e = eta - sm * float(np.interp(eta, xs, ys))
        return fac * A * e ** p if e > 0 else math.inf
    out = {}
    for N, thr in c["eta_thresholds"].items():
        lo, hi = 1e-3, 1.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if need(mid) > int(N):
                lo = mid
            else:
                hi = mid
        out[N] = dict(registered=thr, recomputed=hi, diff=hi - thr)
    return out


def main():
    a, b, c_, e4, e5, d, e, f, g, gv = (J("e1_A.json")["summary"], J("e2_B.json")["summary"], J("e3_C.json")["summary"],
                                         J("e4_laws.json"), J("e5_rule_crosscheck.json"), J("e6_D.json"), J("e7_E.json"),
                                         J("e8_F.json"), J("e9_G.json")["summary"], J("e9_validate.json"))
    vp = json.load(open(L.ROOT + "/verification/v_proof/results.json"))
    nt = rule_nt_check()
    verdict = {}
    A_ok = (a["total_violations"] == 0 and a["g_q_comparisons"] == 0 and a["policy"] == ["L-direct"]
            and a["every_delivered_file_matched"] and a["instrumented_equals_plain"]
            and all(v == a["canary_inputs"] for v in a["canary_detection"].values())
            and a["opened_files"] == ["w6_ldirect/lib/lib_ldirect_T5_by_table.json"])
    verdict["A"] = dict(met=A_ok, decisive=f"G-Q 비교·혼합 연산 위반 {a['total_violations']}건(컴파일 10회), 카나리아 {sum(a['canary_detection'].values())}/{4 * a['canary_inputs']} 검출, 출력 = 납품 12/12, 연 파일 = 라이브러리 1개")
    B_ok = b["pass_path1"] == b["blocks"] == b["pass_path2"] == 96 and b["mutations_rejected_both"] == b["mutations"] and b["unique_assignment_all_files"] and b["template_problems"] == 0
    verdict["B"] = dict(met=B_ok, decisive=f"블록 {b['pass_path1']}/96(자체) · {b['pass_path2']}/96(qcec alt+con), 최대 편차 {b['max_dev']:.1e}, 돌연변이 {b['mutations_rejected_both']}/{b['mutations']} 기각")
    C_ok = c_["all_le_1e12"] and c_["structure_ok"] and c_["target_keys_cover_1_to_10"]
    verdict["C"] = dict(met=C_ok, decisive=f"최대 TVD {max(c_['max_tvd_own'], c_['max_tvd_w2'], c_['max_tvd_vlib']):.1e} ≤ 1e-12 (12/12, 세 경로)")
    fx = d["fixed"]["6144"]
    pk = d["protocol"]["K-median"]
    D_ok = fx["min_p"] >= 0.9 and pk["min_p"] >= 0.9 and max(int(k) for k in pk["NT_hist"]) <= e["cap"]
    verdict["D"] = dict(met=D_ok, decisive=f"K-median 최소 P(인증): N=6,144 고정 {fx['min_p']:.4f}(키당 10⁴회), 프로토콜 P(10개 모두) {pk['p_all10']:.4f}(10⁴회, Wilson 하한 {pk['p_all10_wilson'][0]:.4f}); N_T ≤ {max(int(k) for k in pk['NT_hist']):,}")
    E_ok = e["criterion_E_value_base_one"] <= 480 and e["all_paths_all_variants_le_480"]
    verdict["E"] = dict(met=E_ok, decisive=f"허용 최악 경로 {e['worst']['base_one']['seconds']:.1f} s(job당 sub-job 1개, 보정 {e['worst']['base_one']['calibration_shots']:,}샷 포함) ≤ 480 s; PUB마다 {e['worst']['base_per_pub']['seconds']:.1f}, 비관 {e['worst']['pess_one']['seconds']:.1f} / {e['worst']['pess_per_pub']['seconds']:.1f}")
    tot = f["totals"]
    F_ok = (all(v["false_cert"] == 0 for v in tot.values()) and all(v["trials"] >= 1e5 for v in tot.values())
            and "PROVED" in vp["verdict"] and all(v["min"] > 0 for v in f["class_ii_margins"].values()))
    verdict["F"] = dict(met=F_ok, decisive=f"분석적 키당 ≤ 9.0e-7(V-proof PROVED + 자체 검토), 실측 거짓 인증 0: 균일 0/{tot['uniform']['trials']:,}, 주변분포 곱 0/{tot['product']['trials']:,}, 다른 키 0/{tot['otherkey']['trials']:,}")
    gk = g["own|K-median"]
    G_ok = (max(gk["max_abs_dP"]["6144"], gk["max_abs_dP"]["8192"]) <= 0.05 and len(gk["keys"]) >= 3
            and max(g["w6b|K-median"]["max_abs_dP"]["6144"], g["w6b|K-median"]["max_abs_dP"]["8192"],
                    g["w6b_1e7|K-median"]["max_abs_dP"]["6144"], g["w6b_1e7|K-median"]["max_abs_dP"]["8192"]) <= 0.05)
    verdict["G"] = dict(met=G_ok, decisive=f"자체 Aer(파일 12개, 키 10개, 2·10⁶샷): |ΔP_cert| ≤ {max(gk['max_abs_dP']['6144'], gk['max_abs_dP']['8192']):.0e} @6,144/8,192, |Δη| ≤ {gk['max_abs_d_eta']:.4f}; W6b Aer |ΔP| = {max(g['w6b|K-median']['max_abs_dP']['8192'], g['w6b_1e7|K-median']['max_abs_dP']['8192']):.0f}")
    reached = all(v["met"] for v in verdict.values())
    line = "MILESTONE REACHED" if reached else "MILESTONE NOT REACHED: " + ", ".join(k for k, v in verdict.items() if not v["met"])
    res = dict(role="V-eval2 (independent final verifier, MILESTONE A-G, design L-direct / T5 / (4,4), rule S)",
               date="2026-12-07", verdict=verdict, milestone_line=line,
               A=a, B=b, C=c_, laws=dict(by_setting=e4["by_setting"], durations=e4["durations"]),
               rule_crosscheck=e5, D=d, E=e, F=f, F_analytic_vproof=vp["verdict"], G=g, G_validation=gv,
               rule_NT_threshold_check=nt,
               noise_caveat="All noisy results use the SPEC section 6/8 ASSUMED noise model (no crosstalk, leakage, coherent errors, drift, Stark phases, DD); nothing was submitted to IBM.")
    L.dump(res, os.path.join(HERE, "results.json"))
    for k, v in verdict.items():
        print(k, "MET" if v["met"] else "NOT MET", "|", v["decisive"])
    print(line)
    print("rule_NT max |diff|", max(abs(v["diff"]) for v in nt.values()))


if __name__ == "__main__":
    main()
