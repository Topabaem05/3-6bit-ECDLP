"""s4e_fetch.py -- guide steps 4.5 / 4.8: wait for one job, record usage, save the raw result, export the shots.

Usage:
  $PY -I s4e_fetch.py --ws $WS --job A [--timeout-s 86400]
  $PY -I s4e_fetch.py --ws $WS --job A            # offline rehearsal records are recognised automatically

Steps: result (or the job's final status), job.metrics() usage (quantum_seconds), usage_estimation, execution spans,
raw result JSON (qiskit-ibm-runtime RuntimeEncoder; operator side), then the PINNED exporter
export_shots(result, ids, shots_<job>.json, job, campaign_path=..., require_metadata_id=True).
A refused export or a job that did not finish (cancelled, cut by max_execution_time, error) ends the campaign with
"no conclusion"; nothing is re-run.  Writes $WS/handoff/shots_<job>.json (analyst input) and
$WS/publish/shots_<job>.sha256 (publish this hash).
w13 (v4.1 PUB-order randomisation): if the job was submitted in the sealed random order, the PUB results are put
back into the REGISTERED order by the submission order recorded in job_<job>.json before the pinned export, which
then checks every PUB's circuit metadata id (a wrong re-ordering is refused, never silently exported).
"""
import argparse
import json
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--timeout-s", type=float, default=None)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    EX = H.load_pinned(cfg, campaign, "export_shots")
    rec_path = os.path.join(P["operator"], f"job_{a.job}.json")
    rec = H.load_json(rec_path)
    res = None
    if rec.get("offline"):
        with open(rec["result_pickle"], "rb") as fh:
            res = pickle.load(fh)
        rec["metrics"] = dict(quantum_seconds=None, note="offline rehearsal: no usage")
        rec["status_final"] = "DONE(offline)"
    else:
        svc = H.runtime_service(cfg)
        job = svc.job(rec["job_id"])
        try:
            res = job.result(timeout=a.timeout_s) if a.timeout_s else job.result()
        except Exception as exc:
            rec["result_error"] = f"{type(exc).__name__}: {exc}"[:500]
        rec["metrics"] = H.runtime_metrics(job)
        rec["status_final"] = rec["metrics"].get("status")
        if res is not None:
            rec["spans"] = H.execution_spans(res)
            try:
                from qiskit_ibm_runtime import RuntimeEncoder
                raw_path = os.path.join(P["operator"], f"raw_{a.job}.json")
                with open(raw_path, "w") as fh:
                    json.dump(res, fh, cls=RuntimeEncoder)
                rec["raw_result_sha256"] = H.sha256_file(raw_path)
            except Exception as exc:
                rec["raw_save_error"] = f"{type(exc).__name__}: {exc}"[:300]
    rec["fetch_time_utc"] = H.now_utc()
    U = rec["metrics"].get("quantum_seconds")
    cap = rec["cap_s"]
    rec["usage_s"] = U
    rec["usage_within_cap_plus_margin"] = None if U is None else \
        U <= cap + float(campaign["budget"].get("rolling_cap", {}).get("margin_s", 5.0))
    outcome = None
    if res is None:
        outcome = "NO_RESULT (job not finished, cancelled or cut) -> campaign: no conclusion"
    else:
        shots_path = os.path.join(P["handoff"], f"shots_{a.job}.json")
        if os.path.exists(shots_path):
            raise SystemExit("REFUSED: shot file already exists (never overwrite exported data)")
        try:
            ids_reg = rec["ids_registered_order"]
            ids_sub = rec.get("ids_submission_order") or ids_reg
            ret = []
            for pr_ in list(res):
                md_ = getattr(pr_, "metadata", None) or {}
                cm_ = md_.get("circuit_metadata") if isinstance(md_, dict) else None
                ret.append(cm_.get("id") if isinstance(cm_, dict) else None)
            rec["returned_metadata_order"] = ret
            res_reg = res
            if ids_sub != ids_reg:
                if sorted(ids_sub) != sorted(ids_reg):
                    raise ValueError("submission order is not a permutation of the registered PUBs")
                lst = list(res)
                if len(lst) != len(ids_sub):
                    raise ValueError(f"{len(lst)} PUB results but {len(ids_sub)} submitted PUBs")
                pos = {c: i for i, c in enumerate(ids_sub)}
                res_reg = [lst[pos[c]] for c in ids_reg]
                rec["reordered_to_registered_order"] = True
            ex = EX.export_shots(res_reg, ids_reg, shots_path, a.job, campaign_path=cpath,
                                 require_metadata_id=True)
            rec["shots_file"] = shots_path
            rec["shots_file_sha256"] = ex["file_sha256"]
            n_reg = [s for _c, s, _r in EX.registered_pubs(campaign, a.job)]
            rec["shots_match_registration"] = [p["n"] for p in ex["pubs"]] == n_reg
            with open(os.path.join(P["publish"], f"shots_{a.job}.sha256"), "w") as fh:
                fh.write(f"{ex['file_sha256']}  shots_{a.job}.json\n")
            if ids_sub != ids_reg:            # v4.1 submission record (published with the shot file; no key)
                H.dump_json(dict(job=a.job, submitted_order=ids_sub, returned_metadata_order=ret,
                                 job_id=rec.get("job_id"), shots_file_sha256=ex["file_sha256"]),
                            os.path.join(P["publish"], f"submission_{a.job}.json"))
            outcome = "EXPORTED"
        except Exception as exc:
            rec["export_error"] = f"{type(exc).__name__}: {exc}"[:500]
            outcome = "EXPORT_REFUSED -> campaign: no conclusion"
    rec["fetch_outcome"] = outcome
    H.dump_json(rec, rec_path)
    H.say(f"job {a.job}: {outcome}; usage {U} s (cap {cap} s); status {rec.get('status_final')}")
    if rec.get("shots_file_sha256"):
        H.say(f"shots_{a.job}.json sha256 {rec['shots_file_sha256']}  (publish it; hand the file to the analyst)")
        H.say(f"shot counts equal the registration: {rec['shots_match_registration']}")
    return 0 if outcome == "EXPORTED" else 1


if __name__ == "__main__":
    sys.exit(main())
