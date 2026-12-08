#!/usr/bin/env python3
"""apply_v431_theory_edits.py -- create w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md
from untouched frozen w15_campaign_v4_3/theory/THEOREM_v4_3.md (3763be90...1fcb0),
closing every V-eval6 AUDIT Lens 1 & Lens 3 finding (L1-M2, L1-M3, L1-M4, L1-N1, L1-N2, L3-M1)
and updating module/path citations to frozen w16_campaign_v4_3_1/USER_PACKAGE/.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
SRC = os.path.join(R6, "w15_campaign_v4_3", "theory", "THEOREM_v4_3.md")
SRC_WANT = "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0"
DRAFT_REG = os.path.join(R6, "w16_campaign_v4_3_1", "campaign_v4_3_1_DRAFT.json")
DST_DIR = os.path.join(R6, "w16_campaign_v4_3_1", "theory")
DST = os.path.join(DST_DIR, "THEOREM_v4_3_1.md")
PROV = os.path.join(DST_DIR, "provenance.json")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def short_sha(h: str) -> str:
    return f"{h[:8]}…{h[-6:]}"


def main():
    raw = open(SRC, "rb").read()
    got = sha_bytes(raw)
    assert got == SRC_WANT, f"THEOREM_v4_3.md mismatch: {got}"
    text = raw.decode("utf-8")

    # Read actual v4.3.1 USER_PACKAGE pins from DRAFT (unchanged at Freeze)
    d = json.load(open(DRAFT_REG, encoding="utf-8"))
    pins = d["pins"]
    p_note = pins["w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md"]
    p_rx = pins["w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py"]
    p_rv = pins["w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py"]
    p_bv = pins["w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py"]
    p_pj = pins["w16_campaign_v4_3_1/USER_PACKAGE/protocol42/prejob_v431.py"]
    p_vr = pins["w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/verified_run.py"]
    p_hw = pins["w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/hwlib.py"]
    p_s3 = pins["w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s3_probe.py"]
    p_s4g = pins["w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4g_referee.py"]
    p_s4p = pins["w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4p_order.py"]
    p_rr = pins["w16_campaign_v4_3_1/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json"]
    p_rb = pins["w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py"]
    p_dc = pins["w16_campaign_v4_3_1/USER_PACKAGE/secrets/derive_check.py"]

    edits = [
        # 1. Title & §0.1 status (L1-N1, L1-M3, L3-M1, v4.3.1 provenance)
        (
            "V01_title_and_status",
            "# THEOREM_v4_3 — 캠페인 v4.1/v4.2/v4.3 절차의 거짓 인증 통제\n\n"
            "## 0. 상태, 범위, 읽기 안내\n\n"
            "### 0.1 상태\n\n"
            "- 작성일은 2026-12-07이다.\n"
            "- 작성 근거는 사용자 지시(2026-12-07) \"진행하기 , 검토가 없어도, 연구가 잘 진행되고 있다면 진행하기\"다. 이 지시로 사용자는 이 문서를 주 세션에서 쓰는 것을 허용했다. 사람 검토 없이 진행하는 것도 허용했다(`MILESTONE_H.md` \"사용자 지시 — 검토 없이 진행\").\n"
            "- 이 지시는 사용자가 결정 H-D1–H-D8의 내용을 확인했다는 뜻이 아니다.\n"
            "- 파일 계보: 원문 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(동결 sha256 `68c9b361…ccdb`, 불변 보존)는 Claude 주 세션·서브세션들이 작성하고 편집 세션이 합쳤다(§C). 그 뒤 V-eval5(v4.2 미도달)와 결정 H-D8(2026-12-08)에 따라, Claude Opus 5.5가 주간 사용량 한도에 도달한 2026-12-08 03:03 KST 이후 인수인계받은 Antigravity(Gemini 4) 주 세션이 H-D8 항목 (1)–(5) 코드·등록 정합성 바꿈 23건(U01–U23)을 반영해 이 문서(`w15_campaign_v4_3/theory/THEOREM_v4_3.md`)를 만들었다.\n"
            "- 사람 검토는 없다.\n"
            "- 검증 이력: `THEOREM_v4_2.md` 초판(`2c9eb27e…df1459`)에 대해 V-theory42(독립 검증 4건 + Fable 5.2 Max 수식 검토 `FINAL EVAL: SOUND WITH ISSUES`, Blocker 0, Major 2, Nit 13)를 마치고 84건을 반영한 것이 `68c9b361…ccdb`다(§C.1). v4.3 개정(U01–U23)은 PART A·PART B의 핵심 수학적 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 무작위화 상한 2/10!)과 증명을 바꾸지 않으며, 코드·봉인 분리·`p = NOT COMPUTED`·σ 위생·단일 패키지(`USER_PACKAGE`) 인용을 실제 v4.3 고정 코드에 맞춘 것이다. 이 v4.3 판에 대한 Fable 5.2 Max 재검토는 없으며(Claude 주간 한도), 대신 별도 모델 계열(Gemini 4) 독립 세션의 V-eval6 수식·코드·범위 교차 검증을 수행한다.\n"
            "- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서), 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (2)–(5)(v4.3 코드·위생·예외 정합성)의 이론 보충 문서다.\n"
            "- 등록 고정 조건: 표적 데이터 전에 v4.3 동결 등록(`w15_campaign_v4_3/campaign_v4_3.json`)이 이 파일의 sha256을 `theory.supplement`에 고정한다(기존 동결 `w14_campaign_v4_2/campaign_v4_2.json`은 `THEOREM_v4_2.md` `68c9b361…ccdb`를 그대로 유지).\n"
            "- 같은 등록 개정의 항목 (1)–(3)은 캠페인 v4.2 등록(`w14_campaign_v4_2/campaign_v4_2.json`)과 v4.3 단일 사용자 패키지 고정 사본(`w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md` sha256 `8e6b14ff…3835e1`, `w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`)에 반영되었다. 즉 (1) `theory.assumption`이 (A0.19)–(A0.23)의 형태를 쓰고, (2) 등록 `randomisation_statistic.null_hypothesis`와 `RULE_V42_NOTE.md`가 사영된 𝒵_dec(§B0) 위의 (H_σ)를 쓰며, (3) 등록 결과표와 `rule_v42_extras.py`가 \"partial (DUPLICATE_KEY)\" 표지를 낸다. 원본 `w14_campaign_v4_2/rule/`(v1)은 이력으로만 남아 있으며 어긋나는 곳에서는 이 문서와 등록이 우선한다(§0.3 \"이름 대응\").",
            "# THEOREM_v4_3_1 — 캠페인 v4.1/v4.2/v4.3/v4.3.1 절차의 거짓 인증 통제\n\n"
            "## 0. 상태, 범위, 읽기 안내\n\n"
            "### 0.1 상태\n\n"
            "- 원문 작성일은 2026-12-07(v4.2)이고, v4.3 및 본 v4.3.1 개정일은 2026-12-08이다.\n"
            "- 작성 근거는 사용자 지시(2026-12-07 \"진행하기 , 검토가 없어도, 연구가 잘 진행되고 있다면 진행하기\" 및 2026-12-08 v4.3.1 소개정 진행 승인)다. 사람 검토 없이 진행하는 것도 허용했다(`MILESTONE_H.md`).\n"
            "- 이 지시는 사용자가 결정 H-D1–H-D8a의 내용을 사후 확인했다는 뜻이 아니다.\n"
            "- 파일 계보: 원문 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(동결 sha256 `68c9b361…ccdb`, 불변 보존)는 Claude Opus 5.5 세션들이 작성·편집했다(§C). Claude가 2026-12-08 03:03 KST 주간 한도에 도달한 뒤 Antigravity(Gemini 4) 주 세션이 H-D8 바꿈을 반영해 `w15_campaign_v4_3/theory/THEOREM_v4_3.md`(동결 sha256 `3763be90…1fcb0`, 불변 보존)를 만들었고, V-eval6 3-렌즈 적대적 감사(`verification/v_eval6_parts/AUDIT/RESULTS.md`, Blocker 0 / Major 9)의 지적(`L1-M2`~`L1-M4`, `L1-N1`~`L1-N2`, `L3-M1`)과 결정 H-D8a(v4.3.1) 코드 정비를 모두 반영해 이 문서(`w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`)를 만들었다.\n"
            "- 사람 검토는 없다.\n"
            "- 검증 이력: `THEOREM_v4_2.md` 초판(`2c9eb27e…df1459`)은 V-theory42(독립 4건 + Fable 5.2 Max `FINAL EVAL: SOUND WITH ISSUES`, Blocker 0, Major 2, Nit 13)를 거쳤고 84건 반영판이 `68c9b361…ccdb`다(§C.1). v4.3(`3763be90…1fcb0`)은 V-eval6 독립 6트랙(H1–H8 `MET`, `REHEARSE PASS`, `AUDIT SOUND WITH ISSUES` Blocker 0)을 통과했다. 본 v4.3.1 개정은 PART A·PART B의 핵심 수학적 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 무작위화 상한 2/10!)을 바꾸지 않으며, H-D8 항목 (1)(6-통계량 F8 프로브의 F_0-가측성)·`hwlib.load_hardened`·v2 약속값 4종·`AUDIT_BINDING_NOT_SIGMA`·F13 공개 `submission_B.json` 검증·`REPORT_R9.md` 모형 외 반례와 v4.3.1 고정 해시를 정합하게 기록한다. v4.3/v4.3.1 판에 대한 Fable 5.2 Max 재검토는 없으며(Claude 주간 한도), 별도 모델 계열(Gemini 4) 독립 세션이 V-eval7에서 수식·코드·범위를 재감사한다.\n"
            "- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서), 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5)(v4.3 탐침 F8·무결성·σ 위생·단일 패키지·`NOT COMPUTED`), 결정 H-D8a(v4.3.1 코드·문서 정합성 정비)의 이론 보충 문서다.\n"
            "- 등록 고정 조건: 표적 데이터 전에 v4.3.1 동결 등록(`w16_campaign_v4_3_1/campaign_v4_3_1.json`)이 이 파일의 sha256을 `theory.supplement`에 고정한다(기존 동결 `w14_campaign_v4_2/campaign_v4_2.json`과 `w15_campaign_v4_3/campaign_v4_3.json` 및 그 이론 문서는 불변 유지).\n"
            f"- 앞선 등록 개정 항목 (1)–(3)은 캠페인 v4.2·v4.3 및 본 v4.3.1 단일 사용자 패키지 고정 사본(`w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md` sha256 `{short_sha(p_note)}`, `w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `{short_sha(p_rx)}`)에 반영되었다. 즉 (1) `theory.assumption`이 (A0.19)–(A0.23)의 형태를 쓰고, (2) 등록 `randomisation_statistic.null_hypothesis`와 `RULE_V42_NOTE.md`가 사영된 𝒵_dec(§B0) 위의 (H_σ)를 쓰며, (3) 등록 결과표와 `rule_v42_extras.py`가 \"partial (DUPLICATE_KEY)\" 표지를 낸다. 원본 `w14_campaign_v4_2/rule/`(v1)은 이력으로만 남아 있으며 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다(§0.3 \"이름 대응\").",
        ),
        # 2. §0.3 핵심 결과 1 (L1-M4)
        (
            "V02_sec03_core_result1",
            "1. 가정 (C_τ)와 결정 경로 무결성 (INT) 아래에서 v4.1과 v4.2(등록하지 않은 초안)의 키당 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다. 모든 표적에서 (C_τ)가 성립하면 캠페인 거짓 인증 확률은 9.0 × 10⁻⁶ 이하다(정리 A3.3, 정리 B0). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. v4.2의 (INT)는 이 문서가 실행하지 않은 C1 코드에 기댄다.",
            "1. 가정 (C_τ)와 결정 경로 무결성 (INT) 아래에서 동결 캠페인 v4.1, v4.2, v4.3, v4.3.1의 키당 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다. 모든 표적에서 (C_τ)가 성립하면 캠페인 거짓 인증 확률은 9.0 × 10⁻⁶ 이하다(정리 A3.3, 정리 B0). 상한은 등록된 Job B 하나를 한 번 분석할 때의 값이다. v4.2/v4.3/v4.3.1의 (INT)는 C1(`referee_v42.check_decode`), F13(`s4g_referee.py refetch` + 공개 `submission_B.json`), 그리고 적재 시 검증 바이트 실행기(`verified_run.py`)로 구현되어 V-eval5/V-eval6/V-eval7 스텁·Aer 시험에서 확인되었다(실제 IBM 서버 검증 및 한 사람 모드 한계는 §A6 항목 15·§B5 참조).",
        ),
        # 3. §0.3 이름 대응 (update path & hash to w16)
        (
            "V03_sec03_name_mapping",
            "**이름 대응.** `w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md`(등록 고정 사본 sha256 `8e6b14ff…3835e1`, v1 이력 원본 `w14_campaign_v4_2/rule/RULE_V42_NOTE.md`)의 보조정리 A1, A2, A3은 이 문서의 보조정리 B1.1, B1.2, B1.3이다. 그 문서의 보조정리 B2는 이 문서의 따름정리 B2.1이다. 그 문서의 정리 B는 이 문서의 정리 B2다. 이 문서의 보조정리 A1(근사 곱 법칙 상한)은 RULE_V42_NOTE의 보조정리 A1과 다른 것이다. 등록이 고정한 `RULE_V42_NOTE.md`(`8e6b14ff…3835e1`)와 `rule_v42_extras.py` v3(`19da1351…c173f5`)은 이 문서의 세 정정(규칙 (a) 뒤 인증 한정 및 J ∩ DUP 지운 거짓 1 공개, 사영된 𝒵_dec 위의 (H_σ), DUP 시 \"partial (DUPLICATE_KEY)\" 표지)을 이미 반영한다. v1 원본(`w14_campaign_v4_2/rule/`)과 이 문서가 어긋나는 곳에서는 이 문서와 등록이 우선한다.",
            f"**이름 대응.** `w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md`(동결 고정 사본 sha256 `{short_sha(p_note)}`, v1 이력 원본 `w14_campaign_v4_2/rule/RULE_V42_NOTE.md`)의 보조정리 A1, A2, A3은 이 문서의 보조정리 B1.1, B1.2, B1.3이다. 그 문서의 보조정리 B2는 이 문서의 따름정리 B2.1이다. 그 문서의 정리 B는 이 문서의 정리 B2다. 이 문서의 보조정리 A1(근사 곱 법칙 상한)은 RULE_V42_NOTE의 보조정리 A1과 다른 것이다. 동결 등록이 고정한 `RULE_V42_NOTE.md`(`{short_sha(p_note)}`)와 `rule_v42_extras.py` v3(`{short_sha(p_rx)}`)은 이 문서의 세 정정(규칙 (a) 뒤 인증 한정 및 J ∩ DUP 지운 거짓 1 공개, 사영된 𝒵_dec 위의 (H_σ), DUP 시 \"partial (DUPLICATE_KEY)\" 표지)을 이미 반영한다. v1 원본(`w14_campaign_v4_2/rule/`)과 이 문서가 어긋나는 곳에서는 이 문서와 동결 등록이 우선한다.",
        ),
        # 4. §A6 항목 13, 14, 15, 16 + new 항목 17 (R9 out-of-model localized readout-discriminator failure, L3-M1, L1-N1, L1-M2)
        (
            "V04_secA6_items13_to_17",
            "| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. 그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). v4.3 운영 안내서(`w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`) §2·§9는 A·B 데이터 뒤의 같은 날 재시도를 두지 않으며, 소각된 인스턴스(SIGMA 개봉·Job B 제출·비공개 반환 자료 이탈)의 재사용을 `USE_LEDGER.jsonl`과 `s0_preflight`/`submit_job`으로 금지하고 실무 기본 원칙으로 시도마다 새 재블라인드 인스턴스를 쓰도록 안내한다(H-D8 (3), §B4 요구 3). 다른 창의 새 시도는 등록 `operator_chain.attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. 새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, 가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). | THEOREM_v4 명제 4b, `w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §2·§9 |\n"
            "| 14 | 사람 검토 없음 | 이 문서, THEOREM.md, THEOREM_v4.md는 같은 모델의 에이전트가 쓰고 검토했다. 동결 규칙, KF-G·심판 코드, 시뮬레이터, 가정 잡음 법칙도 같다. 그래서 §E의 수치도 같은 모델의 산출이다. 두 \"독립\" 계산이 같은 SPEC 모형을 쓰면 모형 오류는 서로 잡지 못한다(H5 RESULTS §6 항목 6). | §0.1, `kf_gap/RECOMMENDATION.md` §4.1 항목 8 |\n"
            "| 15 | 결정 경로 무결성 (INT) | (INT)는 세 부분이다(§A3.3). (INT-D2) 공개 뒤 decode 불변, (INT-D1) decode가 공개 샷 파일에 대한 고정 분석자의 출력, (INT-E) 공개 샷 파일이 등록 IBM job의 행이다. v4.1 고정 `referee_v41`은 셋 모두 확인하지 않으며 체인 R `committed()`가 (INT-D2)만 확인했다. v4.3 고정 단일 패키지(`w15_campaign_v4_3/USER_PACKAGE/`) 체인은 (1) `protocol42/referee_v42.py`의 `check_decode`(C1, 재현 포함)를 모든 판정과 봉인 열기 전에 두어 (INT-D1)과 (INT-D2)를 확인하고, (2) 심판의 다시 가져오기(`guide/ref/s4g_referee.py refetch`, F13; v4.3에서는 `gate`/`final` 전 `refetch_<job>.json` 존재를 사전 강제)와 `referee_v42.export_check`로 등록 `ibm_job_id`의 결과를 다시 내보내 공개 샷 해시와 대조해 (INT-E)를 확인하며(운영자 로컬 파일은 신뢰 경로에서 빠지나, 한 사람 방식에서는 같은 계정이라는 한계가 남는다), (3) v4.3(결정 H-D8 (2))의 검증 실행기 `guide/ref/verified_run.py`(sha256 `fb4efe85…5dbb127`, `python -I -B -X pycache_prefix=<새 빈 0700 디렉터리>`)로 모든 체인 R 진입점과 `hwlib`, `protocol42`, `rule_v42_extras`를 적재 시 등록 핀과 대조한 바이트에서만 컴파일·실행하고 패키지·작업 공간·분석자·인스턴스의 바이트코드·심볼릭 링크·비고정 파일을 거부한다. 단, \"한 사람\" 방식과 로컬 루트 오브 트러스트(`tools/check_user_package.py`와 `verified_run.py` 해시 사전 대조)의 절차적 전제는 남는다. | H8 RESULTS §3.3, §7 조건 1, `verification/v_eval4_parts/H2/RESULTS.md` §4 R16, `verification/v_eval5/VERIFICATION.md` §4.1 P4, `w15_campaign_v4_3/integrate/RESULTS.md` |\n"
            "| 16 | 제출 전 조건 G_A의 집행 | `referee_v41`은 감사 영수증과 사전 job START를 확인하지 않는다. 이 확인은 체인 R `s4d_submit.py`에 있다. 정리 A3.3은 Sub_B를 쓰므로 상한은 이것에 기대지 않는다. 그러나 G_A 밖에서 Job B가 제출되면 그때도 (C_τ)가 필요하다. 컴파일·전사·배치 결함은 데이터로 막을 수 없으므로 감사는 실제로 제출할 ISA 회로에 해야 한다. v4.1에서는 강화 ISA 감사 코드를 적재 시 대조하지 않았으나(H2 §6 항목 1), v4.2 C2(`hwlib.load_isa_audit`)가 감사 파일 5종을 적재 시 등록 핀과 대조해 바이트에서 실행하고, v4.3 `verified_run.py`(H-D8 (2))가 체인 R 전체와 `hwlib`·`protocol42`의 적재 시 바이트 무결성과 바이트코드 차단을 강제한다. | H8 RESULTS §7 조건 2, `verification/v_eval4_parts/H2/RESULTS.md` §6 항목 1, `verification/v_eval5_parts/H1H2/RESULTS.md` H2-c1, `w15_campaign_v4_3/fix_integrity/RESULTS.md` |",
            f"| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. 그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). v4.3.1 운영 안내서(`w16_campaign_v4_3_1/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`) §2·§9는 A·B 데이터 뒤의 같은 날 재시도를 두지 않으며, 소각된 인스턴스(SIGMA 개봉·Job B 제출·비공개 반환 자료 이탈; 같은 시도 내 `--record-burn` 포함)의 재사용을 `USE_LEDGER.jsonl`과 `s0_preflight`/`submit_job`으로 금지하고 실무 기본 원칙으로 시도마다 새 재블라인드 인스턴스를 쓰도록 안내한다(H-D8 (3), H-D8a, §B4 요구 3). 다른 창의 새 시도는 등록 `operator_chain.attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. 새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, 가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). | THEOREM_v4 명제 4b, `w16_campaign_v4_3_1/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §2·§9 |\n"
            "| 14 | 사람 검토 없음 | 원문(`THEOREM.md`, `THEOREM_v4.md`, `THEOREM_v4_2.md`)은 Claude Opus 5.5 세션들이 작성·검토했고(V-theory42에 Fable 5.2 Max 1회차), v4.3/v4.3.1 개정(`THEOREM_v4_3.md`, `THEOREM_v4_3_1.md`) 및 V-eval6/V-eval7 검증은 별도 모델 계열인 Antigravity(Gemini 4)가 수행했다(교차 모델 AI 검증이나 사람 전문가 검토와 v4.3/v4.3.1 Fable 재검토는 없음). 두 \"독립\" 계산이 같은 SPEC 모형을 쓰면 모형 오류는 서로 잡지 못한다(H5 RESULTS §6 항목 6). | §0.1, `kf_gap/RECOMMENDATION.md` §4.1 항목 8, `verification/v_eval6/VERIFICATION.md` |\n"
            f"| 15 | 결정 경로 무결성 (INT) | (INT)는 세 부분이다(§A3.3). (INT-D2) 공개 뒤 decode 불변, (INT-D1) decode가 공개 샷 파일에 대한 고정 분석자의 출력, (INT-E) 공개 샷 파일이 등록 IBM job의 행이다. v4.1 고정 `referee_v41`은 셋 모두 확인하지 않으며 체인 R `committed()`가 (INT-D2)만 확인했다. v4.3.1 고정 단일 패키지(`w16_campaign_v4_3_1/USER_PACKAGE/`, 37파일) 체인은 (1) `protocol42/referee_v42.py`(`{short_sha(p_rv)}`)의 `check_decode`(C1, 재현 포함)를 모든 판정과 봉인 열기 전에 두어 (INT-D1)과 (INT-D2)를 확인하고, (2) 심판의 다시 가져오기(`guide/ref/s4g_referee.py` `{short_sha(p_s4g)}` `refetch`, F13; `gate`/`final` 전 `refetch_<job>.json` 존재를 사전 강제하며 Job B는 `$WS`/`$INST` 바깥에 내려받은 공개 `submission_B.json`까지 `--public-file`로 대조 — H-D8a `L2-M2`)와 `referee_v42.export_check`로 등록 `ibm_job_id`의 결과를 다시 내보내 공개 샷 해시와 대조해 (INT-E)를 확인하며(운영자 로컬 파일은 신뢰 경로에서 빠지나, 한 사람 방식에서는 같은 계정이라는 한계가 남는다), (3) 검증 실행기 `guide/ref/verified_run.py`(`{short_sha(p_vr)}`, `python -I -B -X pycache_prefix=<새 빈 0700 디렉터리>`)로 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`를 적재 시 등록 핀과 대조한 바이트에서만 컴파일·실행하고 패키지·작업 공간·분석자·인스턴스의 바이트코드·심볼릭 링크·비고정 파일을 거부한다. 단, \"한 사람\" 방식과 로컬 루트 오브 트러스트(`tools/check_user_package.py`와 `verified_run.py` 해시 사전 대조)의 절차적 전제는 남는다. | H8 RESULTS §3.3, `verification/v_eval5/VERIFICATION.md` §4.1 P4, `verification/v_eval6_parts/AUDIT/RESULTS.md` L2-M2, `w16_campaign_v4_3_1/integrate/RESULTS.md` |\n"
            f"| 16 | 제출 전 조건 G_A의 집행 | `referee_v41`은 감사 영수증과 사전 job START를 확인하지 않는다. 이 확인은 체인 R `s4d_submit.py`에 있다. 정리 A3.3은 Sub_B를 쓰므로 상한은 이것에 기대지 않는다. 그러나 G_A 밖에서 Job B가 제출되면 그때도 (C_τ)가 필요하다. 컴파일·전사·배치 결함은 데이터로 막을 수 없으므로 감사는 실제로 제출할 ISA 회로에 해야 한다. v4.1에서는 강화 ISA 감사 코드를 적재 시 대조하지 않았으나(H2 §6 항목 1), v4.2/v4.3/v4.3.1 C2(`hwlib.load_hardened`, `hwlib.py` `{short_sha(p_hw)}`)는 등록 `hardware_package.hardened_audit.files`의 고정 7파일 중 필수 5종(`isa_audit.py`, `referee_isa_audit.py`, `common.py`, `audit_config.json`, `circuit_audit_w10.py`) 및 `kf_build.py`의 핀을 적재 시 대조하고 핵심 3종(`isa_audit.py`, `audit_config.json`, `circuit_audit_w10.py`)을 검증 바이트에서 직접 실행·파싱하며 나머지 2종(`common.py`, `kf_build.py`)은 `verified_run.py`의 빈 `pycache_prefix`와 `-I -B` 아래 해시 검증 뒤 적재한다. 또한 `verified_run.py`가 체인 R 전체와 `hwlib`·`protocol42`의 적재 시 바이트 무결성과 바이트코드 차단을 강제한다. | H8 RESULTS §7 조건 2, `verification/v_eval4_parts/H2/RESULTS.md` §6 항목 1, `verification/v_eval5_parts/H1H2/RESULTS.md` H2-c1, `verification/v_eval6_parts/AUDIT/RESULTS.md` L1-M2 |\n"
            "| 17 | 모형 밖 국소 판독 판별기 고장 혼합과 현실 성공률 한계 (`REPORT_R9.md`) | R9 독립 강건성 연구(`research/r9_robustness/REPORT_R9.md`)는 SPEC 모형 밖의 구체적 반례를 확인했다. Job B의 단일 표적 PUB에서 정상 샷과 국소 판독 판별기 고장(`e01 ≥ 0.45`)이 혼합되면 클래스 (ii)와 `E_I` 보호가 동시에 깨져 키 1의 실제 거짓 인증이 심판까지 도달한다(v4.1 `1.65–13.95%`, v4.2/v4.3/v4.3.1 규칙 (a) 중복 키 차단 뒤에도 `0.20–0.80%` 잔여 거짓 인증). 이 현상은 (C_τ) 밖이므로 9.0 × 10⁻⁷ 상한이 덮지 못한다. 한편 결맞음(CP)·크로스토크·장치 편차 실패는 모두 거짓 인증 0(안전 실패)이지만, R9 모형 기반 IBM Heron r2 첫 시도 성공률 추정을 선별일 ~65–85%, 통상 비선별일 ~35–65%, 악조건일 <5–30%로 낮추며 현재 보정 사전 job은 CP와 크로스토크에 맹점이 있다. | `research/r9_robustness/REPORT_R9.md`, `verification/v_eval6_parts/AUDIT/RESULTS.md` L3-M1 |",
        ),
        # 5. PART B header (update to v4.2/v4.3/v4.3.1 + w16 path/hashes)
        (
            "V05_partB_header",
            "## PART B. 캠페인 v4.2 추가 요소: 키당 상한, 중복 키 차단, 무작위화 정리, 보고, 재블라인드\n\n"
            "- 이 PART는 결정 H-D7 항목 (3)과 (4)의 이론 부분이다.\n"
            "- 규칙의 정의와 코드는 v4.3 단일 사용자 패키지 고정 사본 `w15_campaign_v4_3/USER_PACKAGE/rule/`에 있다(`RULE_V42_NOTE.md` sha256 `8e6b14ff…3835e1`, `rule_v42_extras.py` v3 sha256 `19da1351…c173f5`; 이력 원본 v1 `w14_campaign_v4_2/rule/` `4857ba1e…203a` / `62f4793d…43fe`, v4.2 고정 v2 `d955b7a2…32a7`에서 계승). 이 PART는 그 정의를 따른다.",
            "## PART B. 캠페인 v4.2/v4.3/v4.3.1 추가 요소: 키당 상한, 탐침 F8, 중복 키 차단, 무작위화 정리, 보고, 재블라인드\n\n"
            "- 이 PART는 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (1)–(5), 결정 H-D8a(v4.3.1)의 이론 부분이다.\n"
            f"- 규칙의 정의와 코드는 v4.3.1 단일 사용자 패키지 고정 사본 `w16_campaign_v4_3_1/USER_PACKAGE/rule/`에 있다(`RULE_V42_NOTE.md` sha256 `{short_sha(p_note)}`, `rule_v42_extras.py` v3 sha256 `{short_sha(p_rx)}`; 이력 원본 v1 `w14_campaign_v4_2/rule/` `4857ba1e…203a` / `62f4793d…43fe`, v4.2 고정 v2 `d955b7a2…32a7`, v4.3 고정 `8e6b14ff…3835e1`에서 계승). 이 PART는 그 정의를 따른다.",
        ),
        # 6. §B0 L817 (L1-M2: replace forbidden v1 field sealed_map_commitment_sha256 with v2/v4.3.1 4 commitments)
        (
            "V06_secB0_commitments",
            "- 사영 1의 이유: v4.x 파생 등록은 σ-약속값(`sealed_map_commitment_sha256`)을 담는다. 그래서 파생 등록의 sha256은 (σ, 솔트)의 결정적 함수이고, 그 값이 decode 입력, 제출 기록, KF-G 파일에 들어간다. 사영하지 않으면 (H_σ)는 하드웨어와 무관하게 정보 이론적으로 거짓이다. 그 값의 은닉은 계산적일 뿐이다.",
            "- 사영 1의 이유: v4.2 판 2 및 v4.3/v4.3.1 파생 등록은 4개의 솔트·씨앗 약속값(`sigma_commitment_sha256`, `psi_commitment_sha256`, `operator_manifest_commitment_sha256`, `job_b_pub_order_commitment_sha256`)을 담는다(구 v1 단일 필드 `sealed_map_commitment_sha256`은 `derive_check.py`에서 금지됨). 그래서 파생 등록의 sha256은 (σ, 솔트)의 결정적 함수이고, 그 값이 decode 입력, 제출 기록, KF-G 파일에 들어간다. 사영하지 않으면 (H_σ)는 하드웨어와 무관하게 정보 이론적으로 거짓이다. 그 값의 은닉은 계산적일 뿐이다.",
        ),
        # 7. §B0 L822 (L1-M2 + L1-M3: F13 export_fidelity, AUDIT_BINDING_NOT_SIGMA non-conditioning, F8 6-stat)
        (
            "V07_secB0_Rep_F8_F13_binding",
            "- Rep은 보고 사건이다. v4.1에서는 관문이 RUN_B이고 Job B가 VALID인 사건이다. v4.2에서는 여기에 Job A와 Job B의 decode 무결성 C1 통과가 더해진다(`referee_v42.gate`, `unseal`). v4.2의 G_A에는 탐침 규칙 F1–F12 통과도 든다. 두 추가 조건은 𝒵_dec와 F_0의 함수이므로 어떤 상한도 바꾸지 않는다.",
            "- Rep은 보고 사건이다. v4.1에서는 관문이 RUN_B이고 Job B가 VALID인 사건이다. v4.2/v4.3/v4.3.1에서는 여기에 Job A·Job B의 decode 무결성 C1 통과와 내보내기 충실도 F13(`s4g_referee.py refetch`, v4.3.1에서는 공개 `submission_B.json` 대조 포함) 통과가 더해진다(`referee_v42.gate`, `unseal`의 PSI 단계). v4.3/v4.3.1의 G_A에는 재보정된 P1 탐침 규칙 F8(6개 정확 정수 통계량 `first_1/0`, `pooled_0/1`, `fresh_0/1`과 모의 영역 모서리 합성곱 문턱, `sim_region` `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs`)을 포함한 F1–F12 통과와 보정 사전 job(`prejob_v431.py`) START도 든다. 이 추가 조건은 모두 𝒵_dec와 F_0의 함수(표적 데이터 전 또는 PSI-전용 차단)이므로 어떤 상한도 바꾸지 않는다.\n"
            "- **SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA` 분기 (`referee_v42.py` `unseal`):** Rep은 반드시 PSI 단계(`𝒵_dec`)에서만 확정된다. `unseal`에서 SIGMA를 연 뒤 `audit_binding != σ`가 발견되면(`AUDIT_BINDING_NOT_SIGMA`) 코드는 `outcome = \"no-conclusion\"`, `p = \"NOT COMPUTED\"`를 반환해 보고와 p 주장을 억제한다. Rep을 `{binding = σ}`로 조건부화하지 않으므로(차단·비계산만 수행), 정리 B0(키당 `9.0 × 10⁻⁷`)와 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α`가 모두 보존된다.",
        ),
        # 8. §B0.1 header & table (L1-M3, L1-M4: remove "초안(등록 아님, 동결되지 않음)", add H-D8 (1) F8 row + H-D8a updates)
        (
            "V08_secB01_table_and_F8",
            "#### B0.1 v4.2가 v4.1에 더하는 것과 키당 상한\n\n"
            "v4.2 초안의 추가 요소를 보조정리 A3.1의 조건으로 점검한다. 모든 요소는 초안이다(등록 아님, 동결되지 않음).\n\n"
            "| 요소 (근거) | 결과 | (B2) | (B3) | 비고 |\n"
            "|:--|:--|:--|:--|:--|\n"
            "| 규칙 (a) 중복 키 차단 (H-D7 (3)) | BLOCKED_DUPLICATE | 예 (B1.5) | 예. 재분석 없음 | §B1 |\n"
            "| 규칙 (b) 무작위화 p-값 (H-D7 (3)) | 보고만 한다 | 예. 키를 바꾸지 않음 | 예 | §B2, §B3 |\n"
            "| caps (H-D7 (2)): PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s | cap에 끊기면 NOT_ANALYZED, 결론 없음 | 예 | 예 | 탐침과 PRE는 표적 데이터 전이고 F_0에 든다(`caps/RESULTS.md`, 초안) |\n"
            "| decode 무결성 C1·내보내기 충실도 F13·코드 무결성 (H-D7 (1), H-D8 (2)) | 실패하면 그 job은 판정 없음, 결론 없음 또는 실행 거부 | 예 | 예. 같은 표적 데이터를 같은 사상으로 다시 계산하고 막기만 한다 | C1(`referee_v42.check_decode`)은 (INT-D1)·(INT-D2)를 확인하고, F13(`s4g_referee.py refetch`)은 등록 `ibm_job_id`를 다시 가져와 (INT-E)를 확인한다(한 사람 방식에서는 같은 계정, §A6 항목 15). v4.3 `verified_run.py`는 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`의 적재 시 핀 검증과 바이트코드 차단을 강제한다. C1 재현 비교는 약속값 전체를 비교하므로 분석자와 심판의 numpy·BLAS 빌드와 플랫폼이 같아야 한다. 다르면 헛된 결론 없음이 날 수 있다(막기만 함) |\n"
            "| 강화 감사 적재 C2 (H-D7 (1)) | 핀과 다르면 제출 거부 | 예 | 예 | 표적 데이터 전 |\n"
            "| 제출 조정 규칙 `reconcile` (H-D7 (1)) | 같은 태그 job이 여럿이면 생성 시각이 가장 이른 것이 등록 job이고, 나머지는 취소하고 가져오지 않고 분석하지 않는다 | 예 | 예. 선택은 결과를 읽지 않는다 | Sub_B는 등록 job의 제출이다 |\n"
            "| 시도 규칙 `attempt_rules` (H-D7 (1)) | 새 시도는 규칙 H, W가 허락할 때만, 모든 시도 공개 | 예 | 표적 데이터 전의 시도는 예. Job B 데이터 뒤 같은 σ로 다시 분석하면 아니오 | §A6 항목 13 |\n"
            "| 재블라인드 (H-D7 (4)) | 새 ID, 새 Σ, 새 s | 해당 없음 | 해당 없음 | 표적 데이터 전에 정해지므로 F_0에 든다(§B4) |\n\n"
            "- 표에 없는 체인 규칙(분석자 디렉터리 검사 C3, 탐침 규칙 F1–F12, rep_delay 규칙, Job B 2시간 창, 배치·시뮬레이션 영역 필터, 가변 Job B cap min(278, ⌊480 − S_L − 5⌋) ≥ 274 s)은 모두 Job B 데이터 전에 정해지거나(F_0에 든다) 막기만 한다. 그래서 b는 바뀌지 않는다.",
            "#### B0.1 v4.2/v4.3/v4.3.1이 v4.1에 더하는 것과 키당 상한\n\n"
            "동결 캠페인 v4.2·v4.3·v4.3.1의 추가 요소를 보조정리 A3.1의 조건으로 점검한다(v4.3.1 동결 등록 `w16_campaign_v4_3_1/campaign_v4_3_1.json` 기준).\n\n"
            "| 요소 (근거) | 결과 | (B2) | (B3) | 비고 |\n"
            "|:--|:--|:--|:--|:--|\n"
            "| P1 탐침 F8 재설계 및 `sim_region` 내림 (H-D8 (1)) | 6개 정확 정수 통계량(`first_1/0`, `pooled_0/1`, `fresh_0/1`) 문턱 초과 시 `DO_NOT_START`(또는 배치 권고); `T1 ≥ 176.6 µs`, `T2 ≥ 90.6 µs` | 예 | 예 | 단일 큐비트 키 무관 회로(`PRB_PAT` 512샷 + `PRB_PATC` 1,024샷)로 표적 데이터 전에만 실행되어 엄밀히 F_0-가측이고 차단 전용이다. 정확 합성곱 보정(모서리 오정지 상한 0.00910 ≤ 0.01)으로 정리 A3.3·B0의 `b = 9.0 × 10⁻⁷`을 바꾸지 않는다 |\n"
            "| 규칙 (a) 중복 키 차단 (H-D7 (3)) | BLOCKED_DUPLICATE | 예 (B1.5) | 예. 재분석 없음 | §B1 |\n"
            "| 규칙 (b) 무작위화 p-값 (H-D7 (3), H-D8 (5)) | 보고만 한다(예외 시 `NOT COMPUTED`) | 예. 키를 바꾸지 않음 | 예 | §B2, §B3 |\n"
            "| caps (H-D7 (2), H-D8a): PRE 35 s, A 111 s, B 278 s, 탐침 포함 480 s | cap에 끊기거나 상한 초과 시 NOT_ANALYZED·결론 없음·거부 | 예 | 예 | 탐침과 PRE(`prejob_v431.py`)는 표적 데이터 전이고 F_0에 든다. `budget_v42.py`는 위조 `submitted_cap > registered_cap` 및 비유한 값도 직접 거부·클램프한다(`H4-F1`) |\n"
            "| decode 무결성 C1·내보내기 충실도 F13·코드 무결성 (H-D7 (1), H-D8 (2), H-D8a) | 실패하면 그 job은 판정 없음, 결론 없음 또는 실행 거부 | 예 | 예. 같은 표적 데이터를 같은 사상으로 다시 계산하고 막기만 한다 | C1(`referee_v42.check_decode`)은 (INT-D1)·(INT-D2)를, F13(`s4g_referee.py refetch` + 공개 `submission_B.json` 대조)은 (INT-E)를 확인한다(한 사람 방식에서는 같은 계정, §A6 항목 15). `verified_run.py`는 모든 체인 R 진입점과 `hwlib`·`protocol42`·`rule_v42_extras`의 적재 시 핀 검증과 바이트코드 차단을 강제한다. C1 재현 비교는 약속값 전체를 비교하므로 분석자와 심판의 numpy·BLAS 빌드와 플랫폼이 같아야 한다 |\n"
            "| 강화 감사 적재 C2 (H-D7 (1), H-D8 (2)) | 핀과 다르면 제출 거부 | 예 | 예 | `hwlib.load_hardened` (고정 7파일/필수 5종/3종 바이트 직접 실행); 표적 데이터 전 |\n"
            "| 제출 조정 규칙 `reconcile` (H-D7 (1)) | 같은 태그 job이 여럿이면 생성 시각이 가장 이른 것이 등록 job이고, 나머지는 취소하고 가져오지 않고 분석하지 않는다 | 예 | 예. 선택은 결과를 읽지 않는다 | Sub_B는 등록 job의 제출이다 |\n"
            "| 시도 규칙 `attempt_rules` 및 인스턴스 소각 (H-D7 (1), H-D8 (3), H-D8a) | 새 시도는 규칙 H, W 및 미소각 인스턴스일 때만 허용, 모든 시도 공개 | 예 | 표적 데이터 전의 시도는 예. Job B 데이터 뒤 같은 σ로 다시 분석하면 아니오 | §A6 항목 13, §B4 요구 3 |\n"
            "| 재블라인드 (H-D7 (4), H-D8 (3)) | 새 ID, 새 Σ, 새 s, 2봉인(PSI/SIGMA) | 해당 없음 | 해당 없음 | 표적 데이터 전에 정해지므로 F_0에 든다(§B4) |\n\n"
            "- 표에 없는 체인 규칙(분석자 디렉터리 검사 C3, 탐침 규칙 F1–F12, rep_delay 규칙, Job B 2시간 창, 배치·시뮬레이션 영역 필터, 가변 Job B cap min(278, ⌊480 − S_L − 5⌋) ≥ 274 s)은 모두 Job B 데이터 전에 정해지거나(F_0에 든다) 막기만 한다. 그래서 b는 바뀌지 않는다.",
        ),
        # 9. §B1 L945 (L1-M4: remove "등록 초안에 대한 요구다")
        (
            "V09_secB1_L945",
            "- 그래서 DUP가 선 캠페인의 분류는 표지와 함께 적는다(예: \"부분(DUPLICATE_KEY)\"). 이것은 등록 초안에 대한 요구다.",
            "- 그래서 DUP가 선 캠페인의 분류는 표지와 함께 적는다(예: `partial (DUPLICATE_KEY)`). 이 규칙은 동결 등록 `outcome_table`과 `rule_v42_extras.py` v3에 반영되어 있다.",
        ),
        # 10. §B1 after L983 (L3-M1: mention R9 localized readout-discriminator failure in §B1 too)
        (
            "V10_secB1_R9_counterexample",
            "- 규칙 (a)는 인증되지 않은 키로 넘어가는 단독 거짓 인증을 막지 못한다.",
            "- 규칙 (a)는 인증되지 않은 키로 넘어가는 단독 거짓 인증을 막지 못한다. 실제 모형 밖 사례로 `research/r9_robustness/REPORT_R9.md`의 드리프트 트랙은 Job B 단일 표적 PUB에서 정상 샷과 국소 판독 판별기 고장(`e01 ≥ 0.45`)이 혼합될 때 키 1의 단독 거짓 인증이 생겨 규칙 (a) 적용 후에도 `0.20–0.80%`가 남음을 보였다(§A6 항목 17).",
        ),
        # 11. §B2 L1007 (L1-M4)
        (
            "V11_secB2_L1007",
            "- 아래 계산과 정리 B2는 중복이 있는 c에도 성립한다. 그래서 C에도 쓸 수 있다. 어느 쪽을 쓸지는 데이터 전에 하나로 정한다. 등록 초안은 C′를 쓴다.",
            "- 아래 계산과 정리 B2는 중복이 있는 c에도 성립한다. 그래서 C에도 쓸 수 있다. 어느 쪽을 쓸지는 데이터 전에 하나로 정한다. 동결 등록(v4.2/v4.3/v4.3.1)은 C′를 쓴다.",
        ),
        # 12. §B2 L1097 (L1-M4)
        (
            "V12_secB2_L1097",
            "- 등록 초안 조각은 귀무를 \"S₀가 주어졌을 때 모든 캠페인 데이터의 결합 법칙이 σ에 의존하지 않는다\"로 적는다(`campaign_v4_2_rule_fragment.json` `randomisation_statistic.null_hypothesis`). σ와 S₀가 독립이면(보조정리 B4.1과 §B4 요구 5) 이 형태와 (B2.15)는 동치다. 단, \"모든 캠페인 데이터\"는 사영된 𝒵_dec로 읽는다. 조각의 문구는 등록 개정 때 이렇게 고쳐야 한다(§0.1).",
            "- 이력상 초기 초안 조각(`campaign_v4_2_rule_fragment.json`)은 귀무를 \"S₀가 주어졌을 때 모든 캠페인 데이터의 결합 법칙이 σ에 의존하지 않는다\"로 적었으나, 동결 등록(v4.2/v4.3/v4.3.1)의 `randomisation_statistic.null_hypothesis`는 이미 사영된 𝒵_dec 위의 (B2.15) 형태로 고쳐져 있다(§0.1). σ와 S₀가 독립이면(보조정리 B4.1과 §B4 요구 5) 두 형태는 동치다.",
        ),
        # 13. §B2 KAT rule path (update to w16)
        (
            "V13_secB2_kat_path",
            "   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`w15_campaign_v4_3/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` `outputs.operator`, kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. 이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다.",
            "   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` `outputs.operator`, kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. 이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다.",
        ),
        # 14. §B3 item 3 (update w16 path & hashes)
        (
            "V14_secB3_item3",
            "3. 계산은 두 방법((B2.6)의 루크 다항식, (B2.7)의 영구식)이 같고 합이 10!일 때만 값을 낸다. 아니면 p를 \"NOT COMPUTED\"(계산 안 됨)로 적고 아무것도 주장하지 않는다. v4.3 고정 코드(`w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `19da1351…c173f5`, `w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py` sha256 `adea84c2…92a8286`)는 이 규칙을 이중으로 강제한다.",
            f"3. 계산은 두 방법((B2.6)의 루크 다항식, (B2.7)의 영구식)이 같고 합이 10!일 때만 값을 낸다. 아니면 p를 \"NOT COMPUTED\"(계산 안 됨)로 적고 아무것도 주장하지 않는다. v4.3.1 고정 코드(`w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `{short_sha(p_rx)}`, `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py` sha256 `{short_sha(p_rv)}`)는 이 규칙을 이중으로 강제한다.",
        ),
        # 15. §B3 item 7 (L1-M2 + L1-M4: include F13 export_fidelity & AUDIT_BINDING_NOT_SIGMA, remove "등록 초안 조각")
        (
            "V15_secB3_item7",
            "7. p는 Rep의 모든 캠페인(성공, 부분, 거짓 인증 실패, 규칙 (a) 뒤 인증이 남지 않은 결론 없음)에서 계산한다. 인증이 남지 않으면 p = 1이다. Rep 밖(관문 STOP, 무효, 끊김, 거부, v4.2에서 A나 B의 C1 실패)에서는 계산하지 않는다. 이것은 등록 초안 조각 `randomisation_statistic.computed_by`와 같다. Rep은 𝒵_dec의 함수이므로 (B2.17)의 조건부형이 성립한다.",
            "7. p는 Rep의 모든 캠페인(성공, 부분, 거짓 인증 실패, 규칙 (a) 뒤 인증이 남지 않은 결론 없음)에서 계산한다. 인증이 남지 않으면 p = 1이다. Rep 밖(관문 STOP, 무효, 끊김, 거부, A나 B의 C1 decode 무결성 실패, F13 내보내기 충실도 `refetch`·공개 `submission_B.json` 대조 실패)에서는 계산하지 않으며(이 경우 v4.3.1 `referee_v42.unseal`은 SIGMA를 열지 않는다), Rep 안에서 SIGMA 개봉 직후 `AUDIT_BINDING_NOT_SIGMA`(`audit_binding != σ`)가 발견된 경우에도 `outcome = \"no-conclusion\"`, `p = \"NOT COMPUTED\"`로 억제한다(Rep을 `{binding = σ}`로 조건부화하지 않으므로 정리 B2의 `P(computed ∧ p ≤ α | Rep) ≤ α` 유지). 이는 동결 등록 `randomisation_statistic.computed_by`와 일치한다.",
        ),
        # 16. §B3 순서 2–3 (L1-N2: accurate dupblock_B local write + public publish ordering)
        (
            "V16_secB3_order",
            "2. 심판이 decode 무결성(v4.2 C1)을 확인한다. 그다음 C′, DUPLICATE_KEY 표지, 차단 수를 계산해 공개한다. 이때 N_h(C′)와 G_{C′} 표도 공개할 수 있다(권고).\n"
            "3. 그다음에 표적 봉인을 공개로 연다. 공개된 약속값으로 봉인 사상을 검증한다.",
            "2. 심판이 decode 무결성(C1)과 내보내기 충실도(F13, 공개 `submission_B.json` 대조 포함) 및 PSI 단계 유효성(Rep 확정)을 확인한 뒤 C′, DUPLICATE_KEY 표지, 차단 수를 `publish/dupblock_B.json`에 기록한다(이때 `decode_B` 약속값은 이미 공개되어 있으며 C′는 그 결정적 함수다).\n"
            "3. Rep이 성립한 경우에만(`verdict_due`이고 PSI·C1·F13 통과) `s4g_referee.py final`이 표적 봉인(SIGMA)을 열어 공개된 약속값과 대조하고, 사용자는 `dupblock_B.json`·`outcome.json`·`opened_map.json`을 공개한다(Rep 밖이면 SIGMA를 열지 않는다).",
        ),
        # 17. §B4 two tools hashes & reblind_v4x & B4.1 (update w16 hashes & paths)
        (
            "V17_secB4_tools",
            "- v4.x용 도구는 이력상 세 단계가 있다(결정 H-D7 (4), H-D8 (2)·(3)·(4)). (i) 초안 판 1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`(sha256 `5a939ec4…0235cb`)와 `REBLIND_V4X_RULE.json`(sha256 `380ca6be…3cb791`)은 아래 결함(B-1) 때문에 폐기되었다(v4.3 `check_user_package.py`·`s0_preflight.py`가 거부). (ii) v4.2 판 2는 `reblind_v4x.py`(`e3b11324…37e68`), `REBLIND_V4X_RULE.json`(`38ca4205…bb34e`), `derive_check.py`(`5d0950dc…2fae`)로 솔트 약속값과 PSI/SIGMA 2봉인 분리를 넣었다. (iii) v4.3 단일 사용자 패키지(`w15_campaign_v4_3/USER_PACKAGE/secrets/`) 고정본은 `reblind_v4x.py`(sha256 `b2f49c8c…326b84`), `REBLIND_V4X_RULE.json`(sha256 `38ca4205…bb34e`), `derive_check.py`(sha256 `5ac33980…fb10105`)이며, 판 2에 검증 실행 가드(`verified_run.py`, H-D8 (2))와 체인 R 반환 묶음·종료 기록 σ 위생(S1–S5) 및 인스턴스 소각 규칙(H-D8 (3))을 더했다.",
            f"- v4.x용 도구는 이력상 세 단계가 있다(결정 H-D7 (4), H-D8 (2)·(3)·(4), H-D8a). (i) 초안 판 1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`(sha256 `5a939ec4…0235cb`)와 `REBLIND_V4X_RULE.json`(sha256 `380ca6be…3cb791`)은 아래 결함(B-1) 때문에 폐기되었다(`check_user_package.py`·`s0_preflight.py`가 거부). (ii) v4.2 판 2는 `reblind_v4x.py`(`e3b11324…37e68`), `REBLIND_V4X_RULE.json`(`38ca4205…bb34e`), `derive_check.py`(`5d0950dc…2fae`)로 솔트 약속값과 PSI/SIGMA 2봉인 분리를 넣었다. (iii) v4.3.1 단일 사용자 패키지(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/`) 고정본은 `reblind_v4x.py`(sha256 `{short_sha(p_rb)}`), `REBLIND_V4X_RULE.json`(sha256 `{short_sha(p_rr)}`), `derive_check.py`(sha256 `{short_sha(p_dc)}`)이며, 판 2에 검증 실행 가드(`verified_run.py`, H-D8 (2))와 체인 R 반환 묶음·종료 기록 σ 위생(S1–S5) 및 인스턴스 소각 규칙(H-D8 (3), H-D8a 같은 시도 소각 거부)을 더했다.",
        ),
        (
            "V18_secB4_reblind_path",
            "등록된 판 2(`e3b11324…37e68`; v4.3 검증 가드 적용본 `w15_campaign_v4_3/USER_PACKAGE/secrets/reblind_v4x.py` `b2f49c8c…326b84`)",
            f"등록된 판 2(`e3b11324…37e68`; v4.3/v4.3.1 검증 가드 적용본 `w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py` `{short_sha(p_rb)}`)",
        ),
        (
            "V19_secB4_after_B41",
            "등록된 판 2(`e3b11324…37e68`)와 v4.3 고정 도구(`w15_campaign_v4_3/USER_PACKAGE/secrets/reblind_v4x.py` `b2f49c8c…326b84`)",
            f"등록된 판 2(`e3b11324…37e68`)와 v4.3/v4.3.1 고정 도구(`w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py` `{short_sha(p_rb)}`)",
        ),
        # 18. §B4 req 3 & req 12 (L1-N2, L1-N3, L1-N4)
        (
            "V20_secB4_req3_same_attempt_burn",
            "`hwlib.submit_job`은 다른 시도가 소각한 인스턴스로의 Job B 제출을 거부한다.",
            "`hwlib.submit_job`은 같은 시도 내 선행 `--record-burn`·`sigma_seal_opened`를 포함해(동일 시도의 `targets_job_submission_intent`만 예외) 어떤 소각 기록이든 존재하는 인스턴스로의 Job B 제출을 거부한다(H-D8a `L1-N3`).",
        ),
        (
            "V21_secB4_req12_invalid_no_open",
            "SIGMA 봉인은 `s4g_referee.py final` 안에서 표적 job(Job B)이 내보내지고 분석된 경우(`hwlib.verdict_due`)에 한해, decode 약속값과 중복 키 차단 결과가 공개되고 PSI 단계에서 Rep이 고정된 뒤에만 연다(`hwlib.load_sigma_checked`가 그 외의 경우 거부하며, 열기 전에 `$INST/USE_LEDGER.jsonl`에 소각 기록을 남긴다).",
            "SIGMA 봉인은 `s4g_referee.py final` 안에서 표적 job(Job B)이 내보내지고 분석되었고(`hwlib.verdict_due`) C1·F13(공개 `submission_B.json` 대조 포함)·PSI 단계 유효성까지 모두 통과해 Rep이 성립한 경우에 한해, `decode_B` 약속값이 공개되고 `publish/dupblock_B.json`이 기록된 뒤에만 연다(H-D8a `L1-N4`: C1/F13 실패나 PSI `INVALID`이면 SIGMA를 열지 않고 `outcome = \"no-conclusion\"`, `sigma_seal = closed`로 마친다; 열기 전에 `$INST/USE_LEDGER.jsonl`에 소각 기록을 남긴다).",
        ),
        # 19. §B5 item 7 (L1-N1)
        (
            "V22_secB5_item7",
            "7. 사람 검토. 이 PART는 같은 모델(Claude)의 에이전트가 쓰고 확인했다.",
            "7. 사람 검토. 이 PART의 원문은 Claude Opus 5.5 세션들이 쓰고 확인했고, v4.3/v4.3.1 개정과 V-eval6/V-eval7 검증은 Antigravity(Gemini 4)가 교차 모델로 수행했다(사람 전문가 검토와 v4.3/v4.3.1 Fable 재검토는 없음).",
        ),
        # 20. §E row 47 (all v4.3.1 pinned hashes)
        (
            "V23_secE_row47",
            "| 47 | 인용 sha256 | 이력(V-theory42): `b1_dup_block.json` `1c9c7410…8f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, v1 `reblind_v4x.py` `5a939ec4…0235cb`, v1 `REBLIND_V4X_RULE.json` `380ca6be…3cb791`; v4.3 통합 `USER_PACKAGE/`: `rule/RULE_V42_NOTE.md` `8e6b14ff…3835e1`, `rule/rule_v42_extras.py` v3 `19da1351…c173f5`, `protocol42/referee_v42.py` `adea84c2…92a8286`, `guide/ref/verified_run.py` `fb4efe85…5dbb127`, `secrets/REBLIND_V4X_RULE.json` v2 `38ca4205…bb34e`, `secrets/reblind_v4x.py` `b2f49c8c…326b84`, `secrets/derive_check.py` `5ac33980…fb10105` | `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. 이력 값은 V-theory42 재계산(`c0_hashes.json`)이고, v4.3 통합 값은 `w15_campaign_v4_3/campaign_v4_3.json`(동결 등록; 초안 `campaign_v4_3_DRAFT.json`에서 36개 `USER_PACKAGE/` 핀 동일)의 `pins`이다. |",
            f"| 47 | 인용 sha256 | 이력(V-theory42): `b1_dup_block.json` `1c9c7410…8f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, v1 `reblind_v4x.py` `5a939ec4…0235cb`, v1 `REBLIND_V4X_RULE.json` `380ca6be…3cb791`; v4.3.1 동결 `w16_campaign_v4_3_1/USER_PACKAGE/`(37파일): `rule/RULE_V42_NOTE.md` `{short_sha(p_note)}`, `rule/rule_v42_extras.py` v3 `{short_sha(p_rx)}`, `protocol42/referee_v42.py` `{short_sha(p_rv)}`, `protocol42/budget_v42.py` `{short_sha(p_bv)}`, `protocol42/prejob_v431.py` `{short_sha(p_pj)}`, `guide/ref/verified_run.py` `{short_sha(p_vr)}`, `guide/ref/hwlib.py` `{short_sha(p_hw)}`, `guide/ref/s3_probe.py` `{short_sha(p_s3)}`, `guide/ref/s4g_referee.py` `{short_sha(p_s4g)}`, `guide/ref/s4p_order.py` `{short_sha(p_s4p)}`, `secrets/REBLIND_V4X_RULE.json` `{short_sha(p_rr)}`, `secrets/reblind_v4x.py` `{short_sha(p_rb)}`, `secrets/derive_check.py` `{short_sha(p_dc)}` | `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. 이력 값은 V-theory42 재계산(`c0_hashes.json`)이고, v4.3.1 값은 `w16_campaign_v4_3_1/campaign_v4_3_1.json`(동결 등록; 37개 `USER_PACKAGE/` 핀)의 `pins`이다. |",
        ),
    ]

    applied = []
    for eid, old, new in edits:
        cnt = text.count(old)
        assert cnt == 1, f"{eid}: expected 1 occurrence, found {cnt}"
        text = text.replace(old, new, 1)
        applied.append({"id": eid, "occurrences": cnt})

    # Verify ZERO residual forbidden/stale tokens from AUDIT L1-M2 / L1-M4
    for bad in ("load_isa_audit", "등록하지 않은 초안", "실행하지 않은 C1", "모든 요소는 초안", "등록 초안"):
        assert bad not in text, f"Residual stale phrase found: {bad}"
    # sealed_map_commitment_sha256 may only appear in the explicit deprecation note we just wrote
    sm_lines = [l for l in text.splitlines() if "sealed_map_commitment_sha256" in l]
    assert len(sm_lines) == 1 and "금지됨" in sm_lines[0], sm_lines

    os.makedirs(DST_DIR, exist_ok=True)
    out_bytes = text.encode("utf-8")
    with open(DST, "wb") as fh:
        fh.write(out_bytes)
    dst_sha = sha_bytes(out_bytes)
    assert sha_bytes(open(SRC, "rb").read()) == SRC_WANT

    prov = {
        "format": "w16-theory-v431-provenance/1",
        "created": "2026-12-08",
        "source_file": "w15_campaign_v4_3/theory/THEOREM_v4_3.md",
        "source_sha256": SRC_WANT,
        "source_untouched": True,
        "output_file": "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md",
        "output_sha256": dst_sha,
        "n_edits": len(applied),
        "applied": applied,
        "audit_items_closed": ["L1-M2", "L1-M3", "L1-M4", "L1-N1", "L1-N2", "L3-M1"],
        "math_bounds_unchanged": {"per_key_bound": 9e-7, "campaign_bound": 9e-6, "randomisation_bound": "2/10!"},
    }
    with open(PROV, "w", encoding="utf-8") as fh:
        json.dump(prov, fh, indent=1, ensure_ascii=False)
        fh.write("\n")

    print(json.dumps({"output_file": DST, "output_sha256": dst_sha, "n_applied": len(applied), "source_untouched": True}))


if __name__ == "__main__":
    main()
