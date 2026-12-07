"""h2_09_results.py -- V-eval4 / H2: collect the outputs into results.json, self-scan this directory with the own leak
detector (truth in memory only), and record the registration sha256 at the end."""
from __future__ import annotations

import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2leak as D  # noqa: E402
import h2_04_leak as LK  # noqa: E402


def main():
    c, sha_end = L.registration()
    start = open(os.path.join(L.HERE, "sha256_start.txt")).read().split()[0]
    o = {n: L.loadj(os.path.join(L.OUT, f"{n}.json")) for n in
         ("h2_01_pins", "h2_02_consts", "h2_03_tamper", "h2_04_leak", "h2_05_leak_controls", "h2_06_hash_recovery")}
    # self-scan of this directory (after all outputs exist)
    roles = {p["id"]: p["role"] for j in c["jobs"] for p in j["pubs"] if p["role"] != "cal"}
    order = list(dict.fromkeys(p["id"] for j in c["jobs"] for p in j["pubs"]))
    truth, _ = LK.build_truth("w8_hdirect/qasm/manifest.json", roles, order, L.ab("w8_hdirect"))
    self_f, self_s, nself = [], [], 0
    for dp, dns, fns in os.walk(L.HERE):
        dns[:] = [d for d in dns if d not in ("__pycache__",)]
        for f in fns:
            p = os.path.join(dp, f)
            if f == "results.json":
                continue
            nself += 1
            D.scan_bytes(truth, os.path.relpath(p, L.HERE), open(p, "rb").read(), self_f, self_s)
    D.seq_direct_checks(truth, self_s, self_f)
    self_bad = [x for x in self_f if x["severity"] in ("LEAK", "REVIEW", "CIRCUIT_LINK")]
    del truth
    p1, p2, p3, p4, p5, p6 = (o[k] for k in sorted(o))
    lk = p4
    prod_bad = lk["public_analyst_own_findings"]
    inprog = [x for x in lk["other_findings"] + lk["other_findings_ldirect"] if x["class"] == "in-progress"]
    res = dict(
        part="V-eval4 / H2 (registration campaign v4.1)",
        registration=dict(file=L.REG_REL, sha256_start=start, sha256_end=sha_end, unchanged=start == sha_end,
                          published_match=p1["registration"]["match"]),
        pins=dict(hash_fields=p1["n_hash_fields"], unhandled=p1["n_unhandled_fields"], checks_ok=p1["n_ok"],
                  checks=p1["n_checks"], groups=p1["groups"], sealed_seed=p1["sealed_seed"],
                  text_refs=f"{p1['n_text_refs_resolved']}/{p1['n_text_refs']}", cross=p1["cross_summary"]),
        constants=dict(checks_ok=p2["n_ok"], checks=p2["n_checks"], embedded=p2["embedded"]),
        tamper=dict(cases_ok=p3["n_ok"], cases=p3["n_cases"], bad=p3["bad"],
                    residual_R16=p3["cases"]["R16_crafted_kfg_binding_decode_of_modified_registration"]["note"],
                    analyst_files_opened_outside_dir=p3["analyst_files_opened_outside_dir"],
                    referee_ctx_repo_files=len(p3["referee_ctx_repo_files_opened"]),
                    referee_ctx_unpinned=p3["referee_ctx_unpinned"], hardened_audit=p3["hardened_audit"],
                    own_order_equals_pinned=p3["own_order_equals_pinned_module"]),
        leak=dict(files_scanned=lk["files_scanned"], classes=lk["classes"], truth=lk["truth_diagnostics"],
                  ldirect_truth=lk["ldirect_diagnostics"], sequences=lk["n_sequences"], order_stats=lk["order_stats"],
                  producer_public_analyst_findings=len(prod_bad), producer_findings=prod_bad,
                  in_progress_findings=inprog,
                  operator_findings=[x for x in lk["other_findings"] if x["class"] == "operator"],
                  controls=dict(positives=p5["positives"], negatives_clean=p5["negatives_clean"]),
                  hash_recovery=dict(n_keyed=p6["n_keyed_ids"], recovered=p6["n_identified_key_correct"]),
                  self_scan=dict(files=nself, findings=len(self_bad))),
    )
    with open(os.path.join(L.HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    with open(os.path.join(L.HERE, "sha256_end.txt"), "w") as fh:
        fh.write(f"{sha_end}  {L.REG_REL}\n")
    print(json.dumps({k: v for k, v in res.items() if k != "leak"}, indent=1, ensure_ascii=False)[:3000])
    print("leak:", {k: res["leak"][k] for k in ("files_scanned", "producer_public_analyst_findings", "controls",
                                               "hash_recovery", "self_scan", "order_stats")})
    print("in-progress findings:", len(inprog))


if __name__ == "__main__":
    main()
