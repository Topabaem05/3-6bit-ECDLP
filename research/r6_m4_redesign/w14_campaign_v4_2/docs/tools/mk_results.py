import hashlib, json, os, sys
R = sys.argv[1]                      # research root
D = os.path.join(R, "r6_m4_redesign", "w14_campaign_v4_2", "docs")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
chk = json.load(open(os.path.join(D, "out", "check_docs.json"), encoding="utf-8"))
after = {}
for p in [os.path.join(R, "r8_followup", "REPORT_F1.md"), os.path.join(R, "r6_m4_redesign", "REPORT_M4_재설계.md")]:
    after[os.path.relpath(p, R)] = sha(p)
for root, _, files in os.walk(D):
    for f in sorted(files):
        if f in ("results.json", "RESULTS.md"):
            continue
        p = os.path.join(root, f)
        after[os.path.relpath(p, R)] = sha(p)
res = {
  "part": "docs",
  "milestone": "M4H, decision H-D7 (campaign v4.2)",
  "status": "DONE",
  "date": "2026-12-07",
  "registration_current": {"file": "r6_m4_redesign/w13_campaign_v4_1/campaign_v4_1.json",
                           "sha256": "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"},
  "inputs": {
    "fable_raw": {"file": "r6_m4_redesign/verification/fable_egm_v41/egm_v41_raw.json",
                  "sha256": sha(os.path.join(R, "r6_m4_redesign/verification/fable_egm_v41/egm_v41_raw.json")),
                  "used": ["reviews[3] zoom-out (R3-00..R3-17)", "reviews[0] formulas (R0-00..R0-10)"]},
    "milestone_h": {"file": "r6_m4_redesign/MILESTONE_H.md", "access": "read only",
                    "sha256_at_end": sha(os.path.join(R, "r6_m4_redesign/MILESTONE_H.md"))},
  },
  "edits": {
    "r8_followup/REPORT_F1.md": {"n_edits": 22, "ids": [f"F1-E{i:02d}" for i in range(1, 23)],
       "sha256_before": "3a03c9f16521110fe44dff8121643353063f9efccd42499e564d96a5b6c2ed94",
       "sha256_after": after["r8_followup/REPORT_F1.md"],
       "findings": ["R3-05 (line 85 only)", "R3-06 (part)", "R3-07", "R3-08", "R3-09", "R3-10 (note only)", "R3-14 (status only)", "R3-15"]},
    "r6_m4_redesign/REPORT_M4_재설계.md": {"n_edits": 5, "ids": [f"M4-E{i:02d}" for i in range(1, 6)],
       "sha256_before": "64207610514f6a4d81ec498e150c54b8bd2e2f59b74959424cf158369146f498",
       "sha256_after": after["r6_m4_redesign/REPORT_M4_재설계.md"],
       "findings": ["R3-11", "R3-16", "R3-17", "R3-06 (part)"]},
  },
  "new_documents": {
    "r6_m4_redesign/w14_campaign_v4_2/docs/ADDENDUM_THEOREM_v3.md": {
      "nature": "reading guide for THEOREM.md under frozen rule S v3; not the H-D6 item (5) document; not pinned in any registration",
      "findings": ["R0-02 (a) full, (b)-(d) pointers", "R0-03", "R0-04", "R0-05", "R0-06", "R0-07", "R0-09", "R0-10 (a)(b)"],
      "frame_status": "THEOREM_FRAME.md (F-C) not adopted in v4.1 (amendment.frames.enabled = false, H-D6) nor in v4.2 (H-D7)",
      "classifier": "write accepted (not refused)"}
  },
  "not_applied": {
    "R3-00,R3-01,R3-02,R3-03,R3-04,R3-12,R3-13": "target MILESTONE_H.md, maintained by orchestrator",
    "R3-05 (tiers)": "decision; only REPORT_F1 line 85 aligned",
    "R3-06 (registration, kf_gap re-score)": "v4.2 registration work of another PART / new computation",
    "R3-07 (MILESTONE_F.md line 29)": "not an assigned edit target; proposed text in RESULTS.md section 4",
    "R3-08 (M4H-structure column)": "new computation",
    "R3-09 (exact margins all keys)": "new computation; written as entry criterion",
    "R3-10 (reorder plan)": "plan decision; note only",
    "R3-14 (choose normative module)": "decision; status sentence only",
    "R0-00": "THEOREM_v4_1.md awaits user decision; not written",
    "R0-01,R0-08,R0-10(c)": "THEOREM_FRAME.md in kf_gap/ (no modification); F-C not adopted",
  },
  "checks": {k: v["ok"] for k, v in chk["checks"].items()},
  "checks_all_ok": chk["all_ok"],
  "negative_controls": {"C1_on_originals_failures": chk["checks"]["C1_negative_control_on_originals"]["n_fail_on_originals"],
                        "C1_items": chk["checks"]["C1_negative_control_on_originals"]["n_items"],
                        "C3_regex_synthetic_tokens": "id and map patterns matched planted synthetic tokens; sha prefixes not matched"},
  "protected_dirs_modified_since_2030": {"by_this_part": 0,
       "observed": ["r6_m4_redesign/verification/fable_egm_v41/REPORT_KO.md (20:32, before this PART's first write at 20:36; not written by this PART)"]},
  "classifier_refusals": [],
  "simulation": "none", "ibm_submission": "none", "credentials": "none", "git": "none",
  "wiki": "llm-wiki and Hindsight unavailable (Hindsight ECONNREFUSED)",
  "open_items_for_orchestrator": [
    "MILESTONE_F.md line 29 still has the false 'no statistical evidence' sentence (R3-07); proposed text in RESULTS.md section 4",
    "insert the v4.2 registration sha256 into REPORT_M4 status box and REPORT_F1 section 4 row 1 / section 5 item 6 once v4.2 is frozen",
    "align the 1/10! wording with the registered v4.2 randomisation statistic (partial outcomes)"
  ],
  "limitations": [
    "same-model agent edits; no human review",
    "Fable estimate for r = 17 under M4H structure (about 637,000 shots, 212 s / 550 s) not re-checked; labelled as such",
    "check_docs.py checks strings, not meaning",
    "randomisation p-values assume the assignment was random and not used in processing"
  ],
  "files_after": after,
}
json.dump(res, open(os.path.join(D, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", len(after), "file hashes")
