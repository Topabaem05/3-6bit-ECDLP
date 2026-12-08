"""s4p_order.py -- REFEREE custody of the registered Job B PUB-order seed (block job_b_pub_order; pinned pub_order_v41).

The seed was drawn at the freeze (or by reblind_v4x.py for a re-blinded instance) into a sealed file OUTSIDE the
repository; its commitment is in the registration.  Nothing is drawn here.

Usage (referee):
  r6py $G/s4p_order.py --ws $WS check                                              # before Job A: seed opens commit
  r6py $G/s4p_order.py --ws $WS release                                            # only after next_cap_B says SUBMIT
  r6py $G/s4p_order.py --ws $WS verify --public-file $RB/submission_B.json         # after Job B export + readback
  r6py $G/s4p_order.py --ws $WS open   --public-file $RB/submission_B.json         # after the final verdict

check   pub_order_v41.commitment(seed, registered Job B IDs) == job_b_pub_order.commitment_sha256; file mode 0600 in a
        0700 directory; prints the backup instruction (if the seed is lost, Job B cannot be validated: INVALID).
release writes operator/pub_order_B.json = derive_order(seed, registered IDs) and the registered commitment (no seed).
verify  v4.3.1/v4.3.2 (L2-M2, V7-L2-M1, V7-L2-N1): requires the downloaded PUBLIC submission_B.json (--public-file /
        --public-submission, outside $WS and $INST, never hardlinked to local publish/), verifies its SHA-256 equals
        local publish/submission_B.json (else PUBLIC_SUBMISSION_B_MISMATCH) and its ibm_job_id equals operator/job_B.json
        job_id when present (else PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH), and runs pub_order_v41.verify strictly on that
        downloaded public copy.
open    v4.3.1/v4.3.2 (L2-M2, V7-L2-M1, V7-L2-N1): verifies the downloaded PUBLIC submission_B.json as above (including
        ibm_job_id vs operator/job_B.json), then writes publish/PUB_ORDER_B.opening.json = seed + commitment, so anyone
        can re-derive the order after the verdict.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import json
import os
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def load_public_submission(ws, cfg, job, pub_arg):
    """v4.3.1/v4.3.2 (L2-M2, V7-L2-N1): require downloaded public submission_<job>.json (outside $WS and $INST,
    never hardlinked to local publish/), verify its SHA-256 matches local publish/submission_<job>.json, and return
    (record, sha256) parsed strictly from the PUBLIC copy."""
    if not pub_arg:
        raise SystemExit(
            f"REFUSED (nothing written): verify / open requires the downloaded PUBLIC submission record "
            f"(--public-file $RB/submission_{job}.json, outside $WS and $INST)"
        )
    fp = os.path.abspath(os.path.expanduser(pub_arg))
    if H.inside(fp, ws):
        raise SystemExit(f"REFUSED (nothing written): public submission_{job}.json must lie outside $WS "
                         f"(download to $RB/submission_{job}.json, never use local publish/)")
    if cfg.get("instance") and H.inside(fp, cfg["instance"]):
        raise SystemExit(f"REFUSED (nothing written): public submission_{job}.json must lie outside $INST")
    want_name = f"submission_{job}.json"
    if os.path.basename(fp) != want_name:
        raise SystemExit(f"REFUSED (nothing written): expected {want_name}, got {os.path.basename(fp)}")
    if not os.path.isfile(fp):
        raise SystemExit(f"REFUSED (nothing written): public {want_name} not found at {fp}")
    local = os.path.join(H.ws_paths(ws)["publish"], want_name)
    if os.path.exists(local) and os.path.samefile(fp, local):
        raise SystemExit(f"REFUSED (nothing written): public {want_name} is the same file (hardlink) "
                         f"as local publish/{want_name}")
    try:
        with open(fp, "rb") as fh:
            raw = fh.read()
        rec = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"REFUSED (nothing written): public {want_name} is not valid JSON ({type(exc).__name__})")
    if not isinstance(rec, dict):
        raise SystemExit(f"REFUSED (nothing written): public {want_name} must be a JSON object")
    pub_sha = H.sha256_bytes(raw)
    if not os.path.isfile(local):
        raise SystemExit(f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_MISMATCH "
                         f"(local publish/{want_name} is missing)")
    local_sha = H.sha256_file(local)
    if pub_sha != local_sha:
        raise SystemExit(
            f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_MISMATCH: downloaded public {want_name} "
            f"sha256 {pub_sha} != local publish/{want_name} sha256 {local_sha}"
        )
    return rec, pub_sha


def bind_public_to_record(ws, job, rec):
    """v4.4 (defect A1, fail closed): the local operator record operator/job_<job>.json MUST exist and its job_id must equal
    the ibm_job_id of the downloaded PUBLIC submission record.  v4.3.2 skipped this check when the record was absent."""
    rec_path = H.record_path(ws, job)
    if not os.path.isfile(rec_path):
        raise SystemExit(
            f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_RECORD_MISSING: the operator record "
            f"operator/job_{job}.json is missing, so the public submission_{job}.json ibm_job_id cannot be bound to it"
        )
    jrec = H.load_json(rec_path)
    if not rec.get("ibm_job_id") or rec.get("ibm_job_id") != jrec.get("job_id"):
        raise SystemExit(
            f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_JOB_ID_MISMATCH: public submission_{job}.json "
            f"ibm_job_id {rec.get('ibm_job_id')!r} != operator/job_{job}.json (job_id) {jrec.get('job_id')!r}"
        )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["check", "release", "verify", "open"])
    ap.add_argument("--public-file", default=None,
                    help="downloaded PUBLIC submission_B.json (outside $WS and $INST; required for verify / open)")
    ap.add_argument("--public-submission", default=None, help="alias for --public-file")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    PO = H.load_module(cfg, campaign, "pub_order")
    po = campaign["job_b_pub_order"]
    job = po["job"]
    ids = [p["id"] for p in H.job_by_name(campaign, job)["pubs"]]
    blk = H.load_seed_block(cfg, campaign, PO)                     # refuses unless the seed opens the commitment
    seed_path = H.rp(cfg, cfg["pub_order_seed"])
    if a.cmd == "check":
        m = os.stat(seed_path).st_mode
        dm = os.stat(os.path.dirname(seed_path)).st_mode
        modes_ok = not (m & 0o077) and not (dm & 0o077)
        rec = dict(step="pub_order_check", time_utc=H.now_utc(), job=job, commitment_sha256=po["commitment_sha256"],
                   seed_opens_commitment=True, file_modes_ok=modes_ok, ids_digest=PO.ids_digest(ids))
        H.dump_json(rec, os.path.join(P["operator"], "pub_order_check.json"))
        H.event(ws, "pub_order_check", ok=True, modes_ok=modes_ok)
        H.say(f"SEED OK: the sealed seed opens the registered commitment {po['commitment_sha256'][:16]}...; file modes "
              f"{'ok' if modes_ok else 'TOO OPEN (chmod 600 file, 700 directory)'}")
        H.say("BACKUP (referee): copy the sealed seed file to a second offline place you control (not the repository, "
              "not a synced folder); if it is lost before the final verdict, Job B is INVALID")
        return 0 if modes_ok else 1
    if a.cmd == "release":
        gp = os.path.join(P["operator"], f"next_cap_{job}.json")
        if not os.path.exists(gp) or H.load_json(gp).get("action") != "SUBMIT":
            raise SystemExit(f"REFUSED: release the order of job {job} only after the gate says SUBMIT")
        op_ = os.path.join(P["operator"], f"pub_order_{job}.json")
        if os.path.exists(op_):
            raise SystemExit("REFUSED: the order was already released")
        order = PO.derive_order(blk["seed"], ids)
        H.dump_json(dict(side="OPERATOR (submission order; no key, no seed)", job=job, campaign_sha256=csha,
                         order=order, commitment_sha256=po["commitment_sha256"], time_utc=H.now_utc()), op_)
        H.event(ws, "pub_order_release", job=job)
        H.say(f"PUB ORDER of job {job} released to the operator ({len(order)} PUBs; identity {order == ids})")
        return 0
    if a.public_file and a.public_submission and os.path.abspath(os.path.expanduser(a.public_file)) != \
            os.path.abspath(os.path.expanduser(a.public_submission)):
        raise SystemExit("REFUSED: --public-file and --public-submission point to different files")
    rec, pub_sub_sha = load_public_submission(ws, cfg, job, a.public_file or a.public_submission)
    bind_public_to_record(ws, job, rec)
    v = PO.verify(blk["seed"], po["commitment_sha256"], ids, rec.get("submitted_ids"), rec.get("returned_metadata_ids"))
    if a.cmd == "verify":
        H.say(f"PUB ORDER verify (public submission_{job}.json sha256 {pub_sub_sha[:16]}...): {v}")
        return 0 if v["ok"] else 1
    if not os.path.exists(os.path.join(P["publish"], "outcome.json")):
        raise SystemExit("REFUSED: open the seed only after the final verdict (s4g_referee.py final)")
    H.dump_json(dict(job=job, seed=blk["seed"], commitment_sha256=po["commitment_sha256"],
                     ids_digest=PO.ids_digest(ids), public_submission_sha256=pub_sub_sha, verify=v,
                     time_utc=H.now_utc(),
                     how_to_check="pub_order_v41.commitment(seed, registered Job B IDs) == commitment; "
                                  "derive_order(seed, IDs) == submission_B.json submitted_ids"),
                os.path.join(P["publish"], f"PUB_ORDER_{job}.opening.json"))
    H.say(f"PUB ORDER of job {job} opened (publish publish/PUB_ORDER_{job}.opening.json): {v}")
    _ = stat
    return 0


if __name__ == "__main__":
    sys.exit(main())
