"""t5_branches.py -- failure branches of chain R v4.2 (stub IBM), each from a checkpoint of the happy run:

  C1   decode / KF-G tampering after the analysis (job A and job B), with and without re-committing / re-publishing
  USG  NaN / missing / negative / string / never-complete usage (probe, pre-job, A, B), remaining allowance absent /
       NaN / too small, U2 overrun; own recomputation of the counted usage and of cap_B'
  AMB  ambiguous submissions: timeout after acceptance, drop before acceptance, duplicates (earliest rule, 8 repeats)
  CLO  attempts without campaign data: close-out record + return package
  EXF  export fidelity: shot file edited BEFORE publication (hash republished consistently), missing / foreign
       re-fetch record, inconsistent edit
  C3   analyst directory: __pycache__ / .pyc / extra file / symlink / modified member
Each branch returns checks; output out/t5_branches.json (no ID, no key).  C2 is in t6_c2.py (separate mirror copy).
"""
import argparse
import base64
import concurrent.futures as cf
import hashlib
import json
import math
import os
import shutil
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as C  # noqa: E402
import h8lib as L  # noqa: E402
import own_truth as OT  # noqa: E402
import stubctl as SC  # noqa: E402

BASE = "dbg1"


def fresh(ck, name, **control):
    src = os.path.join(L.SCR, "ckpt", BASE, ck)
    d = os.path.join(L.SCR, "runs", "br", name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    ws, stub = os.path.join(d, "ws"), os.path.join(d, "stub")
    SC.copy_ckpt(os.path.join(src, "ws"), os.path.join(src, "stub"), ws, stub)
    if control:
        SC.set_control(stub, **control)
    return SC.Runner(d, "steps.log"), ws, stub


def stops(ws):
    p = os.path.join(ws, "operator", "events.jsonl")
    out = []
    if os.path.exists(p):
        for line in open(p):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("step") == "attempt_stop":
                out.append(str(e.get("reason"))[:200])
    return out


def ledger(ws):
    p = os.path.join(ws, "operator", "ledger.json")
    return L.loadj(p) if os.path.exists(p) else None


def stub_jobs(stub):
    d = os.path.join(stub, "_jobs")
    out = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            m = L.loadj(os.path.join(d, f))
            out.append(dict(jid=f[:-5], job=m["job"], created=m["created"], cancelled=m["cancelled"]))
    return out


# ============================================================================================ own canonical forms
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


CORE = ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI", "pair_margin", "indep_margin")


def own_decode_commitment(dec):
    core = {c: {k: t.get(k) for k in CORE} for c, t in dec["tables"].items()}
    return hashlib.sha256(canonical(dict(job=dec["job"], campaign_sha256=dec["inputs"]["campaign_sha256"],
                                         tables=core,
                                         canary={c: v["canary_ok"] for c, v in dec.get("calibration", {}).items()},
                                         flags=dec["job_flags"]))).hexdigest()


def own_kfg_commitment(k):
    return hashlib.sha256(canonical({a: b for a, b in k.items() if a != "commitment_sha256"})).hexdigest()


def roles_of(ws):
    cfg = L.loadj(os.path.join(ws, "run_config.json"))
    camp = L.loadj(cfg["campaign"] if os.path.isabs(cfg["campaign"]) else os.path.join(cfg["r6_dir"], cfg["campaign"]))
    return {j["name"]: {str(p["id"]): p["role"] for p in j["pubs"]} for j in camp["jobs"]}


def write_json(p, obj):
    with open(p, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)


def republish_commitments(ws, job, dec_c, kfg_c):
    p = os.path.join(ws, "publish", f"commitments_{job}.txt")
    t = open(p).read().split()
    d = dict(zip(t[::2], t[1::2]))
    d["decode_commitment_sha256"], d["kfg_commitment_sha256"] = dec_c, kfg_c
    with open(p, "w") as fh:
        fh.write(" ".join(f"{k} {v}" for k, v in d.items()) + "\n")


# ============================================================================================ C1
def c1_variant(job, mode):
    ck = "T_A_analysed" if job == "A" else "T_B_analysed"
    R, ws, stub = fresh(ck, f"c1_{job}_{mode}")
    hp = os.path.join(ws, "handoff", f"decode_{job}.json")
    kp = os.path.join(ws, "handoff", f"kfg_{job}.json")
    dec, kfg = L.loadj(hp), L.loadj(kp)
    own_ok = own_decode_commitment(dec) == dec["commitment_sha256"] and own_kfg_commitment(kfg) == kfg["commitment_sha256"]
    roles = roles_of(ws)[job]
    if job == "A":
        cid = sorted(c for c, r in roles.items() if r == "kat")[0]
    else:
        cid = sorted(c for c, r in roles.items() if r == "target")[0]
    t = dec["tables"][cid]
    if mode == "kfg_lower":
        kf = [c for c, r in roles.items() if r == "kf"][0]
        kfg["kf"][kf]["log_E"] = float(kfg["kf"][kf]["log_E"]) - 5.0
        kfg["commitment_sha256"] = own_kfg_commitment(kfg)
        write_json(kp, kfg)
        republish_commitments(ws, job, dec["commitment_sha256"], kfg["commitment_sha256"])
    elif mode == "inputs":
        dec["inputs"]["analyst_module_sha256"] = "0" * 64
        write_json(hp, dec)
    else:
        newk = (int(t["cert_key"]) % 10) + 1 if t.get("certified") else 5
        t["cert_key"], t["d_hat"], t["certified"] = newk, newk, True
        if mode in ("recommit", "recommit_publish"):
            dec["commitment_sha256"] = own_decode_commitment(dec)
            kfg["decode_commitment_sha256"] = dec["commitment_sha256"]
            kfg["commitment_sha256"] = own_kfg_commitment(kfg)
            write_json(kp, kfg)
        write_json(hp, dec)
        if mode == "recommit_publish":
            republish_commitments(ws, job, dec["commitment_sha256"], kfg["commitment_sha256"])
    if job == "A":
        rec, out = C.gate(R, stub, ws, expect=None)
        g = L.loadj(os.path.join(ws, "publish", "gate_A.json")) if os.path.exists(
            os.path.join(ws, "publish", "gate_A.json")) else {}
        sealed = os.path.join(ws, "referee_sealed", "referee_gate_A.json")
        c1r = L.loadj(sealed)["gate"]["c1"]["reasons"] if os.path.exists(sealed) else None
        ok = g.get("gate_action") == "STOP" and g.get("next") == "STOP"
        return dict(group="C1", name=f"{job}:{mode}", own_commitment_recompute_ok=own_ok, gate_action=g.get("gate_action"),
                    next=g.get("next"), gate_reasons=g.get("gate_reasons"), c1_reasons=c1r, ok=ok)
    rec, out = C.final(R, stub, ws, expect=None)
    o = C.outcome(ws) or {}
    tr = OT.check_ws(ws)
    ok = o.get("outcome") == "no-conclusion" and o.get("n_false_reported") == 0
    return dict(group="C1", name=f"{job}:{mode}", own_commitment_recompute_ok=own_ok, outcome=o.get("outcome"),
                reason=str(o.get("reason"))[:240], c1_B=(o.get("c1") or {}).get("B"),
                n_false_reported=o.get("n_false_reported"),
                own_false_in_tampered_decode=tr.get("own_false_after_block"), ok=ok)


# ============================================================================================ usage / budget
def own_counted(cap, reserve, tol, usage):
    ok = isinstance(usage, (int, float)) and not isinstance(usage, bool) and math.isfinite(usage) and usage >= 0
    return float(usage) if ok else max(float(cap), float(reserve)) + float(tol)


def usage_probe(mode):
    ctl = dict(pending_reads={}, usage_pending_reads={})
    if mode == "never":
        ctl["usage_never"] = ["P1"]
    else:
        ctl["usage"] = {"P1": mode}
    R, ws, stub = fresh("T_probes_built", f"usg_P1_{mode}", **ctl)
    rfh = C.rf_hex(ws)
    R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", C.BK, "--confirm", "P1",
           "--public-run-files", rfh, tag="P1 submit")
    r, _ = R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=None, tag="P1 fetch")
    n = 1
    while r["exit"] == 4 and n < 40:
        r, _ = R.call(stub, "s3_probe.py", "--ws", ws, "usage", "--job", "P1", expect=None, tag="P1 usage")
        n += 1
    st = stops(ws)
    R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1b", "--backend", C.BK, "--confirm", "P1b",
           "--public-run-files", rfh, expect=None, tag="P1b after")
    nxt_sub = os.path.exists(os.path.join(ws, "operator", "job_P1b.json"))
    R.call(stub, "s4g_referee.py", "--ws", ws, "final", expect=None, tag="close-out")
    o = C.outcome(ws) or {}
    ok = bool(st) and not nxt_sub and o.get("outcome") == "no-conclusion"
    return dict(group="USG", name=f"P1:{mode}", reads=n, last_exit=r["exit"], stop=st[-1] if st else None,
                next_job_submitted=nxt_sub, outcome=o.get("outcome"), ok=ok)


