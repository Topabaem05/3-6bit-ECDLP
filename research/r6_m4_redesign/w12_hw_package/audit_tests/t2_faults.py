"""t2_faults.py -- fault injection at the ISA level and the per-job delivery audit's detection matrix.  Simulation only.

Faults are injected into ONE circuit at a time (target-only, KAT-only, KF-only, CAL-only), on the primary calibration
snapshot (seed 20261207) and its rank-1 T5 placement; the faulty ISA circuit is audited against the operator's
chosen placement and the pinned delivered circuit.

Families (per circuit; "ISA" = edit of the transpiled O1 circuit, "compile" = buggy compile then transpile):
  ISA      drop_reset k (8)            conditional reset after measurement k removed
  ISA      phase_sign / phase_drop / phase_wrongbit / phase_wrongreg   one phase correction wrong
  ISA      clbit_perm (16)             consistent relabelling of two record bits (within ca, within cb, ca[i]<->cb[i])
  ISA      meas_swap (16)              the record targets of two measurements swapped (conditions unchanged)
  ISA      reg_swap (1)                a/b register roles swapped (ca <-> cb)
  ISA      drop_cz (3; KF 8)           one CZ removed
  ISA      stray_x (1)                 an X on a register qubit before the cb[0] measurement (positive control)
  ISA      cal_pattern (8, CAL only)   an extra X before measurement k (pattern bit k flipped)
  compile  stage_const                 stage s uses [m]C_s: every law-identical (s, m) of the 72 + 2 random m per stage
  compile  gq_swap (1)                 compile_public(G <-> Q)
  compile  regplace_alt (1)            whole circuit on the second-best register placement (consistent)
  compile  regplace_mixed (2)          one stage's block taken from another register placement
  compile  kf_variant (KF: kf0, kfsym, kick3, realb)
  place    place_rank2 / place_automorphism / place_routing / place_no_initial_layout
           (+ group placement_extra: place_other_hub = best admissible placement with another hub, all 17 circuits)
Ground truth (X1's w8lib simulator on the faulty program, read-only): law changed?  noiseless rule-S v3 limit key
wrong?  product law broken (KF)?  pattern cell lost (CAL)?
Groups (each run stays below ~15 min): prescreen | targets_a (keys 1-3) | targets_b (4-6) | targets_c (7-10) |\n        others (KAT, KF, CAL)
Output: out/t2_<group>.json (aggregates + rows by role/key/family; no file IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t2_faults.py <group> [workers]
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
import hwmodel as H  # noqa: E402
import isa_audit as A  # noqa: E402
import runner as RN  # noqa: E402

SEED = 20261207
STAGES = ["a0", "a1", "a2", "a3", "b0", "b1", "b2", "b3"]
CHUNK = 15


# ============================================================================================== prescreen
def prescreen_one(d):
    """All 72 one-stage-constant errors of key d: law-identical?  noiseless limit key?  (X1 simulator)"""
    CH = C.compiler()
    W = RN.w8lib()
    rs = C.rule_s()
    truth = [e for e in RN.circuits().values() if e["role"] == "target" and e["key"] == d][0]
    P0 = W.p256_to_uv(W.sv_p256(CH.compile_public(7, 2, 6, RN.G, truth["Q"])["ops"])).ravel()
    rows = []
    for s in range(8):
        for m in range(2, 11):
            ops = F.stage_const_ops(CH, RN.G, truth["Q"], s, m)
            P = W.p256_to_uv(W.sv_p256(ops)).ravel()
            lim = int(np.argmax(rs.f @ P)) + 1
            tv = {k: A.tvd(P, A.ideal_key_law(k)) for k in range(1, 11)}
            k2 = min(tv, key=tv.get)
            rows.append(dict(d=d, stage=STAGES[s], s=s, m=m, law_identical=bool(A.tvd(P, P0) <= 1e-9),
                             tvd_true=float(A.tvd(P, P0)), limit_key=lim, wrong_limit=bool(lim != d),
                             other_key_exact=bool(k2 != d and tv[k2] < 1e-9)))
    return rows


def prescreen(nw):
    with Pool(nw) as pool:
        rr = pool.map(prescreen_one, range(1, 11))
    rows = [x for r in rr for x in r]
    rng = np.random.default_rng(C.seed_of("t2|stage_const"))
    sel = {}
    for d in range(1, 11):
        mine = [r for r in rows if r["d"] == d]
        pick = [(r["s"], r["m"]) for r in mine if r["law_identical"]]
        for s in range(8):
            cands = [r["m"] for r in mine if r["s"] == s and not r["law_identical"]]
            for m in rng.choice(cands, size=min(2, len(cands)), replace=False).tolist():
                pick.append((s, int(m)))
        sel[str(d)] = sorted(set(pick))
    out = dict(n=len(rows), law_identical=sum(r["law_identical"] for r in rows),
               law_identical_cases=sorted({(r["stage"], r["m"]) for r in rows if r["law_identical"]}),
               law_identical_by_key_in_key_order=[sum(r["law_identical"] for r in rows if r["d"] == d) for d in range(1, 11)],
               noiseless_wrong_limit=sum(r["wrong_limit"] for r in rows),
               other_key_exact=sum(r["other_key_exact"] for r in rows),
               min_tvd_law_changing=min(r["tvd_true"] for r in rows if not r["law_identical"]),
               selection_by_key=sel, n_selected=sum(len(v) for v in sel.values()),
               note="key-indexed (no file IDs); X1 w8lib simulator; selection = all law-identical + 2 random m per stage")
    C.dumpj(out, os.path.join(C.OUT, "t2_prescreen.json"))
    print({k: v for k, v in out.items() if k != "selection_by_key"})


# ============================================================================================== variants
FULL_TARGET_KEYS = (1, 5, 10)      # full enumeration (1 and 10 are self-inverse keys); seeded subsets elsewhere


def variant_specs(name, sel):
    e = RN.circuits()[name]
    role = e["role"]
    full = role in ("kf", "cal") or (role == "target" and e["key"] in FULL_TARGET_KEYS)
    rng = np.random.default_rng(C.seed_of(f"t2|specs|{name}"))

    def sub(lst, k):
        if full or len(lst) <= k:
            return lst
        idx = sorted(rng.choice(len(lst), size=k, replace=False).tolist())
        return [lst[i] for i in idx]
    specs = []
    if role in ("target", "kat", "kf"):
        specs += sub([("drop_reset", dict(k=k)) for k in range(8)], 4)
        for mode in ("sign", "drop"):
            specs += sub([(f"phase_{mode}", dict(j=j, mode=mode)) for j in range(12)], 4)
        for mode, k in (("wrongbit", 3), ("wrongreg", 3)):
            js = range(12) if mode == "wrongbit" else range(6, 12)        # wrongreg applies to b-corrections
            specs += sub([(f"phase_{mode}", dict(j=j, mode=mode)) for j in js
                          if mode != "wrongbit" or j not in (0, 6)], k)  # wrongbit needs two earlier bits
    if role == "cal":
        specs += [("drop_reset", dict(k=k)) for k in range(8)]
        specs += [("cal_pattern", dict(k=k)) for k in range(8)]
    pairs = [(("ca", i), ("ca", j)) for i in range(4) for j in range(i + 1, 4)]
    pairs += [(("cb", i), ("cb", j)) for i in range(4) for j in range(i + 1, 4)]
    pairs += [(("ca", i), ("cb", i)) for i in range(4)]
    specs += sub([("clbit_perm", dict(a=a, b=b)) for a, b in pairs], 4)
    specs += sub([("meas_swap", dict(a=a, b=b)) for a, b in pairs], 4)
    specs += [("reg_swap", {})]
    if role in ("target", "kat"):
        specs += [("drop_cz", dict(j=j)) for j in (0, 1, 2)]
        specs += [("stray_x", {})]
        specs += [("stage_const", dict(s=s, m=m)) for s, m in sel[str(e["key"])]]
        specs += [("gq_swap", {}), ("regplace_alt", dict(rank=1))]
        specs += [("regplace_mixed", dict(stage=s, rank=1)) for s in (1, 5)]
    if role == "kf":
        specs += [("drop_cz", dict(j=j)) for j in (0, 3, 17, 60, 101, 160, 222, 300)]
        specs += [("stray_x", {})]
        specs += [("kf_variant", dict(kind=k)) for k in ("kf0", "kfsym", "kick3", "realb")]
    specs += [("place_rank2", {}), ("place_no_initial_layout", {})]
    if role != "cal":
        specs += [("place_automorphism", {}), ("place_routing", {})]
    return specs


def _meas_index(bitkey):
    return bitkey[1] + (4 if bitkey[0] == "cb" else 0)


def build_variant(name, fam, par, si, phys, base_prog):
    """-> (text, program or None, applied, note, transpile_s)."""
    e = RN.circuits()[name]
    ctrl = phys[1]
    CH = C.compiler()
    if fam == "drop_reset":
        p, ok, note = F.drop_reset(base_prog, par["k"])
    elif fam.startswith("phase_"):
        p, ok, note = F.phase_fault(base_prog, par["j"], par["mode"], ctrl)
    elif fam == "cal_pattern":
        p, ok, note = F.insert_x_before_measure(base_prog, par["k"], ctrl)
    elif fam == "clbit_perm":
        a, b = tuple(par["a"]), tuple(par["b"])
        p, ok, note = F.clbit_perm(base_prog, {a: b, b: a})
    elif fam == "meas_swap":
        p, ok, note = F.meas_swap(base_prog, _meas_index(par["a"]), _meas_index(par["b"]))
    elif fam == "reg_swap":
        p, ok, note = F.reg_swap(base_prog)
    elif fam == "drop_cz":
        p, ok, note = F.drop_cz(base_prog, par["j"])
    elif fam == "stray_x":
        p, ok, note = F.x_on_register(base_prog, 0, phys, 4)
    else:
        p = None
    if p is not None:
        return A.emit_qasm3(p), p, ok, note, None
    # compile-level and placement faults
    if fam == "stage_const":
        ops = F.stage_const_ops(CH, RN.G, e["Q"], par["s"], par["m"])
    elif fam == "gq_swap":
        ops = F.gq_swap_ops(CH, RN.G, e["Q"])
    elif fam == "regplace_alt":
        ops = F.regplace_ops(CH, RN.G, e["Q"], rank=par["rank"])
    elif fam == "regplace_mixed":
        ops = F.regplace_ops(CH, RN.G, e["Q"], rank=par["rank"], mixed_stage=par["stage"])
    elif fam == "kf_variant":
        KB = C.kf_builder()
        other = [x for x in RN.circuits().values() if x["role"] == "target" and x["key"] == 7][0]
        if par["kind"] == "realb":
            tops = CH.compile_public(7, 2, 6, RN.G, other["Q"])["ops"]
            blk = F._blocks_of(tops)
            if len(blk) != 8 or CH.assemble(blk[:4], blk[4:]) != tops:
                return None, None, False, "block split failed", None
        ops = F.kf_variant_ops(KB, CH, par["kind"], RN.G, other["Q"])
    else:
        ops = None
    if ops is not None:
        isa, txt, dt, same = RN.transpile_ops(ops, si, phys, 1, 11)
        if not same:
            raise RuntimeError("direct circuit differs from the W8 emitter text")
        return txt, None, True, fam, dt
    # placement
    if fam == "place_rank2":
        alt = si["ranked"][1]["phys"]
        isa, txt, dt, _ = RN.transpile_variant(name, si, alt, 1, 11)
        return txt, None, True, "transpiled onto the rank-2 placement", dt
    if fam == "place_other_hub":
        alt = [r["phys"] for r in si["ranked"] if r["phys"][1] != phys[1]][0]
        isa, txt, dt, _ = RN.transpile_variant(name, si, alt, 1, 11)
        return txt, None, True, "best admissible placement with another hub qubit", dt
    if fam == "place_automorphism":
        alt = [phys[2], phys[1], phys[0], phys[3], phys[4]]
        isa, txt, dt, _ = RN.transpile_variant(name, si, alt, 1, 11)
        return txt, None, True, "local leaves 0 <-> 2 swapped", dt
    if fam == "place_routing":
        adj = {}
        for a, b in si["cal"]["edges"]:
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        hub = phys[1]
        d2 = sorted({y for x in adj[hub] for y in adj[x]} - adj[hub] - {hub} - set(phys))
        if not d2:
            return None, None, False, "no distance-2 qubit", None
        alt = [phys[0], phys[1], d2[0], phys[3], phys[4]]
        isa, txt, dt, _ = RN.transpile_variant(name, si, alt, 1, 11, routing_method="sabre")
        return txt, None, True, "local 2 placed at distance 2 from the hub (routing)", dt
    if fam == "place_no_initial_layout":
        isa, txt, dt, _ = RN.transpile_variant(name, si, phys, 1, 11, use_initial_layout=False)
        return txt, None, True, "transpiled without initial_layout", dt
    raise ValueError(fam)


def task(args):
    name, specs = args
    cfg = A.load_config()
    reg = C.registered_audit()
    e = RN.circuits()[name]
    si = RN.snapshot(SEED)
    phys = si["ranked"][0]["phys"]
    isa, base_txt, _, _ = RN.transpile_variant(name, si, phys, 1, 11)
    base_prog = A.parse_qasm3(base_txt)
    rows = []
    for fam, par in specs:
        try:
            txt, prog, applied, note, dt = build_variant(name, fam, par, si, phys, base_prog)
        except KeyError as ex:            # compile-level fault not compilable with the library
            rows.append(dict(family=fam, params=par, role=e["role"], key=e["key"], applied=False,
                             note=f"not compilable: {ex}"[:120]))
            continue
        except Exception as ex:           # noqa: BLE001  (recorded as an error row, never silently dropped)
            rows.append(dict(family=fam, params=par, role=e["role"], key=e["key"], applied=False,
                             error=f"{type(ex).__name__}: {ex}"[:200]))
            continue
        if not applied or txt is None:
            rows.append(dict(family=fam, params=par, role=e["role"], key=e["key"], applied=False, note=note))
            continue
        try:
            same_as_base = A.programs_equal(prog if prog is not None else A.parse_qasm3(txt), base_prog)
        except A.AuditError:
            same_as_base = False
        if same_as_base:
            rows.append(dict(family=fam, params=par, role=e["role"], key=e["key"], applied=False,
                             note="ISA identical to the baseline (no fault present)"))
            continue
        try:
            r = RN.run_audit(txt, name, phys, cfg, reg, e, prog)
        except Exception as ex:           # noqa: BLE001
            rows.append(dict(family=fam, params=par, role=e["role"], key=e["key"], applied=False,
                             error=f"audit {type(ex).__name__}: {ex}"[:200]))
            continue
        r.update(family=fam, params=par, role=e["role"], key=e["key"], applied=True, note=note, transpile_s=dt)
        if e["role"] == "cal":      # what the registered tool would say if the referee passed CAL with key None
            try:
                rn = reg.audit_qasm_text(txt, None)
                r["registered_with_key_none_ok"] = bool(rn["ok"])
            except Exception as ex:     # noqa: BLE001
                r["registered_with_key_none_ok"] = False
                r["registered_with_key_none_error"] = str(ex)[:120]
        rows.append(r)
    return rows


def main():
    group = sys.argv[1]
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    t0 = time.time()
    if group == "prescreen":
        prescreen(nw)
        return
    sel = C.loadj(os.path.join(C.OUT, "t2_prescreen.json"))["selection_by_key"]
    if group == "targets_a":
        nms = [n for n in RN.names(["target"]) if RN.circuits()[n]["key"] <= 3]
    elif group == "targets_b":
        nms = [n for n in RN.names(["target"]) if 4 <= RN.circuits()[n]["key"] <= 6]
    elif group == "targets_c":
        nms = [n for n in RN.names(["target"]) if RN.circuits()[n]["key"] >= 7]
    elif group == "others":
        nms = RN.names(["kat", "kf", "cal"])
    elif group == "placement_extra":
        nms = RN.names()
    else:
        raise SystemExit("unknown group")
    tasks = []
    for n in nms:
        sp = [("place_other_hub", {})] if group == "placement_extra" else variant_specs(n, sel)
        tasks += [(n, sp[i:i + CHUNK]) for i in range(0, len(sp), CHUNK)]
    rows = []
    with Pool(nw) as pool:
        for k, rr in enumerate(pool.imap_unordered(task, tasks)):
            rows += rr
            print(f"{k + 1}/{len(tasks)} tasks, {len(rows)} rows, {time.time() - t0:.0f} s", flush=True)
    out = dict(group=group, snapshot=SEED, placement=RN.snapshot(SEED)["ranked"][0]["phys"], n_rows=len(rows),
               rows=rows, note="rows keyed by role / key / family (no file IDs)", sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, f"t2_{group}.json"))
    app = [r for r in rows if r.get("applied")]
    print("applied", len(app), "law_changed", sum(bool(r["gt"].get("law_changed")) for r in app),
          "registered alarms", sum(r["alarm_registered"] for r in app),
          "hardened alarms", sum(not r["ok_required"] for r in app), "sec", out["sec"])


if __name__ == "__main__":
    main()
