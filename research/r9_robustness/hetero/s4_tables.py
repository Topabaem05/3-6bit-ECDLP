"""s4_tables.py -- markdown tables for RESULTS.md from out/s2_summary.json (numbers come from the evidence files only).
Run: python -I -B s4_tables.py  -> out/tables.md
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hlib as H  # noqa: E402
import scenarios as SC  # noqa: E402


def f(x, n=3):
    if x is None:
        return "—"
    if isinstance(x, float):
        if x != 0 and abs(x) < 10 ** (-n):
            return f"{x:.1e}"
        return f"{x:.{n}f}"
    return str(x)


def ub(x):
    return f"{x:.1e}"


def main():
    s2 = H.loadj(os.path.join(H.OUT, "s2_summary.json"))
    S = s2["scenarios"]
    L = []
    # table 1: campaign-level for all scenarios
    L.append("### 표 A. 시나리오별 캠페인 단위 결과 (v4.1 결정 경로)\n")
    L.append("| 시나리오 | 캠페인 수 | P(사전 job START) | P(RUN_B) | P(Job B 유효) | P(10개 모두 정답) [Wilson 95 %] | P(START·성공) | E[정답 인증 수] | 보고된 거짓 인증 캠페인 (95 % 상한/캠페인) | 원시 거짓 인증 / 표적 표 (95 % 상한/표) |")
    L.append("|:--|--:|--:|--:|--:|:--|--:|--:|:--|:--|")
    for name in SC.ORDER:
        if name not in S:
            continue
        r = S[name]
        w = r["p_success_wilson"]
        L.append(f"| {name} | {r['campaigns']:,} | {f(r['p_start_sampled'])} | {f(r['p_run_b'])} | {f(r['p_job_b_valid'])} | "
                 f"{f(r['p_success'], 4)} [{f(w[0], 4)}, {f(w[1], 4)}] | {f(r['p_start_and_success'], 4)} | "
                 f"{f(r['expected_correct_certifications'], 2)} | {r['false_cert_reported_campaigns']} ({ub(r['false_cert_reported_upper95_per_campaign'])}) | "
                 f"{r['false_cert_raw_target_tables']}/{r['target_tables_raw']:,} ({ub(r['false_cert_raw_upper95_per_table'])}) |")
    # table 2: which gate stops it
    L.append("\n### 표 B. 어디서 멈추는가 (캠페인 비율; Job B 무효는 RUN_B 캠페인 중 비율)\n")
    L.append("| 시나리오 | 사전 job DNS (P1 / P2 / P3 / P4) | A: KAT 관문 (인증 안 됨 / SWAP / PIPELINE) | A: KF-G | A: KF 경보 | A: 카나리아 | A: 순서 가드 | B 무효: 복제 KAT | B 무효: KF-G | B 무효: KF | B 무효: 카나리아 | B 무효: 순서 가드 |")
    L.append("|:--|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
    for name in SC.ORDER:
        if name not in S:
            continue
        r = S[name]
        d = r["prejob_dns_reasons_fraction"]
        a = r["stop_at_A_fraction"]
        b = r["job_b_invalid_fraction_of_run_b"]
        L.append(f"| {name} | {f(d.get('P1_MODAL_CELL_MISMATCH'), 4)} / {f(d.get('P2_LEAKAGE'), 4)} / {f(d.get('P3_NONQND_Q0'), 4)} / {f(d.get('P4_NONQND_Q1'), 4)} | "
                 f"{f(a['kat_not_certified'], 4)} / {f(a['kat_swap'], 4)} / {f(a['kat_pipeline'], 4)} | {f(a['kf_g'], 4)} | {f(a['kf_alarm'], 4)} | "
                 f"{f(a['canary'], 4)} | {f(a['order_guard'], 4)} | {f(b['replica'], 4)} | {f(b['kf_g'], 4)} | {f(b['kf_alarm'], 4)} | "
                 f"{f(b['canary'], 4)} | {f(b['order_guard'], 4)} |")
    # table 3: random device distributions
    L.append("\n### 표 C. 무작위 장치·날의 분포 (장치마다 P(성공) 추정; 좋은 날 = P(성공) ≥ 0.9)\n")
    L.append("| 시나리오 | 장치 수 | 평균 P(성공) | 분위 5 / 10 / 25 % | 히스토그램 [0,.01) [.01,.1) [.1,.5) [.5,.9) [.9,.99) [.99,1] | P(좋은 날) [Wilson 95 %] | 불확실 장치 | min η* 분위 5 / 50 / 95 % | min η* < ×1.5 / < 0.05 / < ×2 | 나쁜 요소 있는 장치 비율 | 나쁜 날 중 나쁜 요소 있음 |")
    L.append("|:--|--:|--:|:--|:--|:--|--:|:--|:--|--:|--:|")
    for name in SC.ORDER:
        if name not in S or S[name]["type"] != "random":
            continue
        r = S[name]
        q = r["p_success_device_quantiles"]
        e = r["eta_star_min_quantiles"]
        w = r["p_good_day_wilson"]
        L.append(f"| {name} | {r['devices']} | {f(r['p_success_device_mean'])} | {f(q['0.05'], 2)} / {f(q['0.1'], 2)} / {f(q['0.25'], 2)} | "
                 f"{' '.join(str(x) for x in r['p_success_device_hist']['counts'])} | {f(r['p_good_day'])} [{f(w[0])}, {f(w[1])}] | "
                 f"{r['good_day_uncertain_devices']} | {f(e['0.05'])} / {f(e['0.5'])} / {f(e['0.95'])} | "
                 f"{f(r['frac_devices_eta_below']['x1.5_min_0.0716'], 2)} / {f(r['frac_devices_eta_below']['0.05'], 2)} / {f(r['frac_devices_eta_below']['x2_min_0.0331'], 2)} | {f(r['frac_devices_with_bad_element'], 2)} | "
                 f"{f(r['frac_bad_days_with_bad_element'], 2)} |")
    # table 4: pre-job 2x2
    L.append("\n### 표 D. 보정 사전 job 판정과 성공의 2×2\n")
    L.append("캠페인 단위(캠페인마다 사전 job 판정 1회 표본, 성공은 그 캠페인을 실제로 돌렸을 때의 결과):\n")
    L.append("| 시나리오 | START·성공 | START·실패 | DNS·성공 | DNS·실패 | P(성공 \\| START) | P(성공 \\| DNS) | P(DNS \\| 실패) (민감도) | P(DNS \\| 성공) (헛경보) |")
    L.append("|:--|--:|--:|--:|--:|--:|--:|--:|--:|")
    for name in SC.ORDER:
        if name not in S:
            continue
        t = S[name]["prejob_2x2_campaigns"]
        L.append(f"| {name} | {t['start_success']} | {t['start_not_success']} | {t['dns_success']} | {t['dns_not_success']} | "
                 f"{f(t['p_success_given_start'])} | {f(t['p_success_given_dns'])} | {f(t['p_dns_given_not_success'])} | {f(t['p_dns_given_success'], 4)} |")
    L.append("\n장치 단위(정확한 P(START | 장치)로 낸 기대 개수):\n")
    L.append("| 시나리오 | 좋은 날·START | 좋은 날·DNS | 나쁜 날·START | 나쁜 날·DNS | P(DNS \\| 나쁜 날) | P(DNS \\| 좋은 날) | P(좋은 날 \\| START) | P(START) < 0.5인 장치 | AUC: P(START) / KF0 P(0) / −점수 / min η* |")
    L.append("|:--|--:|--:|--:|--:|--:|--:|--:|--:|:--|")
    for name in SC.ORDER:
        if name not in S or S[name]["type"] != "random":
            continue
        r = S[name]
        t = r["prejob_2x2_devices_expected"]
        a = r["auc_good_day"]
        L.append(f"| {name} | {f(t['good_start'], 1)} | {f(t['good_dns'], 1)} | {f(t['bad_start'], 1)} | {f(t['bad_dns'], 1)} | "
                 f"{f(t['p_dns_given_bad'])} | {f(t['p_dns_given_good'], 4)} | {f(t['p_good_given_start'])} | {t['devices_flagged_p_start_lt_0_5']} | "
                 f"{f(a['prejob_p_start'], 2)} / {f(a['kf0_p_expected'], 2)} / {f(a['neg_placement_score'], 2)} / {f(a['eta_star_min'], 2)} |")
    # fixed: exact pre-job and eta
    L.append("\n### 표 E. 고정 시나리오의 정확한 사전 job 값과 η*\n")
    L.append("| 시나리오 | 정확 P(START) | P2 누설 평균 개수 (문턱 92) | P3 q0 평균 개수 (문턱 193) | P4 q1 평균 개수 (문턱 192) | P1 실패 상한 | min η* | max η* | KF0 P(셀 0) | KF MI (nats/샷) |")
    L.append("|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
    for name in SC.ORDER:
        if name not in S or S[name]["type"] != "fixed":
            continue
        r = S[name]
        ru = r["prejob_exact_rules"]
        L.append(f"| {name} | {f(r['prejob_exact_p_start'], 4)} | {f(ru['S_leak']['mean_count'], 1)} | {f(ru['S_q0']['mean_count'], 1)} | "
                 f"{f(ru['S_q1']['mean_count'], 1)} | {r['prejob_p1_max_fail']:.1e} | {f(r['eta_star_min'], 4)} | {f(r['eta_star_max'], 4)} | "
                 f"{f(r['kf0_p_expected'])} | {r['kf_mi']:.1e} |")
    P = s2.get("pooled_random", {})
    if P:
        L.append(f"\n### 표 F. 모든 무작위 장치 합산 ({P['devices']}대): min η*에 따른 절벽\n")
        L.append("| min η* 구간 | 장치 | 평균 P(성공) | 좋은 날 비율 |")
        L.append("|:--|--:|--:|--:|")
        for c in P["cliff_eta_star_min"]:
            L.append(f"| [{c['eta_min_range'][0]}, {c['eta_min_range'][1]}) | {c['devices']} | {f(c['mean_p_success'])} | {f(c['frac_good'])} |")
        L.append("\n### 표 G. 나쁜 요소가 하나뿐인 장치: 종류·위치별 (A→B 드리프트 시나리오 제외)\n")
        L.append("| 나쁜 요소 | 장치 | 좋은 날 비율 | 평균 P(성공) |")
        L.append("|:--|--:|--:|--:|")
        for k, a in P["single_bad_element_attribution"].items():
            L.append(f"| {k} | {a['devices']} | {f(a['frac_good'], 2)} | {f(a['mean_p'], 3)} |")
        L.append(f"\n합산 AUC(좋은 날 예측): {P['auc_good_day']}; 사전 job: {P['prejob']}; KF0 탐색 규칙(모집단 값): {P['exploratory_kf0_rule_population']}")
    txt = "\n".join(L) + "\n"
    with open(os.path.join(H.OUT, "tables.md"), "w") as fh:
        fh.write(txt)
    print(txt)


if __name__ == "__main__":
    main()
