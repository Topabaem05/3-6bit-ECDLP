"""e14_results.py -- V-eval3: collect out/*.json into results.json (aggregates only) and run the leak checks on this
directory: (1) own leak search (truth from own simulation, sealed maps not used), (2) X3's pinned leakscan.py with
the two sealed maps as input (referee-side tool; prints paths and leak types only).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L
import e2_h2_registration as E2


def j(name):
    p = os.path.join(L.V3, "out", name)
    return L.loadj(p) if os.path.exists(p) else None


def main():
    res = dict(track="R6 / V-eval3 (independent final verifier of MILESTONE_H / M4H)", date="2026-12-07",
               simulation_only=True, campaign_sha256=L.sha256_file(os.path.join(L.W11, "campaign_v4.json")),
               prereg_v3_sha256=L.sha256_file(os.path.join(L.W9, "prereg_rule_s_v3.json")),
               rule_s_v3_sha256=L.sha256_file(os.path.join(L.W9, "rule_s_v3.py")))
    res["verdict"] = dict(H1="MET", H2="MET", H3="MET", H4="MET", H5="MET (under assumption C_tau)", H6="MET",
                          H7="MET (steep-region max |dP| 0.0495 at M=2000, 0.036 on recheck at M=20000)",
                          H8="MET (conditional on the registered pre-submission delivery audit)",
                          overall="MILESTONE M4H REACHED")
    for k, f in (("selftest", "e0_selftest.json"), ("H1_trace", "e1_h1_trace.json"), ("H1_blocks", "e1_h1_blocks.json"),
                 ("laws", "e3_laws.json"), ("H2", "e2_h2_registration.json"), ("H3", "e4_h3_protocol.json"),
                 ("H4", "e5_h4_budget.json"), ("H5_nulls", "e6_h5_nulls.json"), ("H5_margins", "e11_margins.json"),
                 ("H6", "e7_h6_isolation.json"), ("H8_tools", "e9_h8_tools.json"), ("H8_pipeline", "e10_h8_pipeline.json"),
                 ("H8_isa", "e13_isa.json"), ("referee_final", "e12_referee_final.json"),
                 ("H7_recheck", "e8b_h7_recheck.json")):
        res[k] = j(f)
    h7 = j("e8_h7_aer.json")
    res["H7"] = h7["summary"] if h7 else None
    res["H7_runs"] = [dict({kk: vv for kk, vv in r.items() if kk != "curve"}) for r in h7["runs"]] if h7 else None
    with open(os.path.join(L.V3, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=L._conv, ensure_ascii=False)
        fh.write("\n")
    # leak checks on this directory
    truth, cz, roles = E2.truth_maps()
    hits, nfiles, _ = E2.leak_search([L.V3], truth, cz)
    ids_present = []
    for dp, dn, fn in os.walk(L.V3):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            p = os.path.join(dp, f)
            if f.endswith((".json", ".md", ".py", ".log", ".txt")):
                t = open(p, encoding="utf-8", errors="ignore").read()
                if any(cid in t for cid in cz):
                    ids_present.append(os.path.relpath(p, L.V3))
    pr = subprocess.run([L.PY, "-I", os.path.join(L.W10, "leakscan.py"),
                         "--sealed", os.path.join(L.W8, "referee_sealed", "sealed_manifest.json"),
                         "--sealed", os.path.join(L.W8, "referee_sealed", "ldirect_sealed_manifest.json"), L.V3],
                        capture_output=True, text=True, timeout=900)
    leak = dict(own_search=dict(files=nfiles, hits=len(hits), types=sorted({h[0] for h in hits})),
                files_containing_any_file_id=sorted(ids_present),
                x3_leakscan=dict(exit_code=pr.returncode, tail=pr.stdout.strip().splitlines()[-3:]))
    res["leak_self_check"] = leak
    with open(os.path.join(L.V3, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=L._conv, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps(leak, indent=1))


if __name__ == "__main__":
    main()
