"""s4c_audit.py -- guide step 4.3: REFEREE delivery audit before EACH job (registration operator_procedure item 3).

Usage (the referee runs this; it opens the sealed map):
  $PY -I s4c_audit.py --ws $WS --job A
  $PY -I s4c_audit.py --ws $WS --job B          # again before Job B, on Job B's exact ISA circuits

What it audits, with the PINNED w10_tools/referee/circuit_audit.py (sha256 checked against the registration):
  * the delivered QASM of every key-bearing circuit of the job (targets, KATs) and of KF, and
  * exactly the ISA QASM files of that job ($WS/operator/isa/<ID>.qasm, sha256 = isa_manifest.json),
  against the sealed key (KF: product law).  CAL circuits: the exact noiseless law of the delivered and ISA circuit must
  be a point mass on the registered pattern cell.  Any CIRCUIT_KEY_MISMATCH / CAL mismatch -> do not submit (no
  conclusion; fix and re-register).
Outputs: $WS/referee_sealed/audit_<job>.json (pairs IDs with keys: REFEREE ONLY) and $WS/operator/audit_receipt_<job>.json
(verdict, counts, ISA set digest of the job; no ID, no key).  Prints counts only.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def job_isa_digest(isa_man, ids):
    return H.sha256_text("\n".join(sorted(isa_man["circuits"][c]["isa_qasm_sha256"] for c in ids)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--tol", type=float, default=1e-9)
    a = ap.parse_args(argv)
    import numpy as np
    import qiskit.qasm3 as Q3
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    AU = H.load_pinned(cfg, campaign, "circuit_audit")
    RF = H.load_pinned(cfg, campaign, "referee_x3")
    sealed = RF.load_sealed(H.rp(cfg, cfg["sealed"]))
    isa_man = H.load_json(os.path.join(P["isa"], "isa_manifest.json"))
    if isa_man["campaign_sha256"] != csha:
        raise SystemExit("REFUSED: ISA set was prepared for another campaign file")
    job = H.job_by_name(campaign, a.job)
    ids = [str(p["id"]) for p in job["pubs"]]
    roles = {str(p["id"]): p["role"] for p in job["pubs"]}
    pats = campaign["calibration"]["patterns"]
    isa_text, deliv_text = {}, {}
    for cid in ids:
        t = open(os.path.join(P["isa"], f"{cid}.qasm")).read()
        if H.sha256_text(t) != isa_man["circuits"][cid]["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: an ISA file changed after preparation")
        isa_text[cid] = t
        deliv_text[cid] = H.read_delivered(cfg, campaign, cid)
    keyed = [c for c in ids if roles[c] != "cal"]
    missing = [c for c in keyed if c not in sealed]
    if missing:
        raise SystemExit(f"REFUSED: {len(missing)} circuit(s) of job {a.job} have no sealed entry")
    sub = {c: sealed[c] for c in keyed}
    res_deliv = AU.referee_circuit_audit({c: deliv_text[c] for c in keyed}, sub, tol=a.tol)
    res_isa = AU.referee_circuit_audit({c: isa_text[c] for c in keyed}, sub, tol=a.tol)
    cal_rows, cal_bad = {}, 0
    for c in ids:
        if roles[c] != "cal":
            continue
        exp = H.pattern_cell(pats[c])
        row = {}
        for kind, txt in (("delivered", deliv_text[c]), ("isa", isa_text[c])):
            law = AU.record_law(Q3.loads(txt))
            row[kind] = dict(p_pattern=float(law[exp]), ok=bool(abs(law[exp] - 1.0) <= a.tol))
        row["ok"] = row["delivered"]["ok"] and row["isa"]["ok"]
        cal_bad += int(not row["ok"])
        cal_rows[c] = row
    ok = res_deliv["ok"] and res_isa["ok"] and cal_bad == 0
    verdict = "ALL_CIRCUITS_MATCH_SEALED_KEYS" if ok else "CIRCUIT_KEY_MISMATCH"
    digest = job_isa_digest(isa_man, ids)
    full = dict(side="REFEREE ONLY (pairs IDs with keys)", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha,
                tol=a.tol, delivered=res_deliv, isa=res_isa, cal=cal_rows, verdict=verdict, job_isa_digest=digest)
    H.dump_json(full, os.path.join(P["sealed"], f"audit_{a.job}.json"))
    by_role = {}
    for kind, res in (("delivered", res_deliv), ("isa", res_isa)):
        for c, r in res["rows"].items():
            k = f"{kind}:{r['role']}"
            v = r.get("tvd_sealed", r.get("tvd_product"))
            by_role[k] = max(by_role.get(k, 0.0), float(v))
    receipt = dict(step="s4c_audit", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha, verdict=verdict,
                   n_keyed=len(keyed), n_alarm_delivered=res_deliv["n_alarm"], n_alarm_isa=res_isa["n_alarm"],
                   n_cal=len(cal_rows), n_cal_bad=cal_bad, max_tvd_by_kind_and_role=by_role, tol=a.tol,
                   job_isa_digest=digest, isa_manifest_sha256=H.sha256_file(os.path.join(P["isa"], "isa_manifest.json")))
    sha = H.dump_json(receipt, os.path.join(P["operator"], f"audit_receipt_{a.job}.json"))
    H.say(f"AUDIT job {a.job}: {verdict}; keyed circuits {len(keyed)} (alarms delivered {res_deliv['n_alarm']}, "
          f"ISA {res_isa['n_alarm']}); CAL {len(cal_rows)} (bad {cal_bad}); max TVD by kind/role "
          + ", ".join(f"{k}={v:.1e}" for k, v in sorted(by_role.items())))
    H.say(f"receipt -> audit_receipt_{a.job}.json sha256 {sha}  (full rows only in referee_sealed/)")
    _ = np
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
