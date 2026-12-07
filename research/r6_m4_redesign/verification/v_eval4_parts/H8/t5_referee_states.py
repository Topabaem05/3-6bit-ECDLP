"""t5_referee_states.py -- referee_v41.campaign_referee_v41 (pinned) vs an own decision function written from the
registration text (gate.rules [0]-[6], job_b_validity.rules [0]-[7], outcome_table) on many random but consistent
referee input states.  Base material: two campaigns through the pinned chain (honest K-median; KF-dependent: KF-G alarms
in A and B), then random perturbations of the analyst decode fields (flags, KAT / target certified keys, statuses), of
the KF-G source per job and of the PUB-order record.  The referee does not re-derive decode tables from the commitment,
so perturbed decodes are accepted as inputs (this tests the rule logic, not the analyst)."""
import copy
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_ARGS = list(sys.argv[1:])
sys.argv = [sys.argv[0], "t5base"]
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402
import h8pipe as H  # noqa: E402
import t8_chain as TC  # noqa: E402

N_STATES = int(_ARGS[0]) if _ARGS else 4000
TC.SCR = os.path.join(L.SCRATCH, "chain_t5")


def own_referee(c, dA, dB, keys, kfg_alarm, order_ok, kfg_ok):
    """Own implementation (registration text).  keys: {id: key} for KATs and targets (synthetic sealed map)."""
    jobs = {j["name"]: j for j in c["jobs"]}

    def kat_v(t, k):
        if t is None or t.get("status") != "ANALYZED":
            return "NOT_ANALYZED"
        return L.own_kat_verdict(int(t.get("cert_key") or 0), k)
    fA = dA["job_flags"]
    vA = [kat_v(dA["tables"].get(p["id"]), keys[p["id"]]) for p in jobs["A"]["pubs"] if p["role"] == "kat"]
    stop = (not fA["complete"]) or (not fA["canary_present"]) or (not fA["canary_ok"]) \
        or any(v in ("SWAP_ALARM", "PIPELINE_ERROR") for v in vA) or (not fA["kf_present"]) or fA["kf_alarm"] \
        or fA["n_order_guard_flags"] > 0 or kfg_alarm["A"] or (not kfg_ok["A"]) or not all(v == "PASS" for v in vA)
    if stop:
        return "no-conclusion", "STOP", 0
    fB = dB["job_flags"]
    vB = [kat_v(dB["tables"].get(p["id"]), keys[p["id"]]) for p in jobs["B"]["pubs"] if p["role"] == "kat"]
    inv = (not fB["complete"]) or (not fB["canary_present"]) or (not fB["canary_ok"]) \
        or any(v in ("SWAP_ALARM", "PIPELINE_ERROR") for v in vB) \
        or any(v in ("NOT_CERTIFIED", "NOT_ANALYZED") for v in vB) \
        or (fB["kf_present"] and fB["kf_alarm"]) or bool(set(fB["order_guard_flagged_roles"]) - {"target"}) \
        or kfg_alarm["B"] or (not kfg_ok["B"]) or (not order_ok)
    n_ok = n_false = 0
    nt = 0
    for p in jobs["B"]["pubs"]:
        if p["role"] != "target":
            continue
        nt += 1
        t = dB["tables"].get(p["id"], {})
        if t.get("status") != "ANALYZED" or not t.get("certified"):
            continue
        if int(t["cert_key"]) == keys[p["id"]]:
            n_ok += 1
        else:
            n_false += 1
    if inv:
        return "no-conclusion", "INVALID", 0
    if n_false:
        return "failure-false-certification", "VALID", n_false
    if n_ok == nt:
        return "success", "VALID", 0
    if n_ok:
        return "partial", "VALID", 0
    return "no-conclusion", "VALID", 0


