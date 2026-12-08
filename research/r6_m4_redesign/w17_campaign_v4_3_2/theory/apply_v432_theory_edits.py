#!/usr/bin/env python3
"""apply_v432_theory_edits.py -- Generate w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md
from immutable w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md (sha256 29dc689a...f56043)
via exact-once verbatim edits (Decision H-D8b).

Closes V-eval7 AUDIT findings:
  - V7-L3-M1 (removes premature past-tense verification claims; strictly freeze-time tense)
  - V7-L1-N1 (fixes duplicate §A6 row 17 -> rows 17 & 18 + §C.1 reference)
  - V7-L1-N2 (fixes residual dupblock_B.json "published before opening" timing text at L829 & L1362)
  - V7-L1-N3 (cleans residual L229/L445/L1650 "초안" wording & L1231 computed_by cross-ref)
  - V7-L3-N1 (updates §B3 L1287 required reporting sentence template from "같은 모델" to cross-model handoff)
  - Updates module paths & exact SHA-256s to w17_campaign_v4_3_2/USER_PACKAGE/ (37 files) & V7-L2-M1/N1 fixes.

Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B apply_v432_theory_edits.py
"""
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
W17 = os.path.dirname(HERE)
R6 = os.path.dirname(W17)

SRC = os.path.join(R6, "w16_campaign_v4_3_1", "theory", "THEOREM_v4_3_1.md")
SRC_WANT = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
DST = os.path.join(HERE, "THEOREM_v4_3_2.md")
PROV = os.path.join(HERE, "provenance.json")

