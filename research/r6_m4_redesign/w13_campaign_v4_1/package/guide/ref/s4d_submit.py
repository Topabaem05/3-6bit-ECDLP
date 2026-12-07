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
w13 additions (PART fixes; H-D6):
  * the audit receipt must show the registered audit AND the mandatory hardened ISA audit clean (s4c_audit.py);
  * the first job (and any submission with --submit / --offline) needs --public-run-files HEX: the sha256 of
    $WS/publish/RUN_FILES.sha256 as READ BACK FROM THE PUBLIC RECORD (registration + run files published before data);
  * v4.1, first job: the calibration pre-job report (s3c_calib.py) must say START for the same backend and placement
    and be at most v41.calib_prejob.max_age_h (2 h) old; DO_NOT_START or a missing report -> refused (do not start);
  * v4.1, PUB-order job (Job B): the PUBs are submitted in the referee's sealed random order (s4p_order.py draw); the
    order file must match its commitment, and --public-order-commitment HEX (read back from the public record) must
    equal it.  The exported shot file stays in REGISTERED order (s4e_fetch.py restores it by circuit metadata id).
"""
import json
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
    ap.add_argument("--public-run-files", default=None,
                    help="sha256 of publish/RUN_FILES.sha256 as read back from the PUBLIC record (w13 fix 5)")
    ap.add_argument("--public-order-commitment", default=None,
                    help="v4.1: the PUB-order commitment of this job as read back from the PUBLIC record")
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
    hd = rc.get("hardened") or {}
    if not hd.get("required") or hd.get("verdict") != "SUBMIT_ALLOWED" or not (rc.get("registered") or {}).get("ok"):
        raise SystemExit("REFUSED: the receipt lacks a clean MANDATORY hardened ISA audit (run s4c_audit.py again)")
    inv = H.load_json(os.path.join(P["operator"], "preflight.json"))["run_files"]["sha256"]
    for rel, s_ in (hd.get("code_sha256") or {}).items():
        if inv.get(rel) not in (None, s_):
            raise SystemExit("REFUSED: the hardened audit code of the receipt differs from the published run files")
    # ---- PUBs from the pinned tool
    pubs, ids = EX.prepare_pubs(cpath, a.job, circs)
    if ids != ids_reg:
        raise SystemExit("REFUSED: prepare_pubs order differs from the registration")
    for (c, _pv, _s), cid in zip(pubs, ids):
        if H.sha256_text(Q3.dumps(c)) != isa_man["circuits"][cid]["isa_qasm_sha256"]:
            raise SystemExit("REFUSED: a PUB circuit differs from the audited ISA circuit")
        if (c.metadata or {}).get("id") != cid:
            raise SystemExit("REFUSED: PUB metadata id missing")
    # ---- v4.1 sealed PUB order (Job B): submit in the committed random order; the export restores registered order
    ids_sub = list(ids)
    order_info = None
    if a.job in H.pub_order_jobs(cfg):
        op_ = os.path.join(P["operator"], f"pub_order_{a.job}.json")
        if not os.path.exists(op_):
            raise SystemExit(f"REFUSED: v4.1 PUB order of job {a.job} not released (referee: s4p_order.py draw before "
                             f"Job A, release --job {a.job} after the gate says RUN_B)")
        od = H.load_json(op_)
        com_pub = open(os.path.join(P["publish"], f"PUB_ORDER_{a.job}.commitment")).read().split()[0]
        if od.get("commitment_sha256") != com_pub or sorted(od["order"]) != sorted(ids) or len(set(od["order"])) != len(ids):
            raise SystemExit("REFUSED: the PUB order file does not match its commitment / the registered PUB set")
        if a.submit or a.offline:
            pc = (a.public_order_commitment or "").lower()
            if pc != com_pub:
                raise SystemExit("REFUSED: publish publish/PUB_ORDER_<job>.commitment first and pass the value read back "
                                 "from the PUBLIC record as --public-order-commitment")
        pos = {c: i for i, c in enumerate(ids)}
        pubs = [pubs[pos[c]] for c in od["order"]]
        ids_sub = list(od["order"])
        order_info = dict(commitment_sha256=com_pub, n=len(ids_sub), identity=ids_sub == ids)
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
    # ---- w13 fix 5: registration + run files published before any data (value read back from the public record)
    pub_rf = None
    if a.submit or a.offline:
        pub_rf = H.require_public_run_files(ws, a.public_run_files)
    # ---- v4.1: calibration pre-job verdict before the first job
    calib = None
    v = H.v41(cfg)
    if a.job == first and v and (v.get("calib_prejob") or {}).get("required"):
        cr = os.path.join(P["operator"], "calib", "calib_report.json")
        if not os.path.exists(cr):
            raise SystemExit("REFUSED (v4.1): no calibration pre-job report (s3c_calib.py); do not start")
        rep = H.load_json(cr)
        age_h = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.strptime(
            rep["time_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)).total_seconds() / 3600
        if rep.get("offline") and not a.offline:
            raise SystemExit("REFUSED (v4.1): the calibration pre-job report is an OFFLINE rehearsal report")
        if rep.get("verdict") != "START":
            raise SystemExit(f"REFUSED (v4.1): calibration pre-job says {rep.get('verdict')}: {rep.get('reasons')} "
                             "-> do not start (no data, no conclusion)")
        if rep.get("backend") != isa_man["backend"] or list(rep.get("placement", [])) != list(isa_man["placement"]):
            raise SystemExit("REFUSED (v4.1): the calibration pre-job ran on another backend or placement")
        if age_h > float(v["calib_prejob"].get("max_age_h", 2)):
            raise SystemExit(f"REFUSED (v4.1): the pre-job verdict is {age_h:.1f} h old (max "
                             f"{v['calib_prejob'].get('max_age_h', 2)} h); Job A must follow the pre-job verdict within "
                             "the registered window (repeat the pre-job only if the allowance rule still holds)")
        calib = dict(verdict=rep["verdict"], report_sha256=H.sha256_file(cr), age_h=round(age_h, 2))
    plan = dict(step="s4d_submit_plan", time_utc=H.now_utc(), job=a.job, campaign_sha256=csha, n_pubs=len(pubs),
                shots_total=sum(shots), cap_s=cap, registered_cap_s=job["max_execution_time_s"],
                backend=isa_man["backend"], placement=isa_man["placement"], job_isa_digest=digest,
                usage_needed_before_submit_s=need, gate=gate_info, public_run_files_sha256=pub_rf,
                calib_prejob=calib, pub_order=order_info, hardened_audit=hd.get("verdict"))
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
                   options=opts, ids_registered_order=ids, ids_submission_order=ids_sub, job_id=f"offline-{a.job}")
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
               options=opts, remaining_before_s=rem, usage_raw=raw, ids_registered_order=ids, ids_submission_order=ids_sub)
    H.dump_json(rec, rec_path)
    H.say(f"SUBMITTED job {a.job}: IBM job id {rec['job_id']}  -> {rec_path}")
    H.say("Next: s4e_fetch.py --job " + a.job)
    return 0


if __name__ == "__main__":
    sys.exit(main())
