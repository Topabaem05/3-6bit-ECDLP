"""s4p_order.py -- REFEREE custody of the registered Job B PUB-order seed (block job_b_pub_order; pinned pub_order_v41).

The seed was drawn at the freeze (or by reblind_v4x.py for a re-blinded instance) into a sealed file OUTSIDE the
repository; its commitment is in the registration.  Nothing is drawn here.

Usage (referee):
  $PY -I s4p_order.py --ws $WS check            # before Job A: the sealed seed opens the registered commitment
  $PY -I s4p_order.py --ws $WS release          # only after the gate file next_cap_B.json says SUBMIT
  $PY -I s4p_order.py --ws $WS verify           # after Job B's export: submitted / returned order vs the seed
  $PY -I s4p_order.py --ws $WS open             # after the final verdict: publish the seed (opening)

check   pub_order_v41.commitment(seed, registered Job B IDs) == job_b_pub_order.commitment_sha256; file mode 0600 in a
        0700 directory; prints the backup instruction (if the seed is lost, Job B cannot be validated: INVALID).
release writes operator/pub_order_B.json = derive_order(seed, registered IDs) and the registered commitment (no seed).
verify  pub_order_v41.verify on publish/submission_B.json (the referee's final verdict repeats this through
        referee_v41.order_check; a mismatch makes Job B INVALID).
open    publish/PUB_ORDER_B.opening.json = seed + commitment, so anyone can re-derive the order after the verdict.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.realpath(__file__)), "verified_run.py"), _os.path.realpath(__file__)] + _sys.argv[1:])
import argparse
import os
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["check", "release", "verify", "open"])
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
    sp = os.path.join(P["publish"], f"submission_{job}.json")
    rec = H.load_json(sp) if os.path.exists(sp) else {}
    v = PO.verify(blk["seed"], po["commitment_sha256"], ids, rec.get("submitted_ids"), rec.get("returned_metadata_ids"))
    if a.cmd == "verify":
        H.say(f"PUB ORDER verify: {v}")
        return 0 if v["ok"] else 1
    if not os.path.exists(os.path.join(P["publish"], "outcome.json")):
        raise SystemExit("REFUSED: open the seed only after the final verdict (s4g_referee.py final)")
    H.dump_json(dict(job=job, seed=blk["seed"], commitment_sha256=po["commitment_sha256"],
                     ids_digest=PO.ids_digest(ids), verify=v, time_utc=H.now_utc(),
                     how_to_check="pub_order_v41.commitment(seed, registered Job B IDs) == commitment; "
                                  "derive_order(seed, IDs) == submission_B.json submitted_ids"),
                os.path.join(P["publish"], f"PUB_ORDER_{job}.opening.json"))
    H.say(f"PUB ORDER of job {job} opened (publish publish/PUB_ORDER_{job}.opening.json): {v}")
    _ = stat
    return 0


if __name__ == "__main__":
    sys.exit(main())
