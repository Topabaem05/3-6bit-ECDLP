"""s4c_audit.py -- REFEREE audits before EACH QPU job of the campaign placement (PRE, A, B): the registered audit and
the MANDATORY hardened ISA audit, on exactly the ISA circuits that will be submitted (registration operator_procedure;
calibration_prejob.audit_hook; hardware_package.hardened_audit).

Usage (the referee runs this; it opens the sealed map, which never leaves referee_sealed/ material):
  $PY -I s4c_audit.py --ws $WS --job PRE    # pre-job ISA set (operator/calib/isa): KF0 as KF-type, CALZ/CALT/CALZXT CAL-type
  $PY -I s4c_audit.py --ws $WS --job A      # Job A ISA set (operator/isa)
  $PY -I s4c_audit.py --ws $WS --job B      # again before Job B, on Job B's exact ISA circuits

(1) registered audit (pinned w10 circuit_audit.py, sha256 = registration pin, executed from verified bytes):
    delivered + ISA text of every key-bearing / KF-type circuit against the sealed key (KF, KF0: product law);
    CAL-type circuits: exact noiseless law of delivered + ISA text = point mass on the registered cell.
(2) hardened audit (audit_tests/isa_audit.py + audit_config.json + vendor copy; EVERY listed file compared with its
    registration pin AT LOAD, C2): parse, native, E1-E3 placement, C1 CZ count, C2 CZ skeleton, R registered,
    L1 expected law, L2 pinned law, S instrument equality.
Any alarm -> no receipt with a clean verdict -> the submit step refuses (no conclusion; fix and re-register).
Keys (w14 PART integrate fix F9, THEOREM_v4_2 B4 requirement 12 (i)): KAT and KF keys come from the PSI seal (S0);
TARGET keys are NOT read from any seal -- the SIGMA seal stays closed until the final verdict.  A target's expected
key is its LABEL-INVARIANT circuit binding (hwlib.circuit_bound_keys: the exposed base circuit of the same role equal
to the delivered circuit except its ID line); the target bindings must form a bijection onto the key set, and every
delivered + ISA circuit must pass both audits against that key.  The final verdict re-checks binding = SIGMA after
opening it (a mismatch -> no conclusion).  The binding is held in memory only: audit_<job>.json records target rows
WITHOUT their key.
Outputs: $WS/referee_sealed/audit_<job>.json (KAT rows pair IDs with keys: REFEREE ONLY; target rows carry no key) and
$WS/operator/audit_receipt_<job>.json (verdicts, counts by role, ISA set digest, audit code sha256; no ID, no key).
w15 FIXER sigma S2: for jobs A / B the sha256 of operator/isa/isa_manifest.json (per-ID ISA hashes: an UNSALTED
function of sigma, THEOREM_v4_2 B4 requirement 6) is NOT written into the receipt (which every return package
publishes); it goes to the operator-side binding file $WS/operator/isa/audit_binding_<job>.json (never public; checked by
s4d_submit together with the receipt) and to the referee-side audit file.  The receipt keeps the sorted ISA set digest
(sigma-invariant: the ISA texts carry no ID).  PRE keeps calib_plan.json's sha256 (public file, no instance ID).
Prints counts only.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def isa_set(ws, job, campaign, cfg):
    """(ids, roles, specs-without-keys, isa texts, delivered texts, placement, digest, manifest sha) of one job."""
    P = H.ws_paths(ws)
    if job == "PRE":
        plan = H.load_json(os.path.join(P["calib"], "calib_plan.json"))
        blk, texts = H.prejob_block(cfg, campaign)
        ids = list(plan["ids"])
        roles = {p["id"]: ("kf" if p["id"] == "KF0" else "cal") for p in blk["pubs"]}
        cells = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
        isa = {}
        for cid in ids:
            t = open(os.path.join(P["calib"], "isa", f"{cid}.qasm")).read()
            if H.sha256_text(t) != plan["circuits"][cid]["isa_qasm_sha256"]:
                raise SystemExit("REFUSED: a pre-job ISA file changed after the build")
            isa[cid] = t
        return ids, roles, cells, isa, texts, plan["placement"], plan["isa_digest"], H.sha256_file(
            os.path.join(P["calib"], "calib_plan.json"))
    man_path = os.path.join(P["isa"], "isa_manifest.json")
    man = H.load_json(man_path)
    if man["campaign_sha256"] != cfg["campaign_sha256"]:
        raise SystemExit("REFUSED: ISA set prepared for another registration")
    job_ = H.job_by_name(campaign, job)
    ids = [str(p["id"]) for p in job_["pubs"]]
    roles = {str(p["id"]): p["role"] for p in job_["pubs"]}
    pats = campaign["calibration"]["patterns"]
    cells = {c: H.pattern_cell(pats[c]) for c in ids if roles[c] == "cal"}
    isa, deliv = {}, {}
    for cid in ids:
        t = open(os.path.join(P["isa"], f"{cid}.qasm")).read()
        if H.sha256_text(t) != man["circuits"][cid]["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: an ISA file changed after preparation")
        isa[cid] = t
        deliv[cid] = H.read_delivered(cfg, campaign, cid)
    digest = H.sha256_text("\n".join(sorted(man["circuits"][c]["isa_qasm_sha256"] for c in ids)))
    return ids, roles, cells, isa, deliv, man["placement"], digest, H.sha256_file(man_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--tol", type=float, default=1e-9)
    a = ap.parse_args(argv)
    import qiskit.qasm3 as Q3
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    AU = H.load_module(cfg, campaign, "circuit_audit")
    RF = H.load_module(cfg, campaign, "referee_x3")
    A, acfg, REG, codes = H.load_hardened(cfg, campaign)                         # C2: hash check at load
    ids, roles, cells, isa, deliv, placement, digest, man_sha = isa_set(ws, a.job, campaign, cfg)
    keyed = [c for c in ids if roles[c] != "cal"]
    binding_alarm = False
    if a.job == "PRE":
        sub = {c: dict(role="kf", key=None) for c in keyed}                       # KF0: key-free, product law
    else:
        psi = RF.load_sealed(H.load_psi_checked(cfg, campaign))              # PSI seal only (fix F9)
        nont = [c for c in keyed if roles[c] != "target"]
        tgt = [c for c in keyed if roles[c] == "target"]
        missing = [c for c in nont if c not in psi]
        if missing:
            raise SystemExit(f"REFUSED: {len(missing)} KAT / KF circuit(s) of job {a.job} have no PSI-seal entry")
        sub = {c: psi[c] for c in nont}
        if any(sub[c].get("role") not in (None, roles[c]) for c in nont):
            raise SystemExit("REFUSED: a sealed role differs from the registered role")
        if tgt:
            bound = H.circuit_bound_keys(cfg, campaign, tgt)                 # label-invariant, in memory only
            ks = sorted(v for v in bound.values() if isinstance(v, int))
            all_t = [str(p["id"]) for j in campaign["jobs"] for p in j["pubs"] if p["role"] == "target"]
            if len(ks) != len(tgt) or ks != sorted(set(ks)) or (len(tgt) == len(set(all_t)) and
                                                                ks != list(range(1, len(tgt) + 1))):
                binding_alarm = True                       # verdict CIRCUIT_KEY_MISMATCH (no receipt allows a submit)
                # an unbound target is still audited (against key 1, a placeholder) so that the record is complete
                sub.update({c: dict(role="target", key=(bound[c] if isinstance(bound[c], int) else 1)) for c in tgt})
            else:
                binding_alarm = False
                sub.update({c: dict(role="target", key=bound[c]) for c in tgt})
    res_deliv = AU.referee_circuit_audit({c: deliv[c] for c in keyed}, sub, tol=a.tol)
    res_isa = AU.referee_circuit_audit({c: isa[c] for c in keyed}, sub, tol=a.tol)
    cal_rows, cal_bad = {}, 0
    for c in ids:
        if roles[c] != "cal":
            continue
        row = {}
        for kind, txt in (("delivered", deliv[c]), ("isa", isa[c])):
            law = AU.record_law(Q3.loads(txt))
            row[kind] = dict(p_pattern=float(law[cells[c]]), ok=bool(abs(law[cells[c]] - 1.0) <= a.tol))
        row["ok"] = row["delivered"]["ok"] and row["isa"]["ok"]
        cal_bad += int(not row["ok"])
        cal_rows[c] = row
    reg_ok = res_deliv["ok"] and res_isa["ok"] and cal_bad == 0 and not binding_alarm
    specs = {}
    for c in ids:
        specs[c] = dict(role="cal", pattern_cell=cells[c]) if roles[c] == "cal" else \
            dict(role=roles[c], key=sub[c]["key"])
    unknown = sorted({s["role"] for s in specs.values()} - set(acfg["roles"]))
    if unknown:
        raise SystemExit(f"REFUSED: role(s) {unknown} not configured in the hardened audit config")
    pins = {c: A.PinnedRef(deliv[c], acfg, specs[c]) for c in ids}
    hres = A.audit_job({c: isa[c] for c in ids}, pins, specs, list(placement), acfg, REG)
    failed, by_role = {}, {}
    for c, r in hres["rows"].items():
        br = by_role.setdefault(roles[c], dict(n=0, n_alarm=0))
        br["n"] += 1
        br["n_alarm"] += int(not r["ok_required"])
        for k, v in r["checks"].items():
            if not v:
                failed[k] = failed.get(k, 0) + 1
    hard_ok = hres["verdict"] == "SUBMIT_ALLOWED"
    ok = reg_ok and hard_ok
    good = "ALL_CIRCUITS_MATCH" if a.job == "PRE" else "ALL_CIRCUITS_MATCH_SEALED_KEYS"
    verdict = good if ok else "CIRCUIT_KEY_MISMATCH"
    def strip(res):                                  # target rows: no key before the final verdict (fix F9)
        return dict(res, rows={c: ({k: v for k, v in r.items() if k not in ("key", "d", "expected", "k", "key_nearest")}
                                   if roles.get(c) == "target" else r) for c, r in res["rows"].items()})
    H.dump_json(dict(side="REFEREE ONLY (KAT rows pair IDs with keys; target rows carry no key)", time_utc=H.now_utc(),
                     job=a.job, campaign_sha256=csha, target_binding_alarm=binding_alarm,
                     delivered=strip(res_deliv), isa=strip(res_isa), cal=cal_rows, registered_ok=reg_ok,
                     hardened=dict(rows={c: dict(role=roles[c], checks=r["checks"], ok=r["ok_required"])
                                         for c, r in hres["rows"].items()}, verdict=hres["verdict"]),
                     verdict=verdict, job_isa_digest=digest, isa_manifest_sha256=man_sha),
                os.path.join(P["sealed"], f"audit_{a.job}.json"))
    receipt = dict(step="s4c_audit", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha, verdict=verdict,
                   target_binding="label-invariant (fix F9): bijection onto the key set " +
                                  ("FAILED" if binding_alarm else "ok"),
                   registered=dict(ok=reg_ok, n_keyed=len(keyed), n_alarm_delivered=res_deliv["n_alarm"],
                                   n_alarm_isa=res_isa["n_alarm"], n_cal=len(cal_rows), n_cal_bad=cal_bad),
                   hardened=dict(required=True, verdict=hres["verdict"], n=hres["n"], n_alarm=hres["n_alarm"],
                                 by_role=by_role, failed_checks=failed, code_sha256=codes,
                                 required_checks=list(acfg["required_checks"])),
                   placement=list(placement), job_isa_digest=digest)
    if a.job == "PRE":
        receipt["isa_manifest_sha256"] = man_sha              # calib_plan.json: public, no instance ID
    else:                                                     # w15 FIXER sigma S2: operator side only
        H.dump_json(dict(side="OPERATOR ONLY (never public: the ISA manifest sha256 is an unsalted function of sigma)",
                         job=a.job, receipt_time_utc=receipt["time_utc"], campaign_sha256=csha, verdict=verdict,
                         job_isa_digest=digest, isa_manifest_sha256=man_sha),
                    os.path.join(P["isa"], f"audit_binding_{a.job}.json"))
    sha = H.dump_json(receipt, os.path.join(P["operator"], f"audit_receipt_{a.job}.json"))
    H.event(ws, "audit", job=a.job, verdict=verdict)
    if not ok:
        H.event(ws, "attempt_stop", job=a.job, reason=f"audit alarm before {a.job}: {verdict} {failed}")
    H.say(f"AUDIT job {a.job}: {verdict}")
    H.say(f"  registered audit: {'clean' if reg_ok else 'ALARM'}; keyed/KF-type {len(keyed)} (alarms delivered "
          f"{res_deliv['n_alarm']}, ISA {res_isa['n_alarm']}); CAL-type {len(cal_rows)} (bad {cal_bad})")
    H.say(f"  hardened audit (mandatory, files hash-checked at load): {hres['verdict']}; {hres['n']} circuits, alarms "
          f"{hres['n_alarm']} " + ", ".join(f"{r}={v['n_alarm']}/{v['n']}" for r, v in sorted(by_role.items()))
          + (f"; failed checks {failed}" if failed else ""))
    H.say(f"receipt -> audit_receipt_{a.job}.json sha256 {sha}  (full rows only in referee_sealed/)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
