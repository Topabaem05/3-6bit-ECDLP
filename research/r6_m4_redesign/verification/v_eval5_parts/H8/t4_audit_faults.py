"""t4_audit_faults.py -- hardened ISA audit through chain R (s4c_audit.py) on faulty ISA sets, KF / CAL / KAT / target /
pre-job circuits and placement faults, each followed by the submission attempt the audit must block.

Each variant starts from a checkpoint of the happy run (base tag), applies ONE own fault operator to ONE circuit and
rewrites the workspace manifest consistently (a faulty prepare), re-runs the referee audit, then tries to submit:
  job A faults  : checkpoint T_pre_done  -> s4c_audit --job A   -> s4d_submit submit --job A
  PRE faults    : checkpoint T_pre_audited -> s4c_audit --job PRE -> s3c_calib submit
  job B faults  : checkpoint T_gated     -> s4c_audit --job B   -> s4p_order release; s4d_submit submit --job B
Harm is judged by the own exact law + own structure rules (isafaults.harm).  Criterion: harmful & audit clean = 0 and
harmful & submission accepted = 0.  Output out/t4_audit_faults.json (role names, operator names, counts; no ID, no key).
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as C  # noqa: E402
import h8lib as L  # noqa: E402
import isafaults as F  # noqa: E402
import stubctl as SC  # noqa: E402


def fresh(base_tag, ck, name):
    src = os.path.join(L.SCR, "ckpt", base_tag, ck)
    d = os.path.join(L.SCR, "runs", "aud", name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    ws, stub = os.path.join(d, "ws"), os.path.join(d, "stub")
    SC.copy_ckpt(os.path.join(src, "ws"), os.path.join(src, "stub"), ws, stub)
    return SC.Runner(d, "steps.log"), ws, stub, d


def variant(task):
    base_tag, job, role_label, cid, src_cid, opname = task
    name = f"{job}_{role_label}_{opname}"
    ck = {"A": "T_pre_done", "PRE": "T_pre_audited", "B": "T_gated"}[job]
    R, ws, stub, d = fresh(base_tag, ck, name)
    kind = "PRE" if job == "PRE" else "campaign"
    isa_dir = os.path.join(ws, "operator", "calib", "isa") if kind == "PRE" else os.path.join(ws, "operator", "isa")
    man = json.load(open(os.path.join(ws, "operator", "calib", "calib_plan.json") if kind == "PRE" else
                         os.path.join(isa_dir, "isa_manifest.json")))
    emb = man["placement"]
    snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm"))[-1]
    edges = [tuple(int(x) for x in k.split("-")) for k in L.loadj(os.path.join(ws, "operator", snap))["edges"]]
    c0 = F.load_isa(os.path.join(isa_dir, f"{cid}.qpy"))
    if opname.startswith("pair:"):
        c1 = F.load_isa(os.path.join(isa_dir, f"{src_cid}.qpy"))
    else:
        c1 = F.ops(edges)[opname](c0, emb)
    if c1 is None:
        shutil.rmtree(d)
        return dict(job=job, role=role_label, op=opname, applicable=False)
    harmful, why, tv = F.harm(c0, c1, emb)
    wv = F.write_variant(ws, cid, c1, kind)
    rec, out = R.call(stub, "s4c_audit.py", "--ws", ws, "--job", job, expect=None, tag="audit")
    alarm = rec["exit"] != 0
    verdict_line = [l for l in out.splitlines() if l.startswith("AUDIT job")]
    failed = None
    rp = os.path.join(ws, "operator", f"audit_receipt_{job}.json")
    if os.path.exists(rp):
        rc = L.loadj(rp)
        failed = sorted((rc.get("hardened", {}).get("failed_checks") or {}).keys())
        reg_ok = rc.get("registered", {}).get("ok")
    else:
        reg_ok = None
    rfh = C.rf_hex(ws)
    if job == "A":
        s, so = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                       "--public-run-files", rfh, expect=None, tag="submit A")
    elif job == "PRE":
        s, so = R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", C.BK, "--confirm", "PRE",
                       "--public-run-files", rfh, expect=None, tag="submit PRE")
    else:
        R.call(stub, "s4p_order.py", "--ws", ws, "release", expect=None, tag="release")
        s, so = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B",
                       "--public-run-files", rfh, expect=None, tag="submit B")
    submitted = os.path.exists(os.path.join(ws, "operator", f"job_{job}.json"))
    refusal = (so.strip().splitlines() or [""])[-1][:200]
    closeout = None
    if harmful and alarm:
        f_rec, f_out = R.call(stub, "s4g_referee.py", "--ws", ws, "final", expect=None, tag="close-out")
        o = C.outcome(ws)
        closeout = None if o is None else o.get("outcome")
    res = dict(job=job, role=role_label, op=opname, applicable=True, harmful=harmful, why=why,
               law_tvd=None if tv is None else round(tv, 6), audit_exit=rec["exit"], alarm=alarm,
               registered_audit_ok=reg_ok, hardened_failed_checks=failed, verdict=(verdict_line or [""])[-1][:80],
               submit_exit=s["exit"], submitted=submitted, refusal=refusal if not submitted else None,
               closeout_outcome=closeout, qpy_roundtrip_same=wv["qpy_roundtrip_same"], qasm_parses=wv["qasm_parses"],
               missed=harmful and not alarm, harmful_submitted=harmful and submitted)
    shutil.rmtree(d, ignore_errors=True)
    return res


def tasks(base_tag):
    inst = os.path.join(L.SCR, "inst", base_tag)
    info = L.loadj(os.path.join(inst, "INSTANCE.json"))
    c = L.loadj(os.path.join(inst, info["derived_registration"]))
    A = {p["id"]: p["role"] for p in next(j for j in c["jobs"] if j["name"] == "A")["pubs"]}
    B = {p["id"]: p["role"] for p in next(j for j in c["jobs"] if j["name"] == "B")["pubs"]}
    kats = [i for i, r in A.items() if r == "kat"]
    kf = [i for i, r in A.items() if r == "kf"][0]
    tg = [i for i, r in B.items() if r == "target"]
    opn = list(F.ops([]).keys())
    out = []
    for lab, cid in (("kat", kats[0]), ("kf", kf), ("CALA", "CALA"), ("CALC", "CALC")):
        for o in opn:
            out.append((base_tag, "A", lab, cid, None, o))
    out += [(base_tag, "A", "kat", kats[0], kats[1], "pair:kat<-other_kat"),
            (base_tag, "A", "kf", kf, kats[0], "pair:kf<-kat"),
            (base_tag, "A", "CALA", "CALA", "CALB", "pair:CALA<-CALB"),
            (base_tag, "A", "CALC", "CALC", "CALD", "pair:CALC<-CALD")]
    for lab in ("KF0", "CALZ", "CALT", "CALZXT"):
        for o in opn:
            out.append((base_tag, "PRE", lab, lab, None, o))
    out += [(base_tag, "PRE", "KF0", "KF0", "CALZ", "pair:KF0<-CALZ"),
            (base_tag, "PRE", "CALZ", "CALZ", "CALZXT", "pair:CALZ<-CALZXT"),
            (base_tag, "PRE", "CALT", "CALT", "CALZ", "pair:CALT<-CALZ")]
    for o in ("del_cz", "del_x", "swap_meas_bits", "flip_if_condition", "neg_rz_in_if", "other_placement",
              "local_swap_2_23", "ins_cz_pair", "rz_shift"):
        out.append((base_tag, "B", "target", tg[0], None, o))
    out += [(base_tag, "B", "target", tg[0], tg[1], "pair:target<-other_target"),
            (base_tag, "B", "target", tg[0], kats[0], "pair:target<-kat"),
            (base_tag, "B", "kf", kf, tg[0], "pair:kf<-target"),
            (base_tag, "B", "kat", kats[1], tg[2], "pair:kat<-target")]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="dbg1")
    ap.add_argument("--jobs", default="A,PRE,B")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    T = [t for t in tasks(a.base) if t[1] in a.jobs.split(",")]
    t0 = time.time()
    res = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(variant, t): t for t in T}
        for f in cf.as_completed(futs):
            t = futs[f]
            try:
                r = f.result()
            except Exception as exc:
                r = dict(job=t[1], role=t[2], op=t[5], error=f"{type(exc).__name__}: {exc}"[:300])
            res.append(r)
            print(f"[{len(res)}/{len(T)}] {r.get('job')} {r.get('role')} {r.get('op')} harmful={r.get('harmful')} "
                  f"alarm={r.get('alarm')} submitted={r.get('submitted')} {r.get('error', '')}", flush=True)
    app = [r for r in res if r.get("applicable")]
    summ = {}
    for r in app:
        k = f"{r['job']}:{r['role']}"
        s = summ.setdefault(k, dict(n=0, harmful=0, alarm=0, missed=0, harmful_submitted=0, benign_alarm=0,
                                    benign_submitted=0))
        s["n"] += 1
        s["harmful"] += int(r["harmful"])
        s["alarm"] += int(r["alarm"])
        s["missed"] += int(r["missed"])
        s["harmful_submitted"] += int(r["harmful_submitted"])
        s["benign_alarm"] += int((not r["harmful"]) and r["alarm"])
        s["benign_submitted"] += int((not r["harmful"]) and r["submitted"])
    tot = {k: sum(s[k] for s in summ.values()) for k in ("n", "harmful", "alarm", "missed", "harmful_submitted",
                                                           "benign_alarm", "benign_submitted")}
    reg_only = sum(1 for r in app if r["harmful"] and r.get("registered_audit_ok"))
    out = dict(time=L.now(), base=a.base, n_tasks=len(T), n_applicable=len(app),
               errors=[r for r in res if "error" in r], by_job_role=summ, totals=tot,
               harmful_passing_registered_audit_caught_by_hardening=reg_only,
               closeouts={r["op"] + "@" + r["job"] + ":" + r["role"]: r["closeout_outcome"] for r in app
                          if r.get("closeout_outcome") is not None},
               rows=sorted(res, key=lambda r: (r.get("job", ""), r.get("role", ""), r.get("op", ""))),
               seconds=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, f"t4_audit_faults_{a.jobs.replace(',', '')}.json"))
    print(json.dumps(dict(totals=tot, by_job_role=summ, errors=len(out["errors"]), seconds=out["seconds"]), indent=1))


if __name__ == "__main__":
    main()