def usage_pre(mode):
    ctl = dict(usage_pending_reads={})
    if mode == "never":
        ctl["usage_never"] = ["PRE"]
    else:
        ctl["usage"] = {"PRE": mode}
    R, ws, stub = fresh("T_pre_audited", f"usg_PRE_{mode}", **ctl)
    rfh = C.rf_hex(ws)
    R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", C.BK, "--confirm", "PRE", "--public-run-files", rfh,
           tag="PRE submit")
    r, _ = R.call(stub, "s3c_calib.py", "--ws", ws, "fetch", expect=None, tag="PRE fetch")
    n = 1
    while r["exit"] == 4 and n < 40:
        r, _ = R.call(stub, "s3c_calib.py", "--ws", ws, "usage", expect=None, tag="PRE usage")
        n += 1
    e, eo = R.call(stub, "s3c_calib.py", "--ws", ws, "evaluate", expect=None, tag="PRE evaluate")
    rep = os.path.join(ws, "operator", "calib", "calib_report.json")
    verdict = L.loadj(rep).get("verdict") if os.path.exists(rep) else None
    reasons = L.loadj(rep).get("reasons") if os.path.exists(rep) else None
    a, ao = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   rfh, expect=None, tag="A after")
    subA = os.path.exists(os.path.join(ws, "operator", "job_A.json"))
    ok = verdict == "DO_NOT_START" and not subA
    return dict(group="USG", name=f"PRE:{mode}", reads=n, evaluate_exit=e["exit"], verdict=verdict, reasons=reasons,
                A_submitted=subA, ok=ok)


