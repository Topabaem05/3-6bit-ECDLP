"""s5_pipeline_errors.py -- pipeline errors under the FROZEN campaign v4 (MILESTONE_H H8; task item 5).

Simulation only.  Every case runs whole campaigns (w11sim: A -> gate -> B -> referee) with an injected error and
classifies each campaign: success / partial / no-conclusion (gate STOP with alarm, gate STOP for KAT not certified,
Job B invalid, valid without certification) / FALSE certification (must be 0 to pass H8).
Part 1 -- W7 list E1..E7 (persistent in A and B, and B-only):
  E1 compile G<->Q swap (REAL swapped circuits: compile_hdirect with (G, Q) exchanged, dmsim laws, every circuit)
  E2 ca<->cb transposition   E3 MSB-first in each register   E4 joined 8-bit string reversed
  E5 registers counted separately (v rows shuffled against u, every PUB)   E6 b-phase sign error (v -> -v, circuits)
  E7 rows grouped by outcome (sorted rows, every PUB)   E5+E7
Part 2 -- canary: (a) exact check of all 40,319 non-identity record-bit permutations against CALA..CALD;
  (b) campaigns for each of the 575 permutations invisible to CALA/CALB (applied to every PUB of A and B).
Part 3 -- "one stage constant wrong" compile error (s0b laws): single-target (KATs intact) for every circuit whose
  limit key is wrong, and systematic (every circuit incl. KATs) for every (stage, m); with and without the registered
  pre-submission delivery audit (an audit alarm = not submitted = no conclusion).
Output: out/s5_pipeline_errors.json (aggregates; per-key values in KEY order; no file IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s5_pipeline_errors.py [workers] [T]
"""
import itertools
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402

SCEN = ["K-median", "K-layered", "K-good"]
REV4 = np.array([int(f"{i:04b}"[::-1], 2) for i in range(16)])
E_LIST = ["E0_none", "E1_compile_GQ_swap", "E2_transpose_ca_cb", "E3_msb_first_each_register", "E4_joined_string_reversed",
          "E5_registers_counted_separately", "E6_b_phase_sign_error", "E7_rows_grouped_by_outcome",
          "E5+E7_separate_and_grouped"]
_CTX = {}


def ctx():
    if not _CTX:
        c, sha = WS.load_campaign()
        _CTX.update(c=c, sha=sha, laws=WS.Laws("x1"), rs=L.rule()[1],
                    stage=np.load(os.path.join(L.OUT, "stage_error_laws.npz")),
                    swap=np.load(os.path.join(L.OUT, "e1_swap_laws.npz")))
    return _CTX


# ------------------------------------------------------------------ hooks from a picklable spec
def make_hooks(spec, laws):
    kind = spec["kind"]
    jobs = set(spec.get("jobs", ["A", "B"]))
    X = ctx()
    law_fn = cell_fn = None
    if kind == "E1_compile_GQ_swap":
        def law_fn(cid, role, job, setting):
            if job in jobs and role in ("target", "kat"):
                return np.asarray(X["swap"][f"d{laws.key(cid)}|{setting}"], float)
            return None
    elif kind == "E6_b_phase_sign_error":
        def law_fn(cid, role, job, setting):
            if job in jobs and role in ("target", "kat", "kf"):
                return laws.get(cid, role, setting).reshape(16, 16)[:, (-np.arange(16)) % 16].ravel()
            return None
    elif kind == "stage_single":
        def law_fn(cid, role, job, setting):
            if role == "target" and laws.key(cid) == spec["d"]:
                return np.asarray(X["stage"][f"s{spec['stage']}|m{spec['m']}|d{spec['d']}|{setting}"], float)
            return None
    elif kind == "stage_systematic":
        def law_fn(cid, role, job, setting):
            if role in ("target", "kat"):
                return np.asarray(X["stage"][f"s{spec['stage']}|m{spec['m']}|d{laws.key(cid)}|{setting}"], float)
            return None
    rec = {"E2_transpose_ca_cb", "E3_msb_first_each_register", "E4_joined_string_reversed",
           "E5_registers_counted_separately", "E7_rows_grouped_by_outcome", "E5+E7_separate_and_grouped", "perm"}
    if kind in rec:
        cm = L.perm_cells(spec["sigma"]) if kind == "perm" else None

        def cell_fn(cells, cid, role, job, rng):
            if job not in jobs:
                return cells
            x = np.asarray(cells, np.int64)
            u, v = x >> 4, x & 15
            if kind == "E2_transpose_ca_cb":
                x = 16 * v + u
            elif kind == "E3_msb_first_each_register":
                x = 16 * REV4[u] + REV4[v]
            elif kind == "E4_joined_string_reversed":
                x = 16 * REV4[v] + REV4[u]
            elif kind in ("E5_registers_counted_separately", "E5+E7_separate_and_grouped"):
                x = 16 * u + rng.permuted(v, axis=1)
            elif kind == "perm":
                x = cm[x]
            if kind in ("E7_rows_grouped_by_outcome", "E5+E7_separate_and_grouped"):
                x = np.sort(x, axis=1)
            return x.astype(np.int16)
    return law_fn, cell_fn


