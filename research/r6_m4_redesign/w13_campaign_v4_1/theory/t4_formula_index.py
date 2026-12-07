"""t4_formula_index.py -- reviewer index of the formulas in THEOREM.md and THEOREM_FRAME.md (line numbers located by
anchor substrings in the byte copies in ./sources; each anchor must occur exactly once).

Usage: python -I -B t4_formula_index.py out/t4_formula_index.json FORMULA_INDEX.md
"critical" = the v4 / v4.1 per-key bound max(alpha2, 9 alpha1) depends on the formula.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402

DOCS = {
    "TH": ("w6_rigorous/THEOREM.md", "sources/w6_rigorous__THEOREM.md"),
    "FR": ("kf_gap/mitigation/THEOREM_FRAME.md", "sources/kf_gap__mitigation__THEOREM_FRAME.md"),
}

# (id, doc, section, anchor, formula, what to check, critical)
E = [
    ("TH-1", "TH", "§0", "번호는 x = 16u + v", "x = 16u + v, u = Σ ca[i]2^i, v = Σ cb[i]2^i", "기록 규약이 campaign의 registers 항목과 같은가", True),
    ("TH-2", "TH", "§0", "F_t = σ(x_1, …, x_t, 외부 난수)", "F_t = σ(x_1..x_t, 외부 난수), F_0 = 데이터 전 정보", "F_0를 '데이터와 독립'으로 정의한 문장은 정리 1 증명에 쓰이지 않음(V-proof2 §2-3)", True),
    ("TH-3", "TH", "§0", "f_j = g_j = P(x|j) / Σ_k P(x|k)", "SPEC 기본형 g_j", "동결 규칙은 이 형태가 아님(TH-14). 비교용", False),
    ("TH-4", "TH", "§0", "b_ji = max_x (f_i(x) − f_j(x)) > 0", "b_ji = max_x (f_i − f_j) > 0", "Y_ji ≥ −1이 이 정의에서 나오는가, 모든 순서쌍에서 b_ji > 0", True),
    ("TH-5", "TH", "§0", "Y_ji(x) = (f_j(x) − f_i(x)) / b_ji", "Y_ji = (f_j − f_i)/b_ji ≥ −1", "아래 경계 −1만 증명에 필요", True),
    ("TH-6", "TH", "§0", "θ_1..θ_K ∈ [0, 1)", "θ_k ∈ [0,1), w_k ≥ 0, Σ w_k = 1", "θ < 1이어야 1 + θY > 0", True),
    ("TH-7", "TH", "§0", "E^{ji}_n = Σ_k w_k Π_{t ≤ n} (1 + θ_k Y_ji(x_t))", "E^{ji}_n = Σ_k w_k Π_{t≤n}(1 + θ_k Y_ji(x_t)), E_0 = 1", "구현(pair_log_e)과 같은 식인가", True),
    ("TH-8", "TH", "§0", "S0 = {t : t mod den < num}", "S0 = {t : t mod den < num}, n1 = |D1|", "등록값 num/den = 2/8, 행 번호는 BitArray 행", True),
    ("TH-9", "TH", "§0", "E_I = Σ_c w'_c Π_{t∈D1} Q̂_c(x_t)", "E_I = Σ_c w'_c Π_{D1} Q̂_c / Π_{D1} p̂_a p̂_b", "분자는 D0와 F_0만의 함수, 분모는 D1 주변 MLE 곱", True),
    ("TH-10", "TH", "§0", "p̂_a(u) = #{t∈D1 : u_t = u}/n1", "p̂_a(u) = #{u_t = u}/n1, p̂_b 같음", "D1만으로 계산하는가", True),
    ("TH-11", "TH", "§0", "A_j = {모든 i ≠ j에 대해 E^{ji}_N ≥ 1/α1}", "A_j, 인증 ⇔ A_j ∧ (유일) ∧ E_I ≥ 1/α2; d̂ = argmax_j min_i log E^{ji}_N", "d̂ 동률 처리는 구현 정의(V-proof2 §2-1); d̂는 상한에 들어가지 않음", True),
    ("TH-12", "TH", "§0.0", "f_j = C[ log(0.5·m^vis_j + 0.5/256) ]", "동결 통계량 f_j = C[log(0.5 m^vis_j + 0.5/256)]", "C(이중 중심화)와 m^vis가 prereg v3와 같은가", True),
    ("TH-13", "TH", "§0.0", "θ 격자: 기하 격자 12점", "θ: 0.05..0.95 기하 12점, 같은 가중치", "prereg 값 대조", True),
    ("TH-14", "TH", "§0.0", "Q̂_c = 0.99·[η̂ m^vis_{d0} + (1−η̂)·배경] + 0.01/256", "Q̂_c = 0.99[η̂ m^vis_{d0} + (1−η̂)B_c] + 0.01/256, E_I = ½ Σ_c", "확률법칙·양수·D0만의 함수(THEOREM_v4 명제 1)", True),
    ("TH-15", "TH", "§0.0", "- α1 = α2 = 1e-7.", "α1 = α2 = 10⁻⁷", "등록 상수", True),
    ("TH-16", "TH", "§0.1", "A_V(u | φ) = Π_{s=0}^{m−1}", "A_V(u|φ) = Π_s ½(1 + V_s cos(2π 2^{m−1−s}(φ − u/M)))", "Σ_u A_V = 1 (0 ≤ V_s ≤ 1); 검정력에만 영향", False),
    ("TH-17", "TH", "§0.1", "F_M(x) = Π_j cos²(π 2^j x)", "V = 1이면 Fejér 핵 F_M, 곱셈 공식", "KF 법칙 δ(u=0)×F_16(1/32 − v/16)의 근거(t1: 차이 ≤ 1e-16)", False),
    ("TH-18", "TH", "§0.1", "m^vis_j(u, v) = (1/11) Σ_k A_{Va}(u | k/11) A_{Vb}(v | kj/11)", "m^vis_j = (1/11) Σ_k A_Va(u|k/11) A_Vb(v|kj/11)", "d-대칭(모든 j에 같은 V)", False),
    ("TH-19", "TH", "§1 정리 1", "P( 어떤 n ≥ 0에서 E^{ji}_n ≥ 1/α ) ≤ α", "E[Y_t|F_{t−1}] ≤ 0 ⇒ P(∃n: E_n ≥ 1/α) ≤ α", "Ville; 정지 시각·여러 번 보기 포함", True),
    ("TH-20", "TH", "§1 증명 1", "1 + θY ≥ 1 − θ > 0", "1 + θY ≥ 1 − θ > 0", "Y ≥ −1, θ < 1", True),
    ("TH-21", "TH", "§1 증명 2", "E[M_n(θ) | F_{n−1}] = M_{n−1}(θ) · (1 + θ E[Y_n | F_{n−1}]) ≤ M_{n−1}(θ)", "E[M_n|F_{n−1}] = M_{n−1}(1 + θE[Y_n|F_{n−1}]) ≤ M_{n−1}", "M_{n−1} 가측·양수, 적분 가능성(유한 셀)", True),
    ("TH-22", "TH", "§1 증명 3", "유한 볼록결합 E_n = Σ_k w_k M_n(θ_k)", "E_n = Σ_k w_k M_n(θ_k) 초마팅게일", "조건부 기댓값의 선형성", True),
    ("TH-23", "TH", "§1 증명 4", "1 = E_0 ≥ E[E_{τ_c ∧ m}] ≥ c · P(τ_c ≤ m)", "1 = E_0 ≥ E[E_{τ_c∧m}] ≥ c P(τ_c ≤ m)", "유계 정지 시각 정지 정리, m → ∞ 극한", True),
    ("TH-24", "TH", "§2 정리 2", "≤ Σ_{j≠d} P(E^{jd}_N ≥ 1/α1) ≤ 9 α1", "P(d 아닌 키 인증) ≤ Σ_{j≠d} P(E^{jd}_N ≥ 1/α1) ≤ 9α1", "합집합 9개", True),
    ("TH-25", "TH", "§2 증명", "{j 인증} ⊂ {E^{jd}_N ≥ 1/α1}", "{j 인증} ⊂ {E^{jd}_N ≥ 1/α1}, E[Y_jd|F] = E[f_j − f_d|F]/b_jd ≤ 0", "A_j가 (j, d) 쌍을 포함", True),
    ("TH-26", "TH", "§2.1", "E_Q[f_d − f_j] = Σ_x Δ_Q(x)(f_d − f_j)(x) + E_{B_Q}[f_d − f_j]", "E_Q[f_d − f_j] = Σ Δ_Q (f_d − f_j) + E_{B_Q}[f_d − f_j]", "Q = B_Q + Δ_Q 분해(산술)", False),
    ("TH-27", "TH", "§2.1", "정규화 여유 −0.0093", "g_j의 여유 −0.0093 (L-direct ×2)", "수치(설명용)", False),
    ("TH-28", "TH", "§2.1", "h(u, v) = f(u, v) − (1/16)Σ_v' f(u, v')", "h = f − 행 평균 − 열 평균 + 전체 평균", "동결 f가 이 형태인가", False),
    ("TH-29", "TH", "§2.1 보조정리", "E_{p_a⊗p_b}[h] = Σ_{u,v} (p_a(u) − 1/16)(p_b(v) − 1/16) h(u, v)", "E_{p_a⊗p_b}[h] = Σ (p_a − 1/16)(p_b − 1/16) h", "전개에서 1차 항이 사라지는가", False),
    ("TH-30", "TH", "§2.1", "샷당 기대 로그 성장률 ≤ −1.1e-4", "덮이지 않는 영역의 수치(MI 3.6e-6–1.3e-4, 성장률 ≤ −1.1e-4)", "수치(설명용)", False),
    ("TH-31", "TH", "§3 정리 3", "E[E_I] ≤ 1, P(E_I ≥ 1/α2) ≤ α2", "독립동일 곱 법칙 ⇒ E[E_I] ≤ 1, P(E_I ≥ 1/α2) ≤ α2", "N·분할이 표적 데이터와 독립", True),
    ("TH-32", "TH", "§3 증명 1", "−n1 KL(â ‖ q_a) ≤ 0", "Gibbs: Σ a_u log(q_a/(a_u/n1)) = −n1 KL(â‖q_a) ≤ 0 ⇒ 분모 ≥ Π p(x_t)", "곱 MLE가 모든 곱 법칙보다 우도가 큼", True),
    ("TH-33", "TH", "§3 증명 2", "E_I ≤ Ẽ := Σ_c w'_c Π_{t∈D1} Q̂_c(x_t) / p(x_t)", "E_I ≤ Ẽ = Σ_c w'_c Π_{D1} Q̂_c/p", "1단계에서 바로 나옴(t2: 점별 차이 ≤ 7e-15)", True),
    ("TH-34", "TH", "§3 증명 3", "Π_{t∈D1} Σ_{x : p(x)>0} Q̂_c(x) ≤ 1", "E[Π Q̂_c/p | D0, F_0] = (Σ_{p>0} Q̂_c)^{n1} ≤ 1", "D0와 D1의 조건부 독립(독립동일 + 사전 색인)", True),
    ("TH-35", "TH", "§3 증명 4", "탑 성질로 E[E_I] ≤ E[Ẽ] ≤ 1", "탑 성질 + Markov", "", True),
    ("TH-36", "TH", "§4 정리 4", "log(1e7) = 16.118 nats", "ln 10⁷ = 16.118", "산술", True),
    ("TH-37", "TH", "§4 정리 4", "max(α2, 9α1) = **9.0e-7 ≤ 1e-6**", "키당 ≤ max(α2, 9α1) = 9.0e-7", "클래스 (i)∪(ii)", True),
    ("TH-38", "TH", "§4 정리 4", "10 × 9.0e-7 = 9.0e-6", "캠페인 ≤ 9.0e-6; α = 1e-8이면 18.42 nats, 샷 약 1.12배(추정)", "합집합 10개", False),
    ("TH-39", "TH", "§5 정리 5", "누적곱 Π_{b' ≤ b} E_I^{(b')}", "배치 누적곱 Π_{b'≤b} E_I^{(b')}는 배치 초마팅게일", "v4/v4.1은 Job C 없음 — 쓰이지 않음", False),
    ("TH-40", "TH", "§5 정리 5", "각각 α/2를 쓴다(문턱 +ln 2)", "Bonferroni α/2(+ln 2)", "쓰이지 않음", False),
    ("TH-41", "TH", "§6 정리 6", "P(s(x) | d) = P(x | d⁻¹)", "교환 s(u,v) = (v,u): P(s(x)|d) = P(x|d⁻¹)", "이상 법칙의 대칭(수치 TVD 1.6e-15)", False),
    ("TH-42", "TH", "§6 정리 6", "P_{교환된 키-d 실험}(φ = a) = P_{정직한 키-d⁻¹ 실험}(φ = a)", "관측 법칙이 같으면 어떤 규칙 φ도 구별 불가", "상한이 아니라 한계 진술", False),
    ("TH-43", "TH", "§6 대책", "k ≠ k⁻¹ (mod 11)", "KAT 키 k ∉ {1, 10}", "KAT {2, 3} 충족", False),
    ("TH-44", "TH", "§8", "α = 0.1에서 최대 0.0127", "느슨한 α 수치 확인값", "수치", False),
    ("FR-1", "FR", "§0.1", "c_1 = 1, c_2, …, c_F ∈ Z_11^*", "c_1 = 1, c_f ∈ Z_11^* 서로 다름, c_2 ~ 균일{2..10}", "v4.1에서 F-C 미채택", False),
    ("FR-2", "FR", "§0.1", "Q_f = [c_f]Q", "Q_f = [c_f]Q, 키 c_f d mod 11", "", False),
    ("FR-3", "FR", "§0.1", "ℓ_f = c_f·ℓ_1 (mod 11)", "보고 ⇔ 모든 f에서 ℓ_f ≠ 0, ℓ_f = c_f ℓ_1", "", False),
    ("FR-4", "FR", "§0.3", "𝒢 = σ(F_0, c)", "𝒢 = σ(F_0, c)", "", False),
    ("FR-5", "FR", "§0.3", "F^f_t = σ(𝒢, X^{−f}, x^f_1, …, x^f_t)", "F^f_t = σ(𝒢, X^{−f}, x^f_1..x^f_t)", "m_f는 𝒢-가측이어야 함(check §3.4-1)", False),
    ("FR-6", "FR", "§1 보조정리 A", "E[f_j(x^f_t) − f_m(x^f_t) | F^f_{t−1}] ≤ 0", "(L_f; m): E[f_j − f_m | F^f_{t−1}] ≤ 0", "", False),
    ("FR-7", "FR", "§1 보조정리 A", "P(규칙 S가 프레임 f에서 ℓ을 인증 | 𝒢) ≤ α1", "ℓ ≠ m ⇒ P(ℓ 인증 | 𝒢) ≤ α1", "조건부 Ville(시작 σ-장 내용 무관)", False),
    ("FR-8", "FR", "§1 증명", "{ℓ 인증} ⊂ {E^{f,ℓm}_N ≥ 1/α1}", "{ℓ 인증} ⊂ {E^{f,ℓm}_N ≥ 1/α1}", "", False),
    ("FR-9", "FR", "§2 정리 F", "W = {어떤 ρ ∈ Z_11^* \\ {1}이 있어 모든 f에서 m_f = c_f·ρ·d}", "W = {∃ρ ≠ 1: ∀f m_f = c_f ρ d}", "W ∈ 𝒢는 m_f의 𝒢-가측성에 기댐", False),
    ("FR-10", "FR", "§2 정리 F", "P(FC_τ^F) ≤ 9α1 + P(W).", "P(FC^F) ≤ 9α1 + P(W)", "", False),
    ("FR-11", "FR", "§2 증명", "A_ρ = ∩_f {ℓ_f = c_f ρ d}", "FC^F = ∪_{ρ≠1} A_ρ, A_ρ = ∩_f {ℓ_f = c_f ρ d}", "", False),
    ("FR-12", "FR", "§2 증명", "≤ 9α1·P(W^c) + P(W) ≤ 9α1 + P(W)", "탑 성질", "", False),
    ("FR-13", "FR", "§3 F1", "P(FC_τ^F) ≤ b = max(α2, 9α1)", "프레임 1이 (C_τ)면 ≤ b", "", False),
    ("FR-14", "FR", "§3 F2", "c_2 λ = c_2 d(⇒ λ = d, 모순)", "라벨 상수형이면 W = ∅", "범위는 설정과 ε에 따라 다름(check T2)", False),
    ("FR-15", "FR", "§3 F3", "κ(d) = #{c ∈ {2..10} : μ(2, c d) = c·μ(1, d)}", "P(W|𝒢_0) = 1[μ(1,d) ≠ d] κ(d)/9", "(F3a)(F3b) 가정", False),
    ("FR-16", "FR", "§3 F3", "P(FC_τ^F) ≤ 9α1 + max_d κ(d)/9", "P(FC^F) ≤ 9α1 + max_d κ(d)/9", "κ = 9이면 공허", False),
    ("FR-17", "FR", "§3 F3", "Π_{i=0}^{F−2} (κ − i)/(9 − i)", "F 프레임: P(W|𝒢_0) ≤ Π_{i=0}^{F−2}(κ − i)/(9 − i)", "비복원 추출", False),
    ("FR-18", "FR", "§3 F3", "κ = #{c ≠ 1 : c² = 1} = 1", "역원 오류 κ = 1, 상수 배 κ = 9", "", False),
    ("FR-19", "FR", "§4 J1", "Z^{ji}_t = Σ_c (f_{cj} − f_{ci})(x^c_t) / B_ji", "Z^{ji}_t = Σ_c (f_{cj} − f_{ci})/B_ji, B_ji = Σ_c b_{cj,ci}", "Z ≥ −1", False),
    ("FR-20", "FR", "§4 J1", "Σ_c E[f_{cj}(x^c_t) − f_{cd}(x^c_t) | 앞 라운드들, 𝒢] ≤ 0", "(A-orb)", "", False),
    ("FR-21", "FR", "§4 J1", "Σ_c E_{K_t}[f_{cj}] = Σ_c E_{K_t}[f_{cd}]", "c ↦ cj, c ↦ cd 전단사", "K_t가 10개 프레임에 공통일 때만", False),
    ("FR-22", "FR", "§4 J2", "argmax_j [g_1(j) + g_2(c_2 j)]", "F = 2 결합 최대자, 39 % 틀림", "보호 아님", False),
    ("FR-23", "FR", "§5 정리 7F", "FC_τ^{v4F} = G_KF ∩ R ∩ V^c ∩ O ∩ (FRAME_ALARM 없음) ∩ FC_τ^F ⊂ G_KF ∩ FC_τ^F", "FC^{v4F} ⊂ G_KF ∩ FC^F", "단조성", False),
    ("FR-24", "FR", "§5 비용", "+98 s", "F = 2, N_F = 8,192: 비관 +98 s", "H-D6 비채택 근거", False),
]


def main(out_json, out_md):
    texts = {}
    for k, (orig, copy) in DOCS.items():
        p = os.path.join(T.HERE, copy)
        assert T.sha256_file(p) == T.sha256_file(os.path.join(T.ROOT, orig)), "copy differs from original"
        texts[k] = open(p, encoding="utf-8").read().split("\n")
    rows, problems = [], []
    for fid, doc, sec, anchor, formula, check, crit in E:
        hits = [i + 1 for i, line in enumerate(texts[doc]) if anchor in line]
        if len(hits) != 1:
            problems.append(dict(id=fid, anchor=anchor, hits=hits))
        rows.append(dict(id=fid, doc=DOCS[doc][0], section=sec, line=hits[0] if hits else None, formula=formula,
                         check=check, critical=crit))
    res = dict(n=len(rows), n_critical=sum(r["critical"] for r in rows), anchor_problems=problems,
               doc_sha256={DOCS[k][0]: T.sha256_file(os.path.join(T.ROOT, DOCS[k][0])) for k in DOCS},
               not_indexed="THEOREM_v4_1.md (not written; see RESULTS.md section 0)", rows=rows)
    T.dump(res, out_json)
    md = ["# 수식 색인 — 최종 검토자가 확인할 식 (THEOREM.md, THEOREM_FRAME.md)", "",
          "- 작성: `t4_formula_index.py`가 원본과 바이트가 같은 사본(`sources/`)에서 앵커 문자열로 줄 번호를 찾아 만들었다. 앵커마다 정확히 한 번 나와야 한다(문제 "
          f"{len(problems)}건).",
          "- '상한 경로'가 예인 식에 v4(와 v4.1의) 키당 상한 max(α2, 9α1) = 9.0 × 10⁻⁷이 기댄다. 아니오인 식은 설명, 수치, 쓰이지 않는 선택지, 또는 v4.1에서 채택하지 않은 F-C다.",
          "- THEOREM_v4_1.md는 이 파트에서 만들지 못했다(RESULTS.md §0). 그래서 이 색인에 없다.", ""]
    for k in DOCS:
        md += [f"## {DOCS[k][0]} (sha256 `{res['doc_sha256'][DOCS[k][0]][:8]}…`)", "",
               "| 번호 | 절 | 줄 | 식 | 검토할 점 | 상한 경로 |", "|:--|:--|--:|:--|:--|:--|"]
        for r in rows:
            if r["doc"] == DOCS[k][0]:
                esc = lambda z: str(z).replace("|", "\\|")
                md.append(f"| {r['id']} | {r['section']} | {r['line']} | {esc(r['formula'])} | {esc(r['check'])} | {'예' if r['critical'] else '아니오'} |")
        md.append("")
    md += ["## THEOREM_FRAME.md에 대한 기존 검토 지적 (kf_gap/check §3.4)", "",
           "1. m_f는 𝒢-가측이어야 한다(FR-5, FR-9). 다른 프레임 데이터에 따라 argmax가 바뀌면 정리 F 2단계가 성립하지 않는다.",
           "2. §6 항목 1(프레임 안 드리프트)은 '적응적 드리프트'로 좁힐 수 있다(비적응 독립 샷은 고정 N에서 Markov로 덮임).",
           "3. 정리 7F 둘째 줄의 범위는 '라벨 상수형(설정과 ε 범위에 따라 다름)'이다.",
           "4. v4.1은 F-C를 채택하지 않았다. 이 식들은 v4.1의 보장에 들어가지 않는다. 연결 지점을 켜는 개정이 있으면 그때 검토 대상이다.", ""]
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("rows", len(rows), "critical", res["n_critical"], "problems", problems)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.OUT, "t4_formula_index.json"),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(T.HERE, "FORMULA_INDEX.md"))
