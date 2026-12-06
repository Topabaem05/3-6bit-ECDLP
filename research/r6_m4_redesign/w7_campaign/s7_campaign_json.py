"""s7_campaign_json.py -- writes campaign_v3.json (the pre-registered campaign v3 specification) from w7lib constants
and the outputs of s0-s6.  The Job B PUB order is drawn ONCE with secrets (os.urandom) and reused on every re-run.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_campaign_json.py
"""
import json
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w7lib as L  # noqa: E402

OUT = L.OUT
P = os.path.join(HERE, "campaign_v3.json")


def J(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


s0, s1, s2, s3, s3b, s4, s5, s6, s8a = (J("s0_inputs.json"), J("s1_bitarray.json"), J("s2_budget.json"), J("s3_oc.json"),
                                        J("s3b_nulls.json"), J("s4_kat_errors.json"), J("s5_hdirect.json"),
                                        J("s6_user_tools_test.json"), J("s3c_aer_check.json"))
targets, kats = L.delivered_ids()
old = json.load(open(P)) if os.path.exists(P) else None
if old and "pub_order_B" in old.get("protocol", {}):
    order = old["protocol"]["pub_order_B"]
else:
    order = targets + kats + L.CAL_IDS
    secrets.SystemRandom().shuffle(order)
man = json.load(open(L.W6B_MANIFEST))

checklist_ko = [
    "제출은 사용자 본인의 행동입니다. 이 패키지는 IBM에 아무것도 제출하지 않았고 자격 증명도 없습니다. 아래 항목은 사용자 자신의 IBM Quantum 세션에서 확인합니다.",
    "사전 등록 고정: `shasum -a 256 research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json`이 d1dcf0c4…6e23인지, `w7_campaign/campaign_v3.json`의 sha256을 제출 전에 기록·공개했는지 확인합니다. 데이터를 본 뒤에는 N_T 규칙, 분할, α, 통계량, 상한(cap)을 바꾸지 않습니다.",
    "백엔드: `backend = service.backend('ibm_kingston')`. `backend.num_qubits == 156`, Heron r2, 상태 operational, 내 Open Plan 인스턴스에서 오늘 쓸 수 있는지 확인합니다.",
    "동적 회로: `'if_else' in backend.target.operation_names`인지 확인합니다(표적·KAT 회로마다 조건문 20개, 보정 회로마다 8개).",
    "measure_2: `'measure_2' in backend.target.operation_names`이면 제어 큐비트의 `target['measure_2'][(q,)]`와 `target['measure'][(q,)]`의 duration·error를 비교합니다. 바꾸려면 14개 회로(표적 10, KAT 2, 보정 CALA·CALB) 모두에 같은 변환을 적용하고 `prepare` 검증을 다시 통과시킵니다(이 변환 경로는 여기서 시험하지 못했습니다). 일반 measure를 쓰면 K-slow 시나리오에 해당하고, KAT 관문이 N_T를 늘려 흡수합니다(모의 운용: K-slow에서 10개 모두 인증 1.000).",
    "지속시간과 rep_delay: `target['cz'][edge].duration`(약 68 ns), 측정·피드포워드 시간, `backend.default_rep_delay`를 기록합니다. 예산은 회로 61–63 µs, rep_delay 250 µs를 기준으로, 비관 변형은 104–106 µs, 500 µs, sub-job당 5 s를 가정합니다.",
    "물리 큐비트 배치: 내 세션에서 `campaign_tools.layout(backend)`를 실행하고, 허브(차수 3)를 제어로 하는 T5 배치를 고릅니다. 제어 큐비트의 판독(중간 측정) 오류가 약 3e-2를 넘거나 CZ 오류가 약 5e-3을 넘는 큐비트·엣지는 뺍니다. `$2,$3,$4,$16,$23`은 기본값일 뿐입니다.",
    "ISA 준비: `isa, summary, rows = campaign_tools.prepare(backend, phys, out_dir=...)`가 `n_ok == 14`를 보고해야 합니다(CZ 수 불변, CZ는 고른 엣지에만, 무잡음 분포 일치 ≤ 1e-12). ISA QASM3 파일과 sha256을 기록합니다.",
    "Sampler 옵션: 트월링, 동적 디커플링, 기타 오류 완화를 모두 끕니다. `init_qubits=True`. PUB은 `campaign_tools.sampler_pubs(isa, job, N_T)`가 주는 `(circuit, None, shots)` 형식 그대로 씁니다(PUB마다 샷 수가 다릅니다).",
    "사용량 탐침 P1–P3(약 8.7 QPU s 기준 모형): 각 job의 `job.metrics()['usage']['quantum_seconds']`(또는 `job.usage()`)를 읽습니다. `campaign_tools.probe_fit(u1, u2, u3, integer_seconds=...)` → `budget_guard(spent, a_hat, c_hat, per_pub, 'A')`. `stop`이 참이면 중지합니다. 탐침 데이터는 심판만 보고, 디코딩하지 않습니다.",
    "Job A(KAT 2개 × 8,192 + CALA·CALB × 8,192): 결과를 `export_shots(result, ids, path, 'A')`로 내보냅니다. 이 함수는 data.ca·data.cb를 이름으로 읽고 행(샷) 단위로 결합하며, 행 순서를 그대로 저장합니다. `get_counts()`나 `BitArray.from_counts`로 다시 만든 결과는 쓰지 않습니다(순서 가드가 인증을 막습니다).",
    "블라인드 분석: 분석자에게는 `w6_ldirect/analyst_view.json`과 shots 파일만 줍니다. 분석자가 `campaign_tools.analyze(shots, out)`를 실행하고 `commitment_sha256`을 먼저 공개합니다. 그다음 심판이 봉인 목록으로 `referee_kat(decode, 'A', sealed_path, cap)`를 실행합니다. cap = min(40,960, budget_guard의 dynamic_cap)입니다.",
    "Job A 결정(사전 등록): canary 실패, SWAP_ALARM, PIPELINE_ERROR → STOP(파이프라인 수정, 표적 샷 없음). 두 KAT 모두 PASS → W6a η̂ 표로 N_T(두 KAT η̂ 평균, cap 적용) 또는 STOP. 그 밖(미인증) → Job A'(KAT 2개 × 16,384, 새 데이터, 1회) → 같은 판정, N_T ≥ 16,384.",
    "Job B 전에 `budget_guard(spent, a_hat, c_hat, per_pub, 'B')`를 다시 확인하고, N_T가 유효 상한 이하인지 봅니다. Job B(표적 10 + KAT 복제 2 × N_T, CALA·CALB × 2,048, campaign_v3.json의 PUB 순서)를 내고, 같은 방식으로 내보내기 → 분석 → 약속값 공개 → `referee_kat(decode, 'B')`·`referee_targets(decode)`.",
    "Job B 판정: 복제 KAT가 틀린 키를 인증하거나 canary가 실패하면 표적 결과 전체 무효(TARGETS_INVALID). 복제가 미인증이면 경고만 합니다. 표적마다 규칙 S 인증(키당 거짓 인증 ≤ 9.0e-7, 정리 THEOREM.md)만 결과로 보고하고, 규칙 R은 진단으로만 적습니다.",
    "Job C는 진단 전용으로 사전 등록했습니다. N_T ≤ 8,192이고 `job_C_allowed(...)`가 참일 때만 냅니다. C의 결과로 인증하거나 B의 미인증 표적을 구제하지 않습니다.",
    "표적 데이터를 본 뒤 샷을 더 받거나 다시 분석하지 않습니다(독립성 검정은 고정 N이 필요합니다). 재실행이 필요하면 새 사전 등록(α 분할 포함)을 먼저 합니다.",
    "max_execution_time: job마다 out/s2_budget.json의 값(비관 PUB마다 비용의 1.5배)을 쓰거나 탐침 값으로 다시 계산합니다. 상한에 걸려 멈춘 job도 상한까지 과금됩니다. 제출 전마다 대시보드에서 28일 이동 창의 남은 시간을 확인합니다.",
    "기록: 고른 5큐비트의 오류·T1/T2, job ID, 사용량, rep_delay, ISA sha256, 분석 약속값, 보정 결과(e01, e10, canary)를 저장합니다.",
]

unverified = [
    "IBM Runtime SamplerV2가 BitArray 행을 '획득 순서'로 돌려준다는 것(오프라인, qiskit-ibm-runtime 미설치). 규칙 S에는 '행 순서가 결과값에 의존하지 않음'만 필요하고, 순서 가드가 정렬·묶음 순서를 잡는다. Aer SamplerV2로는 행 단위 결합과 if_else 정렬을 확인했다.",
    "R5 사용량 모형(sub-job 오버헤드, 샷당 비용)과 실제 동적 회로 과금. 탐침 P1–P3과 예산 가드가 이를 재도록 넣었다. 샷당 비용이 약 0.82 ms(sub-job 1개/job) / 0.75 ms(PUB마다)를 넘으면 허용 최악 경로가 480 s를 넘을 수 있으나, 가드가 cap을 낮춘다.",
    "하드웨어 법칙이 SPEC §9 클래스 (i)/(ii)에 속한다는 것. 시뮬레이션 법칙(9개 설정)의 여유만 양수로 확인했다. 결맞는 오류, 크로스토크, 누설, 드리프트, Stark 위상은 모형에 없다.",
    "measure_2 변환 경로, 실제 kingston 결합 지도·보정값(합성 heavy-hex 지도로만 시험).",
    "Job C의 e-값 결합(정리 5 선택지 2)은 채택하지 않았고 시뮬레이션하지 않았다.",
    "규칙 S의 독립 재구현은 이 트랙이 하지 않았다(W6a rule_s.py를 그대로 import).",
]

camp = dict(
    title="R6 campaign v3 (W7): E(F_7) Shor-ECDLP, L-direct / T5 / (4,4), 10 keys, blind rule-S certification within the Open Plan budget",
    date="2026-12-07", status="SIMULATION-ONLY PLAN. Nothing was submitted to IBM. Submission is the user's own action.",
    noise_caveat="All performance numbers use the SPEC 6/8 noise assumptions (exact dmsim laws of the delivered files); no "
                 "crosstalk, leakage, coherent errors, drift, Stark shifts or DD.  Real hardware is likely worse; the KAT "
                 "gate measures visibility before target shots are spent.",
    design=dict(primary=dict(name="L-direct / T5 / (4,4)", source="W6b w6_ldirect (compile_strict.py, table-keyed library)",
                             targets=targets, kats=kats, kat_keys="sealed (referee only)",
                             files=[dict(id=c["id"], role=c["role"], qasm=os.path.join("research/r6_m4_redesign/w6_ldirect", c["file"]),
                                         sha256=c["sha256"]) for c in man["circuits"]],
                             physical_qubits_default=L.T5_PHYS, control_physical_default=L.T5_PHYS[1],
                             cz_range=[509, 530], duration_us_K_median=[61.2, 62.5]),
                calibration_circuits={n: dict(file=f"circuits/{n}.qasm", pattern="".join(map(str, L.CAL_PATTERNS[n])),
                                              expected_cell=L.pattern_cell(L.CAL_PATTERNS[n]),
                                              sha256=L.sha256_file(os.path.join(HERE, "circuits", f"{n}.qasm")))
                                      for n in L.CAL_IDS},
                alternative_reported_not_milestone=dict(name="H-direct / T5 / (4,4)", files="research/r6_m4_redesign/w5_campaign/qasm/primary_m44",
                                                        note="SPEC 8 R-variant a-stages; same frozen rule S with its H-direct visibilities; fixed-N OC in out/s5_hdirect.json")),
    certification=dict(
        rule="S (SPEC 9; W6a frozen v2)", prereg="research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json",
        prereg_sha256=L.PREREG_SHA256, rule_s_py_sha256=L.sha256_file(L.RULE_S_PY), decoder_sha256=L.DECODER_SHA256,
        alpha1=1e-7, alpha2=1e-7,
        analytic_bounds=dict(product_laws_any_certification=1.0e-7, class_ii_wrong_key=9.0e-7, per_key=9.0e-7,
                             campaign_union_10_targets=9.0e-6, proof="research/r6_m4_redesign/w6_rigorous/THEOREM.md"),
        class_ii_margins_delivered_laws={r["scenario"]: r["ruleS_margin_min"] for r in s0["laws"]["rows"]} if s0 else None,
        split=dict(rule="BitArray row index t (0-based, row order of the PubResult): t mod 8 < 2 -> D0, else D1",
                   num=2, den=8),
        order_guard=dict(rule="for x, u, v: A = #adjacent equal rows; flag iff A > E + 8 sqrt(E+1) + 0.01 N with "
                              "E = sum_c c(c-1)/N; a flag blocks certification (never causes one)"),
        rule_R="W2 rule R reported as a diagnostic only", eta_hat="W2 decode_batch profile eta of the certified key "
                                                                  "(product background) -- the quantity W6a's table uses"),
    protocol=dict(
        jobs=dict(
            P1=dict(pubs=[[kats[0], 100]], purpose="usage probe (overhead)"),
            P2=dict(pubs=[[kats[0], 8192]], purpose="usage probe (per-shot cost)"),
            P3=dict(pubs=[[kats[0], 100], [kats[1], 100], ["CALA", 100], ["CALB", 100]], purpose="sub-job split probe"),
            A=dict(pubs=[[kats[0], L.N_KAT], [kats[1], L.N_KAT], ["CALA", L.N_CAL_A], ["CALB", L.N_CAL_A]],
                   purpose="KAT gate + MCM readout calibration + bit-order canary"),
            A2=dict(pubs=[[kats[0], L.N_A2], [kats[1], L.N_A2]], purpose="one escalation with fresh data (only if a KAT is NOT_CERTIFIED without alarm)"),
            B=dict(pubs="10 targets + 2 KAT replicas x N_T, CALA/CALB x 2,048, in pub_order_B", purpose="campaign result"),
            C=dict(pubs="same as B", purpose="DIAGNOSTIC ONLY replicate; allowed iff N_T <= 8,192 and job_C_allowed()")),
        probe_data="referee only; never decoded, never pooled",
        kat_verdict="rule S on the KAT table: PASS (certifies k) / SWAP_ALARM (certifies k^-1) / PIPELINE_ERROR (certifies another key) / NOT_CERTIFIED",
        canary="CALA / CALB modal record must equal the public pattern cell (43 / 212); failure -> STOP (Job A) or TARGETS_INVALID (Job B)",
        gate_A="canary fail or any alarm -> STOP; both PASS -> N_T = rule_NT(mean KAT eta_hat, cap) or STOP; else -> A'",
        gate_A2="any alarm -> STOP; both PASS -> N_T = max(16,384, rule_NT(...)) (<= cap) or STOP; else STOP",
        rule_NT=dict(source="W6a s7_recommend.py (pre-registered there)", grid=L.NT_GRID, factor=L.NT_FACTOR,
                     sd_multiplier=L.NT_SD_MULT, powerlaw=dict(p=L.NT_P, A=L.NT_A),
                     sd_interpolation=dict(eta=L.SD_ETA, sd=L.SD_VAL), eta_aggregate=L.ETA_AGG,
                     eta_thresholds=s0["eta_threshold_for_N_T_le"] if s0 else None,
                     reproduces_w6a_table=s0["w6a_table_reproduction"]["all_same"] if s0 else None),
        cap=dict(static=L.N_CAP_STATIC, reason="largest grid N_T with the worst allowed path <= 480 s in all four budget variants",
                 dynamic_guard="effective cap = min(static, largest N_T with spent + 1.15 x remaining worst case <= 480 s using "
                               "probe-measured a_hat, c_hat); 0 -> STOP"),
        job_B_validity="replica wrong-key certification or canary fail -> TARGETS_INVALID; replica NOT_CERTIFIED -> warning",
        job_C=dict(registered_use="diagnostic only (never certifies, never rescues a target)",
                   bound="unchanged: per key <= 9.0e-7 (C makes no certification)",
                   alternative_not_adopted="THEOREM.md section 5 option 2: concatenate the pair e-processes over B and C and "
                                           "multiply the per-batch independence e-values; same alpha1/alpha2 keep the per-key "
                                           "bound 9.0e-7 (Ville); needs re-registration; not simulated"),
        pub_order_B=order,
        blinding="analyst gets analyst_view.json + per-shot files only; publishes commitment_sha256 before the referee opens any sealed manifest",
        fixed_before_target_data=["N_T (from KAT data via the table)", "split", "alpha", "statistic", "cap", "PUB order"]),
    calibration=dict(N_A=L.N_CAL_A, N_B=L.N_CAL_B, cycles=L.CAL_CYCLES,
                     estimates="first cycle: CALA -> e01, CALB -> e10 (clean); cycles 1..7 by prepared value: composite in-circuit rate",
                     precision=s0["calibration"]["halfwidth_at_N_CAL_A"] if s0 else None,
                     shots_needed_halfwidth_0p005=s0["calibration"]["shots_needed_for_halfwidth_0p005"] if s0 else None,
                     use="diagnostic (does not change N_T) + canary (pre-registered STOP)"),
    budget=dict(model=s2["model"], criterion_E=s2["criterion_E"], cap_selection=s2["cap_selection"],
                per_shot_cost_threshold=s2["per_shot_cost_threshold"], paths=s2["paths"],
                jobs_worst_allowed=s2["jobs_worst_allowed"], max_execution_time_s=s2["max_execution_time_s"],
                max_execution_time_s_job_B_by_N_T=s2["max_execution_time_s_job_B_by_N_T"]) if s2 else None,
    operating_characteristic=dict(
        protocol=[{k: r[k] for k in ("scenario", "trials", "p_proceed", "p_A2", "N_T_hist", "p_all10", "p_all10_wilson",
                                     "min_p_cert_key", "false_cert_targets", "false_cert_kat_replicas_B", "false_cert_kat_A",
                                     "targets_invalid", "canary_false_alarms_A", "canary_false_alarms_B", "qpu_s", "ruleR_diag")}
                  for r in s3["protocol_rows"]] if s3 else None,
        fixed_N=s3["fixed_rows"] if s3 else None, sensitivity=s3["sensitivity_rows"] if s3 else None,
        false_certifications_total=s3["false_certifications_total"] if s3 else None,
        tables_total=s3["tables_total"] if s3 else None,
        nulls=s3b["summary"] if s3b else None,
        kat_pipeline_errors=dict(gate=s4["gate_rows"], target_consequences=s4["target_consequences"],
                                 missed_kat_only=s4["missed_errors_total_kat_only"],
                                 missed_with_canary=s4["missed_errors_total_with_canary"]) if s4 else None,
        order_guard=s1["d_order_guard"] if s1 else None, user_tools_dry_run=s6 and dict(
            prepare=s6["a_layout_prepare"]["prepare_summary"], analyst_isolation=s6["e_analyst_isolation"]["ok"]),
        aer_check=s8a and s8a.get("summary")),
    user_checklist_ko=checklist_ko, unverified_ko=unverified)
L.dumpj(camp, P)
print("campaign_v3.json written; PUB order B:", order, "sha256", L.sha256_file(P))