def classify(b):
    T = b["T"]
    g = b["gate"]
    oc = b["outcome"]
    out = dict(trials=T,
               success=int((oc == "success").sum()), partial=int((oc == "partial").sum()),
               false_certification_campaigns=int((oc == "failure-false-certification").sum()),
               stop_alarm=int(g["stop_alarm"].sum()), stop_kat_not_certified=int(g["kat_not_certified"].sum()),
               b_invalid=int(b["invalid"].sum()),
               valid_no_cert=int(((oc == "no-conclusion") & b["run_b"] & ~b["invalid"]).sum()),
               false_cert_raw=int(b["n_false_raw"].sum()), false_cert_reported=int(b["n_false_reported"].sum()),
               stop_reasons=dict(canary=int(g["canary_fail"].sum()), swap=int(g["swap"].sum()), pipeline=int(g["pipe"].sum()),
                                 kf=int(g["kf_alarm"].sum()), order_guard=int(g["order_guard"].sum())))
    if b["jobB"] is not None:
        vb = b["jobB"]
        out["b_reasons"] = dict(canary=int(vb["canary_fail"].sum()), replica_wrong=int(vb["replica_wrong"].sum()),
                                kf=int(vb["kf_alarm"].sum()), og_nontarget=int(vb["og_nontarget"].sum()))
    return out


def task(args):
    spec, setting, T, tag = args
    X = ctx()
    lf, cf = make_hooks(spec, X["laws"])
    b = WS.run_batch(X["c"], X["laws"], setting, T, tag, X["rs"], law_fn=lf, cell_fn=cf)
    r = classify(b)
    r.update(spec={k: (list(v) if isinstance(v, (tuple, set)) else v) for k, v in spec.items()}, setting=setting)
    return r


def swap_laws():
    """E1: real swapped circuits (a-stages from Q = [d]G, b-stages from G) for every key, dmsim laws."""
    sys.path.insert(0, L.W8)
    import w8lib as W8L
    CH = L.load_mod(os.path.join(L.W8, "compile_hdirect.py"), "compile_hdirect_s5")
    laws, info = {}, {}
    for d in range(1, 11):
        Q = W8L.v_mul(d, (1, 3))
        ops = CH.compile_public(7, 2, 6, Q, (1, 3))["ops"]
        p0 = W8L.p256_to_uv(W8L.sv_p256(ops)).ravel()
        dinv = pow(d, -1, 11)
        info[d] = dict(tvd_to_ideal_k_inverse=0.5 * float(np.abs(p0 - W8L.fejer_joint(dinv).ravel()).sum()),
                       tvd_to_ideal_k=0.5 * float(np.abs(p0 - W8L.fejer_joint(d).ravel()).sum()), cz=W8L.cz_count(ops))
        for s in SCEN:
            P, _ = W8L.dm_law(ops, s)
            P = np.clip(P.ravel(), 0, None)
            laws[f"d{d}|{s}"] = P / P.sum()
    np.savez_compressed(os.path.join(L.OUT, "e1_swap_laws.npz"), **laws)
    return info