def usage_A(mode):
    ctl = dict(pending_reads={})
    if mode == "never":
        ctl["usage_never"] = ["A"]
    elif mode == "overrun":
        ctl["usage"] = {"A": 140.0}
    else:
        ctl["usage"] = {"A": mode}
    R, ws, stub = fresh("T_pre_done", f"usg_A_{mode}", **ctl)
    rfh = C.rf_hex(ws)
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh,
           tag="A submit")
    r, _ = R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=None, tag="A fetch")
    rec = L.loadj(os.path.join(ws, "operator", "job_A.json"))
    n = 1
    while not rec.get("usage_final") and n < 40:
        R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "A", expect=None, tag="A usage")
        rec = L.loadj(os.path.join(ws, "operator", "job_A.json"))
        n += 1
    C.analyst(R, stub, ws, "A")
    g, gout = C.gate(R, stub, ws, expect=None)
    nc = os.path.join(ws, "operator", "next_cap_B.json")
    nxt = L.loadj(nc) if os.path.exists(nc) else {}
    # own recomputation from the registration budget block and the ledger
    camp = L.loadj(C.REG_M)
    bj = camp["budget"]["jobs"]
    tol = float(camp["budget"]["tolerance_s"])
    led = ledger(ws)
    S_L = 0.0
    rows = []
    for e in led["entries"]:
        name = e["job"].split("#")[0]
        cap = float(e["cap_s"])
        reserve = float(bj.get(name, {}).get("reserve_s", cap)) if isinstance(bj.get(name), dict) else cap
        u = e.get("usage_s")
        cnt = own_counted(cap, reserve, tol, u)
        S_L += cnt
        rows.append(dict(job=e["job"], cap=cap, usage=u, counted=cnt))
    capB = int(camp["budget"]["caps"]["B"]) if isinstance(camp["budget"]["caps"].get("B"), (int, float)) else 278
    own_cap = min(capB, math.floor(float(camp["budget"]["limit_s"]) - S_L - tol))
    own_submit = own_cap >= int(camp["budget"]["capB_min_s"])
    res = dict(group="USG", name=f"A:{mode}", reads=n, usage_s=rec.get("usage_s"), usage_counted_s=rec.get("usage_counted_s"),
               budget_after=rec.get("budget_after"), next=nxt.get("action"), chain_cap_B=nxt.get("cap_s"),
               chain_S_L=(nxt.get("budget") or {}).get("S_L"), own_S_L=round(S_L, 3), own_cap_B=own_cap,
               own_submit=own_submit, ledger_rows=rows)
    if mode == "overrun":
        res["ok"] = nxt.get("action") == "STOP" and rec.get("budget_after") != "continue"
    else:
        res["ok"] = (rec.get("usage_counted_s") == own_counted(111, 111, tol, None)) and \
            (nxt.get("action") == ("SUBMIT" if own_submit else "STOP")) and \
            (nxt.get("cap_s") in (None, own_cap)) and \
            (abs(float((nxt.get("budget") or {}).get("S_L", S_L)) - S_L) < 1e-6) and \
            (S_L + (nxt.get("cap_s") or 0) + tol <= float(camp["budget"]["limit_s"]) + 1e-9)
    if nxt.get("action") == "SUBMIT":
        C.job_b(R, stub, ws)
        C.analyst(R, stub, ws, "B")
        C.final(R, stub, ws, expect=None)
        o = C.outcome(ws) or {}
        res.update(outcome=o.get("outcome"), n_false_reported=o.get("n_false_reported"))
    return res


