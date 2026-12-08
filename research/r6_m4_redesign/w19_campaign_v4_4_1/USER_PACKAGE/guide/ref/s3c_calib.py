"""s3c_calib.py -- calibration PRE-JOB "PRE" (registered block calibration_prejob; v4.2: counted inside the 480 s, cap
from the registration).  Same day, same backend and T5 placement as the campaign, after the probes and the audits,
before Job A.  Outcomes: START or DO_NOT_START only (never a higher cap, never a second campaign attempt).

Usage:
  $PY -I s3c_calib.py --ws $WS build    --backend $BK [--level 0|1] [--rebuild]   # transpile on layout_choice.json
  $PY -I s4c_audit.py --ws $WS --job PRE                                          # REFEREE: both audits -> receipt
  $PY -I s3c_calib.py --ws $WS submit   --backend $BK --confirm PRE --public-run-files HEX [--remaining-s R]
  $PY -I s3c_calib.py --ws $WS fetch                    # status first; export shots_PRE.json ONCE; read usage
  $PY -I s3c_calib.py --ws $WS usage                    # re-read the usage only (bounded, settings.usage)
  $PY -I s3c_calib.py --ws $WS evaluate [--remaining-after-s R]   # verdict from the export + usage (repeatable)
  $PY -I s3c_calib.py --ws $WS reconcile [--job PRE] [--dashboard-shows-none] [--cancel-duplicates]
  $PY -I s3c_calib.py --ws $WS offline --public-run-files HEX     # rehearsal: fake backend + qiskit-aer

Verdict = the REGISTERED prejob_v44.evaluate (pinned in calibration_prejob.module_file) on the pinned export, with
U_PRE = the complete qpu_charge_time_seconds (or None) and remaining_after_s = rule W value min(service, dashboard,
R_start - counted usage) (a non-finite value is never passed: C5); the package's independent evaluator is a cross-check
and any disagreement gives DO_NOT_START (P_EVALUATOR_DISAGREEMENT).  fetch never evaluates without usage: while the
usage is pending it says so; after settings.usage.max_reads reads without a complete value the verdict is DO_NOT_START
(P5_USAGE_NOT_REPORTED).  s4d_submit.py refuses Job A without a START report of the same backend and placement younger
than settings.windows_h.prejob_verdict_max_age.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import base64
import math
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def C(ws):
    d = H.ws_paths(ws)["calib"]
    return dict(dir=d, isa=os.path.join(d, "isa"), plan=os.path.join(d, "calib_plan.json"),
                report=os.path.join(d, "calib_report.json"), export=os.path.join(H.ws_paths(ws)["handoff"], "shots_PRE.json"),
                result=os.path.join(d, "calib_result.pkl"))


def build(cfg, campaign, ws, backend, level=None, rebuild=False):
    import qiskit.qasm3 as Q3
    from qiskit import qpy, transpile
    import s4b_prepare as S4B
    st = H.settings(campaign)
    P, c = H.ws_paths(ws), C(ws)
    if os.path.exists(c["plan"]):
        if not rebuild:
            raise SystemExit("REFUSED: the pre-job is already built (use --rebuild before its submission only)")
        if os.path.exists(H.intent_path(ws, "PRE")) or os.path.exists(H.record_path(ws, "PRE")):
            raise SystemExit("REFUSED: the pre-job was (or may have been) submitted: no rebuild in this attempt")
    blk, texts = H.prejob_block(cfg, campaign)
    lc = H.load_json(os.path.join(P["operator"], "layout_choice.json"))
    emb = tuple(lc["choice"]["embedding"])
    level = st["transpile"]["default_level"] if level is None else level
    if level not in st["transpile"]["levels_allowed"]:
        raise SystemExit(f"REFUSED: optimization_level {level} is not registered ({st['transpile']['levels_allowed']})")
    os.makedirs(c["isa"], exist_ok=True)
    rows = {}
    for p in blk["pubs"]:
        cid = p["id"]
        qc = Q3.loads(texts[cid])
        lay = H.layout_list(qc.num_qubits, st["local_qubits"], emb, backend.num_qubits, H.used_qubits(qc))
        t = transpile(qc, backend=backend, initial_layout=lay, optimization_level=level,
                      seed_transpiler=st["transpile"]["seed_transpiler"],
                      qubits_initially_zero=st["transpile"]["qubits_initially_zero"])
        isa_text = Q3.dumps(t)
        with open(os.path.join(c["isa"], f"{cid}.qasm"), "w") as fh:
            fh.write(isa_text)
        bp = os.path.join(c["isa"], f"{cid}.qpy")
        with open(bp, "wb") as fh:
            qpy.dump(t, fh)
        with open(bp, "rb") as fh:
            back = qpy.load(fh)[0]
        sc = S4B.structure_check(t, emb, st)
        ok = (H.cz_count(qc) == H.cz_count(t) and set(H.used_qubits(t)) <= set(emb) and Q3.dumps(back) == isa_text
              and sc["ops_native"] and sc["cz_on_placed_edges"] and sc["measure_on_control_only"])
        rows[cid] = dict(isa_qasm_sha256=H.sha256_text(isa_text), qpy_sha256=H.sha256_file(bp), shots=int(p["shots"]),
                         cz=H.cz_count(t), cz_unchanged=H.cz_count(qc) == H.cz_count(t), ok=ok, **sc)
    plan = dict(format="r6-v441-prejob-plan/1", side="OPERATOR (no key)", time_utc=H.now_utc(), backend=backend.name,
                placement=list(emb), optimization_level=level, job_name=blk["job_name"],
                circuits=rows, ids=[p["id"] for p in blk["pubs"]], ok=all(r["ok"] for r in rows.values()),
                campaign_sha256=cfg["campaign_sha256"],
                isa_digest=H.sha256_text("\n".join(sorted(r["isa_qasm_sha256"] for r in rows.values()))))
    H.dump_json(plan, c["plan"])
    H.event(ws, "prejob_build", ok=plan["ok"], level=level)
    return plan


def load_built(ws):
    from qiskit import qpy
    c = C(ws)
    plan = H.load_json(c["plan"])
    circs = {}
    for cid in plan["ids"]:
        bp = os.path.join(c["isa"], f"{cid}.qpy")
        if H.sha256_file(bp) != plan["circuits"][cid]["qpy_sha256"]:
            raise SystemExit("REFUSED: a pre-job QPY file changed after the build")
        with open(bp, "rb") as fh:
            circs[cid] = qpy.load(fh)[0]
    return plan, circs


def pubs_of(plan, circs):
    out = []
    for cid in plan["ids"]:
        c = circs[cid].copy()
        c.metadata = dict(c.metadata or {}, id=cid)
        out.append((c, None, int(plan["circuits"][cid]["shots"])))
    return out


def require_receipt(ws, plan):
    rp_ = os.path.join(H.ws_paths(ws)["operator"], "audit_receipt_PRE.json")
    if not os.path.exists(rp_):
        raise SystemExit("REFUSED: no referee audit receipt for PRE (run s4c_audit.py --job PRE)")
    rc = H.load_json(rp_)
    if rc.get("verdict") != "ALL_CIRCUITS_MATCH" or rc.get("job_isa_digest") != plan["isa_digest"] or \
            not ((rc.get("hardened") or {}).get("verdict") == "SUBMIT_ALLOWED") or not (rc.get("registered") or {}).get("ok"):
        raise SystemExit("REFUSED: the PRE audit receipt does not cover exactly this ISA set with both audits clean")
    return rc


# ============================================================================================ independent cross-check
def _nonneg_int(v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError("not a non-negative integer")
    return v


def independent_evaluate(export, blk, usage_s=None, remaining_after_s=None):
    """The package's own implementation of ALL the block's rules (P0-P5 of w13 s3c_calib.evaluate unchanged; v4.4: R4 / R5-R7
    rule kinds min_expected_count, predicate_count_max and mismatch_count_max, uniform-shots check), written independently of prejob_v44.py."""
    import numpy as np
    B = np.array([[((x >> 4) >> i) & 1 for i in range(4)] + [((x & 15) >> i) & 1 for i in range(4)]
                  for x in range(256)], dtype=np.int64)

    def stat(name, counts):
        if name == "S_leak":
            u, v = np.arange(256) >> 4, np.arange(256) & 15
            return int(counts @ (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(np.int64))
        pat, pos = {"S_q0": ("00000000", range(1, 7)), "S_q1": ("10101010", (1, 3, 5))}[name]
        e = B ^ np.array([int(c) for c in pat])
        return int(counts @ sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(np.int64)
                                for i in pos))
    reg = [(p["id"], int(p["shots"])) for p in blk["pubs"]]
    reasons, counts = [], {}
    recs = export.get("pubs", []) if export else []
    if not export:
        reasons.append("P0_NO_EXPORT")
    elif export.get("job") != blk["job_name"]:
        reasons.append("P0_WRONG_JOB_NAME")
    if [str(r["id"]) for r in recs] != [i for i, _ in reg]:
        reasons.append("P0_PUB_LIST_OR_ORDER_MISMATCH")
    for r in recs:
        try:
            raw = base64.b64decode(r["cells_b64"])
            want_sha = r["cells_sha256"]
        except (KeyError, TypeError, ValueError):
            reasons.append("P0_CELLS_CORRUPT")
            continue
        if H.sha256_bytes(raw) != want_sha:
            reasons.append("P0_CELLS_CORRUPT")
            continue
        x = np.frombuffer(raw, np.uint8).astype(np.int64)
        if dict(reg).get(str(r["id"])) != len(x) or int(r.get("n", -1)) != len(x):
            reasons.append("P0_SHOTS_MISMATCH")
        if not r.get("metadata_id_checked", False):
            reasons.append("P0_METADATA_ID_NOT_VERIFIED")
        counts[str(r["id"])] = np.bincount(x, minlength=256).astype(np.int64)
    for p in blk["pubs"]:
        if p["id"] not in counts:
            reasons.append("P0_PUB_MISSING")
        elif int(np.argmax(counts[p["id"]])) != int(p["expected_cell"]):
            reasons.append("P1_MODAL_CELL_MISMATCH")
    if len({int(p["shots"]) for p in blk["pubs"]}) != 1:
        reasons.append("P0_SHOTS_NOT_UNIFORM")
    for name, rule in blk["rules"].items():
        if rule["circuit"] not in counts:
            continue
        cc = counts[rule["circuit"]]
        try:
            kind = rule.get("kind", "h_sum")
            ints = lambda k: _nonneg_int(rule[k])  # noqa: E731
            if kind == "h_sum":
                exceed = stat(name, cc) > ints("count_threshold")
            elif kind == "min_expected_count":
                cell = ints("expected_cell")
                exceed = (cell > 255) or int(cc[cell]) < ints("count_min")
                if cell > 255:
                    raise ValueError("cell")
            elif kind == "predicate_count_max":
                pr = rule["predicate"]
                if pr["type"] == "mask_any":
                    mk = _nonneg_int(pr["mask"])
                    if not 1 <= mk <= 255:
                        raise ValueError("mask")
                    sel = [c for c in range(256) if c & mk]
                elif pr["type"] == "xor_bits":
                    ba, bb = _nonneg_int(pr["bits"][0]), _nonneg_int(pr["bits"][1])
                    if ba > 7 or bb > 7 or ba == bb:
                        raise ValueError("bits")
                    sel = [c for c in range(256) if ((c >> ba) & 1) != ((c >> bb) & 1)]
                else:
                    raise ValueError("predicate")
                exceed = int(sum(int(cc[c]) for c in sel)) > ints("count_threshold")
            elif kind == "mismatch_count_max":
                cell = ints("expected_cell")
                if cell > 255:
                    raise ValueError("cell")
                exceed = int(cc.sum() - cc[cell]) > ints("count_threshold")
            else:
                raise ValueError(kind)
        except (KeyError, TypeError, ValueError):
            reasons.append("P0_RULE_MALFORMED")
            continue
        if exceed:
            reasons.append(rule["reason"])
    bud = blk["budget"]
    if usage_s is None:
        reasons.append("P5_USAGE_NOT_REPORTED")
    elif not H.valid_number(usage_s):
        reasons.append("P5_USAGE_MALFORMED")
    elif usage_s > float(bud["cap_s"]) + float(bud["overrun_margin_s"]):
        reasons.append("P5_CAP_NOT_HONOURED")
    if remaining_after_s is None:
        reasons.append("P5_REMAINING_NOT_GIVEN")
    elif not (isinstance(remaining_after_s, (int, float)) and not isinstance(remaining_after_s, bool)
              and math.isfinite(remaining_after_s)):
        reasons.append("P5_REMAINING_INVALID")
    elif remaining_after_s < float(bud["remaining_needed_after_prejob_s"]):
        reasons.append("P5_USAGE_WINDOW")
    return dict(verdict="START" if not reasons else "DO_NOT_START", reasons=sorted(set(reasons)))


def evaluate(cfg, campaign, ws, remaining_after_arg, offline=False):
    """Verdict from the export + the recorded usage.  Returns (report, sha)."""
    PJ = H.load_module(cfg, campaign, "prejob")
    BV, R = H.budget_rules(cfg, campaign, ws)
    c, P = C(ws), H.ws_paths(ws)
    blk = campaign["calibration_prejob"]
    plan = H.load_json(c["plan"])
    rec = H.load_json(H.record_path(ws, "PRE")) if os.path.exists(H.record_path(ws, "PRE")) else {}
    export = H.load_json(c["export"]) if os.path.exists(c["export"]) else None
    if export is not None:
        pub = open(os.path.join(P["publish"], "shots_PRE.sha256")).read().split()[0]
        if H.sha256_file(c["export"]) != pub:
            raise SystemExit("REFUSED: shots_PRE.json differs from its recorded sha256")
    usage = rec.get("usage_s") if not offline else 0.0
    if offline:
        Rv, rrec = 600.0, dict(note="offline rehearsal: remaining allowance SIMULATED")
        R_rule = Rv
    else:
        svc_val = rec.get("remaining_after_service_s")
        Rv, rrec = H.remaining_for_rule(svc_val, remaining_after_arg)
        R_start = H.ledger(ws).get("R_start")
        cnt = sum(BV.counted_usage(R["jobs"][n], cp, u)[0] for n, cp, u in H.executed_for_budget(ws))
        R_rule = None if (Rv is None or not H.valid_number(R_start)) else min(Rv, float(R_start) - cnt)
        if R_rule is not None and not H.valid_number(R_rule):
            R_rule = None
    exp_dict = dict(export, file_sha256=H.sha256_file(c["export"])) if export else {"job": None, "pubs": []}
    reg = PJ.evaluate(exp_dict, campaign, usage, R_rule)
    ind = independent_evaluate(export, blk, usage, R_rule)
    reasons = list(reg["reasons"])
    if rec.get("export_error"):
        reasons.append("P0_EXPORT_REFUSED")
    if rec.get("fetch_state") not in (None, "DONE") and not offline:
        reasons.append(f"P0_JOB_{rec.get('fetch_state')}")
    agree = (reg["verdict"], sorted(reg["reasons"])) == (ind["verdict"], sorted(ind["reasons"]))
    if not agree:
        reasons.append("P_EVALUATOR_DISAGREEMENT")
    verdict = "START" if not reasons else "DO_NOT_START"
    out = dict(format="r6-v441-prejob-report/1", time_utc=H.now_utc(), backend=plan["backend"], placement=plan["placement"],
               job_name=blk["job_name"], cap_s=R["jobs"]["PRE"]["cap_s"], offline=offline, verdict=verdict,
               reasons=sorted(set(reasons)), registered_evaluator=reg, independent_evaluator=ind, evaluators_agree=agree,
               usage_s=usage, usage_status=rec.get("usage_status"), remaining=rrec, remaining_after_rule_s=R_rule,
               shots_file_sha256=None if export is None else H.sha256_file(c["export"]),
               plan_sha256=H.sha256_file(c["plan"]),
               note="START only permits Job A within the registered window; DO_NOT_START ends the attempt")
    sha = H.dump_json(out, c["report"])
    H.dump_json(out, os.path.join(P["publish"], "calib_report.json"))
    H.event(ws, "prejob_verdict", verdict=verdict, reasons=out["reasons"])
    if verdict != "START":
        H.event(ws, "attempt_stop", job="PRE", reason="pre-job DO_NOT_START: " + ",".join(out["reasons"]))
    return out, sha


def export_once(cfg, campaign, ws, plan, res, rec):
    c, P = C(ws), H.ws_paths(ws)
    if os.path.exists(c["export"]):
        raise SystemExit("REFUSED: shots_PRE.json already exists (exported once; run evaluate)")
    EX = H.load_module(cfg, campaign, "export_shots")
    try:
        ex = EX.export_shots(res, plan["ids"], c["export"], "PRE", campaign_path=None, require_metadata_id=True)
        with open(os.path.join(P["publish"], "shots_PRE.sha256"), "w") as fh:
            fh.write(f"{ex['file_sha256']}  shots_PRE.json\n")
        rec["export_sha256"] = ex["file_sha256"]
    except Exception as exc:
        rec["export_error"] = f"{type(exc).__name__}: {exc}"[:300]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["build", "submit", "fetch", "usage", "evaluate", "reconcile", "offline"])
    ap.add_argument("--backend", default=None)
    ap.add_argument("--level", type=int, default=None)
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--confirm", default=None)
    ap.add_argument("--remaining-s", type=float, default=None, help="dashboard value BEFORE the pre-job")
    ap.add_argument("--remaining-after-s", type=float, default=None, help="dashboard value AFTER the pre-job")
    ap.add_argument("--public-run-files", default=None)
    ap.add_argument("--dashboard-shows-none", action="store_true")
    ap.add_argument("--cancel-duplicates", action="store_true")
    ap.add_argument("--job", default="PRE", choices=["PRE"],
                    help="accepted for the guide's uniform `reconcile --job <J>` form (integrate fix F7); only PRE")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    c = C(ws)
    if a.cmd == "offline":
        H.require_public_run_files(ws, a.public_run_files)
        backend = H.fake_heavy_hex_backend()
        plan = build(cfg, campaign, ws, backend, a.level, a.rebuild)
        if not plan["ok"]:
            H.say("PRE build failed (structure): DO_NOT_START")
            return 1
        _, circs = load_built(ws)
        sampler, opts = H.make_sampler(backend, campaign, R["jobs"]["PRE"]["cap_s"], offline=True)
        res = sampler.run(pubs_of(plan, circs)).result()
        rec = dict(offline=True, submitted=True, options=opts, fetch_state="DONE")
        export_once(cfg, campaign, ws, plan, res, rec)
        H.dump_json(rec, os.path.join(c["dir"], "offline_record.json"))
        out, sha = evaluate(cfg, campaign, ws, None, offline=True)
        H.say(f"OFFLINE PRE: {out['verdict']} {out['reasons']} (report sha256 {sha})")
        return 0 if out["verdict"] == "START" else 1
    if a.cmd == "build":
        H.runtime_check(cfg, campaign, submitting=False)
        plan = build(cfg, campaign, ws, H.runtime_service(cfg).backend(a.backend), a.level, a.rebuild)
        H.say(f"PRE built on {plan['backend']} placement {plan['placement']} level {plan['optimization_level']}: "
              f"{len(plan['ids'])} PUBs, structure checks {plan['ok']}; next: s4c_audit.py --job PRE (referee)")
        return 0 if plan["ok"] else 1
    if a.cmd == "reconcile":
        H.runtime_check(cfg, campaign, submitting=False)
        out = H.reconcile_job(ws, cfg, campaign, "PRE", H.runtime_service(cfg), a.dashboard_shows_none,
                              a.cancel_duplicates, plan_record=dict(cap_s=R["jobs"]["PRE"]["cap_s"]))
        H.say(f"RECONCILE PRE: {out['decision']} found {out.get('n_found')} adopted {out.get('adopted')}")
        return 0 if out["decision"] != "NONE_FOUND_CHECK_DASHBOARD" else 2
    if a.cmd == "submit":
        if a.confirm != "PRE":
            raise SystemExit("REFUSED: add --confirm PRE to submit (this spends QPU time)")
        stop = [e for e in H.events(ws) if e["step"] == "attempt_stop"]
        if stop:
            raise SystemExit(f"REFUSED: this attempt has stopped ({stop[-1].get('reason')}); close it out")
        H.require_public_run_files(ws, a.public_run_files)
        H.runtime_check(cfg, campaign, submitting=True)
        H.guard_before_submit(ws, "PRE")
        plan, circs = load_built(ws)
        if not plan["ok"]:
            raise SystemExit("REFUSED: the pre-job build failed its structure checks (rebuild with --level 0?)")
        require_receipt(ws, plan)
        decl = os.path.join(H.ws_paths(ws)["publish"], "probe_declaration.json")
        optional = H.load_json(decl)["declared_optional"] if os.path.exists(decl) else []
        if R["mode"] == "v4.2":
            p1 = os.path.join(H.ws_paths(ws)["publish"], "probe_P1.json")
            if not os.path.exists(p1) or H.load_json(p1).get("verdict") != "PASS" or \
                    H.load_json(p1).get("budget_after") != "continue":
                raise SystemExit("REFUSED: probe P1 has no PASS report (registered: P1 before PRE)")
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend or plan["backend"])
        if backend.name != plan["backend"]:
            raise SystemExit("REFUSED: backend differs from the build")
        rem_s, _raw = H.remaining_usage(svc)
        Rv, rrec = H.remaining_for_rule(rem_s, a.remaining_s)
        R_start = H.ledger(ws).get("R_start")
        if R_start is None and Rv is not None and not H.ledger(ws)["entries"]:
            R_start = H.ledger_set_R_start(ws, Rv)
        dec = BV.before(R, BV.plan(R, optional), "PRE", H.executed_for_budget(ws), H.prior_window_usage(cfg, BV, R),
                        R_start, Rv)
        H.event(ws, "budget_before", job="PRE", reason=dec["reason"], submit=dec["submit"])
        if not dec["submit"]:
            H.event(ws, "attempt_stop", job="PRE", reason=f"budget rule before PRE: {dec['reason']}")
            raise SystemExit(f"REFUSED by the registered budget rules: {dec['reason']} -> do not start")
        sampler, opts = H.make_sampler(backend, campaign, dec["cap_s"], tags=H.job_tags(cfg, campaign, "PRE"))
        rec, _ = H.submit_job(ws, cfg, campaign, "PRE", sampler, pubs_of(plan, circs), H.job_tags(cfg, campaign, "PRE"),
                              dict(cap_s=dec["cap_s"], backend=backend.name, options=opts, remaining=rrec, budget=dec,
                                   ids=plan["ids"]))
        H.say(f"PRE submitted: job id {rec['job_id']}")
        return 0
    if a.cmd in ("fetch", "usage"):
        rp_ = H.record_path(ws, "PRE")
        rec = H.load_json(rp_)
        plan, _ = load_built(ws)
        H.runtime_check(cfg, campaign, submitting=False)
        svc = H.runtime_service(cfg)
        job = svc.job(rec["job_id"])
        if a.cmd == "fetch":
            if rec.get("fetch_state") in ("DONE", "CUT_BY_CAP", "FAILED", "CANCELLED"):
                raise SystemExit(f"REFUSED: already fetched ({rec['fetch_state']}); use `usage` or `evaluate`")
            fs = H.fetch_status(job)
            if fs["state"] == "PENDING":
                H.say(f"PRE: {fs['status']} -> PENDING: wait and run fetch again")
                return 3
            rec["fetch_state"], rec["error_message"] = fs["state"], fs.get("error_message")
            if fs["result"] is not None:
                with open(c["result"], "wb") as fh:
                    pickle.dump(fs["result"], fh)
                export_once(cfg, campaign, ws, plan, fs["result"], rec)
        m = H.runtime_metrics(job)
        rec["usage_s"], rec["usage_status"] = m["usage"]["usage_s"], m["usage"].get("status")
        rec["usage_reads"] = int(rec.get("usage_reads", 0)) + 1
        rem_after, raw = H.remaining_usage(svc)
        rec["remaining_after_service_s"] = rem_after
        H.dump_json(rec, rp_)
        H.ledger_set_usage(ws, "PRE", rec["usage_s"], rec["usage_status"])
        us = H.settings(campaign)["usage"]
        final = rec["usage_s"] is not None or str(rec["usage_status"]).lower() == "complete" or \
            rec["usage_reads"] >= int(us["max_reads"])
        if not final and rec["fetch_state"] == "DONE":
            H.say(f"PRE {rec['fetch_state']}; usage not complete yet (read {rec['usage_reads']}/{us['max_reads']}): run "
                  f"`usage` again in {us['read_interval_s']} s; then `evaluate`")
            return 4
        H.say(f"PRE {rec['fetch_state']}; usage {rec['usage_s']} s ({rec['usage_status']}); next: evaluate")
        return 0
    if a.cmd == "evaluate":
        if not os.path.exists(H.record_path(ws, "PRE")):
            raise SystemExit("REFUSED: no PRE job record")
        rec = H.load_json(H.record_path(ws, "PRE"))
        us = H.settings(campaign)["usage"]
        if rec.get("usage_s") is None and rec.get("fetch_state") == "DONE" and \
                str(rec.get("usage_status")).lower() != "complete" and int(rec.get("usage_reads", 0)) < int(us["max_reads"]):
            raise SystemExit("REFUSED: usage still pending; re-read it with `usage` (no verdict without usage)")
        out, sha = evaluate(cfg, campaign, ws, a.remaining_after_s)
        H.say(f"PRE VERDICT: {out['verdict']} {out['reasons']}  (evaluators agree {out['evaluators_agree']}; report "
              f"sha256 {sha}; publish publish/calib_report.json and publish/shots_PRE.sha256 before Job A)")
        return 0 if out["verdict"] == "START" else 1


if __name__ == "__main__":
    sys.exit(main())
