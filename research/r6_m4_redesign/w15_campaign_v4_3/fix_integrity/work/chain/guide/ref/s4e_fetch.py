"""s4e_fetch.py -- guide steps 4.5 / 4.8: fetch one campaign job (status first), export it ONCE with the pinned
exporter, record its usage.

Usage:
  $PY -I s4e_fetch.py --ws $WS fetch --job A     # QUEUED / RUNNING -> exit 3 "wait and fetch again" (never a stop)
  $PY -I s4e_fetch.py --ws $WS usage --job A     # re-read the usage only (bounded by settings.usage)

DONE: result -> (Job B: pinned operator_v41.reorder_to_registered by circuit-metadata ID, refusing any missing or
mismatched ID) -> pinned export_shots(..., campaign_path=registration, require_metadata_id=True) -> handoff/shots_<job>.json
and publish/shots_<job>.sha256; Job B also publish/submission_B.json = pinned operator_v41.submission_record.  A refused
export ends the campaign with no conclusion (nothing is re-run).  ERROR with the max-execution-time code -> cut by the
cap -> no conclusion; other ERROR / CANCELLED -> no conclusion.  Usage: qpu_charge_time_seconds when usage.status is
'complete'; registered rule U1 when it never becomes complete (counted as cap + tolerance); rule U2: usage above the
submitted cap + tolerance stops the attempt (after A: B is not submitted).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.realpath(__file__)), "verified_run.py"), _os.path.realpath(__file__)] + _sys.argv[1:])
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def export(cfg, campaign, ws, job, rec, res):
    P = H.ws_paths(ws)
    EX = H.load_module(cfg, campaign, "export_shots")
    cpath = H.rp(cfg, cfg["campaign"])
    shots_path = os.path.join(P["handoff"], f"shots_{job}.json")
    if os.path.exists(shots_path):
        raise SystemExit("REFUSED: shot file already exists (exported once; never overwritten)")
    ids_reg, ids_sub = rec["ids_registered_order"], rec["ids_submission_order"]
    try:
        res_reg, returned = res, None
        if job in (campaign["job_b_pub_order"]["job"],):
            OP = H.load_module(cfg, campaign, "operator_v41")
            res_reg, returned = OP.reorder_to_registered(list(res), ids_sub, ids_reg)
        ex = EX.export_shots(res_reg, ids_reg, shots_path, job, campaign_path=cpath, require_metadata_id=True)
        rec["shots_file_sha256"] = ex["file_sha256"]
        rec["shots_match_registration"] = [p["n"] for p in ex["pubs"]] == \
            [s for _c, s, _r in EX.registered_pubs(campaign, job)]
        with open(os.path.join(P["publish"], f"shots_{job}.sha256"), "w") as fh:
            fh.write(f"{ex['file_sha256']}  shots_{job}.json\n")
        if returned is not None:
            OP = H.load_module(cfg, campaign, "operator_v41")
            sr = OP.submission_record(job, cfg["campaign_sha256"], ids_reg, ids_sub, returned, rec.get("job_id"))
            H.dump_json(sr, os.path.join(P["publish"], f"submission_{job}.json"))
            rec["submission_record_sha256"] = sr["record_sha256"]
        return "EXPORTED"
    except Exception as exc:
        rec["export_error"] = f"{type(exc).__name__}: {exc}"[:500]
        return "EXPORT_REFUSED"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["fetch", "usage"])
    ap.add_argument("--job", required=True, choices=["A", "B"])
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    rp_ = H.record_path(ws, a.job)
    if not os.path.exists(rp_):
        raise SystemExit(f"REFUSED: no job record for {a.job}")
    rec = H.load_json(rp_)
    job = None
    if rec.get("offline"):
        if a.cmd == "fetch":
            with open(rec["result_pickle"], "rb") as fh:
                res = pickle.load(fh)
            rec["fetch_state"] = "DONE"
            rec["fetch_outcome"] = export(cfg, campaign, ws, a.job, rec, res)
            rec["results_time_utc"] = H.now_utc()
        rec.update(usage_s=None, usage_status="offline", usage_reads=10 ** 6)
        H.dump_json(rec, rp_)
        H.say(f"OFFLINE job {a.job}: {rec.get('fetch_outcome')}")
        return 0 if rec.get("fetch_outcome") == "EXPORTED" else 1
    H.runtime_check(cfg, campaign, submitting=False)
    svc = H.runtime_service(cfg)
    job = svc.job(rec["job_id"])
    if a.cmd == "fetch":
        if rec.get("fetch_state") in ("DONE", "CUT_BY_CAP", "FAILED", "CANCELLED"):
            raise SystemExit(f"REFUSED: already fetched ({rec['fetch_state']}); use `usage`")
        fs = H.fetch_status(job)
        if fs["state"] == "PENDING":
            H.say(f"job {a.job}: {fs['status']} -> PENDING: wait and run fetch again (this is not a result)")
            return 3
        rec["fetch_state"], rec["error_message"] = fs["state"], fs.get("error_message")
        rec["results_time_utc"] = H.now_utc()
        if fs["state"] == "DONE":
            res = fs["result"]
            rec["spans"] = H.execution_spans(res)
            with open(os.path.join(H.ws_paths(ws)["operator"], f"result_{a.job}.pkl"), "wb") as fh:
                pickle.dump(res, fh)
            rec["fetch_outcome"] = export(cfg, campaign, ws, a.job, rec, res)
        else:
            rec["fetch_outcome"] = f"NO_DATA_{fs['state']}"
        if rec["fetch_outcome"] != "EXPORTED":
            H.event(ws, "attempt_stop", job=a.job, reason=f"job {a.job}: {rec['fetch_outcome']} -> no conclusion")
    m = H.runtime_metrics(job)
    rec["usage_s"], rec["usage_status"] = m["usage"]["usage_s"], m["usage"].get("status")
    rec["usage_keys"] = m["usage"].get("raw_keys")
    rec["usage_reads"] = int(rec.get("usage_reads", 0)) + 1
    H.ledger_set_usage(ws, a.job, rec["usage_s"], rec["usage_status"])
    us = H.settings(campaign)["usage"]
    rec["usage_final"] = rec["usage_s"] is not None or str(rec["usage_status"]).lower() == "complete" or \
        rec["usage_reads"] >= int(us["max_reads"])
    if rec["usage_final"]:
        aft = BV.after(R, a.job, rec["cap_s"], rec["usage_s"])
        rec["budget_after"] = aft
        rec["usage_counted_s"] = BV.counted_usage(R["jobs"][a.job], rec["cap_s"], rec["usage_s"])[0]
        if aft != "continue":
            H.event(ws, "attempt_stop", job=a.job, reason=f"rule U2 after {a.job}: {aft} (usage {rec['usage_s']} s, "
                                                          f"cap {rec['cap_s']} s)")
    H.dump_json(rec, rp_)
    H.say(f"job {a.job}: {rec.get('fetch_state')} {rec.get('fetch_outcome')}; usage {rec['usage_s']} s "
          f"({rec['usage_status']}, read {rec['usage_reads']}/{us['max_reads']}; final {rec['usage_final']}); "
          f"budget after: {rec.get('budget_after')}")
    if rec.get("shots_file_sha256"):
        H.say(f"shots_{a.job}.json sha256 {rec['shots_file_sha256']} (publish; hand the file to the analyst)")
    if not rec["usage_final"]:
        H.say(f"re-read the usage with `usage --job {a.job}` in {us['read_interval_s']} s (the gate needs it)")
    return 0 if rec.get("fetch_outcome") == "EXPORTED" else 1


if __name__ == "__main__":
    sys.exit(main())