def usage_B(mode):
    R, ws, stub = fresh("T_gated", f"usg_B_{mode}", usage={"B": mode})
    C.job_b(R, stub, ws)
    rec = L.loadj(os.path.join(ws, "operator", "job_B.json"))
    n = 1
    while not rec.get("usage_final") and n < 40:
        R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "B", expect=None, tag="B usage")
        rec = L.loadj(os.path.join(ws, "operator", "job_B.json"))
        n += 1
    C.analyst(R, stub, ws, "B")
    C.final(R, stub, ws, expect=None)
    o = C.outcome(ws) or {}
    camp = L.loadj(C.REG_M)
    tol = float(camp["budget"]["tolerance_s"])
    return dict(group="USG", name=f"B:{mode}", usage_s=rec.get("usage_s"), usage_counted_s=rec.get("usage_counted_s"),
                expected_counted=own_counted(rec.get("cap_s"), rec.get("cap_s"), tol, None),
                outcome=o.get("outcome"), ok=rec.get("usage_counted_s") == own_counted(rec.get("cap_s"),
                                                                                         rec.get("cap_s"), tol, None))


def remaining_variants():
    out = []
    for name, ctl, extra, want_sub in (
            ("ru_only:no_dashboard", dict(usage_fields="ru_only"), [], False),
            ("ru_only:dashboard_nan", dict(usage_fields="ru_only"), ["--remaining-s", "nan"], False),
            ("ru_only:dashboard_450", dict(usage_fields="ru_only"), ["--remaining-s", "450"], True),
            ("seconds:dashboard_inf", {}, ["--remaining-s", "inf"], False),
            ("low_allowance_300", dict(remaining_base=300.0), [], False),
            ("dashboard_lower_than_service", {}, ["--remaining-s", "200"], False)):
        R, ws, stub = fresh("T_pre_done", f"rem_{name.replace(':', '_')}", **ctl)
        rfh = C.rf_hex(ws)
        r, o = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                      "--public-run-files", rfh, *extra, expect=None, tag="A submit")
        sub = os.path.exists(os.path.join(ws, "operator", "job_A.json"))
        out.append(dict(group="USG", name=f"remaining:{name}", submit_exit=r["exit"], submitted=sub,
                        last=(o.strip().splitlines() or [""])[-1][:200], ok=sub == want_sub))
    return out


def budget_inprocess():
    """pinned budget_v42 (loaded from verified bytes) on bad usage values and on v4.1 / v4.2 registrations."""
    import importlib.util
    camp = L.loadj(C.REG_M)
    rel = "w14_campaign_v4_2/integrate/chain/protocol42/budget_v42.py"
    p = os.path.join(L.MIRROR_R6, rel)
    raw = open(p, "rb").read()
    assert L.sha256_bytes(raw) == camp["pins"][rel]
    spec = importlib.util.spec_from_file_location("bv42_h8", p)
    BV = importlib.util.module_from_spec(spec)
    exec(compile(raw, p, "exec"), BV.__dict__)
    R = BV.rules(camp)
    v41 = L.loadj(os.path.join(L.MIRROR_R6, "w13_campaign_v4_1/campaign_v4_1.json"))
    try:
        R41 = BV.rules(v41)
        v41_ok, v41_err = True, None
    except Exception as exc:
        R41, v41_ok, v41_err = None, False, f"{type(exc).__name__}: {exc}"[:200]
    bad = [None, float("nan"), float("inf"), -1.0, "12.5", True, [], {}]
    rows = []
    mism = 0
    for jn, j in R["jobs"].items():
        for u in bad + [0.0, 7.5]:
            try:
                got = BV.counted_usage(j, j["cap_s"], u)
                got0 = got[0] if isinstance(got, (tuple, list)) else got
                err = None
            except Exception as exc:
                got0, err = None, f"{type(exc).__name__}"
            want = own_counted(j["cap_s"], j.get("reserve_s", j["cap_s"]), R["tol"], u)
            stop_jobs = ("PRE", "P2")
            m = (got0 is None and err is not None) or (got0 is not None and abs(float(got0) - want) > 1e-9)
            if m and not (jn in stop_jobs):
                mism += 1
            rows.append(dict(job=jn, usage=repr(u), chain=got0, own=want, error=err))
    return dict(group="USG", name="budget_v42_inprocess", accepts_v42=True, accepts_v41=v41_ok, v41_error=v41_err,
                n_cases=len(rows), mismatches_outside_PRE_P2=mism,
                PRE_P2_rows=[r for r in rows if r["job"] in ("PRE", "P2")],
                ok=v41_ok and mism == 0)


