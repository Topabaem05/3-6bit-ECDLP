#!/usr/bin/env python3
"""Build conflict-free, sequentially-verified THEOREM_v4_2.md edit list for Campaign v4.3.

Merges:
  - w15_campaign_v4_3/fix_integrity/out/theorem_v4_2_edits.json (T01..T16)
  - w15_campaign_v4_3/fix_sigma/out/theorem_b4_edits.json       (B4-1..B4-8)
  - w15_campaign_v4_3/fix_package/out/registration_changes.json  (theorem_v4_2_suggestions)

Resolves overlaps (lines 1292, 1303-1314, 1330, 1345-1363) into ONE
conflict-free sequence, substitutes actual integrated USER_PACKAGE/ paths and
sha256 pins from campaign_v4_3_DRAFT.json, and dry-applies every edit in memory
to w14_campaign_v4_2/theory/THEOREM_v4_2.md (WITHOUT modifying the file on disk).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

R6 = pathlib.Path("/Users/topamini/code/양자연구/research/r6_m4_redesign")
W14 = R6 / "w14_campaign_v4_2"
W15 = R6 / "w15_campaign_v4_3"
THEOREM = W14 / "theory" / "THEOREM_v4_2.md"
DRAFT_REG = W15 / "campaign_v4_3_DRAFT.json"
OUT_PATH = W15 / "integrate" / "out" / "theory_edits_unified.json"
EXPECTED_THEOREM_SHA = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def short_sha(h: str, head: int = 8, tail: int = 6) -> str:
    return f"{h[:head]}…{h[-tail:]}"


def main() -> int:
    theorem_sha_before = sha256_file(THEOREM)
    if theorem_sha_before != EXPECTED_THEOREM_SHA:
        raise RuntimeError(
            f"THEOREM_v4_2.md sha256 mismatch: {theorem_sha_before} != {EXPECTED_THEOREM_SHA}"
        )

    reg = json.loads(DRAFT_REG.read_text("utf-8"))
    pins = reg["pins"]

    def pin_short(rel: str, head: int = 8, tail: int = 6) -> str:
        key = f"w15_campaign_v4_3/USER_PACKAGE/{rel}"
        if key not in pins:
            raise KeyError(f"Missing pin in DRAFT registration: {key}")
        return short_sha(pins[key], head, tail)

    def pin_full(rel: str) -> str:
        key = f"w15_campaign_v4_3/USER_PACKAGE/{rel}"
        if key not in pins:
            raise KeyError(f"Missing pin in DRAFT registration: {key}")
        return pins[key]

    # Verify REBLIND_V4X_RULE.json still defines outputs.operator
    rule_json = json.loads((W15 / "USER_PACKAGE" / "secrets" / "REBLIND_V4X_RULE.json").read_text("utf-8"))
    if "operator" not in rule_json.get("outputs", {}):
        raise RuntimeError("REBLIND_V4X_RULE.json missing outputs.operator")

    h_note = pin_short("rule/RULE_V42_NOTE.md")
    h_extras = pin_short("rule/rule_v42_extras.py")
    h_referee = pin_short("protocol42/referee_v42.py", 8, 7)
    h_vrun = pin_short("guide/ref/verified_run.py", 8, 7)
    h_reblind_rule = pin_short("secrets/REBLIND_V4X_RULE.json", 8, 5)
    h_reblind = pin_short("secrets/reblind_v4x.py", 8, 6)
    h_derive = pin_short("secrets/derive_check.py", 8, 7)

    # Load upstream proposals to check provenance verbatim
    fi = json.loads((W15 / "fix_integrity" / "out" / "theorem_v4_2_edits.json").read_text("utf-8"))
    fs = json.loads((W15 / "fix_sigma" / "out" / "theorem_b4_edits.json").read_text("utf-8"))
    fi_by_id = {e["id"]: e for e in fi["edits"]}
    fs_by_id = {e["id"]: e for e in fs["edits"]}

    edits = [
        {
            "id": "U01_sec0_1_registration_items",
            "section": "§0.1 상태",
            "line": 17,
            "sources": ["fix_integrity:T01_sec0_1_registration_items", "fix_package:paths"],
            "scope": "H-D8 (5) — v4.2/v4.3 코드·등록 반영 상태 갱신 (통합 USER_PACKAGE 경로·해시)",
            "old_text": fi_by_id["T01_sec0_1_registration_items"]["old_text"],
            "new_text": (
                "- 같은 등록 개정의 항목 (1)–(3)은 캠페인 v4.2 등록(`w14_campaign_v4_2/campaign_v4_2.json`)과 "
                f"v4.3 단일 사용자 패키지 고정 사본(`w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md` sha256 `{h_note}`, "
                f"`w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `{h_extras}`)에 반영되었다. "
                "즉 (1) `theory.assumption`이 (A0.19)–(A0.23)의 형태를 쓰고, (2) 등록 `randomisation_statistic.null_hypothesis`와 "
                "`RULE_V42_NOTE.md`가 사영된 𝒵_dec(§B0) 위의 (H_σ)를 쓰며, (3) 등록 결과표와 `rule_v42_extras.py`가 "
                "\"partial (DUPLICATE_KEY)\" 표지를 낸다. 원본 `w14_campaign_v4_2/rule/`(v1)은 이력으로만 남아 있으며 "
                "어긋나는 곳에서는 이 문서와 등록이 우선한다(§0.3 \"이름 대응\")."
            ),
        },
        {
            "id": "U02_sec0_3_name_mapping",
            "section": "§0.3 읽기 안내 (이름 대응)",
            "line": 65,
            "sources": ["fix_integrity:T02_sec0_3_name_mapping", "fix_package:suggestion_L65"],
            "scope": "H-D8 (4)+(5) — RULE_V42_NOTE·rule_v42_extras v4.3 USER_PACKAGE 경로·정합성",
            "old_text": fi_by_id["T02_sec0_3_name_mapping"]["old_text"],
            "new_text": (
                f"**이름 대응.** `w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md`(등록 고정 사본 sha256 `{h_note}`, "
                "v1 이력 원본 `w14_campaign_v4_2/rule/RULE_V42_NOTE.md`)의 보조정리 A1, A2, A3은 이 문서의 보조정리 B1.1, B1.2, B1.3이다. "
                "그 문서의 보조정리 B2는 이 문서의 따름정리 B2.1이다. 그 문서의 정리 B는 이 문서의 정리 B2다. "
                "이 문서의 보조정리 A1(근사 곱 법칙 상한)은 RULE_V42_NOTE의 보조정리 A1과 다른 것이다. "
                f"등록이 고정한 `RULE_V42_NOTE.md`(`{h_note}`)와 `rule_v42_extras.py` v3(`{h_extras}`)은 "
                "이 문서의 세 정정(규칙 (a) 뒤 인증 한정 및 J ∩ DUP 지운 거짓 1 공개, 사영된 𝒵_dec 위의 (H_σ), "
                "DUP 시 \"partial (DUPLICATE_KEY)\" 표지)을 이미 반영한다. "
                "v1 원본(`w14_campaign_v4_2/rule/`)과 이 문서가 어긋나는 곳에서는 이 문서와 등록이 우선한다."
            ),
        },
        {
            "id": "U03_secA6_item13_reanalysis_and_burn",
            "section": "§A6 덮이지 않는 것 (항목 13)",
            "line": 765,
            "sources": ["fix_package:suggestion_L765", "fix_sigma:S4_burn_rule"],
            "scope": "H-D8 (3)+(4) — 구 package/guide 경로를 USER_PACKAGE로 갱신하고 소각·새 재블라인드 규칙 반영",
            "old_text": (
                "| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. "
                "그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). "
                "v4.2 운영 안내서 §9 표는 A·B 데이터 뒤의 같은 날 재시도를 두지 않는다. "
                "다른 창의 새 시도는 체인 조각 `attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. "
                "새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, "
                "가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). "
                "| THEOREM_v4 명제 4b, `package/guide/OPERATOR_GUIDE_KO.md` §9 |"
            ),
            "new_text": (
                "| 13 | 등록 밖 재분석과 재실행 | 같은 표적 데이터의 재분석, 다른 설계(L-direct)의 분석, 무효나 취소 뒤 Job B 재실행과 보고는 (B3)을 깬다. "
                "그런 분석은 명제 4b의 합으로 세야 한다. 상한은 분석 횟수만큼 커진다(두 번이면 1.8 × 10⁻⁶). "
                "v4.3 운영 안내서(`w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md`) §2·§9는 A·B 데이터 뒤의 같은 날 재시도를 두지 않으며, "
                "소각된 인스턴스(SIGMA 개봉·Job B 제출·비공개 반환 자료 이탈)의 재사용을 `USE_LEDGER.jsonl`과 `s0_preflight`/`submit_job`으로 금지하고 "
                "실무 기본 원칙으로 시도마다 새 재블라인드 인스턴스를 쓰도록 안내한다(H-D8 (3), §B4 요구 3). "
                "다른 창의 새 시도는 등록 `operator_chain.attempt_rules`(규칙 H, W)를 따르고, QPU 사용 뒤에도 허용된다. "
                "새 시도가 같은 Σ로 Job B를 다시 분석하면 이 항목에 든다. 새 Σ의 시도도 표적을 분석하면 시도마다 b와 10·b가 따로 성립하고, "
                "가족 오류는 시도마다 더해진다. 같은 태그 Job B의 이중 제출, 재시도, 취소 뒤 재제출에서 결과를 본 뒤 하나를 고르는 것도 이 항목에 든다(§A0.4). "
                "| THEOREM_v4 명제 4b, `w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` §2·§9 |"
            ),
        },
        {
            "id": "U04_secA6_item15_INT",
            "section": "§A6 덮이지 않는 것 (항목 15)",
            "line": 767,
            "sources": ["fix_integrity:T03_secA6_item15_INT", "fix_package:suggestion_L767"],
            "scope": "H-D8 (2)+(4)+(5) — (INT) C1·F13 refetch 필수·v4.3 verified_run 바이트코드/적재 시 무결성 반영",
            "old_text": fi_by_id["T03_secA6_item15_INT"]["old_text"],
            "new_text": (
                "| 15 | 결정 경로 무결성 (INT) | (INT)는 세 부분이다(§A3.3). (INT-D2) 공개 뒤 decode 불변, "
                "(INT-D1) decode가 공개 샷 파일에 대한 고정 분석자의 출력, (INT-E) 공개 샷 파일이 등록 IBM job의 행이다. "
                "v4.1 고정 `referee_v41`은 셋 모두 확인하지 않으며 체인 R `committed()`가 (INT-D2)만 확인했다. "
                "v4.3 고정 단일 패키지(`w15_campaign_v4_3/USER_PACKAGE/`) 체인은 "
                "(1) `protocol42/referee_v42.py`의 `check_decode`(C1, 재현 포함)를 모든 판정과 봉인 열기 전에 두어 (INT-D1)과 (INT-D2)를 확인하고, "
                "(2) 심판의 다시 가져오기(`guide/ref/s4g_referee.py refetch`, F13; v4.3에서는 `gate`/`final` 전 `refetch_<job>.json` 존재를 사전 강제)와 "
                "`referee_v42.export_check`로 등록 `ibm_job_id`의 결과를 다시 내보내 공개 샷 해시와 대조해 (INT-E)를 확인하며"
                "(운영자 로컬 파일은 신뢰 경로에서 빠지나, 한 사람 방식에서는 같은 계정이라는 한계가 남는다), "
                f"(3) v4.3(결정 H-D8 (2))의 검증 실행기 `guide/ref/verified_run.py`(sha256 `{h_vrun}`, "
                "`python -I -B -X pycache_prefix=<새 빈 0700 디렉터리>`)로 모든 체인 R 진입점과 `hwlib`, `protocol42`, `rule_v42_extras`를 "
                "적재 시 등록 핀과 대조한 바이트에서만 컴파일·실행하고 패키지·작업 공간·분석자·인스턴스의 바이트코드·심볼릭 링크·비고정 파일을 거부한다. "
                "단, \"한 사람\" 방식과 로컬 루트 오브 트러스트(`tools/check_user_package.py`와 `verified_run.py` 해시 사전 대조)의 절차적 전제는 남는다. "
                "| H8 RESULTS §3.3, §7 조건 1, `verification/v_eval4_parts/H2/RESULTS.md` §4 R16, "
                "`verification/v_eval5/VERIFICATION.md` §4.1 P4, `w15_campaign_v4_3/integrate/RESULTS.md` |"
            ),
        },
        {
            "id": "U05_secA6_item16_GA_loadcheck",
            "section": "§A6 덮이지 않는 것 (항목 16)",
            "line": 768,
            "sources": ["fix_integrity:T04_secA6_item16_GA_loadcheck"],
            "scope": "H-D8 (2)+(5) — C2 감사 코드 적재 시 해시 검사 및 v4.3 검증 바이트 실행 반영",
            "old_text": fi_by_id["T04_secA6_item16_GA_loadcheck"]["old_text"],
            "new_text": fi_by_id["T04_secA6_item16_GA_loadcheck"]["new_text"],
        },
        {
            "id": "U06_partB_header_module_cite",
            "section": "PART B 머리말",
            "line": 805,
            "sources": ["fix_integrity:T05_partB_header_module_cite", "fix_package:suggestion_L805"],
            "scope": "H-D8 (4)+(5) — USER_PACKAGE/rule/ 고정 사본 경로 및 v3 sha256 갱신",
            "old_text": fi_by_id["T05_partB_header_module_cite"]["old_text"],
            "new_text": (
                "- 규칙의 정의와 코드는 v4.3 단일 사용자 패키지 고정 사본 `w15_campaign_v4_3/USER_PACKAGE/rule/`에 있다"
                f"(`RULE_V42_NOTE.md` sha256 `{h_note}`, `rule_v42_extras.py` v3 sha256 `{h_extras}`; "
                "이력 원본 v1 `w14_campaign_v4_2/rule/` `4857ba1e…203a` / `62f4793d…43fe`, "
                "v4.2 고정 v2 `d955b7a2…32a7`에서 계승). 이 PART는 그 정의를 따른다."
            ),
        },
        {
            "id": "U07_secB0_two_seals",
            "section": "§B0 기호",
            "line": 829,
            "sources": ["fix_integrity:T06_secB0_two_seals"],
            "scope": "H-D8 (5) — PSI/SIGMA 봉인 분리 반영",
            "old_text": fi_by_id["T06_secB0_two_seals"]["old_text"],
            "new_text": fi_by_id["T06_secB0_two_seals"]["new_text"],
        },
        {
            "id": "U08_secB0_1_C1_table",
            "section": "§B0.1 v4.2가 v4.1에 더하는 것과 키당 상한",
            "line": 848,
            "sources": ["fix_integrity:T07_secB0_1_C1_table"],
            "scope": "H-D8 (5) — C1 + F13(INT-E) + v4.3 verified_run 반영",
            "old_text": fi_by_id["T07_secB0_1_C1_table"]["old_text"],
            "new_text": fi_by_id["T07_secB0_1_C1_table"]["new_text"],
        },
        {
            "id": "U09_secB2_jdup_count",
            "section": "§B2 따름정리 B2.2 아래",
            "line": 1160,
            "sources": ["fix_integrity:T08_secB2_jdup_count"],
            "scope": "H-D8 (5) — r3_jdup 실측 반영",
            "old_text": fi_by_id["T08_secB2_jdup_count"]["old_text"],
            "new_text": fi_by_id["T08_secB2_jdup_count"]["new_text"],
        },
        {
            "id": "U10_secB2_kat_rule_path",
            "section": "§B2 틀리는 경우 3 (샌 σ)",
            "line": 1206,
            "sources": ["fix_package:paths"],
            "scope": "H-D8 (4) — 구 package/secrets/REBLIND_V4X_RULE.json 경로를 USER_PACKAGE로 갱신",
            "old_text": (
                "   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`package/secrets/REBLIND_V4X_RULE.json` `outputs.operator`, "
                "kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. "
                "이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다."
            ),
            "new_text": (
                "   - KAT 회로는 키 2, 3의 표적 회로와 같은 회로다(`w15_campaign_v4_3/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` "
                "`outputs.operator`, kf_gap/check C2 설명). 그래서 회로를 비교하면 σ⁻¹(2)와 σ⁻¹(3)이 바로 드러난다. "
                "이 문서는 봉인 대응표를 읽지 않으므로 바이트 비교는 하지 않았다."
            ),
        },
        {
            "id": "U11_secB3_item3_NOT_COMPUTED",
            "section": "§B3 사전 등록 항목 3",
            "line": 1226,
            "sources": ["fix_integrity:T09_secB3_item3_NOT_COMPUTED"],
            "scope": "H-D8 (5) 핵심 — p 계산의 모든 예외를 NOT COMPUTED로 기록하고 표적 상태·판정을 절대 중단하지 않음",
            "old_text": fi_by_id["T09_secB3_item3_NOT_COMPUTED"]["old_text"],
            "new_text": (
                "3. 계산은 두 방법((B2.6)의 루크 다항식, (B2.7)의 영구식)이 같고 합이 10!일 때만 값을 낸다. "
                "아니면 p를 \"NOT COMPUTED\"(계산 안 됨)로 적고 아무것도 주장하지 않는다. "
                f"v4.3 고정 코드(`w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py` v3 sha256 `{h_extras}`, "
                f"`w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py` sha256 `{h_referee}`)는 이 규칙을 이중으로 강제한다. "
                "첫째, `target_statuses_v42`는 표적 상태, 중복 키 차단, 캠페인 분류를 먼저 확정하고 마지막에 "
                "`perm_pvalue_or_not_computed`를 부르며, 이 함수는 `(ValueError, ArithmeticError)`뿐 아니라 p 계산에서 발생하는 "
                "모든 `Exception`(`RuntimeError`, `TypeError`, `MemoryError`, `RecursionError` 등 포함; "
                "`KeyboardInterrupt`·`SystemExit` 같은 `BaseException`은 전파)을 잡아 `computed=False`, `p=\"NOT COMPUTED\"`, "
                "`error_type=<예외 형>`을 돌려준다(예외 문구 전문은 등록 실패 부류인 `ValueError`/`ArithmeticError`에만 싣고 "
                "그 밖의 예외는 형 이름만 공개한다). 둘째, `referee_v42.unseal`은 `target_statuses_v42` 호출을 `try`/`except Exception`으로 감싸, "
                "예외가 바깥으로 새더라도 `compute_p=False`로 표적 상태와 캠페인 분류를 다시 계산하고 "
                "`p=\"NOT COMPUTED\"`(예외 형 및 `reason=\"P_COMPUTATION_RAISED_IN_target_statuses_v42\"`)를 기록한다. "
                "따라서 p 계산의 어떤 예외도 표적 상태·중복 차단·캠페인 분류를 바꾸거나 중단하지 않으며, "
                "표적 상태 계산 자체(`dup_key_block` 등)의 실패만 안전 쪽으로 판정을 중단한다."
            ),
        },
        {
            "id": "U12_secB3_report_template_INTE",
            "section": "§B3 보고 문장 틀",
            "line": 1285,
            "sources": ["fix_integrity:T10_secB3_report_template_INTE"],
            "scope": "H-D8 (5) — F13 내보내기 충실도(INT-E) 반영",
            "old_text": fi_by_id["T10_secB3_report_template_INTE"]["old_text"],
            "new_text": fi_by_id["T10_secB3_report_template_INTE"]["new_text"],
        },
        {
            "id": "U13_secB4_two_tools_hashes",
            "section": "§B4 재블라인드 도구와의 관계 (두 도구)",
            "line": 1292,
            "sources": [
                "fix_integrity:T11_secB4_two_tools_hashes",
                "fix_sigma:B4-1",
                "fix_package:suggestion_L1329",
            ],
            "scope": "H-D8 (2)+(3)+(4)+(5) — v1 폐기, v2 이력, v4.3 통합 USER_PACKAGE/secrets/ 경로·해시 통합",
            "old_text": fi_by_id["T11_secB4_two_tools_hashes"]["old_text"],
            "new_text": (
                "- v4.x용 도구는 이력상 세 단계가 있다(결정 H-D7 (4), H-D8 (2)·(3)·(4)). "
                "(i) 초안 판 1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`(sha256 `5a939ec4…0235cb`)와 "
                "`REBLIND_V4X_RULE.json`(sha256 `380ca6be…3cb791`)은 아래 결함(B-1) 때문에 폐기되었다(v4.3 `check_user_package.py`·`s0_preflight.py`가 거부). "
                "(ii) v4.2 판 2는 `reblind_v4x.py`(`e3b11324…37e68`), `REBLIND_V4X_RULE.json`(`38ca4205…bb34e`), "
                "`derive_check.py`(`5d0950dc…2fae`)로 솔트 약속값과 PSI/SIGMA 2봉인 분리를 넣었다. "
                "(iii) v4.3 단일 사용자 패키지(`w15_campaign_v4_3/USER_PACKAGE/secrets/`) 고정본은 "
                f"`reblind_v4x.py`(sha256 `{h_reblind}`), `REBLIND_V4X_RULE.json`(sha256 `{h_reblind_rule}`), "
                f"`derive_check.py`(sha256 `{h_derive}`)이며, 판 2에 검증 실행 가드(`verified_run.py`, H-D8 (2))와 "
                "체인 R 반환 묶음·종료 기록 σ 위생(S1–S5) 및 인스턴스 소각 규칙(H-D8 (3))을 더했다."
            ),
        },
        {
            "id": "U14_secB4_reblind_v4x_status",
            "section": "§B4 reblind_v4x.py 서술 (판 1 결함과 판 2·v4.3 해소)",
            "line": 1303,
            "end_line": 1314,
            "sources": ["fix_sigma:B4-2", "fix_integrity:T12_secB4_reblind_v4x_status"],
            "scope": "H-D8 (3)+(5) — 판 1 결함, 판 2(F8·F9) 해소, v4.2 반환 묶음 누설(H2-f)과 v4.3(S1–S5) 해소 통합",
            "old_text": fs_by_id["B4-2"]["old_text"],
            "new_text": (
                "**reblind_v4x.py (판 1 결함과 판 2·v4.3 해소).**\n"
                "- σ: 새 표적 ID 10개를 정렬하고, 표적 키 10개를 `secrets.SystemRandom().shuffle`로 섞어 차례로 붙인다. "
                "그래서 σ는 균일한 전단사이고 ID, KAT 추첨, 순서 씨앗과 독립이다(CSPRNG가 이상적일 때).\n"
                "- KAT 키는 정렬된 새 KAT ID 위에서 따로 섞는다.\n"
                "- Job B 순서 씨앗은 `pub_order_v41.new_seed`(`secrets.token_hex(32)`)로 새로 뽑는다. 솔트는 약속값마다 독립인 `secrets.token_bytes(32)`다.\n"
                "- 출력 디렉터리가 git 작업 트리 안이면 도구가 거부한다.\n"
                "- **초안 판 1의 결함(V-theory42 B-1, 폐기):** 판 1(`5a939ec4…0235cb`)은 솔트 없는 운영자 매니페스트 해시(`operator_manifest_sha256`)를 "
                "공개 파생 등록에 실었고, 표적과 KAT를 한 봉인 사상(`referee_sealed/sealed_map.json`)에 두었다. "
                "매니페스트는 새 ID·역할(공개)과 ID 주석 줄만 바꾼 옛 회로의 sha256으로 이루어지므로 10! × 2! = 7,257,600개 배정 열거로 "
                "σ를 복원할 수 있었다(합성 재현 42,095번째 후보, 1.3 s, `c2_opman_leak_demo.json`; 판 1 인스턴스 실측 1/7,257,600 일치). "
                "폐기된 판 1 도구로 만든 인스턴스의 무작위화 p는 무효이며, 판 1은 쓰지 않는다.\n"
                "- **판 2의 해소(w14 integrate F8·F9):** 등록된 판 2(`e3b11324…37e68`; v4.3 검증 가드 적용본 "
                f"`w15_campaign_v4_3/USER_PACKAGE/secrets/reblind_v4x.py` `{h_reblind}`)는 `operator_manifest_sha256`을 없애고 "
                "운영자 쪽 32바이트 솔트(`operator/manifest_secret.json`)로 만든 `operator_manifest_commitment_sha256`만 공개한다. "
                "쓰기 전에 금지 해시 목록 + 변이 시험(다른 배정 4개 대 새 솔트)을 통과해야 하며, `derive_check.py --mode public`은 "
                "공개 파일의 모든 64-hex 값을 등록 값·W 함수·솔트 약속값으로 분류한다(10! × 2! 전수 열거 일치 0건: V-eval5 H2-e). "
                "봉인도 PSI(`referee_psi/`: KAT 키, KF, Job B 순서 씨앗 = S₀)와 SIGMA(`referee_sigma/`: 표적 ID → 키) 둘로 나누어 "
                "관문·유효성·감사가 SIGMA를 읽지 않는다(V-eval5 H2-d).\n"
                "- **v4.2 체인 R의 반환 묶음 누설(V-eval5 H2-f)과 v4.3 해소(H-D8 항목 (3), S1–S5):** "
                "v4.2에서는 판 2 인스턴스 자체의 공개 4파일은 깨끗했으나, 체인 R의 `operator/preflight.json`(솔트 없는 운영자 매니페스트 sha256과 "
                "그것을 넣은 실행 파일 다이제스트), `audit_receipt_{A,B}.json`(`isa_manifest_sha256`), 반환 묶음의 단일 최상위 `SHA256SUMS`"
                "(비공개 `operator_side/`·`referee_sealed/` 파일의 sha256 나열)가 공개 부분에 들어가 멈춘 시도 반환 묶음에서도 "
                "7,257,600개 열거로 σ를 복원할 수 있었고, `s4g_referee.py final`과 `s6_package.py`가 표적 데이터 없는 종료에서도 SIGMA를 열었다. "
                "v4.3(S1–S5)은 실행 파일 목록을 공개 형식만으로(`r6-hw-run-files/3`, S1), `isa_manifest_sha256`을 비공개 "
                "`operator/isa/audit_binding_{A,B}.json`으로 옮기고(S2), 표적 데이터가 없을 때 SIGMA 개봉을 금지하고(S3), "
                "인스턴스 소각 규칙(`USE_LEDGER.jsonl`, S4)과 반환 묶음 공개/비공개 분리 + σ 위생 검사(`sigma_hygiene.json`, S5)를 강제한다.\n"
                "- 키당 상한(정리 B0)은 σ의 비밀성을 쓰지 않으므로 위 누설 이력과 수정은 그 수학적 상한을 바꾸지 않는다."
            ),
        },
        {
            "id": "U15_secB4_after_lemma_B4_1",
            "section": "§B4 보조정리 B4.1 아래",
            "line": 1330,
            "sources": ["fix_sigma:B4-3", "fix_integrity:T13_secB4_after_lemma_B4_1"],
            "scope": "H-D8 (3)+(5) — 판 1, v4.2 반환 묶음, 판 2 + v4.3 S1–S5의 정확 구분",
            "old_text": fs_by_id["B4-3"]["old_text"],
            "new_text": (
                "- 판 1(`5a939ec4…0235cb`)에서는 공개 파생 등록의 `operator_manifest_sha256` 때문에, "
                "v4.2 체인 R에서는 반환 묶음의 `preflight.json`·`audit_receipt_{A,B}.json`·단일 `SHA256SUMS`(V-eval5 H2-f) 때문에 "
                "\"약속값을 뺀 모든 공개 파일이 W와 고정 기반 파일의 함수다\"라는 진술이 깨졌다. "
                f"등록된 판 2(`e3b11324…37e68`)와 v4.3 고정 도구(`w15_campaign_v4_3/USER_PACKAGE/secrets/reblind_v4x.py` `{h_reblind}`)에서는 "
                "세 솔트 약속값(`sigma`, `psi`, `operator_manifest`)과 Job B 순서 약속값을 뺀 인스턴스 공개 파일 전체가 W와 기반 파일의 함수이며"
                "(변이 시험과 `derive_check --mode public` 검사; V-eval5 H2-e 6,282개 σ 변형 차이 0), "
                "v4.3 체인 R(S1–S5)에서는 멈춘 시도를 포함한 모든 시도의 반환 묶음 공개 부분도 솔트 없는 σ 의존 값을 담지 않는다"
                "(`s6_package` σ 위생 검사와 7,257,600개 배정 전수 열거로 확인)."
            ),
        },
        {
            "id": "U16_secB4_req3_burn_rule",
            "section": "§B4 요구 조건 3 (인스턴스 재사용·소각 규칙)",
            "line": 1338,
            "sources": ["fix_sigma:B4-4"],
            "scope": "H-D8 (3) — S4 인스턴스 재사용·소각 규칙(USE_LEDGER.jsonl, s0_preflight/submit_job 거부)",
            "old_text": fs_by_id["B4-4"]["old_text"],
            "new_text": fs_by_id["B4-4"]["new_text"],
        },
        {
            "id": "U17_secB4_req6_public_hygiene",
            "section": "§B4 요구 조건 6 (모든 공개 가능 파일의 솔트 없는 σ 의존 금지)",
            "line": 1345,
            "sources": ["fix_sigma:B4-5", "fix_integrity:T14_secB4_req6_req8_req10_req12"],
            "scope": "H-D8 (3)+(5) — 멈춘 시도·종료 반환 묶음 포함 S1·S2·S5 위생 강제",
            "old_text": fs_by_id["B4-5"]["old_text"],
            "new_text": fs_by_id["B4-5"]["new_text"],
        },
        {
            "id": "U18_secB4_req8_two_seals",
            "section": "§B4 요구 조건 8 (PSI/SIGMA 봉인 분리)",
            "line": 1349,
            "sources": ["fix_sigma:B4-6", "fix_integrity:T14_secB4_req6_req8_req10_req12"],
            "scope": "H-D8 (3)+(5) — ψ의 PSI 전용 접근 및 _psi_only / PSI-only Rep 강제",
            "old_text": fs_by_id["B4-6"]["old_text"],
            "new_text": fs_by_id["B4-6"]["new_text"],
        },
        {
            "id": "U19_secB4_req10_referee_audit",
            "section": "§B4 요구 조건 10 (심판·감사의 봉인 분리 및 절차적 한계)",
            "line": 1353,
            "end_line": 1354,
            "sources": ["fix_sigma:B4-7", "fix_integrity:T14_secB4_req6_req8_req10_req12"],
            "scope": "H-D8 (3)+(5) — 심판/감사 PSI 전용 반영 및 r=11 회로 지식 절차적 한계 유지",
            "old_text": fs_by_id["B4-7"]["old_text"],
            "new_text": fs_by_id["B4-7"]["new_text"],
        },
        {
            "id": "U20_secB4_req11_outside_git",
            "section": "§B4 요구 조건 11 (저장소 밖 봉인)",
            "line": 1359,
            "sources": ["fix_integrity:T14_secB4_req6_req8_req10_req12"],
            "scope": "H-D8 (5) — 초안 조각 문구를 등록 reblind_derivation으로 갱신",
            "old_text": (
                "11. 봉인 자료는 모든 git 작업 트리 밖에 둔다. 옛 `reblind.py`를 쓰면 `--sealed-root`를 저장소 밖 경로로 지정하고 실행 기록에 남긴다. "
                "v4.x 초안 도구는 git 작업 트리 안의 출력을 거부한다. "
                "결정 H-D7 항목 (4)와 등록 초안 조각(`requires_from_other_parts.item_4_reblind`)도 \"저장소 밖 봉인\"을 요구한다."
            ),
            "new_text": (
                "11. 봉인 자료는 모든 git 작업 트리 밖에 둔다. 옛 `reblind.py`를 쓰면 `--sealed-root`를 저장소 밖 경로로 지정하고 실행 기록에 남긴다. "
                "v4.x 고정 도구는 git 작업 트리 안의 출력을 거부한다. "
                "결정 H-D7 항목 (4)와 등록 `reblind_derivation`도 \"저장소 밖 봉인\"을 요구한다."
            ),
        },
        {
            "id": "U21_secB4_req12_private_vs_open",
            "section": "§B4 요구 조건 12 (두 봉인 분리 + 표적 데이터 없는 종료/패키징 SIGMA 비개봉)",
            "line": 1360,
            "end_line": 1363,
            "sources": ["fix_sigma:B4-8", "fix_integrity:T14_secB4_req6_req8_req10_req12"],
            "scope": "H-D8 (3)+(5) — 방법 (i) PSI/SIGMA 분리와 v4.3 S3 verdict_due 비개봉 강제",
            "old_text": fs_by_id["B4-8"]["old_text"],
            "new_text": fs_by_id["B4-8"]["new_text"],
        },
        {
            "id": "U22_secB5_unchecked_1_2",
            "section": "§B5 확인하지 않은 것 1–2",
            "line": 1392,
            "end_line": 1393,
            "sources": ["fix_integrity:T15_secB5_unchecked_1_2", "integrate:v4.3_sigma_verification"],
            "scope": "H-D8 (3)+(5) — V-eval5 및 통합 v4.3 확인 상태와 남은 미확인 범위 갱신",
            "old_text": fi_by_id["T15_secB5_unchecked_1_2"]["old_text"],
            "new_text": (
                "1. v4.x 재블라인드 도구와 체인 R의 요구 1–12 충족 여부: v2 도구의 요구 6, 7, 12(PSI/SIGMA 분리, 솔트 약속값, "
                "10!×2! 전수 열거 일치 0건)는 V-eval5 H1H2(H2-d, H2-e)에서 확인되었고, V-eval5 H2-f가 찾은 멈춘 시도 반환 묶음 누설과 "
                "인스턴스 재사용 결함은 v4.3 H-D8 (3)(S1–S5) 통합본에서 수정되어 모든 실패 분기 반환 묶음에 대한 10!×2! = 7,257,600개 "
                "전수 열거 일치 0건과 SIGMA chmod 000 종료·패키징으로 확인되었다(`w15_campaign_v4_3/integrate/RESULTS.md`). "
                "요구 1–4, 10의 운영자 행동은 여전히 절차와 기록에 기댄다.\n"
                "2. `referee_v42.check_decode`(C1)와 `s4g_referee.py refetch`(F13)의 동작은 스텁 런타임, V-eval5 H8(C1 10/10, F13 7/7), "
                "그리고 v4.3 통합 리허설에서 확인되었다. 실제 IBM Runtime이 같은 `ibm_job_id`로 동일 결과를 돌려주는지와 "
                "\"한 사람\" 방식 밖의 분리 계정 검증은 아직 확인하지 않았다(§A6 항목 15)."
            ),
        },
        {
            "id": "U23_secE_row47_hashes",
            "section": "§E 표 행 47 (인용 sha256)",
            "line": 1651,
            "sources": ["fix_integrity:T16_secE_row47_hashes", "fix_package:suggestion_L1651"],
            "scope": "H-D8 (4)+(5) — 인용 sha256에 v4.3 통합 USER_PACKAGE 고정 모듈 해시 반영",
            "old_text": fi_by_id["T16_secE_row47_hashes"]["old_text"],
            "new_text": (
                "| 47 | 인용 sha256 | 이력(V-theory42): `b1_dup_block.json` `1c9c7410…8f6819`, "
                "`r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, "
                "v1 `reblind_v4x.py` `5a939ec4…0235cb`, v1 `REBLIND_V4X_RULE.json` `380ca6be…3cb791`; "
                f"v4.3 통합 `USER_PACKAGE/`: `rule/RULE_V42_NOTE.md` `{h_note}`, "
                f"`rule/rule_v42_extras.py` v3 `{h_extras}`, "
                f"`protocol42/referee_v42.py` `{h_referee}`, "
                f"`guide/ref/verified_run.py` `{h_vrun}`, "
                f"`secrets/REBLIND_V4X_RULE.json` v2 `{h_reblind_rule}`, "
                f"`secrets/reblind_v4x.py` `{h_reblind}`, "
                f"`secrets/derive_check.py` `{h_derive}` "
                "| `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. "
                "이력 값은 V-theory42 재계산(`c0_hashes.json`)이고, v4.3 통합 값은 "
                "`w15_campaign_v4_3/campaign_v4_3_DRAFT.json`의 `pins`이다. |"
            ),
        },
    ]

    # Sequential dry-apply verification in memory (NEVER touch THEOREM_v4_2.md!)
    orig = THEOREM.read_text("utf-8")
    cur = orig
    seq_checks = []
    for idx, ed in enumerate(edits, 1):
        old = ed["old_text"]
        new = ed["new_text"]
        c_orig = orig.count(old)
        c_seq = cur.count(old)
        if c_orig != 1 or c_seq != 1:
            raise RuntimeError(
                f"Edit {idx} ({ed['id']}) failed exact-once check: count_in_orig={c_orig}, count_in_seq={c_seq}"
            )
        if old == new:
            raise RuntimeError(f"Edit {idx} ({ed['id']}) is a no-op")
        cur = cur.replace(old, new, 1)
        ed["occurrences_in_orig"] = c_orig
        ed["occurrences_in_seq"] = c_seq
        seq_checks.append({"order": idx, "id": ed["id"], "orig_count": c_orig, "seq_count": c_seq})

    # Verify dry-applied output has no stale active package/ refs outside historical V-theory42 audit table (lines 1440-1475)
    stale_hits = []
    for lineno, ln in enumerate(cur.splitlines(), 1):
        if any(k in ln for k in ("package/draft/", "package/guide/", "package/secrets/")):
            # Allow explicit historical v1 / v4.1 / w12 citations
            cleaned = (
                ln.replace("w14_campaign_v4_2/package/secrets/", "")
                .replace("w13_campaign_v4_1/package/secrets/", "")
                .replace("w12_hw_package/secrets/", "")
            )
            if any(k in cleaned for k in ("package/draft/", "package/guide/", "package/secrets/")):
                stale_hits.append({"line": lineno, "text": ln[:160]})
    if stale_hits:
        raise RuntimeError(f"Residual stale package/ refs in dry-applied THEOREM: {stale_hits}")

    # Confirm THEOREM_v4_2.md on disk is completely unchanged
    theorem_sha_after = sha256_file(THEOREM)
    if theorem_sha_after != EXPECTED_THEOREM_SHA:
        raise RuntimeError("THEOREM_v4_2.md changed unexpectedly!")

    dry_sha = hashlib.sha256(cur.encode("utf-8")).hexdigest()

    out = {
        "format": "w15-campaign-v4.3-unified-theory-edits/1",
        "decision": "H-D8 (items 2, 3, 4, 5)",
        "target_file": "w14_campaign_v4_2/theory/THEOREM_v4_2.md",
        "target_sha256": theorem_sha_before,
        "applied_here": False,
        "draft_registration": {
            "file": "w15_campaign_v4_3/campaign_v4_3_DRAFT.json",
            "sha256": sha256_file(DRAFT_REG),
        },
        "integrated_module_pins_referenced": {
            "w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md": pin_full("rule/RULE_V42_NOTE.md"),
            "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py": pin_full("rule/rule_v42_extras.py"),
            "w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py": pin_full("protocol42/referee_v42.py"),
            "w15_campaign_v4_3/USER_PACKAGE/guide/ref/verified_run.py": pin_full("guide/ref/verified_run.py"),
            "w15_campaign_v4_3/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json": pin_full("secrets/REBLIND_V4X_RULE.json"),
            "w15_campaign_v4_3/USER_PACKAGE/secrets/reblind_v4x.py": pin_full("secrets/reblind_v4x.py"),
            "w15_campaign_v4_3/USER_PACKAGE/secrets/derive_check.py": pin_full("secrets/derive_check.py"),
        },
        "overlap_resolutions": [
            "Line 1292: merged fix_integrity T11 + fix_sigma B4-1 + fix_package USER_PACKAGE/secrets paths into U13",
            "Lines 1303-1314: merged fix_sigma B4-2 (full heading+bullets incl. H2-f & S1-S5) + fix_integrity T12 into U14",
            "Line 1330: merged fix_sigma B4-3 + fix_integrity T13 (incl. H2-e 6,282 sigma mutations + v4.3 S1-S5 7,257,600 enum) into U15",
            "Lines 1338, 1345-1363: kept fix_sigma B4-4 (req 3 burn rule) as U16, and split overlapping fix_integrity T14 vs fix_sigma B4-5..B4-8 into surgical non-overlapping edits U17 (req 6), U18 (req 8), U19 (req 10), U20 (req 11), U21 (req 12)",
            "Lines 17, 65, 765, 767, 805, 1206, 1392-1393, 1651: unified fix_package canonical USER_PACKAGE/ paths, fix_integrity T01-T03/T05/T15/T16, and integrated v4.3 DRAFT sha256 pins",
        ],
        "n_edits": len(edits),
        "dry_apply_verification": {
            "all_exact_once_in_orig": all(c["orig_count"] == 1 for c in seq_checks),
            "all_exact_once_in_sequence": all(c["seq_count"] == 1 for c in seq_checks),
            "residual_stale_package_refs": len(stale_hits),
            "dry_applied_sha256": dry_sha,
            "target_file_untouched": theorem_sha_after == EXPECTED_THEOREM_SHA,
        },
        "edits": edits,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "out": str(OUT_PATH),
        "n_edits": len(edits),
        "dry_applied_sha256": dry_sha,
        "target_file_untouched": True,
        "residual_stale_package_refs": len(stale_hits),
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
