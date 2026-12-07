"""t3_runtime_job.py -- audit runtime per circuit (wall and CPU time, sequential, one process) and the job-level
audit (Job A: 7 PUB circuits, Job B: 17) on the primary snapshot.  Simulation only.

Runtime: for each of the 17 circuits, REPS repetitions of
   transpile (O1, chosen placement) | qiskit.qasm3.dumps | registered audit (qasm3.loads + its branch simulator) |
   own audit (parse + structure + exact instrument simulation + comparisons) | pinned-reference preparation (once per
   circuit and job; reusable).
CPU time (time.process_time) is reported next to wall time because the machine was heavily loaded.
Job level: isa_audit.audit_job with the registered campaign job lists (IDs and roles from campaign_v4.json, in memory)
-> verdict per job; then one target-only fault (stage a1 constant x2) in Job B -> must be DO_NOT_SUBMIT; and the Job B
reuse rule (same ISA sha256 as audited in Job A for the shared circuits).
Output: out/t3_runtime_job.json (no IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t3_runtime_job.py [reps]
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import faults as F  # noqa: E402
import isa_audit as A  # noqa: E402
import runner as RN  # noqa: E402

SEED = 20261207


def timed(fn):
    w0, c0 = time.perf_counter(), time.process_time()
    out = fn()
    return out, time.perf_counter() - w0, time.process_time() - c0


def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    t0 = time.time()
    cfg = A.load_config()
    reg = C.registered_audit()
    si = RN.snapshot(SEED)
    phys = si["ranked"][0]["phys"]
    import qiskit.qasm3 as Q3
    rows = []
    isa_txt = {}
    for name in RN.names():
        e = RN.circuits()[name]
        qc = RN.loaded(name)
        pin, wp, cp = timed(lambda: A.PinnedRef(e["text"], cfg, e["spec"]))
        for rep in range(reps):
            isa, wt, ct = timed(lambda: __import__("hwmodel").transpile_to(qc, si["backend"], phys, 1, 11))
            txt, wd, cd = timed(lambda: Q3.dumps(isa))
            if e["role"] != "cal":
                key = e["key"]
                rr, wr, cr = timed(lambda: reg.audit_qasm_text(txt, key))
                ok_r = bool(rr["ok"])
            else:
                wr = cr = None
                ok_r = None
            ro, wo, co = timed(lambda: A.audit_circuit(txt, pin, e["spec"], phys, cfg, None))
            rows.append(dict(role=e["role"], key=e["key"], rep=rep, lines=txt.count("\n"),
                             transpile=(wt, ct), dumps=(wd, cd), registered=(wr, cr), own=(wo, co), pinned_prep=(wp, cp),
                             registered_ok=ok_r, own_ok=ro["ok_required"]))
            isa_txt[name] = txt
        print(name.split(":")[0], "done", round(time.time() - t0), flush=True)

    def agg(field, roles):
        w = [r[field][0] for r in rows if r["role"] in roles and r[field][0] is not None]
        c = [r[field][1] for r in rows if r["role"] in roles and r[field][1] is not None]
        return dict(wall=C.stats(w), cpu=C.stats(c))
    groups = dict(target_kat=("target", "kat"), kf=("kf",), cal=("cal",))
    runtime = {f: {g: agg(f, rs) for g, rs in groups.items()} for f in ("transpile", "dumps", "registered", "own", "pinned_prep")}
    lines = {g: C.stats([r["lines"] for r in rows if r["role"] in rs]) for g, rs in groups.items()}

    # ---------------------------------------------------------------- job level (IDs only in memory)
    camp = C.campaign()
    by_cid = {e["cid"]: n for n, e in RN.circuits().items()}
    pins = {e["cid"]: RN.pinned(n, cfg) for n, e in RN.circuits().items()}
    specs = {e["cid"]: e["spec"] for e in RN.circuits().values()}
    jobs = {}
    shaA = {}
    for job in camp["jobs"]:
        ids = [p["id"] for p in job["pubs"]]
        texts = {cid: isa_txt[by_cid[cid]] for cid in ids}
        res, wj, cj = timed(lambda: A.audit_job(texts, pins, specs, phys, cfg, reg))
        jobs[job["name"]] = dict(n=res["n"], n_alarm=res["n_alarm"], verdict=res["verdict"], wall_s=wj, cpu_s=cj)
        if job["name"] == "A":
            shaA = {cid: C.sha256_bytes(texts[cid].encode()) for cid in ids}
        else:
            shared = [cid for cid in ids if cid in shaA]
            jobs["B"]["reuse_same_sha256_as_A"] = sum(C.sha256_bytes(texts[c].encode()) == shaA[c] for c in shared)
            jobs["B"]["reuse_shared"] = len(shared)
    # one target-only fault in Job B
    jobB = [j for j in camp["jobs"] if j["name"] == "B"][0]
    ids = [p["id"] for p in jobB["pubs"]]
    texts = {cid: isa_txt[by_cid[cid]] for cid in ids}
    tgt = sorted([n for n in RN.names(["target"])], key=lambda n: RN.circuits()[n]["key"])[4]
    e = RN.circuits()[tgt]
    ops = F.stage_const_ops(C.compiler(), RN.G, e["Q"], 1, 2)
    _, ftxt, _, _ = RN.transpile_ops(ops, si, phys, 1, 11)
    texts[e["cid"]] = ftxt
    res = A.audit_job(texts, pins, specs, phys, cfg, reg)
    jobs["B_with_one_faulty_target"] = dict(n=res["n"], n_alarm=res["n_alarm"], verdict=res["verdict"],
                                            alarm_roles=sorted(specs[c]["role"] for c, r in res["rows"].items()
                                                               if not r["ok_required"]),
                                            registered_alarms=sum(r["alarm_registered"] for r in res["rows"].values()))
    out = dict(purpose="audit runtime per circuit and job-level verdicts (primary snapshot)", reps=reps,
               placement=phys, runtime_seconds=runtime, isa_lines=lines, jobs=jobs,
               n_rows=len(rows), all_registered_ok=all(r["registered_ok"] in (True, None) for r in rows),
               all_own_ok=all(r["own_ok"] for r in rows),
               machine_note="load average 150-230 on 15 cores during the run; CPU time is the fairer measure",
               sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, "t3_runtime_job.json"))
    print(jobs, "\n", {f: {g: (v["wall"]["median"] if v["wall"] else None, v["cpu"]["median"] if v["cpu"] else None)
                           for g, v in runtime[f].items()} for f in runtime})


if __name__ == "__main__":
    main()
