"""s0_provenance.py -- copy the registered delivery audit into vendor/ and record the sha256 of every file this part
reads (read-only).  Run once before the other scripts.  It writes vendor/circuit_audit_w10.py (byte copy) and
vendor/PROVENANCE.json.  It refuses to run if the frozen campaign (rev 1) or any pinned file differs.

Run: /Users/topamini/code/양자연구/.venv/bin/python -I s0_provenance.py
"""
import datetime
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

READ_ONLY = [
    # pinned by campaign v4 rev 1
    "w10_tools/referee/circuit_audit.py", "w8_hdirect/compile_hdirect.py", "w8_hdirect/qasm/manifest.json",
    "w8_hdirect/lib/lib_hdirect_T5_by_table.json", "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
    "w7_campaign/circuits/CALA.qasm", "w7_campaign/circuits/CALB.qasm", "w11_campaign_v4/circuits/CALC.qasm",
    "w11_campaign_v4/circuits/CALD.qasm", "w10_tools/leakscan.py",
    # not pinned by the campaign (recorded here)
    "w11_campaign_v4/campaign_v4.json", "w8_hdirect/kf_build.py", "w8_hdirect/w8lib.py",
    "w8_hdirect/referee_sealed/sealed_manifest.json", "w5_campaign/w5lib.py",
    "w11_campaign_v4/s8_isa_audit.py", "w11_campaign_v4/campaign_v4_revisions.json",
]


def main():
    camp = C.campaign()                       # raises if not rev 1
    os.makedirs(C.VENDOR, exist_ok=True)
    rows = {}
    for rel in READ_ONLY:
        p = os.path.join(C.R6, rel)
        sha = C.sha256_file(p)
        pinned = camp["pins"].get(rel)
        if pinned is not None and pinned != sha:
            raise RuntimeError(f"{rel} differs from the campaign pin")
        rows[rel] = dict(sha256=sha, campaign_pin=pinned, pinned_by_campaign=pinned is not None,
                         bytes=os.path.getsize(p))
    for c in C.manifest()["circuits"]:          # checks every delivered file against the pinned manifest
        pass
    src = os.path.join(C.R6, "w10_tools/referee/circuit_audit.py")
    dst = os.path.join(C.VENDOR, "circuit_audit_w10.py")
    shutil.copyfile(src, dst)
    if C.sha256_file(dst) != camp["pins"]["w10_tools/referee/circuit_audit.py"]:
        raise RuntimeError("vendor copy differs")
    prov = dict(
        created=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        campaign=dict(path="w11_campaign_v4/campaign_v4.json", sha256=C.CAMPAIGN_SHA256, revision=camp["revision"]),
        copied=[dict(src="w10_tools/referee/circuit_audit.py", dst="audit_tests/vendor/circuit_audit_w10.py",
                     sha256=C.sha256_file(dst), note="byte copy of the registered delivery audit; loaded only after "
                     "a sha256 check against the campaign pin")],
        read_only_inputs=rows,
        delivered_circuits=dict(count=len(C.manifest()["circuits"]),
                                note="13 delivered QASM files read in place (operator side) after a sha256 check "
                                     "against the pinned manifest; not copied (no ID-named circuit leaves w8)"),
        policy="w8-w11 and verification/ were not modified; paths relative to research/r6_m4_redesign")
    C.dumpj(prov, os.path.join(C.VENDOR, "PROVENANCE.json"))
    print("provenance written:", len(rows), "inputs; vendor copy sha256", prov["copied"][0]["sha256"][:12])


if __name__ == "__main__":
    main()
