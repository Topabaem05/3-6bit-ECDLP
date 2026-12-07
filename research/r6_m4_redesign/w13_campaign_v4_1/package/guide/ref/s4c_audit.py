"""s4c_audit.py -- guide step 4.3: REFEREE delivery audit before EACH job (registration operator_procedure item 3)
PLUS the MANDATORY hardened ISA audit (w13 PART fixes; decision H-D6 item 4).

Usage (the referee runs this; it opens the sealed map):
  $PY -I s4c_audit.py --ws $WS --job A
  $PY -I s4c_audit.py --ws $WS --job B          # again before Job B, on Job B's exact ISA circuits

(1) REGISTERED audit, with the PINNED w10_tools/referee/circuit_audit.py (sha256 checked against the registration):
  * the delivered QASM of every key-bearing circuit of the job (targets, KATs) and of KF, and
  * exactly the ISA QASM files of that job ($WS/operator/isa/<ID>.qasm, sha256 = isa_manifest.json),
  against the sealed key (KF: product law).  CAL circuits: the exact noiseless law of the delivered and ISA circuit must
  be a point mass on the registered pattern cell.
(2) HARDENED audit (package audit_tests/isa_audit.py + audit_config.json, sha256 in the preflight / published run-file
  list), on the same ISA texts, against the pinned delivered circuit of each ID and the job's placement:
  parse, native gate set, E1 only the 5 placed qubits, E2 CZ only on the 4 placed T5 edges, E3 measurements only on
  the control, C1 CZ count, C2 CZ skeleton, R registered audit (vendor copy = pin), L1 expected law (KF: pinned law AND
  product law; CAL: pattern cell), L2 law of the pinned circuit, S full instrument equality.  This covers what the
  registered audit cannot see (KF faults that keep a product law, CAL circuits, placement errors).
Any alarm of (1) or (2) -> verdict CIRCUIT_KEY_MISMATCH / DO_NOT_SUBMIT -> do not submit (no conclusion; fix and
re-register).  s4d_submit.py refuses unless the receipt shows BOTH audits clean for exactly this ISA set.
Outputs: $WS/referee_sealed/audit_<job>.json (pairs IDs with keys: REFEREE ONLY) and $WS/operator/audit_receipt_<job>.json
(verdicts, counts by role, ISA set digest of the job, audit code sha256; no ID, no key).  Prints counts only.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def job_isa_digest(isa_man, ids):
    return H.sha256_text("\n".join(sorted(isa_man["circuits"][c]["isa_qasm_sha256"] for c in ids)))


def hardened_audit(cfg, campaign, ids, roles, sealed, isa_text, deliv_text, placement):
    """Package isa_audit.audit_job on the job's ISA texts; returns (sealed rows, public summary)."""
    A, acfg, REG, codes = H.load_hardened(cfg, campaign)
    pats = campaign["calibration"]["patterns"]
    specs = {}
    for c in ids:
        if roles[c] == "cal":
            specs[c] = dict(role="cal", pattern_cell=H.pattern_cell(pats[c]))
        else:
            specs[c] = dict(role=roles[c], key=sealed[c]["key"])
            if sealed[c].get("role") not in (None, roles[c]):
                raise SystemExit("REFUSED: the sealed role of a circuit differs from its registered role")
    unknown = sorted({s["role"] for s in specs.values()} - set(acfg["roles"]))
    if unknown:
        raise SystemExit(f"REFUSED: role(s) {unknown} not configured in the hardened audit config")
    pins = {c: A.PinnedRef(deliv_text[c], acfg, specs[c]) for c in ids}
    res = A.audit_job({c: isa_text[c] for c in ids}, pins, specs, list(placement), acfg, REG)
    failed, by_role = {}, {}
    for c, r in res["rows"].items():
        br = by_role.setdefault(roles[c], dict(n=0, n_alarm=0))
        br["n"] += 1
        br["n_alarm"] += int(not r["ok_required"])
        for k, v in r["checks"].items():
            if not v:
                failed[k] = failed.get(k, 0) + 1
    rows = {c: dict(role=roles[c], key=specs[c].get("key"), checks=r["checks"], ok=r["ok_required"])
            for c, r in res["rows"].items()}
    pub = dict(verdict=res["verdict"], n=res["n"], n_alarm=res["n_alarm"], by_role=by_role, failed_checks=failed,
               required_checks=list(acfg["required_checks"]), code_sha256=codes)
    return rows, pub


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
    reg_ok = res_deliv["ok"] and res_isa["ok"] and cal_bad == 0
    # ---- (2) hardened audit: MANDATORY (w13; H-D6 item 4)
    h_rows, h_pub = hardened_audit(cfg, campaign, ids, roles, sealed, isa_text, deliv_text, isa_man["placement"])
    hard_ok = h_pub["verdict"] == "SUBMIT_ALLOWED"
    ok = reg_ok and hard_ok
    verdict = "ALL_CIRCUITS_MATCH_SEALED_KEYS" if ok else "CIRCUIT_KEY_MISMATCH"
    digest = job_isa_digest(isa_man, ids)
    full = dict(side="REFEREE ONLY (pairs IDs with keys)", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha,
                tol=a.tol, delivered=res_deliv, isa=res_isa, cal=cal_rows, registered_ok=reg_ok,
                hardened=dict(rows=h_rows, **h_pub), verdict=verdict, job_isa_digest=digest)
    H.dump_json(full, os.path.join(P["sealed"], f"audit_{a.job}.json"))
    by_role = {}
    for kind, res in (("delivered", res_deliv), ("isa", res_isa)):
        for c, r in res["rows"].items():
            k = f"{kind}:{r['role']}"
            v = r.get("tvd_sealed", r.get("tvd_product"))
            by_role[k] = max(by_role.get(k, 0.0), float(v))
    receipt = dict(step="s4c_audit", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha, verdict=verdict,
                   registered=dict(ok=reg_ok, n_keyed=len(keyed), n_alarm_delivered=res_deliv["n_alarm"],
                                   n_alarm_isa=res_isa["n_alarm"], n_cal=len(cal_rows), n_cal_bad=cal_bad,
                                   max_tvd_by_kind_and_role=by_role),
                   hardened=dict(required=True, **h_pub),
                   n_keyed=len(keyed), n_alarm_delivered=res_deliv["n_alarm"], n_alarm_isa=res_isa["n_alarm"],
                   n_cal=len(cal_rows), n_cal_bad=cal_bad, max_tvd_by_kind_and_role=by_role, tol=a.tol,
                   placement=list(isa_man["placement"]), job_isa_digest=digest,
                   isa_manifest_sha256=H.sha256_file(os.path.join(P["isa"], "isa_manifest.json")))
    sha = H.dump_json(receipt, os.path.join(P["operator"], f"audit_receipt_{a.job}.json"))
    H.say(f"AUDIT job {a.job}: {verdict}")
    H.say(f"  registered audit: {'clean' if reg_ok else 'ALARM'}; keyed circuits {len(keyed)} (alarms delivered "
          f"{res_deliv['n_alarm']}, ISA {res_isa['n_alarm']}); CAL {len(cal_rows)} (bad {cal_bad}); max TVD by kind/role "
          + ", ".join(f"{k}={v:.1e}" for k, v in sorted(by_role.items())))
    H.say(f"  hardened audit (mandatory): {h_pub['verdict']}; {h_pub['n']} circuits, alarms {h_pub['n_alarm']} by role "
          + ", ".join(f"{r}={v['n_alarm']}/{v['n']}" for r, v in sorted(h_pub["by_role"].items()))
          + (f"; failed checks {h_pub['failed_checks']}" if h_pub["failed_checks"] else ""))
    H.say(f"receipt -> audit_receipt_{a.job}.json sha256 {sha}  (full rows only in referee_sealed/)")
    _ = np
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
