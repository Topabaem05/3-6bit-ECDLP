"""c0_provenance.py -- PART caps of campaign v4.2 (decision H-D7 item 2): copy the pinned inputs, record provenance.

Copies (never modifies) the pinned w10 budget tool into vendor/ after checking its sha256 against the v4.1 registration
pin, and records sha256 of every input file this PART reads (registration, probe definitions, pre-job module, V-eval4
H4 part).  Simulation / arithmetic only: nothing is submitted to IBM, no credentials, no sealed file is read.
Run: python -I -B c0_provenance.py   ->  vendor/budget_w10.py, vendor/PROVENANCE.json, out/c0_inputs.json
"""
import datetime
import hashlib
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))           # research/r6_m4_redesign
REG = "w13_campaign_v4_1/campaign_v4_1.json"
REG_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
PINNED_BUDGET = "w10_tools/budget/budget.py"

INPUTS = [  # (path relative to R6, what this PART takes from it)
    (REG, "jobs A/B (PUBs, shots), budget block (limit, models, durations, caps rule, rolling cap), calibration_prejob "
          "block (4 PUBs x 2,048 shots, durations by circuit type), pins"),
    (PINNED_BUDGET, "pinned R5 cost / hard-cap / break-even / next_job_cap functions (copied to vendor/)"),
    ("w13_campaign_v4_1/package/guide/ref/hwlib.py", "probe jobs P1/P1b/P2 (PROBE_JOBS, config probe caps 20/10/3 s, "
                                                      "P2 16,384 shots) and probe R5 durations 20 / 30 us"),
    ("w13_campaign_v4_1/package/guide/ref/s3_probe.py", "probe submit reserve rule max(cap, pess per-PUB cost); F11/F12"),
    ("w13_campaign_v4_1/package/guide/OPERATOR_GUIDE_KO.md", "probe table section 3.2, F12 consequence, section 5.5"),
    ("w13_campaign_v4_1/protocol/prejob_v41.py", "pre-job P5 rules (cap + 5 s overrun, usage not reported)"),
    ("w13_campaign_v4_1/protocol/out/p6_budget.json", "v4.1 caps screen (A 133 / B 336, pre-job outside)"),
    ("verification/v_eval4_parts/H4/RESULTS.md", "H4 honest record (499 s with pre-job; c* 2.1751 ms binding)"),
    ("verification/v_eval4/VERIFICATION.md", "condition C7 (pre-job cap 35 s)"),
    ("MILESTONE_H.md", "decision H-D7 item (2)"),
    ("../r5_context/RESULTS.md", "R5 record 1.03-1.28 ms per shot (source unknown, all-in seconds / shots)"),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    reg = json.load(open(os.path.join(R6, REG)))
    s = sha(os.path.join(R6, REG))
    if s != REG_SHA:
        raise SystemExit(f"registration sha256 mismatch {s}")
    pin = reg["pins"][PINNED_BUDGET]
    src = os.path.join(R6, PINNED_BUDGET)
    if sha(src) != pin:
        raise SystemExit("pinned budget.py differs from the registration pin")
    dst = os.path.join(HERE, "vendor", "budget_w10.py")
    shutil.copyfile(src, dst)
    if sha(dst) != pin:
        raise SystemExit("copy differs")
    prov = dict(date=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                files={"vendor/budget_w10.py": dict(source=PINNED_BUDGET, sha256=pin, registration_pin=pin,
                                                    registration=REG, registration_sha256=REG_SHA,
                                                    note="byte copy, unmodified; imported by c1/c2 instead of the original")})
    json.dump(prov, open(os.path.join(HERE, "vendor", "PROVENANCE.json"), "w"), indent=1)
    rows = []
    for rel, what in INPUTS:
        p = os.path.normpath(os.path.join(R6, rel))
        rows.append(dict(path=rel, sha256=sha(p), used_for=what))
    out = dict(registration=REG, registration_sha256=REG_SHA, inputs=rows, vendor=prov)
    json.dump(out, open(os.path.join(HERE, "out", "c0_inputs.json"), "w"), indent=1, ensure_ascii=False)
    for r in rows:
        print(r["sha256"][:16], r["path"])
    print("vendor/budget_w10.py ok", pin[:16])


if __name__ == "__main__":
    main()