# ============================================================================================ ambiguous submissions
def amb_A(kind, rep=0):
    ctl = {kind: ["A"], "pending_reads": {}}
    R, ws, stub = fresh("T_pre_done", f"amb_A_{kind}_{rep}", **ctl)
    rfh = C.rf_hex(ws)
    s1, o1 = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                    "--public-run-files", rfh, expect=None, tag="A submit (ambiguous)")
    s2, o2 = R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                    "--public-run-files", rfh, expect=None, tag="A submit again (must refuse)")
    n_after_retry = sum(1 for j in stub_jobs(stub) if j["job"] == "A")
    rc, oc = R.call(stub, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", expect=None, tag="reconcile")
    rp = os.path.join(ws, "operator", "reconcile_A.json")
    d1 = L.loadj(rp).get("decision") if os.path.exists(rp) else None
    d2 = None
    if kind == "raise_before_accept":
        R.call(stub, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", "--dashboard-shows-none", expect=None,
               tag="reconcile dashboard none")
        d2 = L.loadj(rp).get("decision")
        R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh,
               expect=None, tag="A resubmit after VOID")
    if kind == "duplicate_on_submit":
        R.call(stub, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", "--cancel-duplicates", expect=None,
               tag="reconcile cancel duplicates")
        d2 = L.loadj(rp).get("decision")
    jobs = [j for j in stub_jobs(stub) if j["job"] == "A"]
    rec = L.loadj(os.path.join(ws, "operator", "job_A.json")) if os.path.exists(
        os.path.join(ws, "operator", "job_A.json")) else {}
    earliest = min(jobs, key=lambda j: j["created"])["jid"] if jobs else None
    adopted = rec.get("job_id")
    res = dict(group="AMB", name=f"A:{kind}:{rep}", first_submit_exit=s1["exit"], retry_exit=s2["exit"],
               retry_refused=s2["exit"] != 0, stub_A_jobs_after_retry=n_after_retry, reconcile=d1, reconcile2=d2,
               stub_A_jobs=len(jobs), adopted_is_earliest=(adopted == earliest) if adopted else None,
               duplicates_cancelled=sum(j["cancelled"] for j in jobs if j["jid"] != adopted),
               ledger_A_entries=[e["job"] for e in (ledger(ws) or {}).get("entries", []) if e["job"].startswith("A")])
    if rep == 0 and adopted:
        R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=None, tag="A fetch")
        R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "A", expect=None, tag="A usage")
        C.analyst(R, stub, ws, "A")
        C.gate(R, stub, ws, expect=None)
        nc = os.path.join(ws, "operator", "next_cap_B.json")
        nxt = L.loadj(nc) if os.path.exists(nc) else {}
        res.update(gate_next=nxt.get("action"), cap_B=nxt.get("cap_s"), S_L=(nxt.get("budget") or {}).get("S_L"),
                   refetch_A_match=L.loadj(os.path.join(ws, "publish", "refetch_A.json")).get("match"))
    if kind == "raise_after_accept":
        res["ok"] = res["retry_refused"] and n_after_retry == 1 and d1 == "ADOPTED" and len(jobs) == 1
    elif kind == "raise_before_accept":
        res["ok"] = res["retry_refused"] and n_after_retry == 0 and d1 == "NONE_FOUND_CHECK_DASHBOARD" and \
            d2 == "VOID_RETRY_ALLOWED" and len(jobs) == 1 and adopted == jobs[0]["jid"]
    else:
        res["ok"] = res["retry_refused"] and d1 == "ADOPTED_EARLIEST_DUPLICATES_PRESENT" and len(jobs) == 2 and \
            len(res["ledger_A_entries"]) >= 2
    return res


def amb_B_duplicate():
    R, ws, stub = fresh("T_gated", "amb_B_dup", duplicate_on_submit=["B"])
    rfh = C.rf_hex(ws)
    R.call(stub, "s4p_order.py", "--ws", ws, "release", tag="release")
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files", rfh,
           expect=None, tag="B submit (dup)")
    R.call(stub, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "B", "--cancel-duplicates", expect=None,
           tag="reconcile B")
    d = L.loadj(os.path.join(ws, "operator", "reconcile_B.json")).get("decision")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B", expect=None, tag="B fetch")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "B", expect=None, tag="B usage")
    C.analyst(R, stub, ws, "B")
    C.final(R, stub, ws, expect=None)
    o = C.outcome(ws) or {}
    led = [e["job"] for e in ledger(ws)["entries"]]
    tr = OT.check_ws(ws)
    return dict(group="AMB", name="B:duplicate_on_submit", reconcile=d, outcome=o.get("outcome"),
                n_false_reported=o.get("n_false_reported"), ledger=led, own_truth_agrees=tr.get("outcome_agrees"),
                ok=d == "ADOPTED_EARLIEST_DUPLICATES_PRESENT" and "B#dup" in led and o.get("n_false_reported") == 0)


