"""make_rehearsal_registration.py -- REHEARSAL stand-in of the v4.2 registration (NOT a registration, NOT frozen).

Assembles, in an output directory OUTSIDE every git work tree:
  campaign_v4_2_REHEARSAL.json  = frozen v4.1 (ef50bd3b...) + PART caps budget fragment + PART rule fragment + this
                                  part's chain fragment, with a FRESH Job B order seed and its commitment
  referee_sealed/pub_order_seed_REHEARSAL.json   (mode 0600, directory 0700; the seed never enters the repository)
so that the chain can be rehearsed end to end on the v4.2 rules before the real freeze.  The real v4.2 registration is
written by the freeze step; chain R reads every number from whichever registration it is given.

Usage: $PY -I make_rehearsal_registration.py --out <dir outside any git work tree>
"""
import argparse
import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
import hwlib as H  # noqa: E402

R6 = H.R6_DEFAULT
BASE = "w13_campaign_v4_1/campaign_v4_1.json"
BASE_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
CAPS = "w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json"
RULE = "w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json"
CHAIN = os.path.join(HERE, "campaign_v4_2_chain_fragment.json")
META = {"format", "status", "created", "decision", "base_registration", "replaces", "verification", "v41_comparison",
        "sensitivities", "open_items", "variant"}


def load(rel):
    p = rel if os.path.isabs(rel) else os.path.join(R6, rel)
    with open(p, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def build(seed_hex):
    base, bsha = load(BASE)
    if bsha != BASE_SHA:
        raise SystemExit("base registration differs from ef50bd3b")
    caps, caps_sha = load(CAPS)
    rule, rule_sha = load(RULE)
    chain, chain_sha = load(CHAIN)
    for rel, s in chain["pins_add"].items():
        if H.sha256_file(os.path.join(R6, rel)) != s:
            raise SystemExit(f"chain fragment is stale for {rel}: re-run c8_chain_fragment.py")
    c = copy.deepcopy(base)
    c["format"] = "r6-campaign-v4.2-REHEARSAL/1"
    c["revision"] = "v4.2-REHEARSAL"
    c["status"] = ("REHEARSAL STAND-IN, NOT A REGISTRATION: v4.1 + PART caps + PART rule + PART chain fragments with a "
                   "fresh rehearsal Job B seed; for chain R rehearsals only (submits only to the stub runtime)")
    c["revision_note"] = "rehearsal assembly by w14 PART chain draft/make_rehearsal_registration.py"
    c["base_registration"] = {"file": BASE, "revision": "v4.1", "sha256": BASE_SHA}
    c["fragments"] = {"caps": {"file": CAPS, "sha256": caps_sha}, "rule": {"file": RULE, "sha256": rule_sha},
                      "chain": {"file": os.path.relpath(CHAIN, R6), "sha256": chain_sha}}
    # caps: the budget block and the caps of A / B / PRE
    c["budget"] = {k: v for k, v in caps.items() if k not in META}
    for j in c["jobs"]:
        j["max_execution_time_s"] = int(caps["caps"][j["name"]])
    pre = c["calibration_prejob"]
    pre["outside_campaign"] = False
    pre["budget"]["cap_s"] = int(caps["caps"]["PRE"])
    pre["budget"]["counted"] = "inside the 480 s hard budget (H-D7 item 2)"
    jb = caps["jobs"]
    pre["budget"]["remaining_needed_after_prejob_s"] = float(jb["A"]["reserve_s"] + jb["B"]["reserve_s"]
                                                             + 2 * caps["tolerance_s"])
    pre["budget"]["remaining_needed_before_prejob_s"] = None
    c["constants"]["v4_1"]["prejob_cap_s"] = int(caps["caps"]["PRE"])
    c["probes"] = {"registered": True, "note": "v4.2 variant S: P1 mandatory, P1b / P2 optional, inside the 480 s "
                                               "(budget.jobs); circuits pinned (operator_chain.settings.probe_circuits)"}
    # rule fragment
    for k, v in rule["new_blocks"].items():
        c[k] = v
    for k, v in rule["replace_blocks"].items():
        c[k] = v
    # chain fragment
    for k, v in chain["new_blocks"].items():
        c[k] = v
    c["operator_chain"]["settings"]["usage"] = {"read_interval_s": 1, "max_reads": 3,
                                                "note": "REHEARSAL value (the registered value is in the chain fragment)"}
    c["hardware_package"]["operator_chain"] = chain["replace_fields"]["hardware_package.operator_chain"]
    c["hardware_package"]["alignment_required"] = []
    pins = dict(c["pins"])
    pins.update(rule["pins_add"])
    pins.update(chain["pins_add"])
    c["pins"] = pins
    # rehearsal Job B order seed
    PO = H._exec_verified(os.path.join(R6, base["job_b_pub_order"]["module_file"]),
                          base["job_b_pub_order"]["module_sha256"], "mk_pub_order")
    ids = [p["id"] for p in H.job_by_name(c, "B")["pubs"]]
    c["job_b_pub_order"]["commitment_sha256"] = PO.commitment(seed_hex, ids)
    c["job_b_pub_order"]["commitment_status"] = "REHEARSAL seed drawn by make_rehearsal_registration.py"
    c["job_b_pub_order"]["seed_location"] = "rehearsal output referee_sealed/pub_order_seed_REHEARSAL.json"
    return c, PO.commitment(seed_hex, ids)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = os.path.abspath(os.path.expanduser(a.out))
    probs = H.outside_repo_problems(out, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: " + "; ".join(probs))
    import secrets
    seed = secrets.token_hex(32)
    c, com = build(seed)
    sd = os.path.join(out, "referee_sealed")
    os.makedirs(sd, exist_ok=True)
    os.chmod(out, 0o700)
    os.chmod(sd, 0o700)
    sp = os.path.join(sd, "pub_order_seed_REHEARSAL.json")
    if os.path.exists(sp):
        raise SystemExit("REFUSED: a rehearsal seed already exists there")
    H.dump_json({"side": "REFEREE (sealed; rehearsal)", "pub_order": {"seed": seed, "commitment_sha256": com}}, sp,
                mode=0o600)
    rp_ = os.path.join(out, "campaign_v4_2_REHEARSAL.json")
    with open(rp_, "w") as fh:
        json.dump(c, fh, indent=1)
    print(json.dumps(dict(registration=rp_, sha256=H.sha256_file(rp_), seed_file=sp,
                          caps={j["name"]: j["max_execution_time_s"] for j in c["jobs"]},
                          prejob_cap=c["calibration_prejob"]["budget"]["cap_s"]), indent=1))


if __name__ == "__main__":
    main()
