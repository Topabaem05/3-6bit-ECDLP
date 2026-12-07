"""s4d_submit.py -- guide steps 4.4 / 4.7: submit ONE registered job as ONE IBM job (dry run by default).

Usage:
  $PY -I s4d_submit.py --ws $WS --job A                              # dry run: every check, prints the plan
  $PY -I s4d_submit.py --ws $WS --job A --submit --confirm A [--remaining-s 600]
  $PY -I s4d_submit.py --ws $WS --job B --submit --confirm B         # only after s4g_referee.py gate -> SUBMIT
  $PY -I s4d_submit.py --ws $WS --job A --offline                    # rehearsal: qiskit-aer, no IBM

Refuses unless:
  * campaign sha256 = expected; ISA files = isa_manifest.json; QASM3 of every QPY circuit hashes to the audited text;
  * the referee audit receipt of THIS job exists, says ALL_CIRCUITS_MATCH_SEALED_KEYS and covers exactly this ISA set;
  * first job: remaining Open Plan usage >= worst sum of caps + safety (469 + 10 = 479 s for v4 rev 1);
    later job: the referee gate file says SUBMIT with a (rolling) cap <= the registered cap;
  * PUBs come from the PINNED export_shots.prepare_pubs (registered order, shots, metadata {"id"});
  * the placement lies inside the noise region of the registered simulations, or the operator passes
    --accept-outside-sim-region (user decision U-8; recorded in the job record).
Sampler options: no twirling, no dynamical decoupling, no other mitigation, init_qubits=True, default rep_delay,
max_execution_time = cap; one registered job = one sampler.run call = one IBM job.
"""
import argparse
import datetime
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--submit", action="store_true")
    ap.add_argument("--confirm", default=None)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--remaining-s", type=float, default=None)
    ap.add_argument("--accept-outside-sim-region", action="store_true",
                    help="operator decision U-8: submit although the placement is outside the simulated noise region")
    a = ap.parse_args(argv)
    import qiskit.qasm3 as Q3
    from qiskit import qpy
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    EX = H.load_pinned(cfg, campaign, "export_shots")
    BU = H.load_pinned(cfg, campaign, "budget")
    job = H.job_by_name(campaign, a.job)
    rec_path = os.path.join(P["operator"], f"job_{a.job}.json")
    if os.path.exists(rec_path) and (a.submit or a.offline):
        raise SystemExit(f"REFUSED: job {a.job} was already submitted (one IBM job per registered job; no re-run)")
    # ---- ISA set and audit receipt
    man_path = os.path.join(P["isa"], "isa_manifest.json")
    isa_man = H.load_json(man_path)
    if isa_man["campaign_sha256"] != csha:
        raise SystemExit("REFUSED: ISA set prepared for another campaign file")
    ids_reg = [str(p["id"]) for p in job["pubs"]]
    circs = {}
    for cid in ids_reg:
        row = isa_man["circuits"][cid]
        qp = os.path.join(P["isa"], f"{cid}.qpy")
        if H.sha256_file(qp) != row["qpy_sha256"]:
            raise SystemExit("REFUSED: a QPY file changed after preparation")
        with open(qp, "rb") as fh:
            c = qpy.load(fh)[0]
        if H.sha256_text(Q3.dumps(c)) != row["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: a QPY circuit does not reproduce its audited QASM text")
        circs[cid] = c
    rc_path = os.path.join(P["operator"], f"audit_receipt_{a.job}.json")
    if not os.path.exists(rc_path):
        raise SystemExit(f"REFUSED: no referee audit receipt for job {a.job} (run s4c_audit.py --job {a.job})")
    rc = H.load_json(rc_path)
    digest = H.sha256_text("\n".join(sorted(isa_man["circuits"][c]["isa_qasm_sha256"] for c in ids_reg)))
    if rc["verdict"] != "ALL_CIRCUITS_MATCH_SEALED_KEYS" or rc["job_isa_digest"] != digest or \
            rc["isa_manifest_sha256"] != H.sha256_file(man_path) or rc["campaign_sha256"] != csha:
        raise SystemExit("REFUSED: the audit receipt does not cover exactly these ISA circuits with a clean verdict")
    # ---- PUBs from the pinned tool
    pubs, ids = EX.prepare_pubs(cpath, a.job, circs)
    if ids != ids_reg:
        raise SystemExit("REFUSED: prepare_pubs order differs from the registration")
    for (c, _pv, _s), cid in zip(pubs, ids):
        if H.sha256_text(Q3.dumps(c)) != isa_man["circuits"][cid]["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: a PUB circuit differs from the audited ISA circuit")
        if (c.metadata or {}).get("id") != cid:
            raise SystemExit("REFUSED: PUB metadata id missing")
    shots = [s for _c, _p, s in pubs]
    # ---- cap
    first = H.first_job(campaign)
    gate_info = None
    if a.job == first:
        cap = int(job["max_execution_time_s"])
        need = BU.hard_cap_table(campaign)["worst_sum_caps_s"] + float(campaign["constants"].get("caps_safety_s", 10.0))
    else:
        gp = os.path.join(P["operator"], f"next_cap_{a.job}.json")
        if not os.path.exists(gp):
            raise SystemExit(f"REFUSED: no referee gate / rolling cap file for job {a.job} (run s4g_referee.py gate)")
        gate_info = H.load_json(gp)
        if gate_info.get("action") != "SUBMIT":
            raise SystemExit(f"REFUSED: the gate file says {gate_info.get('action')}: {gate_info.get('reason')}")
        cap = int(gate_info["cap_s"])
        if cap > int(job["max_execution_time_s"]):
            raise SystemExit("REFUSED: rolling cap above the registered cap")
        need = cap
    plan = dict(step="s4d_submit_plan", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha, n_pubs=len(pubs),
                shots_total=sum(shots), cap_s=cap, registered_cap_s=job["max_execution_time_s"],
                backend=isa_man["backend"], placement=isa_man["placement"], job_isa_digest=digest,
                usage_needed_before_submit_s=need, gate=gate_info)
    if gate_info and gate_info.get("deadline_utc"):
        late = datetime.datetime.now(datetime.timezone.utc) > datetime.datetime.strptime(
            gate_info["deadline_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        plan["after_2h_deadline"] = late
    H.say(f"job {a.job}: {len(pubs)} PUBs, {sum(shots)} shots, cap {cap} s (registered {job['max_execution_time_s']}), "
          f"backend {isa_man['backend']} placement {isa_man['placement']}")
    # guide 4.1 / user decision U-8: a placement outside the region covered by the registered simulations is refused
    # unless the operator explicitly accepts it (recorded in the job record)
    lc_path = os.path.join(P["operator"], "layout_choice.json")
    lc = H.load_json(lc_path) if os.path.exists(lc_path) else None
    inside = None if lc is None else bool(lc["choice"].get("inside_simulated_region"))
    if lc is not None and list(lc["choice"]["embedding"]) != list(isa_man["placement"]):
        raise SystemExit("REFUSED: layout_choice.json differs from the placement of the ISA set")
    plan["placement_inside_simulated_region"] = inside
    plan["accepted_outside_simulated_region"] = bool(a.accept_outside_sim_region and inside is False)
    if inside is False:
        H.say("WARNING: placement OUTSIDE the simulated noise region: " + "; ".join(lc["choice"]["outside_reasons"]))
        if (a.submit or a.offline) and not a.accept_outside_sim_region:
            raise SystemExit("REFUSED (U-8): placement outside the simulated region; choose another placement, recompute "
                             "(report 7.3 step 4), or add --accept-outside-sim-region as a recorded operator decision")
    if plan.get("after_2h_deadline"):
        H.say("WARNING: later than 2 h after Job A's results; record the gap (validity unchanged, power may drop)")
    if a.offline:
        backend = H.fake_heavy_hex_backend()
        sampler, opts = H.make_sampler(backend, cfg, cap, offline=True)
        t0 = H.now_utc()
        res = sampler.run(pubs).result()
        rp_ = os.path.join(P["operator"], f"result_{a.job}_offline.pkl")
        with open(rp_, "wb") as fh:
            pickle.dump(res, fh)
        rec = dict(plan, step="s4d_submit", offline=True, submitted=True, submit_time_utc=t0, result_pickle=rp_,
                   options=opts, ids_registered_order=ids, job_id=f"offline-{a.job}")
        H.dump_json(rec, rec_path)
        H.say(f"OFFLINE job {a.job} done (qiskit-aer, noiseless) -> {rec_path}")
        return 0
    if not a.submit:
        H.dump_json(plan, os.path.join(P["operator"], f"plan_{a.job}.json"))
        H.say("DRY RUN only. To submit: add --submit --confirm " + a.job)
        return 0
    if a.confirm != a.job:
        raise SystemExit(f"REFUSED: --confirm {a.job} is required to spend QPU time")
    svc = H.runtime_service(cfg)
    backend = svc.backend(isa_man["backend"])
    try:
        st = backend.status()
        if not getattr(st, "operational", True):
            raise SystemExit(f"REFUSED: backend not operational ({getattr(st, 'status_msg', '')})")
        H.say(f"backend {backend.name}: operational, pending jobs {getattr(st, 'pending_jobs', '?')}")
    except SystemExit:
        raise
    except Exception as exc:
        H.say(f"WARNING: backend status unavailable ({type(exc).__name__}); check the IBM dashboard")
    rem, raw = H.remaining_usage(svc)
    if rem is None:
        rem = a.remaining_s
    if rem is None:
        raise SystemExit("REFUSED: remaining usage unknown; read it on the IBM dashboard and pass --remaining-s")
    if rem < need:
        raise SystemExit(f"REFUSED: remaining usage {rem} s < required {need} s (do not start; no conclusion)")
    sampler, opts = H.make_sampler(backend, cfg, cap, tags=["r6-campaign-v4", a.job])
    t0 = H.now_utc()
    rjob = sampler.run(pubs)
    rec = dict(plan, step="s4d_submit", offline=False, submitted=True, submit_time_utc=t0, job_id=rjob.job_id(),
               options=opts, remaining_before_s=rem, usage_raw=raw, ids_registered_order=ids)
    H.dump_json(rec, rec_path)
    H.say(f"SUBMITTED job {a.job}: IBM job id {rec['job_id']}  -> {rec_path}")
    H.say("Next: s4e_fetch.py --job " + a.job)
    return 0


if __name__ == "__main__":
    sys.exit(main())