EDITS = [
    (
        "W01_title_and_status",
        """# THEOREM_v4_3_1 — 캠페인 v4.1/v4.2/v4.3/v4.3.1 절차의 거짓 인증 통제

## 0. 상태, 범위, 읽기 안내

### 0.1 상태

- 원문 작성일은 2026-12-07(v4.2)이고, v4.3 및 본 v4.3.1 개정일은 2026-12-08이다.
- 작성 근거는 사용자 지시(2026-12-07 "진행하기 , 검토가 없어도, 연구가 잘 진행되고 있다면 진행하기" 및 2026-12-08 v4.3.1 소개정 진행 승인)다. 사람 검토 없이 진행하는 것도 허용했다(`MILESTONE_H.md`).
- 이 지시는 사용자가 결정 H-D1–H-D8a의 내용을 사후 확인했다는 뜻이 아니다.
- 파일 계보: 원문 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(동결 sha256 `68c9b361…ccdb`, 불변 보존)는 Claude Opus 5.5 세션들이 작성·편집했다(§C). Claude가 2026-12-08 03:03 KST 주간 한도에 도달한 뒤 Antigravity(Gemini 4) 주 세션이 H-D8 바꿈을 반영해 `w15_campaign_v4_3/theory/THEOREM_v4_3.md`(동결 sha256 `3763be90…1fcb0`, 불변 보존)를 만들었고, V-eval6 3-렌즈 적대적 감사(`verification/v_eval6_parts/AUDIT/RESULTS.md`, Blocker 0 / Major 9)의 지적(`L1-M2`~`L1-M4`, `L1-N1`~`L1-N2`, `L3-M1`)과 결정 H-D8a(v4.3.1) 코드 정비를 모두 반영해 이 문서(`w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`)를 만들었다.
- 사람 검토는 없다.
- 검증 이력: `THEOREM_v4_2.md` 초판(`2c9eb27e…df1459`)은 V-theory42(독립 4건 + Fable 5.2 Max `FINAL EVAL: SOUND WITH ISSUES`, Blocker 0, Major 2, Nit 13)를 거쳤고 84건 반영판이 `68c9b361…ccdb`다(§C.1). v4.3(`3763be90…1fcb0`)은 V-eval6 독립 6트랙(H1–H8 `MET`, `REHEARSE PASS`, `AUDIT SOUND WITH ISSUES` Blocker 0)을 통과했다. 본 v4.3.1 개정은 PART A·PART B의 핵심 수학적 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 무작위화 상한 2/10!)을 바꾸지 않으며, H-D8 항목 (1)(6-통계량 F8 프로브의 F_0-가측성)·`hwlib.load_hardened`·v2 약속값 4종·`AUDIT_BINDING_NOT_SIGMA`·F13 공개 `submission_B.json` 검증·`REPORT_R9.md` 모형 외 반례와 v4.3.1 고정 해시를 정합하게 기록한다. v4.3/v4.3.1 판에 대한 Fable 5.2 Max 재검토는 없으며(Claude 주간 한도), 별도 모델 계열(Gemini 4) 독립 세션이 V-eval7에서 수식·코드·범위를 재감사한다.
- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서), 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5)(v4.3 탐침 F8·무결성·σ 위생·단일 패키지·`NOT COMPUTED`), 결정 H-D8a(v4.3.1 코드·문서 정합성 정비)의 이론 보충 문서다.
- 등록 고정 조건: 표적 데이터 전에 v4.3.1 동결 등록(`w16_campaign_v4_3_1/campaign_v4_3_1.json`)이 이 파일의 sha256을 `theory.supplement`에 고정한다(기존 동결 `w14_campaign_v4_2/campaign_v4_2.json`과 `w15_campaign_v4_3/campaign_v4_3.json` 및 그 이론 문서는 불변 유지).
- 앞선 등록 개정 항목 (1)–(3)은 캠페인 v4.2·v4.3 및 본 v4.3.1 단일 사용자 패키지 고정 사본(`w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md` sha256 `3ce41649…adc005`, `w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`)에 반영되었다. 즉 (1) `theory.assumption`이 (A0.19)–(A0.23)의 형태를 쓰고, (2) 등록 `randomisation_statistic.null_hypothesis`와 `RULE_V42_NOTE.md`가 사영된 𝒵_dec(§B0) 위의 (H_σ)를 쓰며, (3) 등록 결과표와 `rule_v42_extras.py`가 "partial (DUPLICATE_KEY)" 표지를 낸다. 원본 `w14_campaign_v4_2/rule/`(v1)은 이력으로만 남아 있으며 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다(§0.3 "이름 대응").""",
        """# THEOREM_v4_3_2 — 캠페인 v4.1/v4.2/v4.3/v4.3.1/v4.3.2 절차의 거짓 인증 통제

## 0. 상태, 범위, 읽기 안내

### 0.1 상태

- 원문 작성일은 2026-12-07(v4.2)이고, v4.3·v4.3.1 및 본 v4.3.2 개정일은 2026-12-08이다.
- 작성 근거는 사용자 지시(2026-12-07 "진행하기 , 검토가 없어도, 연구가 잘 진행되고 있다면 진행하기" 및 2026-12-08 재검토 후 정비 승인)다. 사람 검토 없이 진행하는 것도 허용했다(`MILESTONE_H.md`).
- 이 지시는 사용자가 결정 H-D1–H-D8b의 내용을 사후 확인했다는 뜻이 아니다.
- 파일 계보: 원문 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(동결 sha256 `68c9b361…ccdb`, 불변 보존)는 Claude Opus 5.5 세션들이 작성·편집했다(§C). Claude가 2026-12-08 03:03 KST 주간 한도에 도달한 뒤 Antigravity(Gemini 4) 주 세션이 H-D8 바꿈을 반영해 `w15_campaign_v4_3/theory/THEOREM_v4_3.md`(동결 sha256 `3763be90…1fcb0`, 불변 보존)를, V-eval6 AUDIT 지적과 H-D8a를 반영해 `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`(동결 sha256 `29dc689a…f56043`, 불변 보존)를 만들었다. 이어 독립 V-eval7 3-렌즈 적대적 감사(`verification/v_eval7_parts/AUDIT/RESULTS.md`, Blocker 0 / Major 2 / Nit 7)가 적발한 `V7-L2-M1`(실패한 `refetch_B` 후 `final` 통과 결함)·`V7-L3-M1`(동결 전 V-eval7 과거형 오기) 및 모든 Nit(`V7-L1-N1`~`N3`, `V7-L2-N1`~`N3`, `V7-L3-N1`)를 결정 H-D8b(v4.3.2)에서 해소해 이 문서(`w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md`)를 만들었다.
- 사람 검토는 없다.
- 검증 이력: `THEOREM_v4_2.md` 초판(`2c9eb27e…df1459`)은 V-theory42(독립 4건 + Fable 5.2 Max `FINAL EVAL: SOUND WITH ISSUES`, Blocker 0, Major 2, Nit 13)를 거쳤고 84건 반영판이 `68c9b361…ccdb`다(§C.1). v4.3(`3763be90…1fcb0`)은 V-eval6(H1–H8 `MET`, `REHEARSE PASS`, `AUDIT SOUND WITH ISSUES` Blocker 0 / Major 9)을, v4.3.1(`29dc689a…f56043`)은 V-eval7(H1–H8 `MET`, `REHEARSE PASS`, `AUDIT SOUND WITH ISSUES` Blocker 0 / Major 2)을 거쳤다. 본 v4.3.2 개정은 PART A·PART B의 핵심 수학적 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 무작위화 상한 2/10!)을 바꾸지 않으며, `referee_v42.export_check`의 `match == True`·`public_submission_sha256`·`ibm_job_id` 강제(`V7-L2-M1`), 모든 `--public-file`의 `$WS`/`$INST` 외부·하드링크 거부(`V7-L2-N1`), 동결 시점 사실에 맞는 검증 시제(`V7-L3-M1`), §A6 번호 정리(`V7-L1-N1`), `dupblock_B.json` 시점 정정(`V7-L1-N2`), 교차 모델 보고 문장 틀(`V7-L3-N1`), v4.3.2 고정 해시를 정합하게 기록한다. v4.3/v4.3.1/v4.3.2 판에 대한 Fable 5.2 Max 재검토와 사람 검토는 없으며(Claude 주간 한도), 본 동결 v4.3.2 판은 동결 후 별도 독립 세션(Antigravity / Gemini 4)이 V-eval8에서 재검증·재감사할 예정이다.
- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서), 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5)(v4.3 탐침 F8·무결성·σ 위생·단일 패키지·`NOT COMPUTED`), 결정 H-D8a(v4.3.1), 결정 H-D8b(v4.3.2 `V7-L2-M1`·`V7-L3-M1`·Nit 완결 패치)의 이론 보충 문서다.
- 등록 고정 조건: 표적 데이터 전에 v4.3.2 동결 등록(`w17_campaign_v4_3_2/campaign_v4_3_2.json`)이 이 파일의 sha256을 `theory.supplement`에 고정한다(기존 동결 `w14_campaign_v4_2/campaign_v4_2.json`, `w15_campaign_v4_3/campaign_v4_3.json`, `w16_campaign_v4_3_1/campaign_v4_3_1.json` 및 각 이론 문서는 불변 유지).
- 앞선 등록 개정 항목 (1)–(3)은 캠페인 v4.2·v4.3·v4.3.1 및 본 v4.3.2 단일 사용자 패키지 고정 사본(`w17_campaign_v4_3_2/USER_PACKAGE/rule/RULE_V42_NOTE.md` sha256 `166cc791…30c263`, `w17_campaign_v4_3_2/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`)에 반영되었다. 즉 (1) `theory.assumption`이 (A0.19)–(A0.23)의 형태를 쓰고, (2) 등록 `randomisation_statistic.null_hypothesis`와 `RULE_V42_NOTE.md`가 사영된 𝒵_dec(§B0) 위의 (H_σ)를 쓰며, (3) 등록 결과표와 `rule_v42_extras.py`가 "partial (DUPLICATE_KEY)" 표지를 낸다. 원본 `w14_campaign_v4_2/rule/`(v1)은 이력으로만 남아 있으며 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다(§0.3 "이름 대응").""",
    ),
    (
        "W02_sec03_core_result1_V7L3M1",
        """1. 가정 (C_τ)와 결정 경로 무결성 (INT) 아래에서 동결 캠페인 v4.1, v4.2, v4.3, v4.3.1의 키당 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다. 모든 표적에서 (C_τ)가 성립하면 캠페인 거짓 인증 확률은 9.0 × 10⁻⁶ 이하다(정리 A3.3, 정리 B0). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. v4.2/v4.3/v4.3.1의 (INT)는 C1(`referee_v42.check_decode`), F13(`s4g_referee.py refetch` + 공개 `submission_B.json`), 그리고 적재 시 검증 바이트 실행기(`verified_run.py`)로 구현되어 V-eval5/V-eval6/V-eval7 스텁·Aer 시험에서 확인되었다(실제 IBM 서버 검증 및 한 사람 모드 한계는 §A6 항목 15·§B5 참조).""",
        """1. 가정 (C_τ)와 결정 경로 무결성 (INT) 아래에서 동결 캠페인 v4.1, v4.2, v4.3, v4.3.1, v4.3.2의 키당 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다. 모든 표적에서 (C_τ)가 성립하면 캠페인 거짓 인증 확률은 9.0 × 10⁻⁶ 이하다(정리 A3.3, 정리 B0). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. v4.2~v4.3.2의 (INT)는 C1(`referee_v42.check_decode`), F13(`s4g_referee.py refetch` + 공개 `submission_B.json` 대조 + `referee_v42.export_check`의 `match == True`·`public_submission_sha256`·`ibm_job_id` 검증), 그리고 적재 시 검증 바이트 실행기(`verified_run.py`)로 구현되었다. 앞선 v4.2/v4.3/v4.3.1 사본은 V-eval5·V-eval6·V-eval7 스텁·Aer 시험을 거쳤고(V-eval7 AUDIT가 적발한 `export_check` fail-open 결함 `V7-L2-M1`을 본 v4.3.2에서 닫음), 본 v4.3.2 사본은 동결 전 통합 시험(`t_v432_unit.py` 67/67 및 리허설 `B44` 포함 41/41분기)을 통과해 동결 후 V-eval8 독립 재검증을 기다린다(실제 IBM 서버 검증 및 한 사람 모드 한계는 §A6 항목 15·§B5 참조).""",
    ),
    (
        "W03_sec03_name_mapping",
        """**이름 대응.** `w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md`(동결 고정 사본 sha256 `3ce41649…adc005`, v1 이력 원본 `w14_campaign_v4_2/rule/RULE_V42_NOTE.md`)의 보조정리 A1, A2, A3은 이 문서의 보조정리 B1.1, B1.2, B1.3이다. 그 문서의 보조정리 B2는 이 문서의 따름정리 B2.1이다. 그 문서의 정리 B는 이 문서의 정리 B2다. 이 문서의 보조정리 A1(근사 곱 법칙 상한)은 RULE_V42_NOTE의 보조정리 A1과 다른 것이다. 동결 등록이 고정한 `RULE_V42_NOTE.md`(`3ce41649…adc005`)와 `rule_v42_extras.py` v3(`19da1351…c173f5`)은 이 문서의 세 정정(규칙 (a) 뒤 인증 한정 및 J ∩ DUP 지운 거짓 1 공개, 사영된 𝒵_dec 위의 (H_σ), DUP 시 "partial (DUPLICATE_KEY)" 표지)을 이미 반영한다. v1 원본(`w14_campaign_v4_2/rule/`)과 이 문서가 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다.""",
        """**이름 대응.** `w17_campaign_v4_3_2/USER_PACKAGE/rule/RULE_V42_NOTE.md`(동결 고정 사본 sha256 `166cc791…30c263`, v1 이력 원본 `w14_campaign_v4_2/rule/RULE_V42_NOTE.md`)의 보조정리 A1, A2, A3은 이 문서의 보조정리 B1.1, B1.2, B1.3이다. 그 문서의 보조정리 B2는 이 문서의 따름정리 B2.1이다. 그 문서의 정리 B는 이 문서의 정리 B2다. 이 문서의 보조정리 A1(근사 곱 법칙 상한)은 RULE_V42_NOTE의 보조정리 A1과 다른 것이다. 동결 등록이 고정한 `RULE_V42_NOTE.md`(`166cc791…30c263`)와 `rule_v42_extras.py` v3(`19da1351…c173f5`)은 이 문서의 세 정정(규칙 (a) 뒤 인증 한정 및 J ∩ DUP 지운 거짓 1 공개, 사영된 𝒵_dec 위의 (H_σ), DUP 시 "partial (DUPLICATE_KEY)" 표지)을 이미 반영한다. v1 원본(`w14_campaign_v4_2/rule/`)과 이 문서가 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다.""",
    ),
    (
        "W04_secA04_L229_V7L1N3",
        """- Sub_B는 등록된 Job B 하나의 제출이다. 같은 태그의 IBM job이 여럿 생기면 v4.2 초안은 생성 시각이 가장 이른 것을 등록 job으로 삼는다(§B0.1). 두 번째 Job B 데이터의 분석은 (B3) 밖이다(§A3.1).""",
        """- Sub_B는 등록된 Job B 하나의 제출이다. 같은 태그의 IBM job이 여럿 생기면 동결 등록 v4.2–v4.3.2(`operator_chain.submission_rules.reconcile`)는 생성 시각이 가장 이른 것을 등록 job으로 삼는다(§B0.1). 두 번째 Job B 데이터의 분석은 (B3) 밖이다(§A3.1).""",
    ),
    (
        "W05_secA2_R306_L445_V7L1N3",
        """| R3-06 (reviews[3] Major) | 봉인 키 배정의 무작위화 상한(1/10!)과 중복 키 차단 규칙이 쓰이지 않는다. | 두 규칙은 v4.1 등록에 없다. 두 규칙은 v4.2 초안의 내용이다. 중복 키 차단은 (B1)–(B3)을 만족하는 막기 규칙이다(보조정리 B1.2). 무작위화 p-값은 결합 결과에 대한 설계 기반 진술이다. 그것은 키당 거짓 인증 상한이 아니다(정리 B2, §B3). | v4.1에는 없다. v4.2에서도 키당 상한은 그대로다(정리 B0). |""",
        """| R3-06 (reviews[3] Major) | 봉인 키 배정의 무작위화 상한(1/10!)과 중복 키 차단 규칙이 쓰이지 않는다. | 두 규칙은 v4.1 등록에 없다. 두 규칙은 동결 v4.2–v4.3.2 등록에 포함되었다. 중복 키 차단은 (B1)–(B3)을 만족하는 막기 규칙이다(보조정리 B1.2). 무작위화 p-값은 결합 결과에 대한 설계 기반 진술이다. 그것은 키당 거짓 인증 상한이 아니다(정리 B2, §B3). | v4.1에는 없다. v4.2–v4.3.2에서도 키당 상한은 그대로다(정리 B0). |""",
    ),
    (
        "W06_secA6_items13_to_18_V7L3M1_V7L1N1",
        """| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. 그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). v4.3.1 운영 안내서(`w16_campaign_v4_3_1/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`) §2·§9는 A·B 데이터 뒤의 같은 날 재시도를 두지 않으며, 소각된 인스턴스(SIGMA 개봉·Job B 제출·비공개 반환 자료 이탈; 같은 시도 내 `--record-burn` 포함)의 재사용을 `USE_LEDGER.jsonl`과 `s0_preflight`/`submit_job`으로 금지하고 실무 기본 원칙으로 시도마다 새 재블라인드 인스턴스를 쓰도록 안내한다(H-D8 (3), H-D8a, §B4 요구 3). 다른 창의 새 시도는 등록 `operator_chain.attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. 새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, 가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). | THEOREM_v4 명제 4b, `w16_campaign_v4_3_1/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §2·§9 |
| 14 | 사람 검토 없음 | 원문(`THEOREM.md`, `THEOREM_v4.md`, `THEOREM_v4_2.md`)은 Claude Opus 5.5 세션들이 작성·검토했고(V-theory42에 Fable 5.2 Max 1회차), v4.3/v4.3.1 개정(`THEOREM_v4_3.md`, `THEOREM_v4_3_1.md`) 및 V-eval6/V-eval7 검증은 별도 모델 계열인 Antigravity(Gemini 4)가 수행했다(교차 모델 AI 검증이나 사람 전문가 검토와 v4.3/v4.3.1 Fable 재검토는 없음). 두 "독립" 계산이 같은 SPEC 모형을 쓰면 모형 오류는 서로 잡지 못한다(H5 RESULTS §6 항목 6). | §0.1, `kf_gap/RECOMMENDATION.md` §4.1 항목 8, `verification/v_eval6/VERIFICATION.md` |
| 15 | 결정 경로 무결성 (INT) | (INT)는 세 부분이다(§A3.3). (INT-D2) 공개 뒤 decode 불변, (INT-D1) decode가 공개 샷 파일에 대한 고정 분석자의 출력, (INT-E) 공개 샷 파일이 등록 IBM job의 행이다. v4.1 고정 `referee_v41`은 셋 모두 확인하지 않으며 체인 R `committed()`가 (INT-D2)만 확인했다. v4.3.1 고정 단일 패키지(`w16_campaign_v4_3_1/USER_PACKAGE/`, 37파일) 체인은 (1) `protocol42/referee_v42.py`(`40aff31e…af7264`)의 `check_decode`(C1, 재현 포함)를 모든 판정과 봉인 열기 전에 두어 (INT-D1)과 (INT-D2)를 확인하고, (2) 심판의 다시 가져오기(`guide/ref/s4g_referee.py` `9b8427cd…f8f4e6` `refetch`, F13; `gate`/`final` 전 `refetch_<job>.json` 존재를 사전 강제하며 Job B는 `$WS`/`$INST` 바깥에 내려받은 공개 `submission_B.json`까지 `--public-file`로 대조 — H-D8a `L2-M2`)와 `referee_v42.export_check`로 등록 `ibm_job_id`의 결과를 다시 내보내 공개 샷 해시와 대조해 (INT-E)를 확인하며(운영자 로컬 파일은 신뢰 경로에서 빠지나, 한 사람 방식에서는 같은 계정이라는 한계가 남는다), (3) 검증 실행기 `guide/ref/verified_run.py`(`f446d536…3416e1`, `python -I -B -X pycache_prefix=<새 빈 0700 디렉터리>`)로 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`를 적재 시 등록 핀과 대조한 바이트에서만 컴파일·실행하고 패키지·작업 공간·분석자·인스턴스의 바이트코드·심볼릭 링크·비고정 파일을 거부한다. 단, "한 사람" 방식과 로컬 루트 오브 트러스트(`tools/check_user_package.py`와 `verified_run.py` 해시 사전 대조)의 절차적 전제는 남는다. | H8 RESULTS §3.3, `verification/v_eval5/VERIFICATION.md` §4.1 P4, `verification/v_eval6_parts/AUDIT/RESULTS.md` L2-M2, `w16_campaign_v4_3_1/integrate/RESULTS.md` |
| 16 | 제출 전 조건 G_A의 집행 | `referee_v41`은 감사 영수증과 사전 job START를 확인하지 않는다. 이 확인은 체인 R `s4d_submit.py`에 있다. 정리 A3.3은 Sub_B를 쓰므로 상한은 이것에 기대지 않는다. 그러나 G_A 밖에서 Job B가 제출되면 그때도 (C_τ)가 필요하다. 컴파일·전사·배치 결함은 데이터로 막을 수 없으므로 감사는 실제로 제출할 ISA 회로에 해야 한다. v4.1에서는 강화 ISA 감사 코드를 적재 시 대조하지 않았으나(H2 §6 항목 1), v4.2/v4.3/v4.3.1 C2(`hwlib.load_hardened`, `hwlib.py` `27d28037…9c80de`)는 등록 `hardware_package.hardened_audit.files`의 고정 7파일 중 필수 5종(`isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json`, `circuit_audit_w10.py`) 및 `kf_build.py`의 핀을 적재 시 대조하고 핵심 3종(`isa_audit.py`, `audit_config.json`, `circuit_audit_w10.py`)을 검증 바이트에서 직접 실행·파싱하며 나머지 2종(`common.py`, `kf_build.py`)은 `verified_run.py`의 빈 `pycache_prefix`와 `-I -B` 아래 해시 검증 뒤 적재한다. 또한 `verified_run.py`가 체인 R 전체와 `hwlib`·`protocol42`의 적재 시 바이트 무결성과 바이트코드 차단을 강제한다. | H8 RESULTS §7 조건 2, `verification/v_eval4_parts/H2/RESULTS.md` §6 항목 1, `verification/v_eval5_parts/H1H2/RESULTS.md` H2-c1, `verification/v_eval6_parts/AUDIT/RESULTS.md` L1-M2 |
| 17 | 모형 밖 국소 판독 판별기 고장 혼합과 현실 성공률 한계 (`REPORT_R9.md`) | R9 독립 강건성 연구(`research/r9_robustness/REPORT_R9.md`)는 SPEC 모형 밖의 구체적 반례를 확인했다. Job B의 단일 표적 PUB에서 정상 샷과 국소 판독 판별기 고장(`e01 ≥ 0.45`)이 혼합되면 클래스 (ii)와 `E_I` 보호가 동시에 깨져 키 1의 실제 거짓 인증이 심판까지 도달한다(v4.1 `1.65–13.95%`, v4.2/v4.3/v4.3.1 규칙 (a) 중복 키 차단 뒤에도 `0.20–0.80%` 잔여 거짓 인증). 이 현상은 (C_τ) 밖이므로 9.0 × 10⁻⁷ 상한이 덮지 못한다. 한편 결맞음(CP)·크로스토크·장치 편차 실패는 모두 거짓 인증 0(안전 실패)이지만, R9 모형 기반 IBM Heron r2 첫 시도 성공률 추정을 선별일 ~65–85%, 통상 비선별일 ~35–65%, 악조건일 <5–30%로 낮추며 현재 보정 사전 job은 CP와 크로스토크에 맹점이 있다. | `research/r9_robustness/REPORT_R9.md`, `verification/v_eval6_parts/AUDIT/RESULTS.md` L3-M1 |
| 17 | 레지스터에 의존하는 기제(판독 크로스토크 M7, Stark 위상 M8) | KF 레지스터가 모두 0인 기저 상태이므로 KF와 KF-G는 이 기제를 원리적으로 보지 못한다. 사전 job의 판정 규칙에는 크로스토크 문턱이 없다. 클래스 (ii)는 모의에서 κ ≤ 3 × 10⁻², θ ≤ 0.3 rad, 레지스터 → 제어 한 방향 모형에서만 확인했다. KAT와 카나리아만 남는다. | `kf_gap/physics/RESULTS.md` §0 항목 3–4, §1 표, §7 항목 3 |""",
        """| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. 그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). v4.3.2 운영 안내서(`w17_campaign_v4_3_2/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`) §2·§9는 A·B 데이터 뒤의 같은 날 재시도를 두지 않으며, 소각된 인스턴스(SIGMA 개봉·Job B 제출·비공개 반환 자료 이탈; 같은 시도 내 `--record-burn` 포함)의 재사용을 `USE_LEDGER.jsonl`과 `s0_preflight`/`submit_job`으로 금지하고 실무 기본 원칙으로 시도마다 새 재블라인드 인스턴스를 쓰도록 안내한다(H-D8 (3), H-D8a, H-D8b, §B4 요구 3). 다른 창의 새 시도는 등록 `operator_chain.attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. 새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, 가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). | THEOREM_v4 명제 4b, `w17_campaign_v4_3_2/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §2·§9 |
| 14 | 사람 검토 없음 | 원문(`THEOREM.md`, `THEOREM_v4.md`, `THEOREM_v4_2.md`)은 Claude Opus 5.5 세션들이 작성·검토했고(V-theory42에 Fable 5.2 Max 1회차), v4.3/v4.3.1 개정(`THEOREM_v4_3.md`, `THEOREM_v4_3_1.md`)과 V-eval6/V-eval7 검증은 별도 모델 계열인 Antigravity(Gemini 4)가 수행했으며, 본 v4.3.2 개정(`THEOREM_v4_3_2.md`)은 동결 후 V-eval8 독립 검증을 기다린다(교차 모델 AI 검증이나 사람 전문가 검토와 v4.3/v4.3.1/v4.3.2 Fable 재검토는 없음). 두 "독립" 계산이 같은 SPEC 모형을 쓰면 모형 오류는 서로 잡지 못한다(H5 RESULTS §6 항목 6). | §0.1, `kf_gap/RECOMMENDATION.md` §4.1 항목 8, `verification/v_eval6/VERIFICATION.md`, `verification/v_eval7/VERIFICATION.md` |
| 15 | 결정 경로 무결성 (INT) | (INT)는 세 부분이다(§A3.3). (INT-D2) 공개 뒤 decode 불변, (INT-D1) decode가 공개 샷 파일에 대한 고정 분석자의 출력, (INT-E) 공개 샷 파일이 등록 IBM job의 행이다. v4.1 고정 `referee_v41`은 셋 모두 확인하지 않으며 체인 R `committed()`가 (INT-D2)만 확인했다. v4.3.2 고정 단일 패키지(`w17_campaign_v4_3_2/USER_PACKAGE/`, 37파일) 체인은 (1) `protocol42/referee_v42.py`(`8d4777f5…0f6e4f`)의 `check_decode`(C1, 재현 포함)를 모든 판정과 봉인 열기 전에 두어 (INT-D1)과 (INT-D2)를 확인하고, (2) 심판의 다시 가져오기(`guide/ref/s4g_referee.py` `e009b1e5…0d4d23` `refetch`, F13; 모든 `--public-file`에 `$WS`/`$INST` 외부 및 `os.path.samefile` 하드링크 거부를 적용하며 `gate`/`final` 전 `refetch_<job>.json` 존재를 사전 강제 — H-D8a `L2-M2`, H-D8b `V7-L2-N1`)와 `referee_v42.export_check`(`refetch["match"] is True`, `public_submission_sha256` 일치, `sub["ibm_job_id"] == refetch["ibm_job_id"]`를 강제해 실패한 `refetch`나 재조회 후 교체에서도 SIGMA를 열지 않음 — H-D8b `V7-L2-M1`)로 등록 `ibm_job_id`의 결과를 다시 내보내 공개 샷 해시와 대조해 (INT-E)를 확인하며(운영자 로컬 파일은 신뢰 경로에서 빠지나, 한 사람 방식에서는 같은 계정이라는 한계가 남는다), (3) 검증 실행기 `guide/ref/verified_run.py`(`a6689985…cf42ef`, `python -I -B -X pycache_prefix=<새 빈 0700 디렉터리>`)로 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`를 적재 시 등록 핀과 대조한 바이트에서만 컴파일·실행하고 패키지·작업 공간·분석자·인스턴스의 바이트코드·심볼릭 링크·비고정 파일을 거부한다. 단, "한 사람" 방식과 로컬 루트 오브 트러스트(`tools/check_user_package.py`와 `verified_run.py` 해시 사전 대조)의 절차적 전제는 남는다. | H8 RESULTS §3.3, `verification/v_eval5/VERIFICATION.md` §4.1 P4, `verification/v_eval6_parts/AUDIT/RESULTS.md` L2-M2, `verification/v_eval7_parts/AUDIT/RESULTS.md` V7-L2-M1/N1, `w17_campaign_v4_3_2/integrate/RESULTS.md` |
| 16 | 제출 전 조건 G_A의 집행 | `referee_v41`은 감사 영수증과 사전 job START를 확인하지 않는다. 이 확인은 체인 R `s4d_submit.py`에 있다. 정리 A3.3은 Sub_B를 쓰므로 상한은 이것에 기대지 않는다. 그러나 G_A 밖에서 Job B가 제출되면 그때도 (C_τ)가 필요하다. 컴파일·전사·배치 결함은 데이터로 막을 수 없으므로 감사는 실제로 제출할 ISA 회로에 해야 한다. v4.1에서는 강화 ISA 감사 코드를 적재 시 대조하지 않았으나(H2 §6 항목 1), v4.2~v4.3.2 C2(`hwlib.load_hardened`, `hwlib.py` `ab363989…db4abb`)는 등록 `hardware_package.hardened_audit.files`의 고정 7파일 중 필수 5종(`isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json`, `circuit_audit_w10.py`) 및 `kf_build.py`의 핀을 적재 시 대조하고 핵심 3종(`isa_audit.py`, `audit_config.json`, `circuit_audit_w10.py`)을 검증 바이트에서 직접 실행·파싱하며 나머지 2종(`common.py`, `kf_build.py`)은 `verified_run.py`의 빈 `pycache_prefix`와 `-I -B` 아래 해시 검증 뒤 적재한다. 또한 `verified_run.py`가 체인 R 전체와 `hwlib`·`protocol42`의 적재 시 바이트 무결성과 바이트코드 차단을 강제한다. | H8 RESULTS §7 조건 2, `verification/v_eval4_parts/H2/RESULTS.md` §6 항목 1, `verification/v_eval5_parts/H1H2/RESULTS.md` H2-c1, `verification/v_eval6_parts/AUDIT/RESULTS.md` L1-M2 |
| 17 | 모형 밖 국소 판독 판별기 고장 혼합과 현실 성공률 한계 (`REPORT_R9.md`) | R9 독립 강건성 연구(`research/r9_robustness/REPORT_R9.md`)는 SPEC 모형 밖의 구체적 반례를 확인했다. Job B의 단일 표적 PUB에서 정상 샷과 국소 판독 판별기 고장(`e01 ≥ 0.45`)이 혼합되면 클래스 (ii)와 `E_I` 보호가 동시에 깨져 키 1의 실제 거짓 인증이 심판까지 도달한다(v4.1 `1.65–13.95%`, v4.2~v4.3.2 규칙 (a) 중복 키 차단 뒤에도 `0.20–0.80%` 잔여 거짓 인증). 이 현상은 (C_τ) 밖이므로 9.0 × 10⁻⁷ 상한이 덮지 못한다. 한편 결맞음(CP)·크로스토크·장치 편차 실패는 모두 거짓 인증 0(안전 실패)이지만, R9 모형 기반 IBM Heron r2 첫 시도 성공률 추정을 선별일 ~65–85%, 통상 비선별일 ~35–65%, 악조건일 <5–30%로 낮추며 현재 보정 사전 job은 CP와 크로스토크에 맹점이 있다. | `research/r9_robustness/REPORT_R9.md`, `verification/v_eval6_parts/AUDIT/RESULTS.md` L3-M1 |
| 18 | 레지스터에 의존하는 기제(판독 크로스토크 M7, Stark 위상 M8) | KF 레지스터가 모두 0인 기저 상태이므로 KF와 KF-G는 이 기제를 원리적으로 보지 못한다. 사전 job의 판정 규칙에는 크로스토크 문턱이 없다. 클래스 (ii)는 모의에서 κ ≤ 3 × 10⁻², θ ≤ 0.3 rad, 레지스터 → 제어 한 방향 모형에서만 확인했다. KAT와 카나리아만 남는다. | `kf_gap/physics/RESULTS.md` §0 항목 3–4, §1 표, §7 항목 3 |""",
    ),
    (
        "W07_partB_header",
        """## PART B. 캠페인 v4.2/v4.3/v4.3.1 추가 요소: 키당 상한, 탐침 F8, 중복 키 차단, 무작위화 정리, 보고, 재블라인드

- 이 PART는 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5), 결정 H-D8a(v4.3.1)의 이론 부분이다.
- 규칙의 정의와 코드는 v4.3.1 단일 사용자 패키지 고정 사본 `w16_campaign_v4_3_1/USER_PACKAGE/rule/`에 있다(`RULE_V42_NOTE.md` sha256 `3ce41649…adc005`, `rule_v42_extras.py` v3 sha256 `19da1351…c173f5`; 이력 원본 v1 `w14_campaign_v4_2/rule/` `4857ba1e…203a` / `62f4793d…43fe`, v4.2 고정 v2 `d955b7a2…32a7`, v4.3 고정 `8e6b14ff…3835e1`에서 계승). 이 PART는 그 정의를 따른다.""",
        """## PART B. 캠페인 v4.2/v4.3/v4.3.1/v4.3.2 추가 요소: 키당 상한, 탐침 F8, 중복 키 차단, 무작위화 정리, 보고, 재블라인드

- 이 PART는 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5), 결정 H-D8a(v4.3.1), 결정 H-D8b(v4.3.2)의 이론 부분이다.
- 규칙의 정의와 코드는 v4.3.2 단일 사용자 패키지 고정 사본 `w17_campaign_v4_3_2/USER_PACKAGE/rule/`에 있다(`RULE_V42_NOTE.md` sha256 `166cc791…30c263`, `rule_v42_extras.py` v3 sha256 `19da1351…c173f5`; 이력 원본 v1 `w14_campaign_v4_2/rule/` `4857ba1e…203a` / `62f4793d…43fe`, v4.2 고정 v2 `d955b7a2…32a7`, v4.3 고정 `8e6b14ff…3835e1`, v4.3.1 고정 `3ce41649…adc005`에서 계승). 이 PART는 그 정의를 따른다.""",
    ),
    (
        "W08_secB0_commitments_Rep_L829_V7L1N2",
        """- 사영 1의 이유: v4.2 판 2 및 v4.3/v4.3.1 파생 등록은 4개의 솔트·씨앗 약속값(`sigma_commitment_sha256`, `psi_commitment_sha256`, `operator_manifest_commitment_sha256`, `job_b_pub_order_commitment_sha256`)을 담는다(구 v1 단일 필드 `sealed_map_commitment_sha256`은 `derive_check.py`에서 금지됨). 그래서 파생 등록의 sha256은 (σ, 솔트)의 결정적 함수이고, 그 값이 decode 입력, 제출 기록, KF-G 파일에 들어간다. 사영하지 않으면 (H_σ)는 하드웨어와 무관하게 정보 이론적으로 거짓이다. 그 값의 은닉은 계산적일 뿐이다.
- 사영 2: 제출 기록은 `operator_v41.submission_record`의 항목(등록 ID, 제출 ID, 반환 메타데이터 ID, IBM job id)만이다. PART A의 O_B와 달리 제출한 ISA 파일은 들어가지 않는다. ISA 파일은 σ를 드러낸다.
- 𝒵_dec에는 σ, 봉인 사상, 봉인 사상의 약속값(σ-약속값), 봉인을 연 뒤의 자료가 들어가지 않는다.
- φ와 ψ는 다이제스트를 같음 검사에만 쓴다. 그래서 φ와 ψ는 사영된 𝒵_dec의 함수다. 이것은 코드 읽기에 기댄 진술이고 정리가 아니다.
- C ∈ (K ∪ {0})^I는 v4.1 판정 경로(규칙 S v3, 순서 가드, 끊긴 job 규칙)가 표적마다 낸 인증 키다. 이 키는 decode에서 읽는다(`certified_keys_from_decode`). C_t = 0은 인증 없음이다. Rep 위에서 C_t = K^{v4.1}_t이고, 일반적으로 K^{v4.1}_t = 1_Rep·C_t다. 규칙 (a)는 유효성이 정해지기 전에(preseal) C로 계산한다.
- Rep은 보고 사건이다. v4.1에서는 관문이 RUN_B이고 Job B가 VALID인 사건이다. v4.2/v4.3/v4.3.1에서는 여기에 Job A·Job B의 decode 무결성 C1 통과와 내보내기 충실도 F13(`s4g_referee.py refetch`, v4.3.1에서는 공개 `submission_B.json` 대조 포함) 통과가 더해진다(`referee_v42.gate`, `unseal`의 PSI 단계). v4.3/v4.3.1의 G_A에는 재보정된 P1 탐침 규칙 F8(6개 정확 정수 통계량 `first_1/0`, `pooled_0/1`, `fresh_0/1`과 모의 영역 모서리 합성곱 문턱, `sim_region` `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs`)을 포함한 F1–F12 통과와 보정 사전 job(`prejob_v431.py`) START도 든다. 이 추가 조건은 모두 𝒵_dec와 F_0의 함수(표적 데이터 전 또는 PSI-전용 차단)이므로 어떤 상한도 바꾸지 않는다.
- **SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA` 분기 (`referee_v42.py` `unseal`):** Rep은 반드시 PSI 단계(`𝒵_dec`)에서만 확정된다. `unseal`에서 SIGMA를 연 뒤 `audit_binding != σ`가 발견되면(`AUDIT_BINDING_NOT_SIGMA`) 코드는 `outcome = "no-conclusion"`, `p = "NOT COMPUTED"`를 반환해 보고와 p 주장을 억제한다. Rep을 `{binding = σ}`로 조건부화하지 않으므로(차단·비계산만 수행), 정리 B0(키당 `9.0 × 10⁻⁷`)와 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α`가 모두 보존된다.
- 판정 경로는 등록된 고정 코드다. 이 성질을 (FIX)로 쓴다.

C = φ(𝒵_dec),  1_Rep = ψ(𝒵_dec)  (φ, ψ는 등록된 결정적 함수)   **(B0.1)**

- v4.1 고정 코드에서는 `gate_decision_v41`과 `job_b_validity_v41`이 `referee_kat` → `load_sealed`로 단일 봉인 사상 파일을 읽었다. v4.2/v4.3 체인(고침 F9)은 봉인을 PSI(`referee_psi/psi_map.json`, S₀: KAT 키·KF·순서 씨앗)와 SIGMA(`referee_sigma/sigma_map.json`, 표적 키)로 나누어, 관문(`gate`)·유효성·감사·순서 도구는 PSI만 읽고 SIGMA는 모든 decode 약속값과 중복 키 차단이 공개된 뒤 `s4g_referee.py final`에서만 연다(`hwlib.load_sigma_checked`). 따라서 ψ는 값뿐 아니라 파일 접근에서도 S₀만 읽는다(V-eval5 H2-d: SIGMA chmod 000에서 final 전 52/52 단계 통과).""",
        """- 사영 1의 이유: v4.2 판 2 및 v4.3~v4.3.2 파생 등록은 4개의 솔트·씨앗 약속값(`sigma_commitment_sha256`, `psi_commitment_sha256`, `operator_manifest_commitment_sha256`, `job_b_pub_order_commitment_sha256`)을 담는다(구 v1 단일 필드 `sealed_map_commitment_sha256`은 `derive_check.py`에서 금지됨). 그래서 파생 등록의 sha256은 (σ, 솔트)의 결정적 함수이고, 그 값이 decode 입력, 제출 기록, KF-G 파일에 들어간다. 사영하지 않으면 (H_σ)는 하드웨어와 무관하게 정보 이론적으로 거짓이다. 그 값의 은닉은 계산적일 뿐이다.
- 사영 2: 제출 기록은 `operator_v41.submission_record`의 항목(등록 ID, 제출 ID, 반환 메타데이터 ID, IBM job id)만이다. PART A의 O_B와 달리 제출한 ISA 파일은 들어가지 않는다. ISA 파일은 σ를 드러낸다.
- 𝒵_dec에는 σ, 봉인 사상, 봉인 사상의 약속값(σ-약속값), 봉인을 연 뒤의 자료가 들어가지 않는다.
- φ와 ψ는 다이제스트를 같음 검사에만 쓴다. 그래서 φ와 ψ는 사영된 𝒵_dec의 함수다. 이것은 코드 읽기에 기댄 진술이고 정리가 아니다.
- C ∈ (K ∪ {0})^I는 v4.1 판정 경로(규칙 S v3, 순서 가드, 끊긴 job 규칙)가 표적마다 낸 인증 키다. 이 키는 decode에서 읽는다(`certified_keys_from_decode`). C_t = 0은 인증 없음이다. Rep 위에서 C_t = K^{v4.1}_t이고, 일반적으로 K^{v4.1}_t = 1_Rep·C_t다. 규칙 (a)는 유효성이 정해지기 전에(preseal) C로 계산한다.
- Rep은 보고 사건이다. v4.1에서는 관문이 RUN_B이고 Job B가 VALID인 사건이다. v4.2~v4.3.2에서는 여기에 Job A·Job B의 decode 무결성 C1 통과와 내보내기 충실도 F13(`s4g_referee.py refetch` + 공개 `submission_B.json` 대조 + v4.3.2 `referee_v42.export_check`의 `match == True`·`public_submission_sha256`·`ibm_job_id` 검증) 통과가 더해진다(`referee_v42.gate`, `unseal`의 PSI 단계). v4.3~v4.3.2의 G_A에는 재보정된 P1 탐침 규칙 F8(6개 정확 정수 통계량 `first_1/0`, `pooled_0/1`, `fresh_0/1`과 모의 영역 모서리 합성곱 문턱, `sim_region` `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs`)을 포함한 F1–F12 통과와 보정 사전 job(`prejob_v431.py`) START도 든다. 이 추가 조건은 모두 𝒵_dec와 F_0의 함수(표적 데이터 전 또는 PSI-전용 차단)이므로 어떤 상한도 바꾸지 않는다.
- **SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA` 분기 (`referee_v42.py` `unseal`):** Rep은 반드시 PSI 단계(`𝒵_dec`)에서만 확정된다. `unseal`에서 SIGMA를 연 뒤 `audit_binding != σ`가 발견되면(`AUDIT_BINDING_NOT_SIGMA`) 코드는 `outcome = "no-conclusion"`, `p = "NOT COMPUTED"`를 반환해 보고와 p 주장을 억제한다. Rep을 `{binding = σ}`로 조건부화하지 않으므로(차단·비계산만 수행), 정리 B0(키당 `9.0 × 10⁻⁷`)와 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α`가 모두 보존된다.
- 판정 경로는 등록된 고정 코드다. 이 성질을 (FIX)로 쓴다.

C = φ(𝒵_dec),  1_Rep = ψ(𝒵_dec)  (φ, ψ는 등록된 결정적 함수)   **(B0.1)**

- v4.1 고정 코드에서는 `gate_decision_v41`과 `job_b_validity_v41`이 `referee_kat` → `load_sealed`로 단일 봉인 사상 파일을 읽었다. v4.2~v4.3.2 체인(고침 F9, H-D8a `L1-N4`, H-D8b `V7-L2-M1`)은 봉인을 PSI(`referee_psi/psi_map.json`, S₀: KAT 키·KF·순서 씨앗)와 SIGMA(`referee_sigma/sigma_map.json`, 표적 키)로 나누어, 관문(`gate`)·유효성·감사·순서 도구는 PSI만 읽고 SIGMA는 모든 decode 약속값이 공개되고 `s4g_referee.py final`이 공개 `decode_B`에서 `publish/dupblock_B.json`을 기록한 뒤(그리고 C1·F13·PSI 유효성 통과로 Rep이 성립한 경우에만) `final` 안에서 연다(`hwlib.load_sigma_checked`; 이후 사용자는 `dupblock_B.json`을 `outcome.json`과 함께 공개한다). 따라서 ψ는 값뿐 아니라 파일 접근에서도 S₀만 읽는다(V-eval5 H2-d: SIGMA chmod 000에서 final 전 52/52 단계 통과).""",
    ),
    (
        "W09_secB01_table",
        """#### B0.1 v4.2/v4.3/v4.3.1이 v4.1에 더하는 것과 키당 상한

동결 캠페인 v4.2·v4.3·v4.3.1의 추가 요소를 보조정리 A3.1의 조건으로 점검한다(v4.3.1 동결 등록 `w16_campaign_v4_3_1/campaign_v4_3_1.json` 기준).

| 요소 (근거) | 결과 | (B2) | (B3) | 비고 |
|:--|:--|:--|:--|:--|
| P1 탐침 F8 재설계 및 `sim_region` 내림 (H-D8 (1)) | 6개 정확 정수 통계량(`first_1/0`, `pooled_0/1`, `fresh_0/1`) 문턱 초과 시 `DO_NOT_START`(또는 배치 권고); `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs` | 예 | 예 | 단일 큐비트 키 무관 회로(`PRB_PAT` 512샷 + `PRB_PATC` 1,024샷)로 표적 데이터 전에만 실행되어 엄밀히 F_0-가측이고 차단 전용이다. 정확 합성곱 보정(모서리 오정지 상한 0.00910 ≤ 0.01)으로 정리 A3.3·B0의 `b = 9.0 × 10⁻⁷`을 바꾸지 않는다 |
| 규칙 (a) 중복 키 차단 (H-D7 (3)) | BLOCKED_DUPLICATE | 예 (B1.5) | 예. 재분석 없음 | §B1 |
| 규칙 (b) 무작위화 p-값 (H-D7 (3), H-D8 (5)) | 보고만 한다(예외 시 `NOT COMPUTED`) | 예. 키를 바꾸지 않음 | 예 | §B2, §B3 |
| caps (H-D7 (2), H-D8a): PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s | cap에 끊기거나 상한 초과 시 NOT_ANALYZED·결론 없음·거부 | 예 | 예 | 탐침과 PRE(`prejob_v431.py`)는 표적 데이터 전이고 F_0에 든다. `budget_v42.py`는 위조 `submitted_cap > registered_cap` 및 비유한 값도 직접 거부·클램프한다(`H4-F1`) |
| decode 무결성 C1·내보내기 충실도 F13·코드 무결성 (H-D7 (1), H-D8 (2), H-D8a) | 실패하면 그 job은 판정 없음, 결론 없음 또는 실행 거부 | 예 | 예. 같은 표적 데이터를 같은 사상으로 다시 계산하고 막기만 한다 | C1(`referee_v42.check_decode`)은 (INT-D1)·(INT-D2)를, F13(`s4g_referee.py refetch` + 공개 `submission_B.json` 대조)은 (INT-E)를 확인한다(한 사람 방식에서는 같은 계정, §A6 항목 15). `verified_run.py`는 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`의 적재 시 핀 검증과 바이트코드 차단을 강제한다. C1 재현 비교는 약속값 전체를 비교하므로 분석자와 심판의 numpy·BLAS 빌드와 플랫폼이 같아야 한다 |""",
        """#### B0.1 v4.2/v4.3/v4.3.1/v4.3.2가 v4.1에 더하는 것과 키당 상한

동결 캠페인 v4.2·v4.3·v4.3.1·v4.3.2의 추가 요소를 보조정리 A3.1의 조건으로 점검한다(v4.3.2 동결 등록 `w17_campaign_v4_3_2/campaign_v4_3_2.json` 기준).

| 요소 (근거) | 결과 | (B2) | (B3) | 비고 |
|:--|:--|:--|:--|:--|
| P1 탐침 F8 재설계 및 `sim_region` 내림 (H-D8 (1)) | 6개 정확 정수 통계량(`first_1/0`, `pooled_0/1`, `fresh_0/1`) 문턱 초과 시 `DO_NOT_START`(또는 배치 권고); `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs` | 예 | 예 | 단일 큐비트 키 무관 회로(`PRB_PAT` 512샷 + `PRB_PATC` 1,024샷)로 표적 데이터 전에만 실행되어 엄밀히 F_0-가측이고 차단 전용이다. 정확 합성곱 보정(모서리 오정지 상한 0.00910 ≤ 0.01)으로 정리 A3.3·B0의 `b = 9.0 × 10⁻⁷`을 바꾸지 않는다 |
| 규칙 (a) 중복 키 차단 (H-D7 (3)) | BLOCKED_DUPLICATE | 예 (B1.5) | 예. 재분석 없음 | §B1 |
| 규칙 (b) 무작위화 p-값 (H-D7 (3), H-D8 (5)) | 보고만 한다(예외 시 `NOT COMPUTED`) | 예. 키를 바꾸지 않음 | 예 | §B2, §B3 |
| caps (H-D7 (2), H-D8a): PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s | cap에 끊기거나 상한 초과 시 NOT_ANALYZED·결론 없음·거부 | 예 | 예 | 탐침과 PRE(`prejob_v431.py`)는 표적 데이터 전이고 F_0에 든다. `budget_v42.py`는 위조 `submitted_cap > registered_cap` 및 비유한 값도 직접 거부·클램프한다(`H4-F1`) |
| decode 무결성 C1·내보내기 충실도 F13·코드 무결성 (H-D7 (1), H-D8 (2), H-D8a, H-D8b) | 실패하면 그 job은 판정 없음, 결론 없음 또는 실행 거부 | 예 | 예. 같은 표적 데이터를 같은 사상으로 다시 계산하고 막기만 한다 | C1(`referee_v42.check_decode`)은 (INT-D1)·(INT-D2)를, F13(`s4g_referee.py refetch` + 공개 `submission_B.json` 대조 + `referee_v42.export_check`의 `match == True`·`public_submission_sha256`·`ibm_job_id` 강제, `V7-L2-M1`)은 (INT-E)를 확인한다(한 사람 방식에서는 같은 계정, §A6 항목 15). `verified_run.py`는 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`의 적재 시 핀 검증과 바이트코드 차단을 강제한다. C1 재현 비교는 약속값 전체를 비교하므로 분석자와 심판의 numpy·BLAS 빌드와 플랫폼이 같아야 한다 |""",
    ),
    (
        "W10_secB2_refs",
        """- 아래 계산과 정리 B2는 중복이 있는 c에도 성립한다. 그래서 C에도 쓸 수 있다. 어느 쪽을 쓸지는 데이터 전에 하나로 정한다. 동결 등록(v4.2/v4.3/v4.3.1)은 C′를 쓴다.""",
        """- 아래 계산과 정리 B2는 중복이 있는 c에도 성립한다. 그래서 C에도 쓸 수 있다. 어느 쪽을 쓸지는 데이터 전에 하나로 정한다. 동결 등록(v4.2~v4.3.2)은 C′를 쓴다.""",
    ),
    (
        "W11_secB2_L1100",
        """- 이력상 초기 초안 조각(`campaign_v4_2_rule_fragment.json`)은 귀무를 "S₀가 주어졌을 때 모든 캠페인 데이터의 결합 법칙이 σ에 의존하지 않는다"로 적었으나, 동결 등록(v4.2/v4.3/v4.3.1)의 `randomisation_statistic.null_hypothesis`는 이미 사영된 𝒵_dec 위의 (B2.15) 형태로 고쳐져 있다(§0.1). σ와 S₀가 독립이면(보조정리 B4.1과 §B4 요구 5) 두 형태는 동치다.""",
        """- 이력상 초기 초안 조각(`campaign_v4_2_rule_fragment.json`)은 귀무를 "S₀가 주어졌을 때 모든 캠페인 데이터의 결합 법칙이 σ에 의존하지 않는다"로 적었으나, 동결 등록(v4.2~v4.3.2)의 `randomisation_statistic.null_hypothesis`는 이미 사영된 𝒵_dec 위의 (B2.15) 형태로 고쳐져 있다(§0.1). σ와 S₀가 독립이면(보조정리 B4.1과 §B4 요구 5) 두 형태는 동치다.""",
    ),
    (
        "W12_secB2_kat_path",
        """   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` `outputs.operator`, kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. 이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다.""",
        """   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`w17_campaign_v4_3_2/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` `outputs.operator`, kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. 이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다.""",
    ),
    (
        "W13_secB3_item3",
        """3. 계산은 두 방법((B2.6)의 루크 다항식, (B2.7)의 영구식)이 같고 합이 10!일 때만 값을 낸다. 아니면 p를 "NOT COMPUTED"(계산 안 됨)로 적고 아무것도 주장하지 않는다. v4.3.1 고정 코드(`w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`, `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py` sha256 `40aff31e…af7264`)는 이 규칙을 이중으로 강제한다.""",
        """3. 계산은 두 방법((B2.6)의 루크 다항식, (B2.7)의 영구식)이 같고 합이 10!일 때만 값을 낸다. 아니면 p를 "NOT COMPUTED"(계산 안 됨)로 적고 아무것도 주장하지 않는다. v4.3.2 고정 코드(`w17_campaign_v4_3_2/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`, `w17_campaign_v4_3_2/USER_PACKAGE/protocol42/referee_v42.py` sha256 `8d4777f5…0f6e4f`)는 이 규칙을 이중으로 강제한다.""",
    ),
    (
        "W14_secB3_item7",
        """7. p는 Rep의 모든 캠페인(성공, 부분, 거짓 인증 실패, 규칙 (a) 뒤 인증이 남지 않은 결론 없음)에서 계산한다. 인증이 남지 않으면 p = 1이다. Rep 밖(관문 STOP, 무효, 끊김, 거부, A나 B의 C1 decode 무결성 실패, F13 내보내기 충실도 `refetch`·공개 `submission_B.json` 대조 실패)에서는 계산하지 않으며(이 경우 v4.3.1 `referee_v42.unseal`은 SIGMA를 열지 않는다), Rep 안에서 SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA`(`audit_binding != σ`)가 발견된 경우에도 `outcome = "no-conclusion"`, `p = "NOT COMPUTED"`로 억제한다(Rep을 `{binding = σ}`로 조건부화하지 않으므로 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α` 유지). 이는 동결 등록 `randomisation_statistic.computed_by`와 일치한다.""",
        """7. p는 Rep의 모든 캠페인(성공, 부분, 거짓 인증 실패, 규칙 (a) 뒤 인증이 남지 않은 결론 없음)에서 계산한다. 인증이 남지 않으면 p = 1이다. Rep 밖(관문 STOP, 무효, 끊김, 거부, A나 B의 C1 decode 무결성 실패, F13 내보내기 충실도 `refetch`·`match`·공개 `submission_B.json` 대조 실패)에서는 계산하지 않으며(이 경우 v4.3.2 `referee_v42.unseal`은 SIGMA를 열지 않는다), Rep 안에서 SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA`(`audit_binding != σ`)가 발견된 경우에도 `outcome = "no-conclusion"`, `p = "NOT COMPUTED"`로 억제한다(Rep을 `{binding = σ}`로 조건부화하지 않으므로 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α` 유지). 이는 동결 등록 `randomisation_statistic.computed_by` 및 `outcome_table.campaign.no-conclusion`과 일치한다.""",
    ),
    (
        "W15_secB3_template_V7L3N1",
        """- 모든 틀(성공, 부분, J)에 다음 문장을 함께 싣고 §A6을 인용한다. "(C_τ)는 하드웨어 법칙에 대한 가정이고 확인할 수 없다. KAT PASS는 이 가정을 세우지 않는다. 이 가정 밖의 알려진 실패(표적에만 걸리는 키 무관 잡음, 회로에 묶인 잡음, 슬롯에 묶인 잡음)는 모의에서 거짓 인증을 냈다(§A6. C2는 v4.2에서도 2,816/4,000). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. 수치는 모형 안의 진술이다. 이론과 코드는 같은 모델이 쓰고 확인했고 사람 검토는 없다." """,
        """- 모든 틀(성공, 부분, J)에 다음 문장을 함께 싣고 §A6을 인용한다. "(C_τ)는 하드웨어 법칙에 대한 가정이고 확인할 수 없다. KAT PASS는 이 가정을 세우지 않는다. 이 가정 밖의 알려진 실패(표적에만 걸리는 키 무관 잡음, 회로에 묶인 잡음, 슬롯에 묶인 잡음, 및 국소 판독 판별기 고장 혼합 e01 ≥ 0.45)는 모의에서 거짓 인증을 냈다(§A6 항목 17; C2는 v4.2에서도 2,816/4,000). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. 수치는 모형 안의 진술이다. 이론 원문(v4.2)과 초기 코드는 Claude Opus 5.5가 작성·검토했고 v4.3/v4.3.1/v4.3.2 개정과 후속 독립 검증은 Antigravity(Gemini 4)가 교차 모델로 수행했으며, v4.3 이후 Fable 5.2 Max 재검토와 사람 전문가 검토는 없다." """,
    ),
    (
        "W16_secB4_tools",
        """- v4.x용 도구는 이력상 세 단계가 있다(결정 H-D7 (4), H-D8 (2)·(3)·(4), H-D8a). (i) 초안 판 1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`(sha256 `5a939ec4…0235cb`)와 `REBLIND_V4X_RULE.json`(sha256 `380ca6be…3cb791`)은 아래 결함(B-1) 때문에 폐기되었다(`check_user_package.py`·`s0_preflight.py`가 거부). (ii) v4.2 판 2는 `reblind_v4x.py`(`e3b11324…37e68`), `REBLIND_V4X_RULE.json`(`38ca4205…bb34e`), `derive_check.py`(`5d0950dc…2fae`)로 솔트 약속값과 PSI/SIGMA 2봉인 분리를 넣었다. (iii) v4.3.1 단일 사용자 패키지(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/`) 고정본은 `reblind_v4x.py`(sha256 `b2f49c8c…326b84`), `REBLIND_V4X_RULE.json`(sha256 `bbd6a8fd…206053`), `derive_check.py`(sha256 `5ac33980…b10105`)이며, 판 2에 검증 실행 가드(`verified_run.py`, H-D8 (2))와 체인 R 반환 묶음·종료 기록 σ 위생(S1–S5) 및 인스턴스 소각 규칙(H-D8 (3), H-D8a 같은 시도 소각 거부)을 더했다.""",
        """- v4.x용 도구는 이력상 세 단계가 있다(결정 H-D7 (4), H-D8 (2)·(3)·(4), H-D8a, H-D8b). (i) 초안 판 1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`(sha256 `5a939ec4…0235cb`)와 `REBLIND_V4X_RULE.json`(sha256 `380ca6be…3cb791`)은 아래 결함(B-1) 때문에 폐기되었다(`check_user_package.py`·`s0_preflight.py`가 거부). (ii) v4.2 판 2는 `reblind_v4x.py`(`e3b11324…37e68`), `REBLIND_V4X_RULE.json`(`38ca4205…bb34e`), `derive_check.py`(`5d0950dc…2fae`)로 솔트 약속값과 PSI/SIGMA 2봉인 분리를 넣었다. (iii) v4.3.2 단일 사용자 패키지(`w17_campaign_v4_3_2/USER_PACKAGE/secrets/`) 고정본은 `reblind_v4x.py`(sha256 `19c77e1a…c25da`), `REBLIND_V4X_RULE.json`(sha256 `4ecaa815…5c900b`), `derive_check.py`(sha256 `5ac33980…b10105`)이며, 판 2에 검증 실행 가드(`verified_run.py`, H-D8 (2))와 체인 R 반환 묶음·종료 기록 σ 위생(S1–S5) 및 인스턴스 소각 규칙(H-D8 (3), H-D8a 같은 시도 소각 거부, H-D8b `dupblock_B` 시점 정정)을 더했다.""",
    ),
    (
        "W17_secB4_reblind_paths",
        """- **판 2의 해소(w14 integrate F8·F9):** 등록된 판 2(`e3b11324…37e68`; v4.3/v4.3.1 검증 가드 적용본 `w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py` `b2f49c8c…326b84`)는""",
        """- **판 2의 해소(w14 integrate F8·F9):** 등록된 판 2(`e3b11324…37e68`; v4.3~v4.3.2 검증 가드 적용본 `w17_campaign_v4_3_2/USER_PACKAGE/secrets/reblind_v4x.py` `19c77e1a…c25da`)는""",
    ),
    (
        "W18_secB4_after_B41",
        """등록된 판 2(`e3b11324…37e68`)와 v4.3/v4.3.1 고정 도구(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py` `b2f49c8c…326b84`)에서는""",
        """등록된 판 2(`e3b11324…37e68`)와 v4.3~v4.3.2 고정 도구(`w17_campaign_v4_3_2/USER_PACKAGE/secrets/reblind_v4x.py` `19c77e1a…c25da`)에서는""",
    ),
    (
        "W19_secB4_req12_L1362_V7L1N2",
        """    - 공개 열기는 표적 봉인의 솔트와 사상을 공개하는 것이다. 공개 열기는 decode 약속값, decode 무결성 확인, 규칙 (a)의 결과가 공개된 뒤에 한다. 그 전에 σ가 공개되면 그 데이터의 p는 무효다.
    - 사적 접근(심판의 KAT 판정, 강화 감사)은 방법 (i)로 구현된다: 등록된 판 2 도구와 체인 R은 KAT·KF·순서 씨앗 봉인(PSI, `referee_psi/`)과 표적 봉인(SIGMA, `referee_sigma/`)을 서로 다른 파일과 독립 32바이트 솔트로 분리한다. 관문·Job B 유효성·감사·순서 도구는 PSI만 읽는다.
    - **판정 대상이 있을 때만 SIGMA 개봉(H-D8 항목 (3), S3):** SIGMA 봉인은 `s4g_referee.py final` 안에서 표적 job(Job B)이 내보내지고 분석되었고(`hwlib.verdict_due`) C1·F13(공개 `submission_B.json` 대조 포함)·PSI 단계 유효성까지 모두 통과해 Rep이 성립한 경우에 한해, `decode_B` 약속값이 공개되고 `publish/dupblock_B.json`이 기록된 뒤에만 연다(H-D8a `L1-N4`: C1/F13 실패나 PSI `INVALID`이면 SIGMA를 열지 않고 `outcome = "no-conclusion"`, `sigma_seal = closed`로 마친다; 열기 전에 `$INST/USE_LEDGER.jsonl`에 소각 기록을 남긴다).""",
        """    - 공개 열기는 표적 봉인의 솔트와 사상을 공개하는 것이다. SIGMA의 사적 개봉은 decode 약속값이 공개되고 `s4g_referee.py final`이 C1·F13·PSI 유효성을 통과해 `publish/dupblock_B.json`을 기록한 뒤에 하며, 공개 열기(솔트·사상 공개)는 최종 판정(`dupblock_B.json`·`outcome.json`) 이후에 한다. 그 전에 σ가 공개되면 그 데이터의 p는 무효다.
    - 사적 접근(심판의 KAT 판정, 강화 감사)은 방법 (i)로 구현된다: 등록된 판 2 도구와 체인 R은 KAT·KF·순서 씨앗 봉인(PSI, `referee_psi/`)과 표적 봉인(SIGMA, `referee_sigma/`)을 서로 다른 파일과 독립 32바이트 솔트로 분리한다. 관문·Job B 유효성·감사·순서 도구는 PSI만 읽는다.
    - **판정 대상이 있을 때만 SIGMA 개봉(H-D8 항목 (3), S3; H-D8a `L1-N4`; H-D8b `V7-L2-M1`):** SIGMA 봉인은 `s4g_referee.py final` 안에서 표적 job(Job B)이 내보내지고 분석되었고(`hwlib.verdict_due`) C1·F13(공개 `submission_B.json` 대조 및 `refetch["match"] is True`·`public_submission_sha256`·`ibm_job_id` 일치 포함)·PSI 단계 유효성까지 모두 통과해 Rep이 성립한 경우에 한해, `decode_B` 약속값이 공개되고 `publish/dupblock_B.json`이 기록된 뒤에만 연다(C1/F13 실패나 PSI `INVALID`이면 SIGMA를 열지 않고 `outcome = "no-conclusion"`, `sigma_seal = closed`로 마친다; 열기 전에 `$INST/USE_LEDGER.jsonl`에 소각 기록을 남긴다).""",
    ),
    (
        "W20_secB5_item7_V7L3M1",
        """7. 사람 검토. 이 PART의 원문은 Claude Opus 5.5 세션들이 쓰고 확인했고, v4.3/v4.3.1 개정과 V-eval6/V-eval7 검증은 Antigravity(Gemini 4)가 교차 모델로 수행했다(사람 전문가 검토와 v4.3/v4.3.1 Fable 재검토는 없음).""",
        """7. 사람 검토. 이 PART의 원문은 Claude Opus 5.5 세션들이 쓰고 확인했고, v4.3/v4.3.1 개정과 V-eval6/V-eval7 검증은 Antigravity(Gemini 4)가 교차 모델로 수행했으며, 본 v4.3.2 개정은 동결 후 V-eval8 독립 검증을 기다린다(사람 전문가 검토와 v4.3/v4.3.1/v4.3.2 Fable 재검토는 없음).""",
    ),
    (
        "W21_secC1_row18_V7L1N1",
        """| §A6 목록이 불완전하다 (scope M2) | 반영. 항목 6(KF-G와 공통 모드 크기), 항목 16(감사 코드의 적재 검사 없음), 새 항목 17(레지스터 의존 기제). |""",
        """| §A6 목록이 불완전하다 (scope M2) | 반영. 항목 6(KF-G와 공통 모드 크기), 항목 16(감사 코드의 적재 검사 없음), 항목 18(v4.2 원문 당시 항목 17, 레지스터 의존 기제). |""",
    ),
    (
        "W22_secE_row45_and_row47_V7L1N3",
        """| 45 | v4.2 caps(초안) | PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s 안 | `w14_campaign_v4_2/caps/RESULTS.md` |
| 46 | PART A 인용 수치 재확인 | 157개, 불일치 0. 단, 한쪽 부등식 "≤ 1 + 2.7 × 10⁻¹²"는 대칭 허용오차로 통과했다. 실제 값은 2.73 × 10⁻¹²다(행 13). | `TW/A/out/a3_cite.json` |
| 47 | 인용 sha256 | 이력(V-theory42): `b1_dup_block.json` `1c9c7410…8f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, v1 `reblind_v4x.py` `5a939ec4…0235cb`, v1 `REBLIND_V4X_RULE.json` `380ca6be…3cb791`; v4.3.1 동결 `w16_campaign_v4_3_1/USER_PACKAGE/`(37파일): `rule/RULE_V42_NOTE.md` `3ce41649…adc005`, `rule/rule_v42_extras.py` v3 `19da1351…c173f5`, `protocol42/referee_v42.py` `40aff31e…af7264`, `protocol42/budget_v42.py` `b0df4561…eeea26`, `protocol42/prejob_v431.py` `09578b65…26f878`, `guide/ref/verified_run.py` `f446d536…3416e1`, `guide/ref/hwlib.py` `27d28037…9c80de`, `guide/ref/s3_probe.py` `3ad98705…1f1188`, `guide/ref/s4g_referee.py` `9b8427cd…f8f4e6`, `guide/ref/s4p_order.py` `c163771c…208cd7`, `secrets/REBLIND_V4X_RULE.json` `bbd6a8fd…206053`, `secrets/reblind_v4x.py` `b2f49c8c…326b84`, `secrets/derive_check.py` `5ac33980…b10105` | `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. 이력 값은 V-theory42 재계산(`c0_hashes.json`)이고, v4.3.1 값은 `w16_campaign_v4_3_1/campaign_v4_3_1.json`(동결 등록; 37개 `USER_PACKAGE/` 핀)의 `pins`이다. |""",
        """| 45 | v4.2–v4.3.2 caps | PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s 안 | `w14_campaign_v4_2/caps/RESULTS.md` |
| 46 | PART A 인용 수치 재확인 | 157개, 불일치 0. 단, 한쪽 부등식 "≤ 1 + 2.7 × 10⁻¹²"는 대칭 허용오차로 통과했다. 실제 값은 2.73 × 10⁻¹²다(행 13). | `TW/A/out/a3_cite.json` |
| 47 | 인용 sha256 | 이력(V-theory42): `b1_dup_block.json` `1c9c7410…8f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, v1 `reblind_v4x.py` `5a939ec4…0235cb`, v1 `REBLIND_V4X_RULE.json` `380ca6be…3cb791`; v4.3.2 동결 `w17_campaign_v4_3_2/USER_PACKAGE/`(37파일): `rule/RULE_V42_NOTE.md` `166cc791…30c263`, `rule/rule_v42_extras.py` v3 `19da1351…c173f5`, `protocol42/referee_v42.py` `8d4777f5…0f6e4f`, `protocol42/budget_v42.py` `b0df4561…eeea26`, `protocol42/prejob_v431.py` `09578b65…26f878`, `guide/ref/verified_run.py` `a6689985…cf42ef`, `guide/ref/hwlib.py` `ab363989…db4abb`, `guide/ref/s3_probe.py` `3ad98705…1f1188`, `guide/ref/s4g_referee.py` `e009b1e5…0d4d23`, `guide/ref/s4p_order.py` `7623986f…f4f6e3`, `guide/ref/s5_publish.py` `a7ae7eaa…3cfe83`, `secrets/REBLIND_V4X_RULE.json` `4ecaa815…5c900b`, `secrets/reblind_v4x.py` `19c77e1a…c25da`, `secrets/derive_check.py` `5ac33980…b10105` | `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. 이력 값은 V-theory42 재계산(`c0_hashes.json`)이고, v4.3.2 값은 `w17_campaign_v4_3_2/campaign_v4_3_2.json`(동결 등록; 37개 `USER_PACKAGE/` 핀)의 `pins`이다. |""",
    ),
]


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    raw = open(SRC, "rb").read()
    got_src = sha_bytes(raw)
    assert got_src == SRC_WANT, f"source sha mismatch: {got_src} != {SRC_WANT}"
    text = raw.decode("utf-8")

    # Strip trailing space accidentally included in W15 if file line has no trailing space
    applied = []
    for eid, old, new in EDITS:
        old_s = old.rstrip(" ") if eid == "W15_secB3_template_V7L3N1" else old
        new_s = new.rstrip(" ") if eid == "W15_secB3_template_V7L3N1" else new
        n = text.count(old_s)
        assert n == 1, f"edit {eid}: expected 1 occurrence, got {n}"
        text = text.replace(old_s, new_s, 1)
        applied.append(dict(id=eid, occurrences=n))

    # Strict self-checks against all V-eval7 AUDIT findings!
    assert "V-eval8에서 확인되었다" not in text and "V-eval8 검증은" not in text
    assert "이론과 코드는 같은 모델이 쓰고 확인했고" not in text
    assert "v4.2 초안은" not in text and "v4.2 초안의 내용이다" not in text and "v4.2 caps(초안)" not in text
    assert "중복 키 차단이 공개된 뒤" not in text and "규칙 (a)의 결과가 공개된 뒤에" not in text
    # Verify §A6 row numbers are strictly 1..18 with no duplicates
    sec_a6 = text.split("### A6.")[1].split("**비고 A6.1")[0]
    row_nums = [int(m.group(1)) for m in re.finditer(r"^\| (\d+) \|", sec_a6, re.M)]
    assert row_nums == list(range(1, 19)), f"unexpected §A6 row numbers: {row_nums}"

    out_bytes = text.encode("utf-8")
    out_sha = sha_bytes(out_bytes)
    os.makedirs(HERE, exist_ok=True)
    with open(DST, "wb") as fh:
        fh.write(out_bytes)

    assert sha_bytes(open(SRC, "rb").read()) == SRC_WANT
    prov = dict(
        format="w17-theory-v432-provenance/1",
        created="2026-12-08",
        source_file="w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md",
        source_sha256=SRC_WANT,
        source_untouched=True,
        output_file="w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md",
        output_sha256=out_sha,
        n_edits=len(applied),
        applied=applied,
        sec_a6_row_numbers=row_nums,
        audit_items_closed=["V7-L3-M1", "V7-L1-N1", "V7-L1-N2", "V7-L1-N3", "V7-L3-N1"],
        math_bounds_unchanged=dict(per_key_bound=9e-7, campaign_bound=9e-6, randomisation_bound="2/10!"),
    )
    with open(PROV, "w", encoding="utf-8") as fh:
        json.dump(prov, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps(dict(output_sha256=out_sha, n_edits=len(applied), sec_a6_rows=len(row_nums)), indent=2))


if __name__ == "__main__":
    main()
