"""t1_baseline_benign.py -- registered + hardened ISA audit on correctly transpiled circuits and on BENIGN variations
(false-alarm test).  Simulation only.

Snapshots: 5 random calibration snapshots of the synthetic 156-qubit heavy-hex backend (seeds below); placement =
rank 1 of the T5 rule on that snapshot.  For each of the 17 circuits (10 targets, 2 KATs, KF, CALA..CALD):
  every snapshot : optimization_level 0 and 1 (in protocol), seed 11
  snapshots 1-2  : optimization_level 2 and 3 (OUT of protocol: law-preserving but the CZ count may change)
  snapshot 1     : O1 with transpiler seeds 12, 13; routing_method default / sabre / none (the values qiskit allows with control flow);
                   export fidelity (the dumps text describes exactly the submitted circuit object; own-emitter round
                   trip gives the same audit); identity ISA edits (x;x pairs, sx^4, rz split, rz + 4 pi, rz + 2 pi,
                   rz(0), id, x -> sx sx, barriers, delays, cb declared before ca) and one out-of-protocol edit
                   (cz;cz identity pair).
Output: out/t1_baseline_benign.json (aggregates; no IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t1_baseline_benign.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import common as C  # noqa: E402
import faults as F  # noqa: E402
import isa_audit as A  # noqa: E402
import runner as RN  # noqa: E402

SNAP_SEEDS = [20261207, 1101, 2202, 3303, 4404]


def task(args):
    seed, name, primary, deep = args
    cfg = A.load_config()
    reg = C.registered_audit()
    e = RN.circuits()[name]
    si = RN.snapshot(seed)
    phys = si["ranked"][0]["phys"]
    rows = []

    def add(family, variant, txt, level=None, prog=None, extra=None, t_tr=None):
        try:
            r = RN.run_audit(txt, name, phys, cfg, reg, e, prog)
        except Exception as ex:      # noqa: BLE001  (recorded, never silently dropped)
            rows.append(dict(family=family, variant=variant, role=e["role"], key=e["key"], snapshot=seed,
                             error=f"{type(ex).__name__}: {ex}"[:200]))
            return
        r.update(family=family, variant=variant, role=e["role"], key=e["key"], snapshot=seed, level=level,
                 transpile_s=t_tr)
        if extra:
            r.update(extra)
        rows.append(r)

    levels = [0, 1] + ([2, 3] if deep else [])
    base_isa = base_txt = None
    for lv in levels:
        isa, txt, ttr, tdump = RN.transpile_variant(name, si, phys, lv, 11)
        fam = "in_protocol_transpile" if lv in (0, 1) else "out_of_protocol_transpile"
        ops = dict(isa.count_ops())
        add(fam, f"O{lv}", txt, lv, extra=dict(count_ops={k: int(v) for k, v in ops.items()}, dumps_s=tdump),
            t_tr=ttr)
        if lv == 1:
            base_isa, base_txt = isa, txt
    if primary:
        for s in (12, 13):
            isa, txt, ttr, _ = RN.transpile_variant(name, si, phys, 1, s)
            add("in_protocol_transpile", f"O1_seed{s}", txt, 1, t_tr=ttr)
        for rm in ("default", "sabre", "none"):
            isa, txt, ttr, _ = RN.transpile_variant(name, si, phys, 1, 11, routing_method=rm)
            add("in_protocol_transpile", f"O1_routing_{rm}", txt, 1, t_tr=ttr)
        # export fidelity
        p_obj = A.from_qiskit(base_isa)
        p_txt = A.parse_qasm3(base_txt)
        fid = A.programs_equal(p_obj, p_txt)
        em = A.emit_qasm3(p_txt)
        add("export_fidelity", "own_emitter_roundtrip", em, 1, prog=A.parse_qasm3(em),
            extra=dict(object_equals_dumps_text=bool(fid)))
        rng = np.random.default_rng(C.seed_of(f"t1|{name}"))
        for kind in F.BENIGN_IN_PROTOCOL + F.BENIGN_OUT_OF_PROTOCOL:
            try:
                p2, applied, note = F.benign(p_txt, kind, phys, rng)
            except Exception as ex:      # noqa: BLE001
                rows.append(dict(family="benign_isa_edit", variant=kind, role=e["role"], key=e["key"], snapshot=seed,
                                 error=f"generator {type(ex).__name__}: {ex}"[:200]))
                continue
            if not applied:
                continue
            fam = "benign_isa_edit" if kind in F.BENIGN_IN_PROTOCOL else "out_of_protocol_edit"
            add(fam, kind, A.emit_qasm3(p2), 1, prog=p2, extra=dict(applied=applied))
    return dict(seed=seed, role=e["role"], key=e["key"], rows=rows)


def summarize(rows, by=("family", "variant")):
    out = {}
    for r in rows:
        k = "|".join(str(r[b]) for b in by)
        s = out.setdefault(k, dict(n=0, registered_alarm=0, registered_applicable=0, hardened_alarm=0,
                                   cz_rule_alarm=0, law_changed=0, check_fail={}))
        s["n"] += 1
        s["registered_applicable"] += "R_registered" in r["checks"]
        s["registered_alarm"] += bool(r["alarm_registered"])
        s["hardened_alarm"] += not r["ok_required"]
        s["cz_rule_alarm"] += bool(r["alarm_cz_rule"])
        s["law_changed"] += bool(r["gt"].get("law_changed"))
        for c, v in r["checks"].items():
            if not v:
                s["check_fail"][c] = s["check_fail"].get(c, 0) + 1
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    nm = RN.names()
    tasks = [(s, n, i == 0, i < 2) for i, s in enumerate(SNAP_SEEDS) for n in nm]
    # heavy (primary) tasks first
    tasks.sort(key=lambda t: (not t[2], not t[3]))
    res = []
    with Pool(nw) as pool:
        for k, r in enumerate(pool.imap_unordered(task, tasks)):
            res.append(r)
            if (k + 1) % 10 == 0:
                print(f"{k + 1}/{len(tasks)} tasks, {time.time() - t0:.0f} s", flush=True)
    errs = [x for r in res for x in r["rows"] if "error" in x]
    rows = [x for r in res for x in r["rows"] if "error" not in x]
    snaps = []
    for s in SNAP_SEEDS:
        si = RN.snapshot(s)
        snaps.append(dict(seed=s, n_t5_embeddings=si["n_emb"], excluded=si["excl"], n_admissible=len(si["ranked"]),
                          chosen_placement_local0to4=si["ranked"][0]["phys"], chosen_score=si["ranked"][0]["score"],
                          rank2_placement=si["ranked"][1]["phys"], faulty_qubits=si["snap"]["faulty_qubits"],
                          faulty_edges=si["snap"]["faulty_edges"], n_edges=len(si["snap"]["edges"])))
    inprot = [r for r in rows if r["family"] in ("in_protocol_transpile", "benign_isa_edit", "export_fidelity")]
    outprot = [r for r in rows if r["family"] in ("out_of_protocol_transpile", "out_of_protocol_edit")]
    law_dev = [r["tvd_pinned"] for r in rows if r["tvd_pinned"] is not None]
    third = [r["gt"]["own_vs_third_tvd"] for r in rows if r["gt"].get("own_vs_third_tvd") is not None]
    reg_vals = [r["reg"]["value"] for r in inprot if r["reg"].get("value") is not None]
    out = dict(
        purpose="registered + hardened ISA audit on correct transpilations and benign variations (false alarms)",
        snapshots=snaps,
        n_rows=len(rows),
        in_protocol=dict(n=len(inprot), registered_applicable=sum("R_registered" in r["checks"] for r in inprot),
                         registered_false_alarms=sum(r["alarm_registered"] for r in inprot),
                         hardened_false_alarms=sum(not r["ok_required"] for r in inprot),
                         cz_rule_false_alarms=sum(r["alarm_cz_rule"] for r in inprot),
                         law_changed=sum(bool(r["gt"].get("law_changed")) for r in inprot),
                         max_registered_tvd=max(reg_vals) if reg_vals else None),
        out_of_protocol=dict(n=len(outprot), registered_alarms=sum(r["alarm_registered"] for r in outprot),
                             hardened_alarms=sum(not r["ok_required"] for r in outprot),
                             cz_rule_alarms=sum(r["alarm_cz_rule"] for r in outprot),
                             law_changed=sum(bool(r["gt"].get("law_changed")) for r in outprot)),
        export_fidelity=dict(object_equals_dumps_text=sum(r.get("object_equals_dumps_text", False) for r in rows
                                                          if r["family"] == "export_fidelity"),
                             n=sum(r["family"] == "export_fidelity" for r in rows)),
        max_tvd_isa_vs_pinned=max(law_dev) if law_dev else None,
        max_own_vs_third_simulator_tvd=max(third) if third else None,
        by_variant=summarize(rows),
        by_variant_and_role=summarize(rows, ("family", "variant", "role")),
        cz_change_out_of_protocol=sorted({(r["role"], r["variant"], r["n_cz"]) for r in outprot
                                          if r["alarm_cz_rule"]}, key=str)[:0],
        timing=dict(
            registered_s_by_role={ro: C.stats([r["timing"]["registered_s"] for r in rows if r["role"] == ro
                                               and "R_registered" in r["checks"]]) for ro in ("target", "kat", "kf")},
            own_s_by_role={ro: C.stats([r["timing"]["own_s"] for r in rows if r["role"] == ro])
                           for ro in ("target", "kat", "kf", "cal")},
            transpile_s_by_level={lv: C.stats([r["transpile_s"] for r in rows if r["level"] == lv
                                               and r.get("transpile_s") is not None]) for lv in (0, 1, 2, 3)},
            isa_ops_O1={ro: C.stats([sum(r["count_ops"].values()) for r in rows if r["role"] == ro
                                     and r["variant"] == "O1" and "count_ops" in r]) for ro in ("target", "kat", "kf", "cal")}),
        errors=errs,
        note="no file IDs; rows aggregated by family / variant / role; synthetic backend, not ibm_kingston",
        sec=round(time.time() - t0, 1))
    # per-role CZ change summary of out-of-protocol variants (counts only)
    chg = {}
    for r in outprot:
        if r["alarm_cz_rule"]:
            k = f"{r['variant']}|{r['role']}"
            chg[k] = chg.get(k, 0) + 1
    out["out_of_protocol_cz_rule_alarms_by_variant_role"] = chg
    C.dumpj(out, os.path.join(C.OUT, "t1_baseline_benign.json"))
    C.dumpj(dict(rows=[{k: v for k, v in r.items() if k not in ("count_ops",)} for r in rows]),
            os.path.join(C.OUT, "t1_rows.json"))
    print("in protocol", out["in_protocol"], "\nout of protocol", out["out_of_protocol"], "\nexport", out["export_fidelity"],
          "\nsec", out["sec"])


if __name__ == "__main__":
    main()
