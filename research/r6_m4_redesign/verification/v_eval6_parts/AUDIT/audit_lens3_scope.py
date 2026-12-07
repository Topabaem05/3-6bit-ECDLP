#!/usr/bin/env python3
"""Independent Adversarial Audit — Lens 3: Scope, Honesty & Out-of-Model Risk Audit.

Checks across campaign_v4_3.json, THEOREM_v4_3.md, USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md,
USER_PACKAGE/guide/CHECKLIST_KO.md, USER_PACKAGE/rule/RULE_V42_NOTE.md, MILESTONE_H.md,
w15_campaign_v4_3/theory/provenance.json, and research/r9_robustness/REPORT_R9.md:
1. Simulation-only / in-model conditional disclosures (no false claim of IBM Heron r2 success).
2. Honest reflection of REPORT_R9.md findings:
   - Model-based success probability (~35-65% typical / ~65-85% screened-day)
   - Localized readout-discriminator mixture (e01 >= 0.45, breaking class (ii), 0.20-0.80% residual after v4.2 dup-key block)
   - Target-only key-independent noise limit
   - PRE blind spots (CP, ZZ crosstalk, $23/(3,4)) and prejob_v41.report() key-name bug (CALZXT_minus_CALZ_err)
3. Benchmark (r=11, classically trivial), NOT cryptanalysis.
4. No human review, auto-approved H-D1..H-D8 pending user confirmation.
5. Honest Claude Opus 5.5 -> Antigravity (Gemini 4) handoff provenance and absence of Fable 5.2 Max re-review on v4.3.
6. Also verifies the prejob_v41.report() bug directly against the pinned module!
"""
import importlib.util
import json
import os
import re
import sys

sys.dont_write_bytecode = True

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
DOCS = {
    "campaign_v4_3.json": os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json"),
    "THEOREM_v4_3.md": os.path.join(R6, "w15_campaign_v4_3/theory/THEOREM_v4_3.md"),
    "provenance.json": os.path.join(R6, "w15_campaign_v4_3/theory/provenance.json"),
    "OPERATOR_GUIDE_KO.md": os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md"),
    "CHECKLIST_KO.md": os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/guide/CHECKLIST_KO.md"),
    "RULE_V42_NOTE.md": os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md"),
    "MILESTONE_H.md": os.path.join(R6, "MILESTONE_H.md"),
    "REPORT_R9.md": "/Users/topamini/code/양자연구/research/r9_robustness/REPORT_R9.md",
}

CHECKS = {
    "sim_only_or_in_model": r"simulation only|시뮬레이션 전용|시뮬레이션 단계|가정 잡음 모형|in-model|모델 기반|model-based|assumptions",
    "not_cryptanalysis_benchmark": r"benchmark,\s*not cryptanalysis|암호해독이 아니다|하드웨어 벤치마크",
    "no_human_review": r"no human review|사람 검토(?:는)? 없|사람 검증자가 아니|not reviewed by a person",
    "auto_approved_HD1_HD8": r"H-D1.{0,5}H-D8|자동승인|auto-approved",
    "claude_to_gemini_provenance": r"Antigravity|Gemini 4|Claude Opus 5\.5|주간.*한도|weekly.*limit",
    "no_fable_rereview_v43": r"Fable 5\.2 Max.*(?:재검토는 없|NOT been re-reviewed)|not.*re-reviewed by Fable",
    "r9_reference": r"REPORT_R9|r9_robustness",
    "r9_success_prob_35_65": r"35%?\s*[–-]\s*65%|65%?\s*[–-]\s*85%",
    "r9_readout_mixture_e01": r"e01\s*[≥>=]\s*0\.45|판독 분별기|discriminator",
    "target_only_key_indep": r"표적에만 걸리는 키 무관|target-only|표적 전용 키 무관",
    "prejob_report_bug": r"CALZXT_minus_CALZ_err|prejob_v41\.report",
    "heron_r2_no_guarantee": r"하드웨어 성공을 보장하지 않|does not guarantee|하드웨어 법칙은 포함하지 않|실제 장치 법칙은 범위 밖|실제 IBM QPU 측정값이 아니",
}


