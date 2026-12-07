"""v2_delivery.py -- H1 (a): the delivery registered by campaign v4.2 equals the v4.1 delivery, and the pre-job circuits
are unchanged.  Own code; reads no sealed map (circuits are compared by role and bytes, never by key).

Checks
  D1 jobs: same job names / kinds / PUB lists (id, role, shots) in v4.1 and v4.2 (caps may differ: budget, not delivery).
  D2 every pin shared by v4.1 and v4.2 has the same sha256; delivery-relevant pins (w8 compiler, library, manifest,
     kf_build, calibration circuits, w10 export / audit tools) are present in both and equal.
  D3 the w8 operator manifest (pinned) lists every registered target / kat / kf ID once; each listed circuit file exists,
     equals its manifest sha256 and carries exactly one '// file id: <ID>' line with its own ID.
  D4 pre-job: calibration_prejob.pubs (id, role, shots, circuit, sha256, expected_cell) identical in v4.1 and v4.2; each
     circuit file equals its sha256 and its registration pin; prejob_v41.py pin unchanged.
  D5 blocks that define the circuits / readout (design, registers, calibration, N_T, kat_key_set, rule, kf_g, gate,
     job_b_validity, order_guard) are identical in v4.1 and v4.2.
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

FID = re.compile(r"(?m)^// file id: ([A-Za-z0-9]+)$")


def main():
    s0 = V.sha_f(V.REG)
    a, b = V.load_json(V.REG41), V.load_json(V.REG)
    res = dict(registration_sha256_start=s0, v41_sha256=V.sha_f(V.REG41))
    # D1
    def plist(c):
        return [(j["name"], j.get("kind"), [(p["id"], p["role"], p["shots"]) for p in j["pubs"]]) for j in c["jobs"]]
    res["D1_jobs_pub_lists_equal"] = plist(a) == plist(b)
    res["D1_caps"] = {j["name"]: [ja["max_execution_time_s"], j["max_execution_time_s"]]
                      for ja, j in zip(a["jobs"], b["jobs"])}
    other = []
    for ja, jb in zip(a["jobs"], b["jobs"]):
        for k in sorted(set(ja) | set(jb)):
            if k not in ("pubs", "max_execution_time_s") and ja.get(k) != jb.get(k):
                other.append((ja["name"], k))
    res["D1_other_job_field_diffs"] = other
    # D2
    pa, pb = a["pins"], b["pins"]
    shared = sorted(set(pa) & set(pb))
    res["D2_n_pins_v41"], res["D2_n_pins_v42"], res["D2_n_shared"] = len(pa), len(pb), len(shared)
    res["D2_shared_pin_diffs"] = [k for k in shared if pa[k] != pb[k]]
    res["D2_removed_in_v42"] = sorted(set(pa) - set(pb))
    res["D2_added_in_v42"] = sorted(set(pb) - set(pa))
    deliv = [k for k in pb if k.startswith("w8_hdirect/") or k in b["calibration"]["circuits"].values() or
             k in ("w10_tools/operator/export_shots.py", "w10_tools/referee/circuit_audit.py")]
    res["D2_delivery_pins"] = {k: dict(v41=pa.get(k), v42=pb[k], file_ok=os.path.isfile(os.path.join(V.R6, k)) and
                                       V.sha_f(os.path.join(V.R6, k)) == pb[k]) for k in sorted(deliv)}
    res["D2_delivery_pins_ok"] = all(v["v41"] == v["v42"] and v["file_ok"] for v in res["D2_delivery_pins"].values())
    res["D2_calibration_circuits_pinned"] = all(rel in pb for rel in b["calibration"]["circuits"].values())
    # D3
    man_rel = "w8_hdirect/qasm/manifest.json"
    man = V.load_json(os.path.join(V.R6, man_rel))
    res["D3_manifest_pin_ok"] = V.sha_f(os.path.join(V.R6, man_rel)) == pb[man_rel] == pa.get(man_rel)
    reg_ids = {}
    for j in b["jobs"]:
        for p in j["pubs"]:
            if p["role"] in ("target", "kat", "kf"):
                reg_ids.setdefault(p["id"], set()).add(p["role"])
    rows = {}
    for row in man["circuits"]:
        rows.setdefault(row["id"], []).append(row)
    bad = []
    n_ok = 0
    for cid in sorted(reg_ids):
        r = rows.get(cid, [])
        if len(r) != 1:
            bad.append((cid[:2] + "..", "manifest rows", len(r)))
            continue
        fp = os.path.join(V.R6, "w8_hdirect", r[0]["file"])
        if not os.path.isfile(fp):
            bad.append((cid[:2] + "..", "file missing"))
            continue
        t = V.read_bytes(fp)
        ok = V.sha_b(t) == r[0]["sha256"] and FID.findall(t.decode("utf-8")) == [cid] and \
            (r[0].get("role") in (None,) or r[0].get("role") in reg_ids[cid])
        n_ok += ok
        if not ok:
            bad.append((cid[:2] + "..", "sha/id/role"))
    res["D3_n_registered_keyed_ids"] = len(reg_ids)
    res["D3_roles"] = {r: sum(1 for v in reg_ids.values() if r in v) for r in ("target", "kat", "kf")}
    res["D3_n_ok"] = n_ok
    res["D3_bad"] = bad
    # D4
    fa, fb = a["calibration_prejob"], b["calibration_prejob"]
    res["D4_prejob_pubs_identical"] = fa["pubs"] == fb["pubs"]
    res["D4_prejob_ids"] = [p["id"] for p in fb["pubs"]]
    res["D4_prejob_files_ok"] = {p["id"]: V.sha_f(os.path.join(V.R6, p["circuit"])) == p["sha256"] == pb.get(p["circuit"])
                                 == pa.get(p["circuit"]) for p in fb["pubs"]}
    res["D4_prejob_module_same"] = (fa["module_file"], fa["module_sha256"]) == (fb["module_file"], fb["module_sha256"])
    res["D4_prejob_block_fields_changed"] = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
    res["D4_prejob_cap"] = [fa["budget"]["cap_s"], fb["budget"]["cap_s"]]
    # D5
    blocks = ("design", "registers", "calibration", "N_T", "kat_key_set", "rule", "kf_g", "gate", "job_b_validity",
              "order_guard")
    res["D5_identical_blocks"] = {k: a.get(k) == b.get(k) for k in blocks}
    res["D1_D5_ok"] = (res["D1_jobs_pub_lists_equal"] and not res["D1_other_job_field_diffs"] and
                       not res["D2_shared_pin_diffs"] and res["D2_delivery_pins_ok"] and res["D3_manifest_pin_ok"] and
                       not bad and n_ok == len(reg_ids) and res["D4_prejob_pubs_identical"] and
                       all(res["D4_prejob_files_ok"].values()) and res["D4_prejob_module_same"] and
                       all(res["D5_identical_blocks"].values()))
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v2_delivery.json")
    print(json.dumps(res, indent=1, default=list)[:6000])
    print("->", p, s)


if __name__ == "__main__":
    main()
