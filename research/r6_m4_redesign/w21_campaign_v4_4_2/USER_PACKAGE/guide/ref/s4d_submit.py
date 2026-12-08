"""s4d_submit.py -- guide steps 4.4 / 4.7: submit ONE registered campaign job (A or B) as ONE IBM job.

Usage:
  $PY -I s4d_submit.py --ws $WS plan   --job A                    # dry run: every check, prints the plan
  $PY -I s4d_submit.py --ws $WS submit --job A --confirm A --public-run-files HEX [--remaining-s R]
  $PY -I s4d_submit.py --ws $WS submit --job B --confirm B --public-run-files HEX [--remaining-s R]
  $PY -I s4d_submit.py --ws $WS reconcile --job A [--dashboard-shows-none] [--cancel-duplicates]
  $PY -I s4d_submit.py --ws $WS offline --job A --public-run-files HEX   # rehearsal: qiskit-aer, no IBM

Refuses unless (all registered; nothing for the operator to decide):
  * the run files equal the published RUN_FILES.sha256 (value read back from the public copy);
  * the ISA files equal isa_manifest.json, every QPY circuit reproduces its audited QASM text, and the referee receipt
    of THIS job shows the registered AND the hardened audit clean for exactly this ISA set;
  * the attempt has not stopped (probe / pre-job DO_NOT_START, audit alarm, budget refusal);
  * Job A: the pre-job report says START for the same backend and placement and is younger than
    settings.windows_h.prejob_verdict_max_age; the placement passes the registered filters inside the simulated region;
  * Job B: the referee gate file next_cap_B.json says SUBMIT, it is inside settings.windows_h.job_b_after_a_results of
    Job A's results, the sealed order was released (operator/pub_order_B.json = pub_order_v41.derive_order of the sealed
    seed; its commitment = the registration's) and the PUBs are built by the pinned operator_v41.submission_pubs;
  * the registered budget rules (protocol44/budget_v44: H, W; B with the rolled cap) allow the job; the cap used is
    the rule's cap, never above the registered one;
  * the installed qiskit-ibm-runtime is the registered pin (rehearsal workspaces: the stub only).
Submission is idempotent: an intent record is written before sampler.run; after any error use `reconcile`.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def checks(cfg, campaign, ws, job, BV, R, a, real):
    import qiskit.qasm3 as Q3
    from qiskit import qpy
    P = H.ws_paths(ws)
    stop = [e for e in H.events(ws) if e["step"] == "attempt_stop"]
    if stop:
        raise SystemExit(f"REFUSED: this attempt has stopped ({stop[-1].get('reason')}); close it out (s4g final)")
    man_path = os.path.join(P["isa"], "isa_manifest.json")
    man = H.load_json(man_path)
    if man["campaign_sha256"] != cfg["campaign_sha256"]:
        raise SystemExit("REFUSED: ISA set prepared for another registration")
    j = H.job_by_name(campaign, job)
    ids = [str(p["id"]) for p in j["pubs"]]
    circs = {}
    for cid in ids:
        row = man["circuits"][cid]
        qp = os.path.join(P["isa"], f"{cid}.qpy")
        if H.sha256_file(qp) != row["qpy_sha256"]:
            raise SystemExit("REFUSED: a QPY file changed after preparation")
        with open(qp, "rb") as fh:
            c = qpy.load(fh)[0]
        if H.sha256_text(Q3.dumps(c)) != row["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: a QPY circuit does not reproduce its audited QASM text")
        circs[cid] = c
    rc_path = os.path.join(P["operator"], f"audit_receipt_{job}.json")
    if not os.path.exists(rc_path):
        raise SystemExit(f"REFUSED: no referee audit receipt for job {job} (s4c_audit.py --job {job})")
    rc = H.load_json(rc_path)
    bd_path = os.path.join(P["isa"], f"audit_binding_{job}.json")      # w15 FIXER sigma S2: operator-side binding
    bd = H.load_json(bd_path) if os.path.exists(bd_path) else {}
    digest = H.sha256_text("\n".join(sorted(man["circuits"][c]["isa_qasm_sha256"] for c in ids)))
    if rc["verdict"] != "ALL_CIRCUITS_MATCH_SEALED_KEYS" or rc["job_isa_digest"] != digest or \
            bd.get("isa_manifest_sha256") != H.sha256_file(man_path) or bd.get("job") != job or \
            bd.get("receipt_time_utc") != rc.get("time_utc") or bd.get("job_isa_digest") != digest or \
            rc["campaign_sha256"] != cfg["campaign_sha256"] or \
            (rc.get("hardened") or {}).get("verdict") != "SUBMIT_ALLOWED" or not (rc.get("registered") or {}).get("ok"):
        raise SystemExit("REFUSED: the audit receipt does not cover exactly these ISA circuits with BOTH audits clean")
    lc = H.load_json(os.path.join(P["operator"], "layout_choice.json"))
    if list(lc["choice"]["embedding"]) != list(man["placement"]):
        raise SystemExit("REFUSED: layout_choice.json differs from the placement of the ISA set")
    if not lc["choice"]["ok"] or not lc["choice"]["inside_simulated_region"]:
        raise SystemExit("REFUSED (registered layout rule): the placement fails the filters or lies outside the "
                         "simulated region")
    EX = H.load_module(cfg, campaign, "export_shots")
    cpath = H.rp(cfg, cfg["campaign"])
    info = dict(job=job, backend=man["backend"], placement=man["placement"], job_isa_digest=digest)
    first = H.first_job(campaign)
    win = H.settings(campaign)["windows_h"]
    if job == first:
        rp_ = os.path.join(P["calib"], "calib_report.json")
        if not os.path.exists(rp_):
            raise SystemExit("REFUSED: no pre-job report (s3c_calib.py evaluate); do not start")
        rep = H.load_json(rp_)
        if rep.get("verdict") != "START":
            raise SystemExit(f"REFUSED: the pre-job says {rep.get('verdict')} {rep.get('reasons')}: do not start")
        if real and rep.get("offline"):
            raise SystemExit("REFUSED: the pre-job report is an OFFLINE rehearsal report")
        if rep.get("backend") != man["backend"] or list(rep.get("placement", [])) != list(man["placement"]):
            raise SystemExit("REFUSED: the pre-job ran on another backend or placement")
        age = H.age_h(rep["time_utc"])
        if age > float(win["prejob_verdict_max_age"]):
            H.event(ws, "attempt_stop", job=job, reason=f"pre-job verdict expired ({age:.2f} h)")
            raise SystemExit(f"REFUSED: the pre-job verdict is {age:.2f} h old (registered max "
                             f"{win['prejob_verdict_max_age']} h): the attempt ends (OPERATOR_GUIDE_KO.md section 9)")
        info["prejob"] = dict(verdict="START", age_h=round(age, 3), report_sha256=H.sha256_file(rp_))
        pubs, pids = EX.prepare_pubs(cpath, job, circs)
        if pids != ids:
            raise SystemExit("REFUSED: prepare_pubs order differs from the registration")
        sub_ids, cap_from_gate = ids, None
    else:
        gp = os.path.join(P["operator"], f"next_cap_{job}.json")
        if not os.path.exists(gp):
            raise SystemExit(f"REFUSED: no referee gate file for job {job} (s4g_referee.py gate)")
        g = H.load_json(gp)
        if g.get("action") != "SUBMIT":
            raise SystemExit(f"REFUSED: the gate says {g.get('action')}: {g.get('reason')}")
        if H.age_h(g["results_time_utc"]) > float(win["job_b_after_a_results"]):
            H.event(ws, "attempt_stop", job=job, reason="Job B window after A's results expired")
            raise SystemExit("REFUSED: more than the registered window after Job A's results: Job B is not submitted "
                             "(no conclusion; OPERATOR_GUIDE_KO.md section 9)")
        cap_from_gate = int(g["cap_s"])
        op_ = os.path.join(P["operator"], f"pub_order_{job}.json")
        if not os.path.exists(op_):
            raise SystemExit(f"REFUSED: the sealed PUB order of {job} was not released (referee: s4p_order.py release)")
        od = H.load_json(op_)
        po = campaign["job_b_pub_order"]
        if od.get("commitment_sha256") != po["commitment_sha256"] or sorted(od["order"]) != sorted(ids) or \
                len(set(od["order"])) != len(ids):
            raise SystemExit("REFUSED: the released order is not a permutation of the registered PUBs under the "
                             "registered commitment")
        OP = H.load_module(cfg, campaign, "operator_v41")
        pubs, sub_ids = OP.submission_pubs(EX, cpath, job, circs, od["order"])
        info["pub_order"] = dict(commitment_sha256=po["commitment_sha256"], identity=list(sub_ids) == ids)
    for (c, _pv, _s), cid in zip(pubs, sub_ids):
        if (c.metadata or {}).get("id") != cid or H.sha256_text(Q3.dumps(c)) != man["circuits"][cid]["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: a PUB circuit differs from the audited ISA circuit or lacks its metadata id")
    return pubs, list(sub_ids), ids, info, cap_from_gate


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["plan", "submit", "reconcile", "offline"])
    ap.add_argument("--job", required=True, choices=["A", "B"])
    ap.add_argument("--confirm", default=None)
    ap.add_argument("--remaining-s", type=float, default=None)
    ap.add_argument("--public-run-files", default=None)
    ap.add_argument("--dashboard-shows-none", action="store_true")
    ap.add_argument("--cancel-duplicates", action="store_true")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    P = H.ws_paths(ws)
    if a.cmd == "reconcile":
        H.runtime_check(cfg, campaign, submitting=False)
        out = H.reconcile_job(ws, cfg, campaign, a.job, H.runtime_service(cfg), a.dashboard_shows_none,
                              a.cancel_duplicates)
        H.say(f"RECONCILE {a.job}: {out['decision']} found {out.get('n_found')} adopted {out.get('adopted')} "
              f"duplicates {out.get('duplicates')}")
        return 0 if out["decision"] != "NONE_FOUND_CHECK_DASHBOARD" else 2
    real = a.cmd == "submit"
    if a.cmd in ("submit", "offline"):
        H.require_public_run_files(ws, a.public_run_files)
    if real:
        if a.confirm != a.job:
            raise SystemExit(f"REFUSED: --confirm {a.job} is required to spend QPU time")
        H.runtime_check(cfg, campaign, submitting=True)
        H.guard_before_submit(ws, a.job)
    elif a.cmd == "offline" and os.path.exists(H.record_path(ws, a.job)):
        raise SystemExit(f"REFUSED: job {a.job} already has a record")
    pubs, sub_ids, ids, info, cap_gate = checks(cfg, campaign, ws, a.job, BV, R, a, real)
    decl = os.path.join(P["publish"], "probe_declaration.json")
    optional = H.load_json(decl)["declared_optional"] if os.path.exists(decl) else []
    svc = rem_s = None
    if real:
        svc = H.runtime_service(cfg)
        rem_s, _raw = H.remaining_usage(svc)
    Rv, rrec = H.remaining_for_rule(rem_s, a.remaining_s) if real else (600.0, dict(note="offline/plan: simulated"))
    R_start = H.ledger(ws).get("R_start") if real else 600.0
    executed = H.executed_for_budget(ws) if real else [(n, R["jobs"][n]["cap_s"], 0.0)
                                                       for n in [j["name"] for j in BV.plan(R, optional)]
                                                       [:[j["name"] for j in BV.plan(R, optional)].index(a.job)]]
    dec = BV.before(R, BV.plan(R, optional), a.job, executed, H.prior_window_usage(cfg, BV, R), R_start, Rv)
    plan = dict(step="s4d_plan", time_utc=H.now_utc(), campaign_sha256=csha, n_pubs=len(pubs),
                shots_total=sum(s for _c, _p, s in pubs), registered_cap_s=H.job_by_name(campaign, a.job)
                ["max_execution_time_s"], budget=dec, remaining=rrec, **info)
    H.say(f"job {a.job}: {len(pubs)} PUBs, {plan['shots_total']} shots, budget rule -> {dec['reason']} cap {dec.get('cap_s')} s "
          f"(registered {plan['registered_cap_s']}), backend {info['backend']} placement {info['placement']}")
    if not dec["submit"]:
        if real:
            H.event(ws, "attempt_stop", job=a.job, reason=f"budget rule before {a.job}: {dec['reason']}")
        raise SystemExit(f"REFUSED by the registered budget rules: {dec['reason']} -> no conclusion")
    cap = int(dec["cap_s"])
    if cap > int(plan["registered_cap_s"]):
        raise SystemExit("REFUSED: cap above the registered cap")
    if cap_gate is not None and real and cap != cap_gate:
        raise SystemExit(f"REFUSED: the gate's rolled cap {cap_gate} s differs from the budget rule's {cap} s")
    if cap_gate is not None and not real:
        cap = min(cap, cap_gate)
    plan["cap_s"] = cap
    if a.cmd == "plan":
        H.dump_json(plan, os.path.join(P["operator"], f"plan_{a.job}.json"))
        H.say(f"DRY RUN only (cap {cap} s). To submit: submit --job {a.job} --confirm {a.job} --public-run-files HEX")
        return 0
    tags = H.job_tags(cfg, campaign, a.job)
    if a.cmd == "offline":
        sampler, opts = H.make_sampler(H.fake_heavy_hex_backend(), campaign, cap, offline=True, tags=tags)
        res = sampler.run(pubs).result()
        rp_ = os.path.join(P["operator"], f"result_{a.job}_offline.pkl")
        with open(rp_, "wb") as fh:
            pickle.dump(res, fh)
        rec = dict(plan, step="offline", offline=True, submitted=True, submit_time_utc=H.now_utc(), result_pickle=rp_,
                   options=opts, ids_registered_order=ids, ids_submission_order=sub_ids, job_id=f"offline-{a.job}")
        H.dump_json(rec, H.record_path(ws, a.job))
        H.ledger_add(ws, a.job, rec["job_id"], cap, rec["submit_time_utc"])
        H.say(f"OFFLINE job {a.job} done (qiskit-aer, noiseless)")
        return 0
    backend = svc.backend(info["backend"])
    try:
        st = backend.status()
        if not getattr(st, "operational", True):
            raise SystemExit(f"REFUSED: backend not operational ({getattr(st, 'status_msg', '')})")
    except SystemExit:
        raise
    except Exception as exc:
        H.say(f"WARNING: backend status unavailable ({type(exc).__name__}); check the IBM dashboard")
    sampler, opts = H.make_sampler(backend, campaign, cap, tags=tags)
    rec, sha = H.submit_job(ws, cfg, campaign, a.job, sampler, pubs, tags,
                            dict(plan, options=opts, ids_registered_order=ids, ids_submission_order=sub_ids))
    H.say(f"SUBMITTED job {a.job}: IBM job id {rec['job_id']} (record sha256 {sha}); next: s4e_fetch.py --ws $WS fetch --job {a.job}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
