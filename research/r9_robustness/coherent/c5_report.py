"""c5_report.py -- r9 / coherent: Korean markdown tables from results.json -> out/tables.md (pasted into RESULTS.md).
Run: python -I -B c5_report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json")))
LAB = {
    "A_canary": "카나리아(A)", "A_KAT_wrong_key": "KAT 틀린 키(A)", "A_KF_alarm": "KF 경보(A)",
    "A_order_guard": "순서 감시(A)", "A_KAT_not_certified": "KAT 미인증(A)", "A_KF_G": "KF-G(A)",
    "A_other": "기타(A)", "B_canary": "카나리아(B)", "B_replica_KAT": "복제 KAT(B)", "B_KF_alarm": "KF 경보(B)",
    "B_order_guard": "순서 감시(B)", "B_KF_G": "KF-G(B)", "B_other_invalid": "기타 무효(B)",
    "valid_false_certification": "거짓 인증", "success": "성공", "valid_partial": "유효·일부",
    "valid_no_certification": "유효·인증 없음"}
PRE = {"P1_modal_KF0": "P1(KF0)", "P1_modal_CALZ": "P1(CALZ)", "P1_modal_CALT": "P1(CALT)",
       "P1_modal_CALZXT": "P1(CALZXT)", "S_leak": "P2 S_leak", "S_q0": "P3 S_q0", "S_q1": "P4 S_q1"}


def f3(x):
    return "—" if x is None else f"{x:.3f}"


def f4(x):
    return "—" if x is None else f"{x:.4f}"


def sci(x):
    return "—" if x is None else (f"{x:.1e}" if x else "0")


def stop(r):
    if r["p_success"] >= 0.995 and not r["dominant_stop"]:
        return "—"
    return "; ".join(f"{LAB[k]} {p:.2f}" for k, p in r["dominant_stop"][:2]) or "—"


def pre(r):
    if r["p_do_not_start"] < 0.005:
        return f"START {r['p_start']:.3f}"
    fl = {k: v for k, v in r["prejob_flags"].items() if v > 0.005}
    top = sorted(fl.items(), key=lambda kv: -kv[1])[:2]
    return f"**DNS {r['p_do_not_start']:.3f}** (" + ", ".join(f"{PRE[k]} {v:.2f}" for k, v in top) + ")"


def fc(r):
    return f"{r['false_cert_per_campaign']:.0f} (≤ {r['false_cert_per_campaign_upper95']:.1e})"


def eq(r):
    e = r["equiv"]
    out = []
    if "r_sx" in e:
        out.append(f"r_sx {e['r_sx']:.1e} ({e['r_sx_over_e1']:.1f}·e1)")
    if "r_cz" in e:
        out.append(f"r_cz {e['r_cz']:.1e} ({e['r_cz_over_e2']:.2f}·e2)")
    if "p_assign" in e:
        out.append(f"p_ro {e['p_assign']:.1e} ({e['p_assign_over_ero']:.2f}·e_ro)")
    return ", ".join(out) or "—"


HDR = ("| {p} | 등가 불충실도 | 사전 job | P(RUN_B) | P(B 유효∧RUN_B) | **P(성공)** [95 % CP] | P(START∧성공) | "
       "E[정답 인증] | 거짓 인증/캠페인 (95 % 상한) | 주된 차단(비율) | class-(ii) 여유 min | 틀린 키 성장>0 키 수 |\n"
       "|--:|:--|:--|--:|--:|--:|--:|--:|:--|:--|--:|--:|")


def row(r, val):
    d = r["diag"]
    return (f"| {val} | {eq(r)} | {pre(r)} | {f3(r['p_run_b'])} | {f3(r['p_valid_and_run'])} | "
            f"**{f4(r['p_success'])}** [{f3(r['cp95_success'][0])}, {f3(r['cp95_success'][1])}] | "
            f"{f4(r['p_success_incl_prejob'])} | {r['expected_correct_certs']:.2f} | {fc(r)} | {stop(r)} | "
            f"{d['class_ii_margin_min']:+.4f} | {d['n_keys_wrong_key_growth_positive']} |")


def main():
    L = []
    b = R["baseline"]
    L.append("### 표 B0. 비결맞음 기준선 (K-median ×f, 결맞는 오류 없음, 캠페인 2,000회씩)\n")
    L.append(HDR.format(p="f"))
    for r, f in zip(b["rows"], b["f"]):
        L.append(row(r, f"×{f:g}"))
    L.append(f"\n50 % 지점(선형 보간) f50 = {f3(b['f50'])}, 0.99 지점 f99 = {f3(b['f99'])}.\n")
    M = R.get("matched_incoherent", {})
    if M:
        L.append("### 표 B1. 비결맞음 단일 변수 대조 (K-median에서 한 변수만 올림, 캠페인 2,000회씩)\n")
        L.append(HDR.format(p="변수 = 값"))
        for par, m in M.items():
            for r in m["rows"]:
                L.append(row(r, r["base"].split(":")[1]))
        L.append("")
        for par, m in M.items():
            L.append(f"- {par}: 50 % 지점 {sci(m['x50'])} (K-median 값에서 증가분 {sci(m['increment_at_50'])}), "
                     f"0.99 지점 {sci(m['x99'])}.")
        L.append("")
    CV = R.get("coherent_vs_incoherent_at_50", {})
    if CV:
        L.append("### 표 B2. 50 % 지점에서 결맞는 오류의 평균 불충실도와 같은 변수의 비결맞음 증가분\n")
        L.append("| 계열 | 50 % 지점 | 결맞는 오류의 불충실도(또는 할당 오류) | 비결맞음 단일 변수 | 비결맞음 50 % 증가분 | 비(비결맞음/결맞음) |")
        L.append("|:--|--:|--:|:--|--:|--:|")
        fld = {"e1": "r_sx", "e2": "r_cz", "e_ro": "p_assign"}
        for k, c in CV.items():
            L.append(f"| {k} | {f4(c['x50'])} | {sci(c['coherent_equiv_at_50'])} | {c['matched_param']} | "
                     f"{sci(c['matched_incoherent_increment_at_50'])} | "
                     f"{'—' if c['ratio_incoherent_over_coherent'] is None else format(c['ratio_incoherent_over_coherent'], '.2f')} |")
        L.append("")
    names = {"OR": "1Q 과회전 OR (ε = sx 회전각 오차, x는 2ε; rad)", "CP": "CZ 조건부 위상 CP (φ, rad)",
             "RB": "판독 기저 기울기 RB (θ, y축; rad)", "ORe": "OR 변형 ORe (sx와 x 모두 ε)",
             "RBx": "RB 변형 RBx (x축 기울기)"}
    sym = {"OR": "ε", "ORe": "ε", "CP": "φ", "RB": "θ", "RBx": "θ"}
    n = 1
    for base, bname in (("K-median", "K-median 위"), ("none", "단독(비결맞음 잡음 없음)")):
        for kind in ("OR", "CP", "RB", "ORe", "RBx"):
            for sg in ("+", "-"):
                k = f"{base}|{kind}|{sg}"
                if k not in R["families"]:
                    continue
                F = R["families"][k]
                L.append(f"### 표 {n}. {names[kind]}, {bname}, 부호 {sg}\n")
                n += 1
                L.append(HDR.format(p=sym[kind]))
                for r in F["rows"]:
                    L.append(row(r, f"{r['value']:+.3f}"))
                s = F["summary"]
                L.append(f"\n|{sym[kind]}| 0.99 지점 {f4(s['x99'])}, 0.90 지점 {f4(s['x90'])}, 50 % 지점 {f4(s['x50'])}, "
                         f"성공 0이 시작되는 격자값 {s['first_grid_value_success_0']}, 사전 job DNS 50 % 지점 "
                         f"{f4(s['prejob_x50'])}, 보고된 거짓 인증 {s['false_cert_reported_total']} / "
                         f"{s['campaigns_total']} 캠페인, 반사실 Job B 원시 거짓 인증 {s['raw_false_counterfactual_total']}.\n")
    if R.get("combined"):
        L.append(f"### 표 {n}. 결합: K-median + OR + CP + RB (단독 50 % 지점의 s배)\n")
        L.append(HDR.format(p="s (ε, φ, θ)"))
        for r in R["combined"]:
            sp = r["spec"]
            nm = f"{sp['s']:+.1f} ({sp['eps']:+.3f}, {sp['phi']:+.3f}, {sp['theta']:+.3f})"
            L.append(row(r, nm))
        L.append("")
    with open(os.path.join(HERE, "out", "tables.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("wrote out/tables.md", len(L), "lines")


if __name__ == "__main__":
    main()
