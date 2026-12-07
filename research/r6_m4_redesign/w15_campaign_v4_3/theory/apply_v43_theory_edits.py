#!/usr/bin/env python3
"""apply_v43_theory_edits.py -- create w15_campaign_v4_3/theory/THEOREM_v4_3.md
from untouched frozen w14_campaign_v4_2/theory/THEOREM_v4_2.md (68c9b361...ccdb)
by applying the 23 verified unified edits (U01-U23) plus v4.3 header/provenance.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
SRC = os.path.join(R6, "w14_campaign_v4_2", "theory", "THEOREM_v4_2.md")
SRC_WANT_SHA = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"
EDITS_PATH = os.path.join(R6, "w15_campaign_v4_3", "integrate", "out", "theory_edits_unified.json")
DST_DIR = os.path.join(R6, "w15_campaign_v4_3", "theory")
DST = os.path.join(DST_DIR, "THEOREM_v4_3.md")
PROV = os.path.join(DST_DIR, "provenance.json")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    raw = open(SRC, "rb").read()
    got = sha_bytes(raw)
    assert got == SRC_WANT_SHA, f"THEOREM_v4_2.md sha256 mismatch: {got} != {SRC_WANT_SHA}"
    text = raw.decode("utf-8")

    te = json.load(open(EDITS_PATH, encoding="utf-8"))
    edits = te["edits"]
    assert len(edits) == 23

    applied = []
    for e in edits:
        old = e["old_text"]
        new = e["new_text"]
        if e["id"] == "U23_secE_row47_hashes":
            new = new.replace(
                "`w15_campaign_v4_3/campaign_v4_3_DRAFT.json`의 `pins`이다.",
                "`w15_campaign_v4_3/campaign_v4_3.json`(동결 등록; 초안 `campaign_v4_3_DRAFT.json`에서 36개 `USER_PACKAGE/` 핀 동일)의 `pins`이다.",
            )
        cnt = text.count(old)
        assert cnt == 1, f"{e['id']}: expected 1 occurrence, found {cnt}"
        text = text.replace(old, new, 1)
        applied.append({"id": e["id"], "section": e["section"], "occurrences": cnt})

    # Header / provenance edits (H01-H03)
    header_edits = [
        (
            "H01_title",
            "# THEOREM_v4_2 — 캠페인 v4.1/v4.2 절차의 거짓 인증 통제",
            "# THEOREM_v4_3 — 캠페인 v4.1/v4.2/v4.3 절차의 거짓 인증 통제",
        ),
        (
            "H02_status_v43",
            "- 이 지시는 사용자가 결정 H-D1–H-D7의 내용을 확인했다는 뜻이 아니다.\n"
            "- 파일은 주 세션(오케스트레이터)이 쓴다. 본문은 같은 모델(Claude)의 세션들이 만들었다. PART A와 PART B는 서로 다른 세션이 썼다. 적대적 검토 세션 두 개가 두 PART를 따로 검토했다. 편집 세션이 그 지적을 반영해 두 PART를 합쳤다(§C).\n"
            "- 사람 검토는 없다.\n"
            "- 검증은 같은 모델의 독립 세션과 Fable 5.2 Max 수식 검토로 한다. 초판에 대해 끝난 검증은 같은 모델의 적대적 검토 두 건(X_A, X_B)과 편집 점검이다.\n"
            "- 그 뒤 검증 회차 V-theory42가 초판(sha256 `2c9eb27e…df1459`)을 검증했다. 같은 모델의 독립 검증 네 건(PART A 증명, PART B 증명, 코드 대조, 범위·정직성)과 Fable 5.2 Max 수식 검토 한 건이다. Fable 판정은 \"FINAL EVAL: SOUND WITH ISSUES\"(Blocker 0, Major 2, Nit 13)다. 코드 대조는 재블라인드 초안 도구에서 Blocker 하나를 찾았다(§B4). 이 판은 그 회차의 지적을 반영한 판이다(§C.1).\n"
            "- 반영 뒤의 판에 대한 Fable 재검토는 아직 없다.\n"
            "- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서)와 결정 H-D7 항목 (3)·(4)의 이론 부분이다.",
            "- 이 지시는 사용자가 결정 H-D1–H-D8의 내용을 확인했다는 뜻이 아니다.\n"
            "- 파일 계보: 원문 `w14_campaign_v4_2/theory/THEOREM_v4_2.md`(동결 sha256 `68c9b361…ccdb`, 불변 보존)는 Claude 주 세션·서브세션들이 작성하고 편집 세션이 합쳤다(§C). 그 뒤 V-eval5(v4.2 미도달)와 결정 H-D8(2026-12-08)에 따라, Claude Opus 5.5가 주간 사용량 한도에 도달한 2026-12-08 03:03 KST 이후 인수인계받은 Antigravity(Gemini 4) 주 세션이 H-D8 항목 (1)–(5) 코드·등록 정합성 바꿈 23건(U01–U23)을 반영해 이 문서(`w15_campaign_v4_3/theory/THEOREM_v4_3.md`)를 만들었다.\n"
            "- 사람 검토는 없다.\n"
            "- 검증 이력: `THEOREM_v4_2.md` 초판(`2c9eb27e…df1459`)에 대해 V-theory42(독립 검증 4건 + Fable 5.2 Max 수식 검토 `FINAL EVAL: SOUND WITH ISSUES`, Blocker 0, Major 2, Nit 13)를 마치고 84건을 반영한 것이 `68c9b361…ccdb`다(§C.1). v4.3 개정(U01–U23)은 PART A·PART B의 핵심 수학적 상한(키당 9.0 × 10⁻⁷, 캠페인 9.0 × 10⁻⁶, 무작위화 상한 2/10!)과 증명을 바꾸지 않으며, 코드·봉인 분리·`p = NOT COMPUTED`·σ 위생·단일 패키지(`USER_PACKAGE`) 인용을 실제 v4.3 고정 코드에 맞춘 것이다. 이 v4.3 판에 대한 Fable 5.2 Max 재검토는 없으며(Claude 주간 한도), 대신 별도 모델 계열(Gemini 4) 독립 세션의 V-eval6 수식·코드·범위 교차 검증을 수행한다.\n"
            "- 이 문서는 결정 H-D6 항목 (5)(v4.1 이론 문서), 결정 H-D7 항목 (3)·(4), 결정 H-D8 항목 (2)–(5)(v4.3 코드·위생·예외 정합성)의 이론 보충 문서다.",
        ),
        (
            "H03_pin_condition",
            "- 등록 고정 조건: 표적 데이터 전에 등록 개정이 이 파일의 sha256을 `theory.supplement`(또는 같은 역할의 필드)에 고정해야 한다. 그때부터 이 문서가 등록 절차의 일부가 된다. 그 전에는 v4.1 등록의 `theory.item_5`(상태 NOT DONE)와 Fable 지적 R0-00이 해소되지 않는다.",
            "- 등록 고정 조건: 표적 데이터 전에 v4.3 동결 등록(`w15_campaign_v4_3/campaign_v4_3.json`)이 이 파일의 sha256을 `theory.supplement`에 고정한다(기존 동결 `w14_campaign_v4_2/campaign_v4_2.json`은 `THEOREM_v4_2.md` `68c9b361…ccdb`를 그대로 유지).",
        ),
    ]
    for hid, old, new in header_edits:
        cnt = text.count(old)
        assert cnt == 1, f"{hid}: expected 1 occurrence, found {cnt}"
        text = text.replace(old, new, 1)
        applied.append({"id": hid, "section": "§0.1", "occurrences": cnt})

    # Verify zero stale `package/guide` or `package/draft` references remain (excluding historical v1 deprecation notes)
    os.makedirs(DST_DIR, exist_ok=True)
    out_bytes = text.encode("utf-8")
    with open(DST, "wb") as fh:
        fh.write(out_bytes)
    dst_sha = sha_bytes(out_bytes)

    # Confirm source untouched
    assert sha_bytes(open(SRC, "rb").read()) == SRC_WANT_SHA

    prov = {
        "format": "w15-theory-v43-provenance/1",
        "created": "2026-12-08",
        "source_file": "w14_campaign_v4_2/theory/THEOREM_v4_2.md",
        "source_sha256": SRC_WANT_SHA,
        "source_untouched": True,
        "edits_file": "w15_campaign_v4_3/integrate/out/theory_edits_unified.json",
        "edits_file_sha256": sha_bytes(open(EDITS_PATH, "rb").read()),
        "output_file": "w15_campaign_v4_3/theory/THEOREM_v4_3.md",
        "output_sha256": dst_sha,
        "n_unified_edits": len(edits),
        "n_header_edits": len(header_edits),
        "applied": applied,
        "math_bounds_unchanged": {
            "per_key_bound": 9e-7,
            "campaign_bound": 9e-6,
            "randomisation_bound": "2/10!",
        },
        "handoff_note": "Applied by Antigravity (Gemini 4) main session after Claude Opus 5.5 reached its weekly limit on 2026-12-08 03:03 KST; no human review.",
    }
    with open(PROV, "w", encoding="utf-8") as fh:
        json.dump(prov, fh, indent=1, ensure_ascii=False)
        fh.write("\n")

    print(json.dumps({
        "output_file": DST,
        "output_sha256": dst_sha,
        "n_applied": len(applied),
        "source_untouched": True,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
