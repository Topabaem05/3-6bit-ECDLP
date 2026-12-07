"""t8_family_chain.py -- fault families THROUGH chain R (stub physics applies the family at Job A / Job B submission),
from the happy run's checkpoint T_pre_done, and the IDENTITY check of the own emulation (mclib) against the chain's
referee on the SAME shot files.

Per campaign: A submit -> fetch -> usage -> analyst A -> refetch A -> gate -> (SUBMIT: release, B submit, fetch, usage,
analyst B, refetch B, final) or close-out with A only.  Then:
  * own truth (physics, in memory): own_truth.check_ws
  * own emulation on the exported shot files: gate action, Job B validity, outcome label, false / correct counts,
    KF-G log E of Job A; compared with publish/gate_A.json and publish/outcome.json.
Output out/t8_family_chain.json (no ID, no key per ID).
"""
import argparse
import base64
import concurrent.futures as cf
import json
import math
import os
import shutil
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import chainlib as C  # noqa: E402
import h8lib as L  # noqa: E402
import own_truth as OT  # noqa: E402
import stubctl as SC  # noqa: E402

BASE = "dbg1"

FAMS = []


def add(name, setting, family, scope="all", reps=1, **kw):
    for r in range(reps):
        FAMS.append(dict(name=name, rep=r, setting=setting, family=family, scope=scope, **kw))


add("honest", "K-median", None, reps=4)
add("honest", "K-layered", None, reps=2)
add("honest", "K-median-x1.5", None, reps=2)
add("honest", "K-good", None, reps=2)
add("common copy_mul10 0.4725", "K-good", dict(kind="mix", name="copy:10", eps=0.4725), reps=3)
add("common map2,8 0.45", "K-median", dict(kind="mix", name="map:2,8", eps=0.45), reps=2)
add("common n3_all 0.5", "K-median", dict(kind="npz", family="n3_all", eps="0.5000"), reps=2)
add("common n2f_all 0.4", "K-median", dict(kind="npz", family="n2f_all", eps="0.4000"), reps=2)
add("record transpose B-only", "K-median", dict(kind="mix", name="transpose", eps=1.0), scope="jobs", jobs=["B"])
add("target-only copy_id 0.2", "K-median", dict(kind="mix", name="copy:1", eps=0.2), scope="targets", reps=4)
add("circuit-dep C2 vneg 0.62", "K-median", dict(kind="mix", name="vneg", eps=0.62), scope="keys_not_kat", reps=3)
add("slots 0-4 copy_id 0.2", "K-median", dict(kind="mix", name="copy:1", eps=0.2), scope="slots",
    slots=list(range(5)), reps=3)
add("kf-only copy_id 0.3", "K-median", dict(kind="mix", name="copy:1", eps=0.3), scope="kf", reps=2)


def cells_of(shot_path):
    s = L.loadj(shot_path)
    return {str(r["id"]): np.frombuffer(base64.b64decode(r["cells_b64"]), np.uint8).astype(np.int64)
            for r in s["pubs"]}


def emulate(ws, rs):
    """own emulation of the gate / validity / outcome on the chain's own exported shot files."""
    import mclib as MC
    roles = {}
    cfg = L.loadj(os.path.join(ws, "run_config.json"))
    camp = L.loadj(cfg["campaign"])
    for j in camp["jobs"]:
        roles[j["name"]] = {str(p["id"]): p["role"] for p in j["pubs"]}
    keyed = sorted({c for j in roles.values() for c, r in j.items() if r in ("target", "kat")})
    tk = OT.true_keys(ws, keyed)                                       # physics, in memory only
    res = {}
    for job, layout in (("A", MC.JOB_A), ("B", MC.JOB_B)):
        sp = os.path.join(ws, "handoff", f"shots_{job}.json")
        if not os.path.exists(sp):
            continue
        cl = cells_of(sp)
        name_of = {}
        for cid, r in roles[job].items():
            if r == "cal":
                name_of[cid] = cid
            elif r == "kf":
                name_of[cid] = "KF"
            elif r == "kat":
                name_of[cid] = f"kat{tk[cid]}"
            else:
                name_of[cid] = f"t{tk[cid]}"
        stats = {name_of[c]: MC.table_stats(x[None, :]) for c, x in cl.items()}
        dec, f = MC.job_decisions(rs, stats, [n for n, _ in layout])
        res[job] = (dec, f)
    out = {}
    if "A" in res:
        runA, runA1 = MC.gate_A(res["A"][1])
        out.update(gate=("RUN_B" if runA[0] else "STOP"), kfgA_logE=float(res["A"][1]["kfg"][0]))
    if "B" in res:
        vB, _ = MC.valid_B(res["B"][1])
        K = MC.targets(res["B"][0])
        o = MC.outcomes(K, runA & vB)
        out.update(validB=bool(vB[0]), label=o["label"][0], false=int(o["false_b"][0]), correct=int(o["correct"][0]),
                   raw_false=int(o["raw_false"][0]), blocked=int(o["blocked"][0]),
                   p=None if o["p"][0] is None else f"{o['p'][0].numerator}/{o['p'][0].denominator}")
    return out