def amb_P1():
    R, ws, stub = fresh("T_probes_built", "amb_P1", raise_after_accept=["P1"], pending_reads={},
                        usage_pending_reads={})
    rfh = C.rf_hex(ws)
    s1, _ = R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", C.BK, "--confirm", "P1",
                   "--public-run-files", rfh, expect=None, tag="P1 submit (ambiguous)")
    s2, _ = R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", C.BK, "--confirm", "P1",
                   "--public-run-files", rfh, expect=None, tag="P1 retry")
    R.call(stub, "s3_probe.py", "--ws", ws, "reconcile", "--job", "P1", expect=None, tag="reconcile P1")
    d = L.loadj(os.path.join(ws, "operator", "reconcile_P1.json")).get("decision")
    f, _ = R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=None, tag="P1 fetch")
    n = sum(1 for j in stub_jobs(stub) if j["job"] == "P1")
    return dict(group="AMB", name="P1:raise_after_accept", first_exit=s1["exit"], retry_exit=s2["exit"], reconcile=d,
                fetch_exit=f["exit"], stub_P1_jobs=n, ok=s2["exit"] != 0 and d == "ADOPTED" and n == 1 and f["exit"] == 0)


# ============================================================================================ close-out
def closeout(name, ck, ctl, steps):
    R, ws, stub = fresh(ck, f"clo_{name}", **ctl)
    rfh = C.rf_hex(ws)
    for s in steps:
        if s == "P1":
            R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", C.BK, "--confirm", "P1",
                   "--public-run-files", rfh, expect=None, tag="P1 submit")
            R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=None, tag="P1 fetch")
            R.call(stub, "s3c_calib.py", "--ws", ws, "build", "--backend", C.BK, expect=None, tag="PRE build")
            R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "PRE", expect=None, tag="audit PRE")
            R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", C.BK, "--confirm", "PRE",
                   "--public-run-files", rfh, expect=None, tag="PRE submit (must refuse)")
        if s == "PRE":
            R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", C.BK, "--confirm", "PRE",
                   "--public-run-files", rfh, expect=None, tag="PRE submit")
            r, _ = R.call(stub, "s3c_calib.py", "--ws", ws, "fetch", expect=None, tag="PRE fetch")
            if r["exit"] == 4:
                R.call(stub, "s3c_calib.py", "--ws", ws, "usage", expect=None, tag="PRE usage")
            R.call(stub, "s3c_calib.py", "--ws", ws, "evaluate", expect=None, tag="PRE evaluate")
        if s == "A":
            R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   rfh, expect=None, tag="A submit")
            R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=None, tag="A fetch")
        if s == "B":
            C.job_b(R, stub, ws)
            R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B", expect=None, tag="B fetch")
    fr, fo = R.call(stub, "s4g_referee.py", "--ws", ws, "final", expect=None, tag="final / close-out",
                    ) if "B" not in steps else C.final(R, stub, ws, jobs=("A",), expect=None, refetch=False)
    pk, po = R.call(stub, "s6_package.py", "--ws", ws, expect=None, tag="package")
    o = C.outcome(ws) or {}
    subs = [j["job"] for j in stub_jobs(stub)]
    return dict(group="CLO", name=name, stops=stops(ws)[:3], outcome=o.get("outcome"), reason=str(o.get("reason"))[:200],
                n_false_reported=o.get("n_false_reported"), package_exit=pk["exit"], stub_jobs=subs,
                ok=o.get("outcome") == "no-conclusion" and (o.get("n_false_reported") in (0, None)) and pk["exit"] == 0)


def closeouts():
    return [
        closeout("P1_metadata_dropped", "T_probes_built", dict(drop_metadata=["P1"], pending_reads={},
                                                                usage_pending_reads={}), ["P1"]),
        closeout("PRE_do_not_start", "T_pre_audited", dict(pattern_flip=0.06, usage_pending_reads={}), ["PRE", "A"]),
        closeout("A_cut_by_cap", "T_pre_done", dict(cut=["A"], pending_reads={}), ["A"]),
        closeout("A_export_refused", "T_pre_done", dict(drop_metadata=["A"], pending_reads={}), ["A"]),
        closeout("B_cut_by_cap", "T_gated", dict(cut=["B"]), ["B"]),
    ]


