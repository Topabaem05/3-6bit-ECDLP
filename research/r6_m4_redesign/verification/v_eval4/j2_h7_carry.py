"""J2 (judge V-eval4): H7 carry-over condition -- the circuits and every input H7 used are unchanged from v4 rev 1.

Checks (count-only output; no ID -> key and no per-ID hash is written):
  1. every rev-1 pin keeps its sha256 in v4.1 and matches the file on disk;
  2. the operator manifest pin is the same in both registrations and in the rev-1 H7 report;
  3. all 13 delivered QASM files (10 target, 2 KAT, 1 KF) hash to the manifest; the manifest ID set equals the job IDs;
  4. the blocks H7 depends on (rule, N_T, design, registers, calibration, kat_key_set, jobs) are identical;
  5. the delivered QASM files were last modified before the rev-1 freeze (mtime, informative).
"""
import hashlib
import json
import os
import sys
import time

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
R1 = os.path.join(ROOT, "w11_campaign_v4/campaign_v4.json")
R41 = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1.json")
OUT = os.path.join(ROOT, "verification/v_eval4/out/j2_h7_carry.json")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    a, b = json.load(open(R1)), json.load(open(R41))
    res = {"time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "rev1_sha256": sha(R1), "v41_sha256": sha(R41)}
    # 1. pins
    pa, pb = a["pins"], b["pins"]
    same = [k for k in pa if pb.get(k) == pa[k]]
    disk = [k for k in pb if os.path.exists(os.path.join(ROOT, k)) and sha(os.path.join(ROOT, k)) == pb[k]]
    res["pins"] = {"rev1": len(pa), "v41": len(pb), "rev1_kept": len(same), "v41_match_disk": len(disk)}
    # 2. manifest pin
    mkey = "w8_hdirect/qasm/manifest.json"
    mpin = pb[mkey]
    h7md = open(os.path.join(ROOT, "verification/v_eval3_parts/H7/RESULTS.md"), encoding="utf-8").read()
    res["manifest"] = {"pin_equal_rev1": pa[mkey] == mpin, "pin_equal_disk": sha(os.path.join(ROOT, mkey)) == mpin,
                       "rev1_H7_report_names_same_manifest_prefix": mpin[:8] in h7md}
    # 3. delivered files
    man = json.load(open(os.path.join(ROOT, mkey)))["circuits"]
    roles = {}
    ok = 0
    for c in man:
        p = os.path.join(ROOT, "w8_hdirect/qasm", os.path.basename(c["file"]))
        roles[c["role"]] = roles.get(c["role"], 0) + 1
        ok += int(sha(p) == c["sha256"])
    job_ids = set()
    for j in b["jobs"]:
        for pub in j["pubs"]:
            if not pub["id"].startswith("CAL"):
                job_ids.add(pub["id"])
    res["delivered"] = {"n": len(man), "roles": roles, "sha_match_manifest": ok,
                        "manifest_ids_equal_job_ids": set(c["id"] for c in man) == job_ids}
    # 4. blocks
    blocks = ["rule", "N_T", "design", "registers", "calibration", "kat_key_set", "jobs", "order_guard", "paths",
              "second_attempt", "probes"]
    res["blocks_identical"] = {k: a.get(k) == b.get(k) for k in blocks}
    # 5. mtimes (informative): rev-1 freeze = mtime of campaign_v4.json
    t_freeze = os.stat(R1).st_mtime
    mt = [os.stat(os.path.join(ROOT, "w8_hdirect/qasm", os.path.basename(c["file"]))).st_mtime for c in man]
    res["qasm_mtime_before_rev1_file_mtime"] = sum(int(t <= t_freeze) for t in mt)
    res["carry_over_condition_holds"] = (res["pins"]["rev1_kept"] == len(pa) and res["manifest"]["pin_equal_rev1"]
                                         and res["manifest"]["pin_equal_disk"] and ok == len(man) == 13
                                         and res["delivered"]["manifest_ids_equal_job_ids"]
                                         and all(res["blocks_identical"].values()))
    json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res["carry_over_condition_holds"] else 1


if __name__ == "__main__":
    sys.exit(main())