def one(spec, idx):
    import mclib as MC
    src = os.path.join(L.SCR, "ckpt", BASE, "T_pre_done")
    name = f"fam_{idx:02d}"
    d = os.path.join(L.SCR, "runs", "fam", name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    ws, stub = os.path.join(d, "ws"), os.path.join(d, "stub")
    SC.copy_ckpt(os.path.join(src, "ws"), os.path.join(src, "stub"), ws, stub)
    shutil.copyfile(os.path.join(HERE, "faults.py"), os.path.join(stub, "qiskit_ibm_runtime", "_faults.py"))  # current maps
    ctl = dict(setting=spec["setting"], family=spec["family"], scope=spec["scope"], seed=1000 + idx, pending_reads={})
    if "slots" in spec:
        ctl["slots"] = spec["slots"]
    if "jobs" in spec:
        ctl["jobs"] = spec["jobs"]
    SC.set_control(stub, **ctl)
    R = SC.Runner(d, "steps.log")
    rfh = C.rf_hex(ws)
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh,
           tag="A submit")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", tag="A fetch")
    C.analyst(R, stub, ws, "A")
    g, gout = C.gate(R, stub, ws, expect=None)
    gj = L.loadj(os.path.join(ws, "publish", "gate_A.json"))
    if gj.get("next") == "SUBMIT":
        C.job_b(R, stub, ws)
        C.analyst(R, stub, ws, "B")
        C.final(R, stub, ws, expect=None)
    else:
        C.final(R, stub, ws, jobs=("A",), expect=None, refetch=False)
    o = C.outcome(ws) or {}
    tr = OT.check_ws(ws)
    rs = MC.load_rule()
    em = emulate(ws, rs)
    chain_label = o.get("outcome")
    agree = (em.get("gate") == gj.get("gate_action"))
    if "label" in em:
        agree = agree and em["label"] == chain_label and em["false"] == (o.get("n_false_reported") or 0) and \
            (em["correct"] == (o.get("n_certified_correct") or 0) or chain_label == "no-conclusion")
        rnd = o.get("randomisation") or {}
        if rnd.get("p") is not None and em.get("p") is not None and em["validB"]:
            agree = agree and rnd.get("p") == em["p"]
    else:
        agree = agree and chain_label == "no-conclusion"
    kfg_chain = (gj.get("kfg") or {}).get("log_E")
    kfg_diff = abs(kfg_chain[0] - em["kfgA_logE"]) if kfg_chain else None
    res = dict(idx=idx, name=spec["name"], setting=spec["setting"], scope=spec["scope"], gate=gj.get("gate_action"),
               gate_reasons=gj.get("gate_reasons"), outcome=chain_label, n_false_reported=o.get("n_false_reported"),
               n_correct=o.get("n_certified_correct"), duplicate=o.get("duplicate"),
               p=(o.get("randomisation") or {}).get("p"), psi_phase=o.get("psi_phase"),
               own_truth=dict((k, tr.get(k)) for k in ("own_raw_false_v41", "own_blocked", "own_correct",
                                                       "own_false_after_block", "own_p", "outcome_agrees", "p_agrees")),
               emulation=em, emulation_agrees=agree, kfgA_logE_abs_diff=kfg_diff,
               steps_unexpected=sum(not s["ok"] for s in R.steps))
    shutil.rmtree(d, ignore_errors=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    rows = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(one, s, i): (s, i) for i, s in enumerate(FAMS)}
        for f in cf.as_completed(futs):
            s, i = futs[f]
            try:
                r = f.result()
            except Exception as exc:
                r = dict(idx=i, name=s["name"], error=f"{type(exc).__name__}: {exc}"[:300])
            rows.append(r)
            print(f"[{len(rows)}/{len(FAMS)}] {r.get('name')} {r.get('setting', '')} gate={r.get('gate')} "
                  f"outcome={r.get('outcome')} F={r.get('n_false_reported')} agree={r.get('emulation_agrees')} "
                  f"{r.get('error', '')}", flush=True)
    by = {}
    for r in rows:
        b = by.setdefault(r["name"], dict(n=0, agree=0, false_reported_campaigns=0, outcomes={}))
        b["n"] += 1
        b["agree"] += int(bool(r.get("emulation_agrees")))
        b["false_reported_campaigns"] += int((r.get("n_false_reported") or 0) > 0)
        b["outcomes"][str(r.get("outcome"))] = b["outcomes"].get(str(r.get("outcome")), 0) + 1
    out = dict(time=L.now(), base=BASE, n=len(rows), n_agree=sum(int(bool(r.get("emulation_agrees"))) for r in rows),
               max_kfg_logE_diff=max([r["kfgA_logE_abs_diff"] for r in rows if r.get("kfgA_logE_abs_diff") is not None],
                                     default=None),
               own_truth_outcome_agrees=sum(1 for r in rows if (r.get("own_truth") or {}).get("outcome_agrees")),
               own_truth_checked=sum(1 for r in rows if (r.get("own_truth") or {}).get("outcome_agrees") is not None),
               by_family=by, rows=sorted(rows, key=lambda r: r["idx"]), seconds=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "t8_family_chain.json"))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