def perturb(dec, job, rng, keys, c):
    d = copy.deepcopy(dec)
    f = d["job_flags"]
    if rng.random() < 0.08:
        f["complete"] = False
    if rng.random() < 0.08:
        f["canary_ok"] = False
    if rng.random() < 0.04:
        f["canary_present"] = False
    if rng.random() < 0.08:
        f["kf_alarm"] = True
        f["kf_reasons"] = sorted(set(f["kf_reasons"] + [["KF_CERTIFIED", "KF_INDEPENDENCE_REJECT",
                                                          "KF_ORDER_GUARD"][rng.integers(3)]]))
    if rng.random() < 0.1:
        roles = sorted(set(rng.choice(["target", "kat", "kf", "cal"], size=rng.integers(1, 3)).tolist()))
        f["order_guard_flagged_roles"] = roles
        f["n_order_guard_flags"] = len(roles)
    for p in next(j for j in c["jobs"] if j["name"] == job)["pubs"]:
        t = d["tables"].get(p["id"])
        if t is None:
            continue
        if p["role"] == "kat" and rng.random() < 0.15:
            k = keys[p["id"]]
            ck = [k, L.inverse_mod(k), int(rng.choice([x for x in L.KEYS if x not in (k, L.inverse_mod(k))])), 0][
                rng.integers(4)]
            t["cert_key"], t["certified"] = ck, bool(ck)
        if p["role"] == "kat" and rng.random() < 0.03:
            t["status"] = "INCOMPLETE"
        if p["role"] == "target" and rng.random() < 0.08:
            k = keys[p["id"]]
            ck = [k, int(rng.choice([x for x in L.KEYS if x != k])), 0][rng.integers(3)]
            t["cert_key"], t["certified"] = ck, bool(ck)
        if p["role"] == "target" and rng.random() < 0.02:
            t["status"] = "MISSING"
    return d


def main():
    t0 = time.time()
    ctx = H.Ctx()
    ch = TC.Chain(ctx.c)
    rng = np.random.default_rng(L.seed_of("t5"))
    tk = rng.permutation(np.arange(1, 11))
    base = {}
    for name, fam, where in (("honest", None, None),
                             ("kfdep", ("map", "copy", 0.30), lambda role, k, job, slot: role == "kf")):
        w = H.World(ctx, "K-median", fam, where)
        cells, _ = H.gen_cells(ctx, w, 1, rng, None, ("A", "B"), "registered", None, ("A", "B"), tk)
        res, info = ch.run(cells, tk, keep=True)
        base[name] = info
    keys = {cid: v["key"] for cid, v in base["honest"]["sealed"]["circuits"].items() if v["key"] is not None}
    RV, ctxR = ch.RV, ch.ctxR
    agree, n = 0, 0
    mism = []
    tally = {}
    for s in range(N_STATES):
        src = {j: ("kfdep" if rng.random() < 0.15 else "honest") for j in ("A", "B")}
        decodes = {j: perturb(base[src[j]]["decodes"][j], j, rng, keys, ctx.c) for j in ("A", "B")}
        kfgs = {j: base[src[j]]["kfgs"][j] for j in ("A", "B")}
        paths = {j: base[src[j]]["paths"][j] for j in ("A", "B")}
        published = {j: base[src[j]]["published"][j] for j in ("A", "B")}
        kfg_ok = {"A": True, "B": True}
        if rng.random() < 0.05:                                   # wrong KF-G file for B (other campaign)
            other = "kfdep" if src["B"] == "honest" else "honest"
            kfgs["B"] = base[other]["kfgs"]["B"]
            kfg_ok["B"] = False
        u = rng.random()
        rec = base["honest"]["rec"]
        order_ok = True
        if u < 0.05:
            rec = None
            order_ok = False
        elif u < 0.10:
            rec = dict(rec, submitted_ids=list(reversed(rec["submitted_ids"])),
                       returned_metadata_ids=list(reversed(rec["submitted_ids"])))
            order_ok = False
        kfg_alarm = {j: src[j] == "kfdep" for j in ("A", "B")}
        res = RV.campaign_referee_v41(ctxR, decodes, kfgs, base["honest"]["sealed_path"], paths, rec,
                                      base["honest"]["sealed_order"], published)
        tr = res["trail"]
        ref_stage = "STOP" if tr[0]["action"] != "RUN_B" else ("INVALID" if tr[-1].get("validity") == "INVALID"
                                                                else "VALID")
        own = own_referee(ctx.c, decodes["A"], decodes["B"], keys, kfg_alarm, order_ok, kfg_ok)
        ok = (res["outcome"], ref_stage, res.get("n_false_reported", 0)) == own
        n += 1
        agree += ok
        tally[own[0]] = tally.get(own[0], 0) + 1
        if not ok and len(mism) < 10:
            mism.append(dict(ref=[res["outcome"], ref_stage, res.get("n_false_reported", 0)], own=list(own),
                             reasons=tr[-1].get("reasons")))
    for b in base.values():
        shutil.rmtree(b["wd"])
        os.remove(b["sealed_path"])
    shutil.rmtree(TC.SCR)
    out = dict(registration_sha256=ctx.sha, n_states=n, agree=agree, outcomes_own=tally, mismatches=mism,
               scratch_removed=not os.path.exists(TC.SCR), seconds=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, "t5_referee_states.json"))
    print(json.dumps(out, indent=1)[:3000])


if __name__ == "__main__":
    main()