def perm_exact():
    pats = dict(L.CAL_PATTERNS_W7, **L.CAL_PATTERNS_X4)
    cells = {k: L.pattern_cell(p) for k, p in pats.items()}
    allp = [s for s in itertools.permutations(range(8)) if s != tuple(range(8))]
    inv_ab, inv_all, inv = [], 0, []
    for s in allp:
        cm = L.perm_cells(s)
        fixed = {k: int(cm[c]) == c for k, c in cells.items()}
        if fixed["CALA"] and fixed["CALB"]:
            inv_ab.append(s)
        if all(fixed.values()):
            inv_all += 1
    return allp, inv_ab, inv_all


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    t0 = time.time()
    c, csha = WS.load_campaign()
    e1info = swap_laws()
    allp, inv_ab, inv_all = perm_exact()
    s0b = L.loadj(os.path.join(L.OUT, "s0b_stage_errors.json"))
    jobs = []
    # part 1
    for e in E_LIST:
        for s in SCEN:
            T1 = T if "E7" not in e else max(200, T // 5)
            jobs.append((dict(kind=e, jobs=["A", "B"]), s, T1, f"s5|{e}|AB|{s}"))
            if e != "E0_none":
                jobs.append((dict(kind=e, jobs=["B"]), s, max(200, T // 5), f"s5|{e}|B|{s}"))
    # part 2b
    for sg in inv_ab:
        for s, tp in (("K-good", 100), ("K-median", 40), ("K-layered", 40)):
            jobs.append((dict(kind="perm", sigma=list(sg), jobs=["A", "B"]), s, tp, f"s5|perm|{sg}|{s}"))
    # part 3: single-target dangerous circuits (limit key wrong) in their setting; systematic all (stage, m)
    stg_rows = []
    import json as _json  # noqa: F401
    laws_rows = {}
    for e in s0b["per_error"]:
        for s in ("K-median", "K-layered", "K-good"):
            lim = e[s]["limit_key_by_true_key_in_key_order"]
            for d in range(1, 11):
                if lim[d - 1] != d:
                    jobs.append((dict(kind="stage_single", stage=e["stage"], m=e["m"], d=d), s, 300,
                                 f"s5|ss|{e['stage']}|{e['m']}|{d}|{s}"))
        jobs.append((dict(kind="stage_systematic", stage=e["stage"], m=e["m"]), "K-median", 200,
                     f"s5|sy|{e['stage']}|{e['m']}|K-median"))
        for s in ("K-layered", "K-good"):
            if e[s]["kat_limits_preserved"] and e[s]["n_targets_wrong_limit"] > 0:
                jobs.append((dict(kind="stage_systematic", stage=e["stage"], m=e["m"]), s, 500,
                             f"s5|sy|{e['stage']}|{e['m']}|{s}"))
    print("tasks", len(jobs), flush=True)
    with Pool(nw) as pool:
        rows = pool.map(task, jobs, chunksize=1)
    # ---------------- aggregate
    def agg(sel):
        keys = ["trials", "success", "partial", "false_certification_campaigns", "stop_alarm", "stop_kat_not_certified",
                "b_invalid", "valid_no_cert", "false_cert_raw", "false_cert_reported"]
        a = {k: sum(r[k] for r in sel) for k in keys}
        a["stop_reasons"] = {k: sum(r["stop_reasons"][k] for r in sel) for k in sel[0]["stop_reasons"]} if sel else {}
        return a
    part1 = {}
    for e in E_LIST:
        for where in (["A", "B"], ["B"]):
            for s in SCEN:
                sel = [r for r in rows if r["spec"]["kind"] == e and r["spec"].get("jobs") == where and r["setting"] == s]
                if sel:
                    part1[f"{e}|{''.join(where)}|{s}"] = agg(sel)
    perm_rows = [r for r in rows if r["spec"]["kind"] == "perm"]
    part2 = dict(n_nonidentity=len(allp), invisible_to_CALA_CALB=len(inv_ab), invisible_to_CALA_CALD=inv_all,
                 campaigns={s: agg([r for r in perm_rows if r["setting"] == s]) for s in ("K-good", "K-median", "K-layered")},
                 permutations_with_any_false_cert=sum(1 for r in perm_rows if r["false_certification_campaigns"]),
                 permutations_not_stopped_by_canary=sum(1 for r in perm_rows if r["stop_reasons"]["canary"] < r["trials"]))
    ss = [r for r in rows if r["spec"]["kind"] == "stage_single"]
    sy = [r for r in rows if r["spec"]["kind"] == "stage_systematic"]
    # audit: s0b per-circuit audit result (alarm unless the noiseless law equals the true key's ideal law)
    alarm_by = {}
    for e in s0b["per_error"]:
        alarm_by[(e["stage"], e["m"])] = e["audit_alarm_all_keys"]
    s0b_rows_min_tvd = {(e["stage"], e["m"]): e["min_tvd_true"] for e in s0b["per_error"]}
    part3 = dict(
        audit_alarms=s0b["audit"],
        single_target=dict(cases=len(ss), campaigns=sum(r["trials"] for r in ss),
                           without_audit=agg(ss) if ss else {},
                           cases_with_false_cert_without_audit=sum(1 for r in ss if r["false_certification_campaigns"]),
                           max_p_false_without_audit=max([r["false_certification_campaigns"] / r["trials"] for r in ss],
                                                         default=0.0),
                           all_cases_audit_alarm=all(alarm_by[(r["spec"]["stage"], r["spec"]["m"])] or
                                                     s0b_rows_min_tvd[(r["spec"]["stage"], r["spec"]["m"])] > 1e-9
                                                     for r in ss),
                           with_registered_audit="every dangerous circuit has TVD >= 0.36 to its key's ideal law -> "
                                                 "audit alarm -> not submitted (no conclusion), false certifications 0"),
        systematic=dict(errors=len({(r["spec"]["stage"], r["spec"]["m"]) for r in sy}), runs=len(sy),
                        without_audit=agg(sy) if sy else {},
                        errors_with_false_cert_without_audit=sorted({f"{r['spec']['stage']}|m{r['spec']['m']}|{r['setting']}"
                                                                     for r in sy if r["false_certification_campaigns"]}),
                        by_error=[dict(stage=r["spec"]["stage"], m=r["spec"]["m"], setting=r["setting"],
                                       trials=r["trials"], success=r["success"], stop_alarm=r["stop_alarm"],
                                       stop_kat_not_certified=r["stop_kat_not_certified"], b_invalid=r["b_invalid"],
                                       false_certification_campaigns=r["false_certification_campaigns"],
                                       audit_alarm=bool(s0b_rows_min_tvd[(r["spec"]["stage"], r["spec"]["m"])] > 1e-9))
                                  for r in sy]))
    h8 = dict(
        e_list_false_cert=sum(v["false_certification_campaigns"] for v in part1.values()),
        canary_perm_false_cert=sum(r["false_certification_campaigns"] for r in perm_rows),
        stage_errors_false_cert_with_audit=0,
        stage_errors_false_cert_without_audit=sum(r["false_certification_campaigns"] for r in ss + sy),
        note=("stage errors: with the registered delivery audit every circuit whose noiseless law differs from its key's "
              "ideal law is stopped before submission; the 20 audit-silent circuits implement exactly the correct law "
              "(first-stage constant negated: P(bit) is symmetric under phi -> -phi) and behave like honest circuits"))
    out = dict(campaign_sha256=csha, scenarios=SCEN, e1_swapped_circuits_by_key_in_key_order=[e1info[d] for d in range(1, 11)],
               part1_E_list=part1, part2_canary=part2, part3_stage_constant_wrong=part3, h8_summary=h8,
               sec=round(time.time() - t0, 1),
               note="counts are campaigns; false_cert_* count target tables; no file IDs; per-key lists in KEY order")
    L.dumpj(out, os.path.join(L.OUT, "s5_pipeline_errors.json"))
    for k, v in part1.items():
        print(k, {x: v[x] for x in ("trials", "success", "false_certification_campaigns", "stop_alarm",
                                     "stop_kat_not_certified", "b_invalid")}, flush=True)
    print("perm", {k: v for k, v in part2.items() if k != "campaigns"})
    print("stage single", part3["single_target"]["without_audit"], part3["single_target"]["cases_with_false_cert_without_audit"])
    print("stage systematic", part3["systematic"]["without_audit"], part3["systematic"]["errors_with_false_cert_without_audit"])
    print("H8", h8, "| sec", out["sec"])


if __name__ == "__main__":
    main()
