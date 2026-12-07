"""t0_provenance.py -- byte-copy the documents and data this part relies on into ./sources/ and record sha256.

Usage: python -I -B t0_provenance.py out/t0_provenance.json
A file is copied only if it contains no registered PUB ID and no W8-style ID string; otherwise only its path and sha256
are recorded (operator-side law files are never copied).  Original files are opened read-only.
"""
from __future__ import annotations

import glob
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402

COPY = [
    "w6_rigorous/THEOREM.md",
    "w9_rules3/THEOREM_v4.md",
    "kf_gap/mitigation/THEOREM_FRAME.md",
    "verification/v_proof2/RESULTS.md",
    "kf_gap/RECOMMENDATION.md",
    "kf_gap/check/RESULTS.md",
    "kf_gap/mitigation/RESULTS.md",
    "kf_gap/physics/RESULTS.md",
    "kf_gap/mitigation/m2_mc.py",
    "kf_gap/check/out/c6_kfg_honest.json",
    "w12_hw_package/check/RESULTS.md",
    "w12_hw_package/audit_tests/RESULTS.md",
    "w8_hdirect/RESULTS.md",
    "MILESTONE_H.md",
    "SPEC_v4.md",
] + sorted(os.path.relpath(p, T.ROOT) for p in glob.glob(os.path.join(T.ROOT, "kf_gap/check/out/c3/*.json")))

RECORD_ONLY = [
    "w11_campaign_v4/campaign_v4.json",        # carries PUB IDs (no keys); read in place
    "w8_hdirect/out/laws_dmsim.npz",           # operator-side: per-ID laws (key computable) -- never copied
    "w8_hdirect/out/kf0_laws_dmsim.npz",       # diagnostic KF0/KF-sym laws
    "w9_rules3/prereg_rule_s_v3.json",
    "w9_rules3/rule_s_v3.py",
]


def main(out):
    ids = set(T.registered_ids())
    rows = []
    os.makedirs(T.SRC, exist_ok=True)
    for rel in COPY:
        src = os.path.join(T.ROOT, rel)
        data = open(src, "rb").read()
        txt = data.decode("utf-8", errors="replace")
        has_id = bool(T.ID_RE.search(txt)) or any(i in txt for i in ids)
        row = dict(path=rel, sha256=T.sha256_file(src), bytes=len(data), copied=False)
        if not has_id:
            dst = os.path.join(T.SRC, rel.replace("/", "__"))
            shutil.copyfile(src, dst)
            row.update(copied=True, copy=os.path.relpath(dst, T.HERE), copy_sha256=T.sha256_file(dst))
            assert row["copy_sha256"] == row["sha256"]
        else:
            row["reason_not_copied"] = "contains a PUB-ID-like string"
        rows.append(row)
    for rel in RECORD_ONLY:
        src = os.path.join(T.ROOT, rel)
        rows.append(dict(path=rel, sha256=T.sha256_file(src), bytes=os.path.getsize(src), copied=False,
                         reason_not_copied="read in place only (IDs or operator-side data)"))
    res = dict(date=time.strftime("%Y-%m-%d"), root="research/r6_m4_redesign", n_files=len(rows),
               n_copied=sum(r["copied"] for r in rows), campaign_v4_sha256_ok=(rows[-5]["sha256"] == T.CAMPAIGN_SHA),
               files=rows)
    T.dump(res, out)
    print("files", len(rows), "copied", res["n_copied"], "campaign sha ok", res["campaign_v4_sha256_ok"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.OUT, "t0_provenance.json"))
