#!/usr/bin/env python3
"""j_checks.py -- V-eval6 Judge independent integrity & cross-check script on frozen Campaign v4.3.
Simulation only; no IBM calls, no credentials, no git, no sealed map reads.
Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B j_checks.py
"""
import datetime as dt
import hashlib
import json
import os
import stat
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "out")

REG_REL = "w15_campaign_v4_3/campaign_v4_3.json"
REG_WANT = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
TH43_REL = "w15_campaign_v4_3/theory/THEOREM_v4_3.md"
TH43_WANT = "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0"
V42_REG_REL = "w14_campaign_v4_2/campaign_v4_2.json"
V42_REG_WANT = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
V42_TH_REL = "w14_campaign_v4_2/theory/THEOREM_v4_2.md"
V42_TH_WANT = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"
PKG_REL = "w15_campaign_v4_3/USER_PACKAGE"

PARTS = ["H1H2", "H3H5", "H4H6", "H8", "REHEARSE", "AUDIT"]


def ab(relp: str) -> str:
    return os.path.join(R6, relp)


def sha_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    # j1: Frozen registration + all 76 pins + 36 USER_PACKAGE files + untouched v4.2
    reg_sha = sha_file(ab(REG_REL))
    assert reg_sha == REG_WANT, f"reg sha mismatch: {reg_sha}"
    sha_txt = open(ab("w15_campaign_v4_3/campaign_v4_3.sha256")).read().split()[0]
    assert sha_txt == REG_WANT
    c = json.load(open(ab(REG_REL), encoding="utf-8"))
    pins = c["pins"]
    bad_pins = [k for k, v in pins.items() if sha_file(ab(k)) != v]
    assert not bad_pins, bad_pins
    assert sha_file(ab(TH43_REL)) == TH43_WANT == c["theory"]["supplement"]["sha256"]
    assert sha_file(ab(V42_REG_REL)) == V42_REG_WANT
    assert sha_file(ab(V42_TH_REL)) == V42_TH_WANT

    pkg_files = []
    for dp, dn, fs in os.walk(ab(PKG_REL), followlinks=False):
        assert "__pycache__" not in dn
        for d in dn:
            assert not os.path.islink(os.path.join(dp, d))
        dn.sort()
        for f in sorted(fs):
            fp = os.path.join(dp, f)
            st = os.lstat(fp)
            assert stat.S_ISREG(st.st_mode) and not f.endswith((".pyc", ".pyo"))
            pkg_files.append(os.path.relpath(fp, R6))
    pkg_files.sort()
    tree_dig = sha_bytes("".join(f"{r}:{sha_file(ab(r))}\n" for r in pkg_files).encode())
    assert len(pkg_files) == 36 == c["hardware_package"]["package_tree"]["n_files"]
    assert tree_dig == c["hardware_package"]["package_tree"]["digest"]

    # j2: Budget arithmetic check
    b = c["budget"]
    worst_path = ["P1", "P1b", "P2", "PRE", "A", "B"]
    cap_sum = sum(b["caps"][k] for k in worst_path)
    res_sum = sum(b["reserves"][k] for k in worst_path)
    assert cap_sum == 458 <= b["limit_s"] == 480
    assert res_sum + b["safety_s"] == 479 <= b["limit_s"] == 480
    assert c["calibration_prejob"]["outside_campaign"] is False
    assert b["jobs"]["PRE"]["counted_in_480"] is True

    # j3: All 6 V-eval6 part inputs + H7+ check + R9 report hashes
    part_inputs = {}
    for p in PARTS:
        relp = f"verification/v_eval6_parts/{p}/results.json"
        fp = ab(relp)
        raw_j = json.load(open(fp, encoding="utf-8"))
        part_inputs[p] = {
            "results_json": relp,
            "results_json_sha256": sha_file(fp),
            "results_md": f"verification/v_eval6_parts/{p}/RESULTS.md",
            "results_md_sha256": sha_file(ab(f"verification/v_eval6_parts/{p}/RESULTS.md")),
            "top_verdict": raw_j.get("verdict") or raw_j.get("overall_verdict") or raw_j.get("verdicts"),
        }

    h7p_rel = "verification/v_h7plus_check/results.json"
    r9_rel = "../r9_robustness/results.json"
    extra_inputs = {
        "v_h7plus_check": {"file": h7p_rel, "sha256": sha_file(ab(h7p_rel))},
        "r9_robustness": {"file": "research/r9_robustness/results.json", "sha256": sha_file(ab(r9_rel))},
        "v_eval6_pre": {"file": "verification/v_eval6_pre/results.json", "sha256": sha_file(ab("verification/v_eval6_pre/results.json"))},
    }

    # j4: Zero bytecode check in w15_campaign_v4_3 and verification/v_eval6*
    bytecode_found = []
    for root in (ab("w15_campaign_v4_3"), ab("verification/v_eval6_parts"), ab("verification/v_eval6_pre"), HERE):
        for dp, dn, fs in os.walk(root):
            if "__pycache__" in dn:
                bytecode_found.append(os.path.join(dp, "__pycache__"))
            for f in fs:
                if f.endswith((".pyc", ".pyo")):
                    bytecode_found.append(os.path.join(dp, f))
    assert not bytecode_found, bytecode_found

    out = {
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "j1_registration_and_pins": {
            "registration": REG_REL,
            "sha256": reg_sha,
            "n_pins": len(pins),
            "bad_pins": 0,
            "n_user_package_files": len(pkg_files),
            "user_package_tree_digest": tree_dig,
            "theorem_v4_3_sha256": TH43_WANT,
            "v4_2_untouched": True,
        },
        "j2_budget": {
            "worst_path": worst_path,
            "worst_cap_sum_s": cap_sum,
            "worst_reserve_plus_safety_s": res_sum + b["safety_s"],
            "limit_s": b["limit_s"],
            "prejob_counted_in_480": True,
        },
        "j3_parts": part_inputs,
        "j3_extra": extra_inputs,
        "j4_bytecode_clean": True,
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "j_checks.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
