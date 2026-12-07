"""s4p_order.py -- v4.1 (decision H-D6 item 2): REFEREE draws, seals and commits the random PUB order of Job B.

Usage:
  $PY -I s4p_order.py --ws $WS draw    --job B   # referee, once, BEFORE Job A is submitted; publish the commitment
  $PY -I s4p_order.py --ws $WS release --job B   # referee, only after the gate says RUN_B (next_cap_B.json SUBMIT)
  $PY -I s4p_order.py --ws $WS verify  --job B   # order / submission record / returned metadata vs commitment
  $PY -I s4p_order.py --ws $WS open    --job B   # after the final verdict: publish the opening (order + salt)
(Under the frozen v4.1 registration the seed and its commitment are registered (protocol part, block job_b_pub_order:
HMAC Fisher-Yates from a sealed seed, commitment in the registration) and the order is derived with the registered
module; this script is the rehearsal implementation of the same operator-visible steps: commitment public before
data, order released to the operator only after RUN_B, submission in that order, export in registered order,
verification by the referee, Job B INVALID on any mismatch.)

draw: a uniformly random permutation of the registered PUB list of the job (targets, replica KATs, KF replica, CAL
mixed) from the OS CSPRNG (secrets.SystemRandom), and a 32-byte salt.  Commitment
  C = sha256(b"r6-hw-pub-order-commit/1\n" || salt || canonical_json({"job": J, "order": [IDs]})).
draw writes $WS/referee_sealed/pub_order_<J>.json (order, salt, C) and $WS/publish/PUB_ORDER_<J>.commitment (C).
PUBLISH C before any data; s4d_submit.py needs it back from the public record (--public-order-commitment).
release (after RUN_B) writes $WS/operator/pub_order_<J>.json (order, C; no key) for the submission.
A second draw is refused (no re-drawing until an order looks convenient).  The shot file stays in REGISTERED order,
so analyst, referee and every pinned tool are unchanged.  Only the order on the device is randomised.
"""
import argparse
import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["draw", "release", "verify", "open"])
    ap.add_argument("--job", required=True)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    if a.job not in H.pub_order_jobs(cfg):
        raise SystemExit(f"REFUSED: job {a.job} has no PUB-order randomisation in this run configuration")
    ids = [str(p["id"]) for p in H.job_by_name(campaign, a.job)["pubs"]]
    sp = os.path.join(P["sealed"], f"pub_order_{a.job}.json")
    opp = os.path.join(P["operator"], f"pub_order_{a.job}.json")
    cp = os.path.join(P["publish"], f"PUB_ORDER_{a.job}.commitment")
    if a.cmd == "draw":
        if os.path.exists(sp) or os.path.exists(cp):
            raise SystemExit("REFUSED: the PUB order of this job was already drawn (one draw per run)")
        if os.path.exists(os.path.join(P["operator"], f"job_{a.job}.json")):
            raise SystemExit("REFUSED: the job was already submitted")
        order = list(ids)
        secrets.SystemRandom().shuffle(order)
        salt = secrets.token_hex(32)
        com = H.order_commitment(a.job, order, salt)
        H.dump_json(dict(side="REFEREE (sealed until the final verdict)", job=a.job, campaign_sha256=csha, order=order,
                         salt_hex=salt, commitment_sha256=com, time_utc=H.now_utc(),
                         scheme="sha256(TAG || salt || canonical_json({job, order}))", tag=H.ORDER_TAG.decode()),
                    sp)
        with open(cp, "w") as fh:
            fh.write(f"{com}  PUB order commitment of job {a.job} (v4.1; opened after the final verdict)\n")
        H.say(f"PUB ORDER job {a.job}: {len(order)} PUBs drawn; identity order: {order == ids}")
        H.say(f"PUBLISH NOW: publish/PUB_ORDER_{a.job}.commitment = {com}  (before any data)")
        return 0
    rec = H.load_json(sp)
    if a.cmd == "release":
        gp = os.path.join(P["operator"], f"next_cap_{a.job}.json")
        if not os.path.exists(gp) or H.load_json(gp).get("action") != "SUBMIT":
            raise SystemExit(f"REFUSED: release the order of job {a.job} only after the gate says RUN_B / SUBMIT")
        if os.path.exists(opp):
            raise SystemExit("REFUSED: the order was already released")
        H.dump_json(dict(side="OPERATOR (submission order; no key)", job=a.job, campaign_sha256=csha, order=rec["order"],
                         commitment_sha256=rec["commitment_sha256"], time_utc=H.now_utc()), opp)
        H.say(f"PUB ORDER job {a.job} released to the operator ({len(rec['order'])} PUBs)")
        return 0
    ok_com = H.order_commitment(a.job, rec["order"], rec["salt_hex"]) == rec["commitment_sha256"] == \
        open(cp).read().split()[0]
    ok_perm = sorted(rec["order"]) == sorted(ids) and len(set(rec["order"])) == len(ids)
    jr = os.path.join(P["operator"], f"job_{a.job}.json")
    jrec = H.load_json(jr) if os.path.exists(jr) else {}
    sub = jrec.get("ids_submission_order")
    ret = jrec.get("returned_metadata_order")
    ok_sub = sub is None or (sub == rec["order"] and (ret is None or ret == rec["order"]))
    res = dict(job=a.job, commitment_ok=ok_com, permutation_of_registered_pubs=ok_perm,
               submitted_in_committed_order=(None if sub is None else sub == rec["order"]),
               returned_in_submitted_order=(None if ret is None else ret == rec["order"]))
    if a.cmd == "verify":
        H.say(str(res))
        return 0 if (ok_com and ok_perm and ok_sub) else 1
    if not os.path.exists(os.path.join(P["publish"], "outcome.json")):
        raise SystemExit("REFUSED: open the PUB order only after the final verdict (s4g_referee.py final)")
    # the opening is published whatever the verification says (a mismatch already made the job INVALID in `final`)
    H.dump_json(dict(res, order=rec["order"], salt_hex=rec["salt_hex"], commitment_sha256=rec["commitment_sha256"],
                     scheme=rec["scheme"], tag=rec["tag"], verified=bool(ok_com and ok_perm and ok_sub)),
                os.path.join(P["publish"], f"PUB_ORDER_{a.job}.opening.json"))
    H.say(f"PUB ORDER job {a.job} opened: {res}")
    return 0 if (ok_com and ok_perm and ok_sub) else 1


if __name__ == "__main__":
    sys.exit(main())