def main():
    matrix = {}
    for name, path in DOCS.items():
        txt = open(path, encoding="utf-8").read()
        row = {}
        for k, pat in CHECKS.items():
            m = re.findall(pat, txt, flags=re.I)
            row[k] = len(m)
        matrix[name] = row

    # Verify the prejob_v41.report() bug directly on the pinned w13 prejob_v41.py
    import numpy as np
    pj_path = os.path.join(R6, "w13_campaign_v4_1/protocol/prejob_v41.py")
    spec = importlib.util.spec_from_file_location("audit_prejob_v41", pj_path)
    PJ = importlib.util.module_from_spec(spec)
    with open(pj_path, "rb") as fh:
        exec(compile(fh.read(), pj_path, "exec"), PJ.__dict__)
    dummy_counts = {
        "CALZ": np.bincount(np.zeros(2048, dtype=np.int64), minlength=256),
        "CALT": np.bincount(np.full(2048, 85, dtype=np.int64), minlength=256),
        "CALZXT": np.bincount(np.zeros(2048, dtype=np.int64), minlength=256),
        "KF0": np.bincount(np.zeros(2048, dtype=np.int64), minlength=256),
    }
    rep = PJ.report(dummy_counts)
    prejob_bug_confirmed = "CALZXT_minus_CALZ_err" not in rep

    # Verify R9 REPORT_R9.md 14 raw SHA-256 hashes actually match disk
    r9_txt = open(DOCS["REPORT_R9.md"], encoding="utf-8").read()
    r9_rows = re.findall(r"`([^`]+/results\.json)`\s*\|\s*`([0-9a-f]{64})`", r9_txt)
    import hashlib
    r9_hash_bad = []
    for rel, want in r9_rows:
        fp = os.path.join("/Users/topamini/code/양자연구/research", rel)
        if not os.path.exists(fp):
            r9_hash_bad.append({"file": rel, "err": "MISSING"})
        else:
            got = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            if got != want:
                r9_hash_bad.append({"file": rel, "want": want, "got": got})

    # Verify MILESTONE_H.md staleness details
    mh = open(DOCS["MILESTONE_H.md"], encoding="utf-8").read()
    mh_lines = mh.splitlines()

    # Verify V-theory42 round1_record.json for historical draft hash 2c9eb27e...df1459
    vt42_path = os.path.join(R6, "verification/v_theory42/round1_record.json")
    vt42_txt = open(vt42_path, encoding="utf-8").read() if os.path.exists(vt42_path) else ""
    draft_2c9_verified = "2c9eb27e" in vt42_txt and "df1459" in vt42_txt

    out = {
        "disclosure_matrix": matrix,
        "prejob_v41_report_bug": {
            "confirmed_missing_CALZXT_minus_CALZ_err": prejob_bug_confirmed,
            "returned_keys": sorted(rep.keys()),
            "buggy_line_82": "if \"CALZ\" in out and \"CALZXT\" in out:  # keys are CALZ_err_rate / CALZXT_err_rate",
        },
        "report_r9_raw_hashes": {
            "n_checked": len(r9_rows),
            "n_bad": len(r9_hash_bad),
            "bad": r9_hash_bad,
        },
        "milestone_h_status": {
            "top_line_3": mh_lines[2] if len(mh_lines) >= 3 else "",
            "last_line": mh_lines[-1] if mh_lines else "",
            "mentions_v4_3_freeze": "668b8444" in mh or "v4.3 동결" in mh,
            "mentions_gemini_handoff": "Gemini" in mh or "Antigravity" in mh,
            "mentions_report_r9": "REPORT_R9" in mh,
        },
        "v_theory42_draft_hash_2c9eb27e_verified_in_round1_record": draft_2c9_verified,
    }

    out_path = os.path.join(R6, "verification/v_eval6_parts/AUDIT/lens3_check.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
