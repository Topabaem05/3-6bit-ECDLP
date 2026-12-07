"""i0b_copy_rule.py -- w14 PART integrate, step 0b: provenance-recorded byte copy of the PART rule files that the v4.2
DRAFT pins or that the orchestrator's theory-alignment items (3) and (4) change (w14_campaign_v4_2/rule/ is never
written; the copies live in integrate/rule/ and every later change is listed in out/i2_fixes.json).

  $PY -I -B i0b_copy_rule.py          # once; refuses if integrate/rule exists

Copied: rule_v42_extras.py, RULE_V42_NOTE.md, campaign_v4_2_rule_fragment.json, r1_selftest.py (self-test of the
module).  r3_jdup.py and the self-test import sim42 / r2_sim READ-ONLY from the ORIGINAL rule/ directory (not
copied).  No ID, no key, no sealed file is read or written here.
"""
import hashlib
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
SRC = os.path.join(W14, "rule")
DST = os.path.join(HERE, "rule")
FILES = ["rule_v42_extras.py", "RULE_V42_NOTE.md", "campaign_v4_2_rule_fragment.json", "r1_selftest.py"]


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    if os.path.exists(DST):
        raise SystemExit("REFUSED: integrate/rule exists (copy once; changes are recorded as fixes)")
    os.makedirs(DST)
    rows = []
    for f in FILES:
        s, d = os.path.join(SRC, f), os.path.join(DST, f)
        shutil.copy2(s, d)
        rows.append(dict(file=f"rule/{f}", source=f"w14_campaign_v4_2/rule/{f}", source_sha256=sha(s),
                         copy_sha256=sha(d)))
    rec = dict(format="w14-integrate-copy-rule/1", time="2026-12-07",
               note="byte copies of w14 PART rule files; later changes in integrate/out/i2_fixes.json (F10-F12)",
               n_files=len(rows), byte_identical_at_copy=all(r["source_sha256"] == r["copy_sha256"] for r in rows),
               files=rows)
    with open(os.path.join(HERE, "PROVENANCE_COPY_RULE.json"), "w") as fh:
        json.dump(rec, fh, indent=1)
    print(json.dumps(dict(n_files=len(rows), byte_identical=rec["byte_identical_at_copy"])))


if __name__ == "__main__":
    main()
