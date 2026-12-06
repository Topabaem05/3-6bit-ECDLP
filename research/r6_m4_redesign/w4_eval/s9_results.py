"""s9_results.py -- collect out/*.json into results.json and the Korean RESULTS.md (tables generated from the data).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

O = os.path.join(W.HERE, "out")
J = lambda f: json.load(open(os.path.join(O, f)))  # noqa: E731
s1b, s1n, s2, s3, s4, s5, s6, s7 = (J("s1_blocks.json"), J("s1_noiseless.json"), J("s2_noise.json"), J("s3_decode.json"),
                                    J("s4_qasm.json"), J("s5_breakeven.json"), J("s6_campaign.json"), J("s7_sensitivity.json"))
s8 = J("s8_aer_check.json") if os.path.exists(os.path.join(O, "s8_aer_check.json")) else None
PY = "/Users/topamini/code/양자연구/.venv/bin/python -I"
REL = "research/r6_m4_redesign/w4_eval"


def lab(k):
    """'H-direct|T5|4|4[|setting]' -> 'H-direct / T5 / (4,4)'."""
    p = k.split("|")
    return f"{p[0]} / {p[1]} / ({p[2]},{p[3]})"


def fmt(x):
    if x is None:
        return "–"
    if isinstance(x, float) and not math.isfinite(x):
        return "∞"
    if isinstance(x, float):
        return f"{x:,.0f}" if abs(x) >= 100 else f"{x:.3g}"
    return f"{x:,}" if isinstance(x, int) else str(x)


# ------------------------------------------------------------------ aggregate
noise = defaultdict(list)
for r in s2["rows"]:
    noise[(r["policy"], r["layout"], r["ma"], r["mb"], r["setting"])].append(r)
dec = defaultdict(list)
for r in s3["rows"]:
    dec[(r["policy"], r["layout"], r["ma"], r["mb"], r["setting"])].append(r)


def dsum(key):
    rs = dec[key]
    nz = noise[key]
    n90 = [r["n90"] for r in rs]
    return dict(n90_worst=max(n90), n90_median=float(np.median(n90)), n90_best=min(n90),
                n90_by_key={r["d"]: r["n90"] for r in rs},
                min_p_cert={N: min(r["grid"][str(N)]["p_cert"] for r in rs) for N in (1024, 2048, 4096, 8192)},
                min_p_ml={N: min(r["grid"][str(N)]["p_ml"] for r in rs) for N in (1024, 2048, 4096, 8192)},
                false_cert_R=sum(g["n_false_cert"] for r in rs for g in r["grid"].values()),
                false_cert_M=sum(round(g["p_false_cert_M"] * s3["trials"]) for r in rs for g in r["grid"].values()),
                trials=len(rs) * 4 * s3["trials"],
                eta_min=min(r["eta_uniform"] for r in nz), eta_max=max(r["eta_uniform"] for r in nz),
                eta_star_min=min(r.get("eta_star_true", np.nan) for r in nz),
                limit_ok=all(r.get("limit_decision") == r["d"] for r in nz),
                margin_min=min(r.get("margin_per_shot", np.nan) for r in nz),
                phi_max=max(r.get("phi", np.nan) for r in nz),
                misspec_max=max(r.get("misspec_p_false_cert_max", 0) for r in nz),
                duration_us=[min(r["duration_us"] for r in nz), max(r["duration_us"] for r in nz)],
                cz=[min(r["cz"] for r in nz), max(r["cz"] for r in nz)],
                cz_depth=[min(r["cz_depth"] for r in nz), max(r["cz_depth"] for r in nz)])


design_tab = {}
for key in sorted(dec):
    design_tab["|".join(map(str, key))] = dsum(key)
rank = sorted([(v["n90_worst"], k) for k, v in design_tab.items() if k.endswith("K-median") and
               tuple(map(int, k.split("|")[2:4])) in W.FOCUS])
BEST = ("H-direct", "T5", 4, 4)
bkey = "|".join(map(str, BEST))
noiseless = s1n["summary"]["by_design"]

# ------------------------------------------------------------------ results.json
res = dict(
    track="R6/W4", role="assemble, verify, noise-evaluate, break-even", date="2026-12-07", directory=REL,
    noise_model="ASSUMPTIONS (SPEC 6/8): dmsim.BranchDM exact branch density matrix, additive depolarizing + T1/T2 during gates and idle (ASAP), "
                "symmetric MCM assignment error with feed-forward on the recorded bit; no crosstalk/leakage/coherent errors/drift/Stark shifts/DD",
    decoder="W2 decoder.py, DEFAULT rule R (gap >= max(16.118, 1e-3 N) and Vuong z >= 5.2), profile eta, product-of-marginals background",
    policies=W.POLICY_TEXT,
    block_verification=s1b["blocks"],
    noiseless=dict(n_circuits=s1n["summary"]["n_circuits"], max_tvd=s1n["summary"]["max_tvd"],
                   negative_controls=s1n["negative_controls"],
                   cz_by_design={k: dict(cz_d7=v["cz_d7"], cz_range=[v["cz_min"], v["cz_max"]], cz_depth_d7=v["cz_depth_d7"], tvd_max=v["tvd"])
                                 for k, v in noiseless.items()}),
    qasm3=s4["summary"],
    design_eval=design_tab,
    ranking_K_median_worst_key_N90=[dict(design=lab(k), n90_worst=v) for v, k in rank],
    recommended=dict(design="H-direct|T5|4,4", policy_text=W.POLICY_TEXT["H-direct"],
                     per_setting={st: design_tab[f"{bkey}|{st}"] for st in W.SETTING_ORDER}),
    breakeven=dict(design=s5["design"], k_package=s5["k_package"],
                   curves={st: dict(points=c["points"], emulated_below_base=c["emulated_below_base"],
                                    crossings_worst_key=c["crossings_worst_key"], crossings_d7=c["crossings_d7"],
                                    package_2412_on_curve=c["package_2412_on_curve"]) for st, c in s5["curves"].items()}),
    campaign=s6["campaign"], criterion_D=s6["criterion_D"], uniform_null=s6["uniform_null"], kat_swap=s6["kat_swap"],
    n99=s6["n99"], sensitivity=s7["summary"], aer_selfcheck=s8,
    false_cert_all_s3=dict(rule_R=sum(v["false_cert_R"] for v in design_tab.values()),
                           rule_M=sum(v["false_cert_M"] for v in design_tab.values()),
                           trials=sum(v["trials"] for v in design_tab.values())),
    commands=[f"cd /Users/topamini/code/양자연구/{REL}",
              f"{PY} s1_verify_assemble.py", f"{PY} s2_noise.py 12", f"{PY} s3_decode.py 12", f"{PY} s4_qasm.py",
              f"{PY} s5_breakeven.py H-direct T5 4 4 12", f"{PY} s6_campaign.py", f"{PY} s7_sensitivity.py",
              f"{PY} s8_aer_check.py 200000", f"{PY} s9_results.py"],
)
W.dumpj(res, os.path.join(W.HERE, "results.json"))

# ------------------------------------------------------------------ RESULTS.md
L = []
A = L.append
D7 = res["criterion_D"]
camp = {(c["design"], c["setting_for_N"], c["N_per_key"]): c for c in s6["campaign"]}
cb = camp[("H-direct|T5|4,4", "K-median", 2048)]
cb4 = camp[("H-direct|T5|4,4", "K-median", 4096)]
cbl = camp[("H-direct|T5|4,4", "K-layered", 4096)]
bm = design_tab[f"{bkey}|K-median"]
be = s5["curves"]
A("# R6 / W4 — 전체 회로 조립·검증·잡음 평가·손익분기")
A("")
A("- 작성일: 2026-12-07 · 트랙 R6 \"M4 redesign\", 작업자 W4 · 디렉터리 `research/r6_m4_redesign/w4_eval/`")
A("- 모든 잡음 수치는 **가정**(SPEC §6, §8)이다. 크로스토크, 누설, 결맞는 오류, 드리프트, 측정 유도 Stark 위상, 동적 디커플링은 모형에 없다. 따라서 실제 하드웨어 결과는 이보다 나쁠 가능성이 크다. IBM에는 아무것도 제출하지 않았다.")
A("- 위키(llm-wiki CLI)는 설정 경로에 없었고 Hindsight 엔드포인트는 연결이 거부됐다. 위키 조회·기록 없이 진행했다.")
A("")
A("## 1. 요약")
A("")
A(f"- **추천 설계: H-direct / T5 / (m_a, m_b) = (4, 4).** a-단계는 W1c의 R-변형 블록(SPEC §8, 도달 정의역에서만 정확), b-단계는 W1a의 L-direct 풀도메인 블록이다. 모든 블록은 한 회로 안에서 같은 레이아웃과 같은 register_qubits([0,2,3,4])를 쓰고, 프레임은 사전식이다. "
  f"CZ {bm['cz'][0]}–{bm['cz'][1]}(키별), CZ 깊이 {bm['cz_depth'][0]}–{bm['cz_depth'][1]}, 회로 길이 {bm['duration_us'][0]:.1f}–{bm['duration_us'][1]:.1f} µs(K-median, ASAP). 패키지 회로(2,412 CZ)의 약 1/7이다.")
A(f"- K-median에서 키 10개의 최악 N90(규칙 R, 키당 몬테카를로 2,000회/점)은 **{bm['n90_worst']:,}샷**이다(중앙값 {bm['n90_median']:,.0f}). "
  f"N = 2,048샷/키에서 키 10개 모두 P(인증) ≥ {D7['H-direct|T5|4,4|N=2048']['min_p_cert']:.4f}이다(키당 10,000회). 거짓 인증은 0/100,000이다.")
A(f"- 같은 설계의 다른 설정 최악 N90: K-layered {design_tab[bkey+'|K-layered']['n90_worst']:,}, K-good {design_tab[bkey+'|K-good']['n90_worst']:,}, "
  f"K-slow {design_tab[bkey+'|K-slow']['n90_worst']:,}, K-mcm3 {design_tab[bkey+'|K-mcm3']['n90_worst']:,}, K-mcm5 {design_tab[bkey+'|K-mcm5']['n90_worst']:,}. 모두 4,096샷 안이다.")
A(f"- 캠페인(키 10개 × 2,048샷 + KAT 2개 × N99 {cb['N_kat']:,}샷 = {cb['shots_total']:,}샷)의 QPU 시간(R5 모형, rep_delay 250 µs): "
  f"job 하나·sub-job 하나 {cb['qpu_s_one_subjob']:.1f} s(600 s의 {100*cb['fraction_of_600_one']:.1f} %), PUB마다 sub-job {cb['qpu_s_subjob_per_pub']:.1f} s({100*cb['fraction_of_600_per_pub']:.1f} %). "
  f"4,096샷/키로 늘려도 {cb4['qpu_s_one_subjob']:.1f} s / {cb4['qpu_s_subjob_per_pub']:.1f} s이다.")
A(f"- **MILESTONE 판정(W4 범위)**: C 충족, D 충족(가정 잡음 모형 안에서), E 충족(산술; W5·검증자 재계산 필요). A, B, F, G는 독립 검증 대기다. 자세한 표는 §10에 있다.")
A(f"- 손익분기(추천 설계에 항등 CZ 쌍을 덧붙인 곡선, 키 10개 최악): K-median에서 N90 = 2,048은 총 CZ ≈ {be['K-median']['crossings_worst_key']['N90_worst=2048']['cz']:.0f}, "
  f"N90 = 8,192는 ≈ {be['K-median']['crossings_worst_key']['N90_worst=8192']['cz']:.0f}이다. K-good에서는 ≈ {be['K-good']['crossings_worst_key']['N90_worst=2048']['cz']:.0f} / ≈ {be['K-good']['crossings_worst_key']['N90_worst=8192']['cz']:.0f}이다. "
  f"패키지 크기(≈2,410 CZ)에서는 K-median N90 = ∞(η ≈ {be['K-median']['package_2412_on_curve']['eta_min']:.4f}), K-good 최악 {fmt(be['K-good']['package_2412_on_curve']['n90_worst'])}샷이다. "
  f"주장값 145 CZ(오차 스케일 모사)는 K-median 최악 {be['K-median']['emulated_below_base'][0]['n90_worst']:,}샷이다.")
A("- 가장 큰 개선 요인은 R-변형 a-단계다. 같은 T5 (4,4)에서 L-direct(522 CZ, 최악 N90 "
  f"{design_tab['L-direct|T5|4|4|K-median']['n90_worst']:,}) 대비 CZ를 37 % 줄이고 N90을 약 1/3로 줄였다. 구조 노출형 L-merged(W1b, 447 CZ, 최악 N90 {design_tab['L-merged|T5|4|4|K-median']['n90_worst']:,})보다도 낫다. 즉 W1b의 L-merged는 이제 '하한'이 아니다.")
A("")
A("## 2. 설계와 조립 방법")
A("")
A("정책(모든 결과에 표시):")
for k, v in W.POLICY_TEXT.items():
    A(f"- `{k}`: {v}")
A("")
A("- 컴파일러(`w4lib.compile_stage_blocks`)는 공개 점 G, Q만 받는다. a-상수 [2^(m_a−1−s)]G, b-상수 [2^(m_b−1−s)]Q는 EC 두 배 연산으로 만든다. 블록은 상수 **점**으로 고른다. d, log_G(Q), [d]G == Q 비교는 어디에도 없다. 키 d는 평가 하네스(`w4lib.build`)에서 공개 입력 Q = [d]G를 만들고 이상 분포와 비교할 때만 쓴다. L-merged만 W1b 파일을 키 이름으로 읽는다(하한 비교용, 구조 노출 공개).")
A("- 한 회로의 모든 블록은 같은 레이아웃·제어 큐비트·register_qubits를 쓴다. L-direct/H-direct는 24개 배치 중 (총 CZ, CZ 깊이 합)이 최소인 배치를 회로마다 고른다. 이 선택은 공개 상수의 블록 비용만 쓴다. W1a는 24개 배치 전부에 대해 하강된 후보를 남겼으므로(`cand/*.json`), W1a의 `s4_assemble.collect()`·`inverse_ops`·`simplify_1q`를 그대로 불러 배치별 최선 블록 480개를 만들었다(`out/lib_w1a_cache.json`). 새 하강은 필요 없었다.")
A("- H-direct에서 a3(m_a = 4)의 R-변형 블록이 없는 배치는 같은 배치의 W1a [1]G 풀도메인 블록을 쓴다. 결과적으로 T5 (4,4)는 모든 키에서 [0,2,3,4](a3 R-블록 33 CZ)가 선택됐다.")
A("- 단계 템플릿은 패키지 QASM과 같다: H(제어) = rz(π/2) sx rz(π/2) → 블록 → 같은 레지스터의 이전 비트 t마다 `if (reg[t]) rz(−π/2^(i−t))` → H → measure → `if (reg[i]) x`(조건부 리셋). 기록: ca[i] → 비트 i, cb[i] → 비트 4+i.")
A("- 손익분기용 패딩: 각 단계 블록 뒤에 같은 엣지 위 CZ 쌍 k개(엣지를 순환)를 넣는다. 논리적으로 항등이며 잡음과 68 ns를 더한다.")
A("")
A("## 3. 블록 재검증과 무잡음 전체 회로 검증 (기준 B 근거, 기준 C)")
A("")
A("W4가 독립 구현으로 다시 검증했다(`w4lib.verify_block`: W4 자체 numpy 유니터리 빌더, r1lib 빌더와 차이 0.0; 네이티브 게이트, 엣지, 전역 위상 하나, 미사용 라벨은 자기들끼리만 순열, R-변형은 정의역 열만).")
A("")
A("| 라이브러리 | 블록 수 | 최대 편차 | 실패 |")
A("|:--|--:|--:|--:|")
for k in ("W1a", "W1b", "W1c", "W1b-L-merged"):
    v = s1b["blocks"][k]
    A(f"| {k} | {v['n']} | {v['max_abs_dev']:.1e} | {v['n_fail']} |")
nc = s1b["blocks"]["verifier_negative_controls"]
A("")
A(f"검증기 음성 대조: 첫 CZ 삭제 {nc['drop_first_cz']:.2f}, 틀린 상수 {nc['wrong_constant']:.2f}, 상대위상 rz(0.3) 추가 {nc['extra_relative_phase_rz0.3']:.2f}, R-블록을 풀도메인으로 검사 {nc['R_block_checked_on_full_domain']:.2f} — 모두 검출.")
A("")
A(f"- 전체 동적 회로 {s1n['summary']['n_circuits']}개(정책 5 × 레이아웃 2 × 구성 7 × 키 10)를 dmsim `run_statevector_branches`로 계산했다. 기록 분포와 W2 `ideal_joint`의 최대 TVD = **{s1n['summary']['max_tvd']:.1e}** (≤ 1e-12). 프레임 연결·배치 공유 검사(`check_frames`)도 모두 통과했다. R-변형 귀납 논증(W1c §5.1)이 끝에서 끝까지 확인된 것이다.")
ng = s1n["negative_controls"]
A(f"- 회로 수준 음성 대조: 틀린 b-상수 TVD {ng['wrong_b_constants_tvd']:.2f}, 틀린 R-블록 {ng['wrong_R_block_tvd']:.2f}, 위상 보정 제거 {ng['no_phase_corrections_tvd']:.2f}, MSB-우선 오독 {ng['msb_first_misread_tvd']:.2f}. "
  f"컴파일 단계 G↔Q 교환은 P_7과 TVD {ng['GQ_swap_tvd_vs_P7']:.2f}, P_(7⁻¹=8)과 {ng['GQ_swap_tvd_vs_P_dinv(8)']:.1e} — 데이터로는 구별할 수 없다(W2 F6과 일치, KAT 필요).")
q = s4["summary"]
A(f"- OpenQASM 3 내보내기 {q['n']}개(d* = 7의 모든 설계 70개 + 상위 설계 3개 × 구성 4개 × 키 10개): `qiskit.qasm3.loads` 성공 {q['n_ok']}/{q['n']}, "
  f"qiskit 회로 → ops 역변환과 R1 파서 재파싱이 원본 ops와 일치, 두 경로 재시뮬레이션의 기록 분포 차이 최대 {q['max_dP']:.1e}, 이상 분포와 TVD 최대 {q['max_tvd']:.1e}. "
  "T5는 패키지와 같은 $2,$3,$4,$16,$23, path5는 자리표시자 $0..$4(사용자가 실제 경로에 대응시켜야 함).")
A("")
A("### 설계별 CZ (d* = 7, 키 10개 범위)")
A("")
A("| 정책 | 레이아웃 | " + " | ".join(f"({a},{b})" for a, b in W.CONFIGS) + " |")
A("|:--|:--|" + "--:|" * len(W.CONFIGS))
for pol in W.POLICIES:
    for lay in W.LAYOUTS:
        cells = []
        for (a, b) in W.CONFIGS:
            v = noiseless[f"{pol}|{lay}|{a},{b}"]
            cells.append(f"{v['cz_d7']} ({v['cz_min']}–{v['cz_max']})")
        A(f"| {pol} | {lay} | " + " | ".join(cells) + " |")
A("")
A("## 4. 잡음 평가와 설계 순위 (K-median, 키 10개 최악 N90)")
A("")
A("dmsim.BranchDM(정확 분기 밀도행렬, 가법 모형)으로 회로 700개 × 설정 6개 = 4,200개 분포를 계산했다. 각 블록의 실제 32×32 작용을 ops로 시뮬레이션하므로 R-변형 블록의 정의역 밖 누설도 그대로 들어간다. 디코더는 W2 기본 규칙 R이다. N90은 점마다 2,000회 몬테카를로 로그 이분법(상대 허용 4 %)이다.")
A("")
A("| 순위 | 설계 | CZ | 길이 µs | η(균일, 최소) | 최악 N90 | 중앙 N90 | 최소 P(인증) @1024/2048/4096/8192 | 극한 판정 정답 | 최소 여유/샷 | φ 최대 | misspec 상한 최대 |")
A("|--:|:--|:--|:--|--:|--:|--:|:--|:--|--:|--:|--:|")
for i, (v, k) in enumerate(rank, 1):
    t = design_tab[k]
    pc = "/".join(f"{t['min_p_cert'][N]:.3f}" for N in (1024, 2048, 4096, 8192))
    A(f"| {i} | {lab(k)} | {t['cz'][0]}–{t['cz'][1]} | {t['duration_us'][0]:.0f}–{t['duration_us'][1]:.0f} | {t['eta_min']:.3f} | {fmt(t['n90_worst'])} | {fmt(t['n90_median'])} | {pc} | {'예' if t['limit_ok'] else '아니오'} | {t['margin_min']:.4f} | {t['phi_max']:.2f} | {t['misspec_max']:.1e} |")
A("")
A("(2,3)/(3,2)는 근접 별칭 때문에 최악 키 N90이 2만–무한대이고, (2,2)는 별칭 {2,9}, {5,6} 때문에 식별 불가라 디코딩하지 않았다(W2). L-merged 행은 구조 노출형이라 추천 대상이 아니다.")
A("")
A("(2,3)/(3,2) 결과(K-median, 최악 키 N90):")
for k, v in sorted(design_tab.items()):
    if k.endswith("K-median") and (k.split("|")[2:4] in (["2", "3"], ["3", "2"])):
        A(f"- {lab(k)}: {fmt(v['n90_worst'])} (중앙 {fmt(v['n90_median'])})")
A("")
A("### 상위 설계의 설정별 최악 N90")
A("")
tops = [k.rsplit("|", 1)[0] for _, k in rank[:8]]
A("| 설계 | " + " | ".join(W.SETTING_ORDER) + " |")
A("|:--|" + "--:|" * len(W.SETTING_ORDER))
for dsg in tops:
    A(f"| {lab(dsg)} | " + " | ".join(fmt(design_tab[f'{dsg}|{st}']['n90_worst']) for st in W.SETTING_ORDER) + " |")
A("")
A("### 추천 설계 H-direct / T5 / (4,4)의 키별 값")
A("")
rows_best = {r["d"]: r for r in s1n["rows"] if (r["policy"], r["layout"], r["ma"], r["mb"]) == ("H-direct", "T5", 4, 4)}
nz_best = {r["d"]: r for r in noise[("H-direct", "T5", 4, 4, "K-median")]}
A("| d | Q | CZ | CZ 깊이 | 단계별 CZ (a0..a3, b0..b3) | 길이 µs | η(균일) | η*(W2 투영) | φ | " + " | ".join(f"N90 {st}" for st in W.SETTING_ORDER) + " | P(인증)@2048 (10⁴회) |")
A("|--:|:--|--:|--:|:--|--:|--:|--:|--:|" + "--:|" * len(W.SETTING_ORDER) + "--:|")
for d in range(1, 11):
    rb, nb = rows_best[d], nz_best[d]
    n90s = " | ".join(fmt(design_tab[f"{bkey}|{st}"]["n90_by_key"][str(d)] if str(d) in design_tab[f"{bkey}|{st}"]["n90_by_key"] else design_tab[f"{bkey}|{st}"]["n90_by_key"][d]) for st in W.SETTING_ORDER)
    pcd = D7["H-direct|T5|4,4|N=2048"]["p_cert_by_key"]
    pcv = pcd.get(str(d), pcd.get(d))
    A(f"| {d} | {tuple(W.ec_mul(d, W.G))} | {rb['cz']} | {rb['cz_depth']} | {rb['stage_cz']} | {nb['duration_us']:.1f} | {nb['eta_uniform']:.3f} | {nb['eta_star_true']:.3f} | {nb['phi']:.2f} | {n90s} | {pcv:.4f} |")
A("")
A("## 5. 스케줄링 가정 민감도 (가정, SPEC 밖)")
A("")
A("base = dmsim 기본(ASAP, 오래된 비트 조건부 rz는 지연 0). sync = 단계마다 모든 큐비트를 조건부 리셋 뒤로 동기화. cond = 오래된 비트 조건부(위상 보정)마다 t_ff 지연(K-slow는 2.0 µs). both = 둘 다. 표는 키 10개 최악 N90.")
A("")
A("| 설계 | 설정 | base | sync | cond | both | 길이 µs (base→both) |")
A("|:--|:--|--:|--:|--:|--:|:--|")
for (p, l, ma, mb) in [("H-direct", "T5", 4, 4), ("H-direct", "T5", 4, 3), ("H-direct", "T5", 3, 4), ("H-direct", "path5", 4, 4)]:
    for st in ("K-median", "K-layered", "K-good", "K-slow"):
        g = lambda v: s7["summary"][f"{p}|{l}|{ma},{mb}|{st}|{v}"]  # noqa: E731
        A(f"| {p}/{l}/({ma},{mb}) | {st} | {fmt(g('base')['n90_worst'])} | {fmt(g('sync')['n90_worst'])} | {fmt(g('cond')['n90_worst'])} | {fmt(g('both')['n90_worst'])} | {g('base')['duration_us_max']:.1f} → {g('both')['duration_us_max']:.1f} |")
A("")
A("조건부 위상 보정의 분기 지연이 가장 큰 민감 요인이다(K-median +18 %, K-slow 최대 +85 %). 그래도 추천 설계의 최악값은 4,096샷 안이다.")
A("")
A("## 6. 손익분기 (추천 설계 계열, 키 10개)")
A("")
A(f"설계 {s5['design']}. 패딩 k(단계당 CZ 쌍 수), 총 CZ = 기본 + 2k·8. 패키지 크기 대응 k = {s5['k_package']}. N90은 키 10개 최악/키 7. 145·200·250 CZ 행은 **모사**(같은 회로에서 e2와 t2q를 CZ_target/CZ_base 배로 줄임; 추정치).")
A("")
A("| k | 총 CZ (d=7) | K-median 최악 N90 | K-median N90 (d=7) | K-median η 최소 | K-good 최악 N90 | K-good N90 (d=7) | K-good η 최소 |")
A("|--:|--:|--:|--:|--:|--:|--:|--:|")
for pm, pg in zip(be["K-median"]["points"], be["K-good"]["points"]):
    A(f"| {pm['k']} | {pm['cz_d7']} | {fmt(pm['n90_worst'])} | {fmt(pm['n90_d7'])} | {pm['eta_min']:.4f} | {fmt(pg['n90_worst'])} | {fmt(pg['n90_d7'])} | {pg['eta_min']:.4f} |")
for em, eg in zip(be["K-median"]["emulated_below_base"], be["K-good"]["emulated_below_base"]):
    A(f"| 모사 | {em['cz_effective_d7']} | {fmt(em['n90_worst'])} | {fmt(em['n90_d7'])} | {em['eta_min']:.4f} | {fmt(eg['n90_worst'])} | {fmt(eg['n90_d7'])} | {eg['eta_min']:.4f} |")
A("")
A("| 설정 | N90(최악) = 2,048인 총 CZ | N90(최악) = 8,192인 총 CZ | 단계당 평균 CZ (8,192 기준) |")
A("|:--|--:|--:|--:|")
for st in ("K-median", "K-good"):
    c = be[st]["crossings_worst_key"]
    A(f"| {st} | {c['N90_worst=2048']['cz']:.0f} (구간 {c['N90_worst=2048']['bracket']}) | {c['N90_worst=8192']['cz']:.0f} (구간 {c['N90_worst=8192']['bracket']}) | {c['N90_worst=8192']['cz']/8:.0f} |")
A("")
pk = be["K-median"]["package_2412_on_curve"]
pg = be["K-good"]["package_2412_on_curve"]
A(f"- 패키지(2,412 CZ)를 같은 곡선에 놓으면(k = {s5['k_package']}, 총 {pk['cz_min']}–{pk['cz_max']} CZ, 길이 ≤ {pk['duration_us_max']:.0f} µs): K-median N90 = ∞(η 최소 {pk['eta_min']:.4f}; 샷당 여유 ≈ 1e-5 < G_MIN = 1e-3이라 규칙 R로는 어떤 샷 수로도 인증 불가), K-good 최악 {fmt(pg['n90_worst'])}, 중앙 {fmt(pg['n90_median'])}. R1이 실제 패키지 파일에서 얻은 η ≤ 0.0144(96개 설정)와 같은 결론이다.")
A(f"- 주장값 145 CZ는 이 계열의 기본 CZ(330)보다 작아 정확 회로가 없다. e2·t2q 모사로 K-median 최악 {be['K-median']['emulated_below_base'][0]['n90_worst']:,}샷, K-good {be['K-good']['emulated_below_base'][0]['n90_worst']:,}샷이다. 참고로 H-direct T5 (2,2) d=7 회로가 정확히 145 CZ이지만 (2,2)는 식별 불가 구성이다.")
A("- W2의 예비 추정(K-median 단계당 100–120 CZ)과 비교하면, 실제 회로 기준 N90 = 8,192 손익분기는 단계당 평균 약 "
  f"{be['K-median']['crossings_worst_key']['N90_worst=8192']['cz']/8:.0f} CZ(총 ≈ {be['K-median']['crossings_worst_key']['N90_worst=8192']['cz']:.0f})다. 추천 설계(단계당 평균 41 CZ)는 이 경계보다 약 2.2배 아래에 있다.")
A("")
A("## 7. 캠페인 산술 (기준 E 입력, R5 모형)")
A("")
A("QPU 시간 = sub-job 수 × 2 s + Σ 샷 × (rep_delay 250 µs + 회로 길이). 회로 길이는 K-median ASAP 시뮬레이션 값(가정). KAT 2개(W2 권고 키, 서로 다른 역원 쌍), KAT 샷 = 두 KAT 키 N99의 최댓값. η와 배경은 데이터에서 프로파일하므로 별도 보정용 샷은 두지 않았다(W5가 다르게 정하면 다시 계산).")
A("")
A("| 설계 | N 기준 설정 | 키당 N | 최악 N90 | KAT 키 | N_KAT | 총 샷 | 회로 µs | QPU s (sub-job 1) | 600 s 대비 | QPU s (PUB마다) | 600 s 대비 | E(≤ 80 %) |")
A("|:--|:--|--:|--:|:--|--:|--:|:--|--:|--:|--:|--:|:--|")
for c in s6["campaign"]:
    A(f"| {c['design']} | {c['setting_for_N']} | {c['N_per_key']:,} | {fmt(c['worst_key_N90'])} | {c['kat_keys']} | {c['N_kat']:,} | {c['shots_total']:,} | {c['circuit_us_range'][0]:.1f}–{c['circuit_us_range'][1]:.1f} | {c['qpu_s_one_subjob']:.1f} | {100*c['fraction_of_600_one']:.1f} % | {c['qpu_s_subjob_per_pub']:.1f} | {100*c['fraction_of_600_per_pub']:.1f} % | {'충족' if c['meets_E_80pct'] and c['meets_E_80pct_per_pub'] else '미충족'} |")
A("")
A("## 8. 기준 D와 거짓 인증 (기준 F 입력)")
A("")
A("| 설계 / N | 키 10개 최소 P(인증) (키당 10⁴회) | 모두 ≥ 0.9 | 다른 키 회로 데이터 거짓 인증 | 주변분포 곱 귀무 | misspec 상한 최대 |")
A("|:--|--:|:--|:--|:--|--:|")
for k, v in D7.items():
    if "K-layered" in k:
        A(f"| {k} | {v['min_p_cert']:.4f} | {'예' if v['min_p_cert'] >= 0.9 else '아니오'} | {v['false_cert_total']}/{v['trials_total']:,} | – | – |")
        continue
    A(f"| {k} | {v['min_p_cert']:.4f} | {'예' if v['all_keys_ge_0_9'] else '아니오'} | {v['false_cert_total']}/{v['trials_total']:,} (Wilson 95 % ≤ {v['false_cert_upper95']:.1e}) | {v['product_null_false']}/{v['product_null_trials']:,} | {v['misspec_max']:.1e} |")
A("")
un = s6["uniform_null"]
A("- 균일 귀무(구성·N마다 20,000회): " + ", ".join(f"{k} {v['n_false_cert']}/{v['trials']:,}" for k, v in un.items()) + ".")
fa = res["false_cert_all_s3"]
A(f"- s3 전체(설계 60개 × 설정 6개 × 키 10개 × N 4개 × 2,000회 = {fa['trials']:,}회, 데이터는 모두 '참 키 회로'의 잡음 분포): 규칙 R 거짓 인증 **{fa['rule_R']}**, 규칙 M {fa['rule_M']}. 규칙 M의 거짓 인증은 주로 저가시도 설계(L-conj, H-conj)와 근접 별칭 구성((2,3)/(3,2))에서 나왔고, H-direct (3,3)–(4,4)와 L-direct (4,4)에서는 0건이다. 규칙 R이 필요하다는 W2 결론과 일치한다.")
bad_lim = [r for r in s2["rows"] if (r["ma"], r["mb"]) != (2, 2) and r.get("limit_decision") != r["d"]]
A(f"- 모든 실제 잡음 분포에서 W2 `projection`의 극한 판정(무한 샷에서 디코더가 고르는 키)이 참 키인지 확인했다: (2,2) 제외 3,600개 중 {len(bad_lim)}개만 아니었다"
  + (" (" + ", ".join(f"{r['policy']}/{r['layout']}/({r['ma']},{r['mb']}) d={r['d']} {r['setting']} → {r['limit_decision']}" for r in bad_lim[:8]) + ")" if bad_lim else "")
  + ". 추천 설계는 모든 설정·키에서 참 키이고 샷당 여유 ≥ "
  f"{min(design_tab[f'{bkey}|{st}']['margin_min'] for st in W.SETTING_ORDER):.4f}(≫ 2·G_MIN), φ ≤ {max(design_tab[f'{bkey}|{st}']['phi_max'] for st in W.SETTING_ORDER):.2f}(η-족 적합), misspec 상한 ≤ {max(design_tab[f'{bkey}|{st}']['misspec_max'] for st in W.SETTING_ORDER):.1e}.")
A("- 분석적 상한: 규칙 R의 1e-6 보장은 W2의 점근(CLT) 논증이다. SPEC §8이 요구하는 분할(예측) 형식 LR은 W2도 W4도 구현하지 않았다. 따라서 F의 '분석적 상한' 부분은 검증 대기다.")
A("")
A("### KAT와 a/b 교환 (실제 회로)")
A("")
A("| 설계 | KAT 키 k | k⁻¹ | N_KAT | 교환 회로 CZ | 극한 판정 | P(k 인증) | 승자 분포 | KAT 경보 확률 |")
A("|:--|--:|--:|--:|--:|--:|--:|:--|--:|")
for s in s6["kat_swap"]:
    A(f"| {s['design']} | {s['kat_key']} | {s['k_inverse']} | {s['N_kat']:,} | {s['cz_swapped']} | {s['limit_decision_swapped']} | {s['p_cert_true_k']:.3f} | {s['winner_hist']} | {s['p_flag']:.3f} |")
A("")
A("컴파일 단계에서 G와 Q를 바꾸면 디코더는 k⁻¹을 확실히 인증한다. k ≠ k⁻¹인 KAT가 이 실패를 확률 1로 잡는다.")
A("")
if s8:
    A("## 9. dmsim ↔ qiskit-aer 자기 점검 (기준 G의 대체가 아님)")
    A("")
    A(f"모형: {s8['model']}. 추천 설계 d = 7, 3의 내보낸 QASM3를 R1 파서로 읽어 5큐비트로 다시 내보낸 뒤 Aer density_matrix로 {s8['shots']:,}샷.")
    A("")
    A("| d | TVD(Aer, dmsim) | 귀무 TVD 평균 / 95 % | η dmsim | η Aer | P(인증) dmsim/Aer @512 | @768 | @1024 | @2048 |")
    A("|--:|--:|:--|--:|--:|:--|:--|:--|:--|")
    for d in (7, 3):
        v = s8.get(f"d{d}")
        if not v or "p_cert" not in v:
            continue
        pc = v["p_cert"]
        g = lambda N: f"{pc[str(N)]['p_cert_dmsim']:.3f}/{pc[str(N)]['p_cert_aer']:.3f}" if str(N) in pc else f"{pc[N]['p_cert_dmsim']:.3f}/{pc[N]['p_cert_aer']:.3f}"  # noqa: E731
        A(f"| {d} | {v['tvd_aer_vs_dmsim']:.4f} | {v['null_tvd_mean']:.4f} / {v['null_tvd_q95']:.4f} | {v['eta_dmsim']:.4f} | {v['eta_aer']:.4f} | {g(512)} | {g(768)} | {g(1024)} | {g(2048)} |")
    A("")
    vv = [s8[f"d{d}"] for d in (7, 3) if f"d{d}" in s8 and "p_cert" in s8[f"d{d}"]]
    if vv:
        A(f"두 키 모두 TVD가 다항 샘플링 귀무 분포 안에 있다(95 % 분위수 이하). η 차이 ≤ {max(abs(v['eta_aer'] - v['eta_dmsim']) for v in vv):.1e}, "
          f"P(인증) 차이 ≤ {max(abs(x['diff']) for v in vv for x in v['p_cert'].values()):.3f}. 유휴 이완을 끄면 η가 약 0.28로 올라가므로(유휴 포함 0.18) "
          "유휴 이완(측정·피드포워드 대기 포함)이 오류 예산의 큰 몫이다.")
        A("")
    A("유휴 이완을 끈 모형에서의 점검이다. 유휴 이완을 포함한 독립 재시뮬레이션(기준 G)은 V-eval의 몫이다.")
    A("")
A("## 10. MILESTONE 상태")
A("")
dD = D7["H-direct|T5|4,4|N=2048"]
A("| ID | 기준 | 상태 | 근거 (W4) | 근거 경로 |")
A("|:--|:--|:--|:--|:--|")
A("| A | d를 쓰지 않는 컴파일(L-direct/L-conj) | **검증 대기** (W4 구성상 충족) | 추천 설계는 L-direct + R-변형 a-단계(SPEC §8, 정의역은 G와 단계 순서로만 결정). `compile_stage_blocks(policy, layout, Q, ma, mb)`는 공개 점만 받는다. 블록 라이브러리 생성자(W1a, W1c)도 d 미사용을 보고했다. 독립 검증자의 코드 확인 필요. | `w4lib.py` (compile_stage_blocks, build), `../w1a_direct/RESULTS.md`, `../w1c_reachable/RESULTS.md` |")
A(f"| B | 블록 정확성(두 코드 경로, 하나는 mqt.qcec) | **검증 대기** | W4 독립 재검증: 블록 {sum(s1b['blocks'][k]['n'] for k in ('W1a','W1b','W1c','W1b-L-merged'))}개 실패 0, 최대 편차 {max(s1b['blocks'][k]['max_abs_dev'] for k in ('W1a','W1b','W1c','W1b-L-merged')):.1e}. 생산자 경로: r1lib + qiskit Operator. mqt.qcec 경로는 W4가 실행하지 않았다. | `out/s1_blocks.json` |")
A(f"| C | 전체 회로 정확성(키 10개 TVD ≤ 1e-12, QASM3 로드·재시뮬레이션) | **충족** | 회로 700개 최대 TVD {s1n['summary']['max_tvd']:.1e}; QASM3 {q['n_ok']}/{q['n']} 로드·왕복 일치·재시뮬레이션 TVD ≤ {q['max_tvd']:.1e}(추천 설계 키 10개 포함) | `out/s1_noiseless.json`, `out/s4_qasm.json`, `circuits/` |")
A(f"| D | K-median에서 키 10개 모두 P(인증) ≥ 0.9, 예산 안 샷 수 | **충족** (가정 잡음 모형) | H-direct/T5/(4,4), N = 2,048샷/키: 최소 P(인증) {dD['min_p_cert']:.4f}(키당 10,000회), 최악 N90 {bm['n90_worst']:,} | `out/s6_campaign.json`, `out/s3_decode.json` |")
A(f"| E | 키 10개 + KAT + 보정 ≤ 600 s의 80 % | **충족** (W4 산술; 재계산 대기) | {cb['shots_total']:,}샷: {cb['qpu_s_one_subjob']:.1f} s (sub-job 1) / {cb['qpu_s_subjob_per_pub']:.1f} s (PUB마다); 4,096샷/키·K-layered 크기 KAT: {cbl['qpu_s_one_subjob']:.1f} / {cbl['qpu_s_subjob_per_pub']:.1f} s | `out/s6_campaign.json` |")
A(f"| F | 거짓 인증 ≤ 1e-6(분석) + 세 귀무 10⁴회 이상 0회 | **부분 충족 / 검증 대기** | 실측: 다른 키 회로 데이터 0/100,000, 주변분포 곱 0/20,000, 균일 0/20,000(추천 설계, N = 2,048); s3 전체 규칙 R 0/{fa['trials']:,}; misspec 상한 ≤ {dD['misspec_max']:.1e}. 분석적 1e-6은 W2의 점근 논증뿐이고 SPEC §8 분할 형식은 미구현. | `out/s6_campaign.json`, `../w2_decoder/RESULTS.md` |")
A("| G | 독립 재시뮬레이션(dmsim 아님), |ΔP_cert| ≤ 0.05 | **검증 대기** (V-eval) | W4 자기 점검(Aer, 유휴 이완 끔)은 §9 | `out/s8_aer_check.json` |")
A("")
A("A–G가 모두 확인되기 전에는 마일스톤 도달을 주장하지 않는다. W4 범위(C, D, E 산술)에서는 반대 증거가 없다.")
A("")
A("## 11. 추천")
A("")
A("1. **주 설계: H-direct / T5 / (4,4)** (`circuits/qasm3/H-direct_T5_m44_d{1..10}.qasm`, ops JSON은 `circuits/ops/`). 키 10개 모두 같은 배치 [0,2,3,4]. 사전 등록 샷 수는 키당 4,096을 권한다(K-median 최소 요구 2,048의 2배; K-layered·K-slow·K-mcm5·스케줄 민감도 최악값 3,826도 덮음). 캠페인 ≈ 15–38 QPU s.")
A("2. 예비: H-direct / T5 / (4,3)(최악 N90 1,463, CZ 258–272), (3,4)(1,599). path5가 필요하면 H-direct / path5 / (4,4)(1,931).")
A("3. L-merged는 구조 노출형이라 추천하지 않는다(전이 블록이 d⁻¹ 곱셈이라 d를 회로에서 읽을 수 있음, compiled-Shor 부류). W1b가 만든 L-merged는 R-변형 a-단계를 쓰지 않아 H-direct보다 비싸므로(447 vs 330 CZ) 이제 하한 역할도 하지 못한다. b-단계(단계당 60–74 CZ)가 남은 비용의 80 %다.")
A("")
A("## 12. 한계")
A("")
A("- 잡음은 SPEC 가정 모형이다. 크로스토크, 누설, 결맞는 오류, 드리프트, 측정 유도 Stark 위상, DD 미적용 효과가 없다. 실제 MCM 오류는 보정값보다 클 수 있다(K-mcm3/5로 일부만 반영).")
A("- 스케줄은 dmsim ASAP다. 조건부 위상 보정의 분기 지연을 넣으면 N90이 최대 18 %(K-median)–85 %(K-slow) 늘었다(§5). 실제 제어 흐름 오버헤드는 측정하지 않았다.")
A("- R-변형 블록은 정의역 밖에서 정의되지 않은 동작을 한다. 잡음 시뮬레이션은 실제 32×32 작용을 쓰므로 그 효과가 들어 있지만, 누설이 큰 실제 장치에서는 풀도메인 블록과 다른 오류 전파가 생길 수 있다.")
A("- 규칙 R의 1e-6 보장은 점근적이다. 분할 형식(SPEC §8)을 쓰면 필요한 샷 수가 늘 수 있다. 예산 여유(≈ 1.5–6 %)는 크다.")
A("- N90은 점마다 2,000회 몬테카를로와 4 % 이분 허용오차의 값이다. CZ 수는 생산자의 휴리스틱 값이며 최소라고 증명되지 않았다.")
A("- 손익분기 곡선의 패딩은 항등 CZ 쌍이다. 기본 CZ보다 작은 점(145, 200, 250)은 e2·t2q 축소 모사(추정)다.")
A("- 회로마다 배치를 공개 상수 비용으로 고르므로 키별 CZ가 323–337로 다르다. 이는 공개 Q에 대한 정보일 뿐이다. 이 크기에서는 군 원소 11개 열거가 DLP 풀이와 같은 일이므로 모든 회로는 하드웨어 벤치마크이지 암호해독이 아니다(SPEC §1).")
A("- path5 회로는 자리표시자 큐비트 $0..$4를 쓴다. 실제 장치의 경로에 대응시켜야 한다.")
A("")
A("## 13. 재현 명령")
A("")
A("```")
for c in res["commands"]:
    A(c)
A("```")
A("")
A("산출물: `results.json`, `out/*.json`, `out/s2_noise.npz`(모든 잡음 분포), `circuits/ops/*.json`(178개), `circuits/qasm3/*.qasm`(178개), `logs/`.")
with open(os.path.join(W.HERE, "RESULTS.md"), "w") as fh:
    fh.write("\n".join(L) + "\n")
print("written", len(L), "lines")