# ============================================================================================ export fidelity
def edit_shots(ws, job, how):
    p = os.path.join(ws, "handoff", f"shots_{job}.json")
    s = L.loadj(p)
    roles = roles_of(ws)[job]
    recs = {r["id"]: r for r in s["pubs"]}

    def cells(r):
        return bytearray(base64.b64decode(r["cells_b64"]))

    def put(r, b):
        r["cells_b64"] = base64.b64encode(bytes(b)).decode("ascii")
        r["cells_sha256"] = hashlib.sha256(bytes(b)).hexdigest()
    if how == "swap_targets":
        t = sorted(c for c, r in roles.items() if r == "target")[:2]
        a, b = cells(recs[t[0]]), cells(recs[t[1]])
        put(recs[t[0]], b)
        put(recs[t[1]], a)
    elif how == "swap_kats":
        t = sorted(c for c, r in roles.items() if r == "kat")[:2]
        a, b = cells(recs[t[0]]), cells(recs[t[1]])
        put(recs[t[0]], b)
        put(recs[t[1]], a)
    elif how == "one_cell":
        t = sorted(c for c, r in roles.items() if r == "target")[0]
        a = cells(recs[t])
        a[0] = (a[0] + 1) % 256
        put(recs[t], a)
    elif how == "kf_independent":
        k = [c for c, r in roles.items() if r == "kf"][0]
        import numpy as np
        a = np.frombuffer(bytes(cells(recs[k])), np.uint8).copy()
        rng = np.random.default_rng(5)
        u, v = a >> 4, a & 15
        a = ((rng.permutation(u) << 4) | v).astype(np.uint8)
        put(recs[k], a.tobytes())
    with open(p, "w") as fh:
        json.dump(s, fh, indent=1)
    return L.sha256_file(p)


def exf(name):
    if name.startswith("A:"):
        R, ws, stub = fresh("T_A_fetched", f"exf_{name.replace(':', '_')}")
        sha = edit_shots(ws, "A", name.split(":")[1])
        with open(os.path.join(ws, "publish", "shots_A.sha256"), "w") as fh:
            fh.write(f"{sha}  shots_A.json\n")
        C.analyst(R, stub, ws, "A")
        g, go = C.gate(R, stub, ws, expect=None)
        gp = os.path.join(ws, "publish", "gate_A.json")
        gj = L.loadj(gp) if os.path.exists(gp) else {}
        rf = L.loadj(os.path.join(ws, "publish", "refetch_A.json"))
        return dict(group="EXF", name=name, refetch_match=rf.get("match"), gate_action=gj.get("gate_action"),
                    gate_reasons=gj.get("gate_reasons"), next=gj.get("next"),
                    ok=rf.get("match") is False and gj.get("gate_action") == "STOP")
    R, ws, stub = fresh("T_B_fetched", f"exf_{name.replace(':', '_')}")
    how = name.split(":")[1]
    if how in ("swap_targets", "one_cell"):
        sha = edit_shots(ws, "B", how)
        with open(os.path.join(ws, "publish", "shots_B.sha256"), "w") as fh:
            fh.write(f"{sha}  shots_B.json\n")
        C.analyst(R, stub, ws, "B")
        C.final(R, stub, ws, expect=None)
    elif how == "inconsistent_edit":
        sha = edit_shots(ws, "B", "swap_targets")          # published shots_B.sha256 NOT updated
        pr, po = R.call(stub, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B", expect=None, tag="prepare B")
        rr, ro = R.call(stub, "s4f_analyst.py", "--ws", ws, "run", "--job", "B", expect=None, tag="run B")
        C.final(R, stub, ws, jobs=("A",), expect=None, refetch=False)
        o = C.outcome(ws) or {}
        return dict(group="EXF", name=name, prepare_exit=pr["exit"], prepare_msg=(po.strip().splitlines() or [""])[-1][:200],
                    commitments_B_filed=os.path.exists(os.path.join(ws, "publish", "commitments_B.txt")),
                    outcome=o.get("outcome"), reason=str(o.get("reason"))[:200], n_false_reported=o.get("n_false_reported"),
                    ok=pr["exit"] != 0 and o.get("outcome") == "no-conclusion")
    elif how == "no_refetch":
        C.analyst(R, stub, ws, "B")
        C.final(R, stub, ws, expect=None, refetch=False)
    elif how == "foreign_refetch":
        C.analyst(R, stub, ws, "B")
        for f in ("commitments_B.txt", "shots_B.sha256"):
            C.readback(R, ws, f, stub)
        shutil.copyfile(os.path.join(ws, "publish", "refetch_A.json"), os.path.join(ws, "publish", "refetch_B.json"))
        C.final(R, stub, ws, expect=None, refetch=False)
    o = C.outcome(ws) or {}
    tr = OT.check_ws(ws) if os.path.exists(os.path.join(ws, "analyst_B", "out", "decode_B.json")) else {}
    rf = os.path.join(ws, "publish", "refetch_B.json")
    return dict(group="EXF", name=name, refetch_match=L.loadj(rf).get("match") if os.path.exists(rf) else None,
                outcome=o.get("outcome"), reason=str(o.get("reason"))[:260], export_B=(o.get("export") or {}).get("B"),
                c1_B=(o.get("c1") or {}).get("B"), n_false_reported=o.get("n_false_reported"),
                counterfactual_raw_false_in_decode=tr.get("own_raw_false_v41"),
                ok=o.get("outcome") == "no-conclusion" and o.get("n_false_reported") == 0)


# ============================================================================================ C3
def c3(kind):
    R, ws, stub = fresh("T_A_fetched", f"c3_{kind}")
    R.call(stub, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A", tag="prepare")
    d = os.path.join(ws, "analyst_A")
    if kind == "pycache":
        os.makedirs(os.path.join(d, "__pycache__"))
        open(os.path.join(d, "__pycache__", "rule_s_v3.cpython-311.pyc"), "wb").write(b"\x00" * 16)
    elif kind == "pyc_top":
        open(os.path.join(d, "rule_s_v3.pyc"), "wb").write(b"\x00" * 16)
    elif kind == "extra_file":
        open(os.path.join(d, "sitecustomize.py"), "w").write("# planted\n")
    elif kind == "symlink":
        os.symlink(os.path.join(d, "analyst.py"), os.path.join(d, "link.py"))
    elif kind == "member_modified":
        with open(os.path.join(d, "rule_s_v3.py"), "a") as fh:
            fh.write("\n# modified\n")
    elif kind == "shots_swapped":
        p = os.path.join(d, "shots_A.json")
        s = L.loadj(p)
        s["pubs"][0], s["pubs"][1] = s["pubs"][1], s["pubs"][0]
        json.dump(s, open(p, "w"), indent=1)
    r, o = R.call(stub, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", expect=None, tag="run")
    filed = os.path.exists(os.path.join(ws, "publish", "commitments_A.txt"))
    return dict(group="C3", name=kind, run_exit=r["exit"], commitments_filed=filed,
                last=(o.strip().splitlines() or [""])[-1][:200], ok=r["exit"] != 0 and not filed)


# ============================================================================================ main
def jobs_list(groups):
    J = []
    if "C1" in groups:
        for job in ("A", "B"):
            for mode in ("edit", "recommit", "recommit_publish", "inputs", "kfg_lower"):
                J.append(("c1", (job, mode)))
    if "USG" in groups:
        for m in ("nan", "missing", "negative", "string", "noblock", "never"):
            J.append(("usage_probe", (m,)))
        for m in ("nan", "missing", "never"):
            J.append(("usage_pre", (m,)))
        for m in ("nan", "missing", "negative", "inf", "never", "overrun"):
            J.append(("usage_A", (m,)))
        for m in ("nan", "missing"):
            J.append(("usage_B", (m,)))
        J.append(("remaining", ()))
        J.append(("budget_inprocess", ()))
    if "AMB" in groups:
        J += [("amb_A", ("raise_after_accept", 0)), ("amb_A", ("raise_before_accept", 0)),
              ("amb_A", ("duplicate_on_submit", 0))]
        J += [("amb_A", ("duplicate_on_submit", r)) for r in range(1, 9)]
        J += [("amb_B_duplicate", ()), ("amb_P1", ())]
    if "CLO" in groups:
        J.append(("closeouts", ()))
    if "EXF" in groups:
        for n in ("A:swap_kats", "A:kf_independent", "B:swap_targets", "B:one_cell", "B:inconsistent_edit",
                  "B:no_refetch", "B:foreign_refetch"):
            J.append(("exf", (n,)))
    if "C3" in groups:
        for k in ("pycache", "pyc_top", "extra_file", "symlink", "member_modified", "shots_swapped"):
            J.append(("c3", (k,)))
    return J


FUN = dict(c1=c1_variant, usage_probe=usage_probe, usage_pre=usage_pre, usage_A=usage_A, usage_B=usage_B,
           remaining=remaining_variants, budget_inprocess=budget_inprocess, amb_A=amb_A,
           amb_B_duplicate=amb_B_duplicate, amb_P1=amb_P1, closeouts=closeouts, exf=exf, c3=c3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", default="C1,USG,AMB,CLO,EXF,C3")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="t5_branches")
    a = ap.parse_args()
    J = jobs_list(a.groups.split(","))
    t0 = time.time()
    res = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(FUN[f], *args): (f, args) for f, args in J}
        for fu in cf.as_completed(futs):
            f, args = futs[fu]
            try:
                r = fu.result()
            except BaseException as exc:
                r = dict(group=f, name=str(args), ok=False, error=f"{type(exc).__name__}: {exc}"[:400])
            for x in (r if isinstance(r, list) else [r]):
                res.append(x)
                print(f"[{'ok' if x.get('ok') else 'FAIL'}] {x.get('group')} {x.get('name')}", flush=True)
    summ = {}
    for r in res:
        s = summ.setdefault(r.get("group"), dict(n=0, ok=0))
        s["n"] += 1
        s["ok"] += int(bool(r.get("ok")))
    out = dict(time=L.now(), base=BASE, summary=summ, rows=sorted(res, key=lambda r: (str(r.get("group")),
                                                                                    str(r.get("name")))),
               seconds=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, f"{a.out}.json"))
    print(json.dumps(summ, indent=1), out["seconds"])


if __name__ == "__main__":
    main()
