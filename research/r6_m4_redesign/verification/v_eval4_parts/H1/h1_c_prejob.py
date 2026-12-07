"""h1_c_prejob.py -- V-eval4 / H1 part C: are the v4.1 calibration PRE-JOB circuits (KF0, CALZ, CALT, CALZXT) correct?

Own code; producer modules are used only as objects of comparison (read-only, no bytecode written).
  C1  registration block: IDs / order / shots 2,048 / expected cells; every circuit file sha256 = block sha256 = pin;
      package rehearsal copies (package/guide/calib) differ only in comment lines
  C2  parse (own == qiskit), placement (only T5 qubits, KF0 on $2 $3 $4 $16, CAL on $3 [+ $2 $4 $16 for CALZXT]),
      CZ only on T5 edges and touching the control, measurements only on the control, record order ca[0..3] cb[0..3]
  C3  CAL circuits = this verifier's own construction from the definition (cycle i: x if p_i = 1; measure -> bit i;
      if (bit) x), CALZXT = x on the control's T5 neighbours first; the same construction reproduces the pinned rev-1
      CALA..CALD from their registered patterns (template consistency)
  C4  KF0 = delivered KF with exactly the four b-stage kick rz(alpha) gates removed (op-level diff); every KF0 block is
      a global phase x identity on all 32 basis states (own unitary + qiskit Operator); 330 CZ, per-stage CZ / x counts
      equal to KF
  C5  noiseless laws by three paths: point masses on the registered expected cells (KF0 0, CALZ 0, CALT 85, CALZXT 0)
  C6  record layout <-> rules: own per-cell statistics == prejob_v41 STATS vectors (all 256 cells); deterministic fault
      injection in this verifier's simulator (non-QND flips after a measurement, sticky control) lands on the cycles
      the rules count; synthetic exports through the registered prejob_v41.evaluate: noiseless -> START,
      faults above threshold -> DO_NOT_START with the right reason
  C7  the circuits the threshold simulation used (p1_prejob.circuit_ops, vendored physlib = kf_gap/physics/physlib.py)
      are op-identical to the registered files
  C8  transpile (qiskit, generic heavy-hex rows 0-1 of a Heron-r2-like map with the T5 edges, optimization_level 0 and
      1, qubits_initially_zero=False, fixed layout): CZ count kept, native ops, noiseless law of the ISA circuit
      unchanged; CALZXT keeps its neighbour X gates
Output: out/h1_c_prejob.json
"""
import base64
import hashlib
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import h1lib as L  # noqa: E402

t0 = time.time()
TOL = 1e-12
reg = L.loadj(L.REG_V41)
sha_start = L.sha256_file(L.REG_V41)
blk = reg["calibration_prejob"]
man = L.loadj(L.rp("w8_hdirect/qasm/manifest.json"))
PHYS = man["design"]["physical_qubits_local0to4"]
CTRL = PHYS.index(man["design"]["control_physical"])
T5_EDGES_PHYS = {(2, 3), (3, 4), (3, 16), (16, 23)}
EDGES = {tuple(sorted((PHYS.index(a), PHYS.index(b)))) for a, b in T5_EDGES_PHYS}
NEIGH = sorted(set(a for e in EDGES for a in e if CTRL in e) - {CTRL})          # locals adjacent to the control
out = dict(part="C pre-job circuits", reg_v41_sha256_start=sha_start, control_local=CTRL,
           control_neighbours_phys=[PHYS[q] for q in NEIGH])
PATTERNS = {"CALZ": "00000000", "CALT": "10101010", "CALZXT": "00000000"}


def own_cell(pattern):
    b = [int(c) for c in pattern]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def own_cal_ops(pattern, neighbours=False):
    ops = [("x", q) for q in NEIGH] if neighbours else []
    for i, ch in enumerate(pattern):
        key = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", CTRL))
        ops.append(("measure", CTRL, key))
        ops.append(("if", key, [("x", CTRL)]))
    return ops


def body(text):
    return [ln for ln in text.splitlines() if not ln.strip().startswith("//")]


# ---------------------------------------------------------------- C1
ids = [p["id"] for p in blk["pubs"]]
c1 = dict(ids=ids, ids_ok=ids == ["KF0", "CALZ", "CALT", "CALZXT"], shots=[p["shots"] for p in blk["pubs"]],
          shots_ok=all(int(p["shots"]) == 2048 for p in blk["pubs"]), job_name=blk["job_name"],
          outside_campaign=blk["outside_campaign"] and all(i not in [q["id"] for j in reg["jobs"] for q in j["pubs"]]
                                                           for i in ids), files={})
texts = {}
for p in blk["pubs"]:
    path = L.rp(p["circuit"])
    texts[p["id"]] = open(path).read()
    h = L.sha256_file(path)
    pk = L.rp(os.path.join("w13_campaign_v4_1/package/guide/calib", p["id"] + ".qasm"))
    c1["files"][p["id"]] = dict(file=p["circuit"], sha_ok=h == p["sha256"], pin_ok=reg["pins"].get(p["circuit"]) == h,
                                expected_cell=p["expected_cell"],
                                package_copy_sha_equal=os.path.exists(pk) and L.sha256_file(pk) == h,
                                package_copy_body_equal=os.path.exists(pk) and body(open(pk).read()) == body(texts[p["id"]]))
c1["module_pin_ok"] = reg["pins"].get(blk["module_file"]) == blk["module_sha256"] == L.sha256_file(L.rp(blk["module_file"]))
c1["expected_cells_own"] = {"KF0": 0, **{k: own_cell(v) for k, v in PATTERNS.items()}}
c1["expected_cells_ok"] = all(c1["expected_cells_own"][p["id"]] == int(p["expected_cell"]) for p in blk["pubs"])
out["C1"] = c1

# ---------------------------------------------------------------- C2 / C3 / C5
ops = {}
c2, c5 = {}, {}
for cid, text in texts.items():
    oo, info = L.parse_qasm_own(text, PHYS)
    oq, _ = L.parse_qasm_qiskit(text, PHYS)
    ops[cid] = oo
    flat = []

    def walk(lst, cond):
        for o in lst:
            if o[0] == "if":
                walk(o[2], o[1])
            else:
                flat.append((o, cond))
    walk(oo, None)
    czs = [o for o, _ in flat if o[0] == "cz"]
    meas = [o for o, _ in flat if o[0] == "measure"]
    c2[cid] = dict(parse_equal=L.ops_equal(oo, oq, 1e-15), used_phys=info["used_phys"], n_cz=len(czs),
                   cz_on_t5_edges=all(tuple(sorted(o[1:3])) in EDGES for o in czs),
                   cz_touch_control=all(CTRL in o[1:3] for o in czs),
                   meas_on_control=all(o[1] == CTRL for o in meas), n_meas=len(meas),
                   record_order_ok=[o[2] for o in meas] == [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)],
                   cond_on_control=all(o[1] == CTRL for o, c in flat if c is not None),
                   registers=info["registers"])
    la, pa = L.sim_branch(oo)
    lb, _ = L.sim_branch(oq)
    lc = L.sim_deferred_qiskit(oq)
    exp = next(int(p["expected_cell"]) for p in blk["pubs"] if p["id"] == cid)
    pm = L.point_mass(exp)
    c5[cid] = dict(expected_cell=exp, tvd_paths=[L.tvd(x, pm) for x in (la, lb, lc)],
                   modal=int(np.argmax(la)), ok=max(L.tvd(x, pm) for x in (la, lb, lc)) <= TOL)
out["C2"] = c2
c3 = {cid: L.ops_equal(ops[cid], own_cal_ops(pat, cid == "CALZXT"), 0.0) for cid, pat in PATTERNS.items()}
c3_rev1 = {}
for cid, pat in reg["calibration"]["patterns"].items():
    t = open(L.rp(reg["calibration"]["circuits"][cid])).read()
    c3_rev1[cid] = L.ops_equal(L.parse_qasm_own(t, PHYS)[0], own_cal_ops(pat), 0.0)
out["C3"] = dict(own_construction_equal=c3, rev1_CALA_D_reproduced_by_same_construction=c3_rev1,
                 calzxt_x_qubits_phys=[PHYS[o[1]] for o in ops["CALZXT"] if o[0] == "x" and o[1] != CTRL],
                 calzxt_x_before_first_measure=all(o[0] == "x" for o in ops["CALZXT"][:3]))
out["C5"] = c5

# ---------------------------------------------------------------- C4  KF0 vs delivered KF
kf_entry = next(c for c in man["circuits"] if c["role"] == "kf")
kf_text = open(L.rp(os.path.join("w8_hdirect", kf_entry["file"]))).read()
kf_ops, _ = L.parse_qasm_own(kf_text, PHYS)
kf_st = L.slice_stages(kf_ops, CTRL)
k0_st = L.slice_stages(ops["KF0"], CTRL)
alphas = [2 * math.pi * 2 ** (3 - s) / 32 for s in range(4)]
removed, stripped = [], []
for k, s in enumerate(kf_st):
    blk_ops = list(s["block"])
    if k >= 4:
        o = blk_ops[0]
        if o[0] == "rz" and o[1] == CTRL and abs(o[2] - alphas[k - 4]) < 1e-12:
            removed.append(o[2] / (2 * math.pi))
            blk_ops = blk_ops[1:]
    stripped.append(blk_ops)
blocks_equal = [L.ops_equal(a, b["block"], 1e-15) for a, b in zip(stripped, k0_st)]
# full op-level diff: rebuild KF without kicks by deleting those 4 ops from the flat op list
# (walk stage by stage: in stages 4..7 remove the first op after the leading H, i.e. the 4th op of the stage)
res_list = []
stage_start = 0
for s in range(8):
    # find measure index of stage s
    j = stage_start
    while kf_ops[j][0] != "measure":
        j += 1
    seg = kf_ops[stage_start:j]
    if s >= 4:
        assert seg[3][0] == "rz" and seg[3][1] == CTRL
        seg = seg[:3] + seg[4:]
    res_list += seg + kf_ops[j:j + 2]
    stage_start = j + 2
res_list += kf_ops[stage_start:]
c4 = dict(kick_over_2pi_removed=removed, n_removed=len(removed), blocks_equal_after_kick_removal=blocks_equal,
          full_ops_equal_after_kick_removal=L.ops_equal(res_list, ops["KF0"], 1e-15),
          len_kf=len(kf_ops), len_kf0=len(ops["KF0"]),
          template_problems_kf0=sum(len(s["problems"]) for s in k0_st))
dev = []
for s in k0_st:
    for U in (L.unitary_own(s["block"]), L.unitary_qiskit(s["block"])):
        ph = U[0, 0]
        dev.append(float(np.abs(U - ph * np.eye(32)).max()))
c4["kf0_block_identity_max_dev"] = max(dev)
c4["per_stage_cz"] = [sum(1 for o in s["block"] if o[0] == "cz") for s in k0_st]
c4["per_stage_x_control"] = [sum(1 for o in s["block"] if o[0] == "x" and o[1] == CTRL) for s in k0_st]
c4["per_stage_cz_kf"] = [sum(1 for o in s["block"] if o[0] == "cz") for s in kf_st]
c4["per_stage_x_kf"] = [sum(1 for o in s["block"] if o[0] == "x" and o[1] == CTRL) for s in kf_st]
c4["skeleton_equal"] = c4["per_stage_cz"] == c4["per_stage_cz_kf"] and c4["per_stage_x_control"] == c4["per_stage_x_kf"]
out["C4"] = c4

# ---------------------------------------------------------------- C6  record layout <-> rules
spec = importlib.util.spec_from_file_location("prejob_v41_ro", L.rp(blk["module_file"]))
PJ = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PJ)


def own_bits(x):
    u, v = x >> 4, x & 15
    return [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]   # cycle i -> record bit i


def own_h_leak(x):
    b = own_bits(x)
    # control leaked during a-cycle j (sticky 1, reset ineffective): bits j..7 all 1, earlier a-bits 0
    return int(any(b == [0] * j + [1] * (8 - j) for j in range(4)))


def own_h_iso(pattern, positions, x):
    e = [b ^ int(p) for b, p in zip(own_bits(x), pattern)]
    return sum(1 for i in positions if e[i] == 1 and e[i - 1] == 0 and e[i + 1] == 0)


own = {"S_leak": np.array([own_h_leak(x) for x in range(256)]),
       "S_q0": np.array([own_h_iso("00000000", range(1, 7), x) for x in range(256)]),
       "S_q1": np.array([own_h_iso("10101010", (1, 3, 5), x) for x in range(256)])}
stats_equal = {k: bool(np.array_equal(own[k], PJ.STATS[k]())) for k in own}
rule_circuit = {k: blk["rules"][k]["circuit"] for k in blk["rules"]}


def inject_after_measure(oplist, cycle, gate_ops):
    """insert gate_ops right after the measurement of record cycle `cycle` (before its conditional reset)."""
    key = ("ca", cycle) if cycle < 4 else ("cb", cycle - 4)
    new = []
    for o in oplist:
        new.append(o)
        if o[0] == "measure" and o[2] == key:
            new += gate_ops
    return new


def modal(law):
    return int(np.argmax(law))


inj = dict(CALZ=[], CALT=[])
for j in range(8):
    law, _ = L.sim_branch(inject_after_measure(ops["CALZ"], j, [("x", CTRL)]))
    x = modal(law)
    inj["CALZ"].append(dict(flip_after_cycle=j, p_cell=float(law[x]), S_q0=int(own["S_q0"][x]),
                            error_cycles=[i for i, b in enumerate(own_bits(x)) if b]))
for j in (0, 2, 4, 6):
    law, _ = L.sim_branch(inject_after_measure(ops["CALT"], j, [("x", CTRL)]))
    x = modal(law)
    e = [b ^ int(p) for b, p in zip(own_bits(x), "10101010")]
    inj["CALT"].append(dict(flip_after_cycle=j, p_cell=float(law[x]), S_q1=int(own["S_q1"][x]),
                            error_cycles=[i for i, b in enumerate(e) if b]))
inj_ok = (all(r["S_q0"] == (1 if r["flip_after_cycle"] <= 5 else 0) and abs(r["p_cell"] - 1) < 1e-12
              and (r["error_cycles"] == ([r["flip_after_cycle"] + 1] if r["flip_after_cycle"] < 7 else []))
              for r in inj["CALZ"])
          and all(r["S_q1"] == (1 if r["flip_after_cycle"] <= 4 else 0) and r["error_cycles"] == [r["flip_after_cycle"] + 1]
                  and abs(r["p_cell"] - 1) < 1e-12 for r in inj["CALT"]))
law_kf0, _ = L.sim_branch(ops["KF0"])
sticky_cells = [16 * sum(1 << i for i in range(j, 4)) + 15 for j in range(4)]
c6 = dict(stats_equal_prejob_v41=stats_equal, rule_circuits=rule_circuit, injection=inj, injection_ok=inj_ok,
          sticky_cells=sticky_cells, sticky_cells_flagged=[int(own["S_leak"][x]) for x in sticky_cells],
          kf0_noiseless_mass_on_leak_cells=float(law_kf0 @ own["S_leak"]),
          cal_noiseless_counts={k: float(L.sim_branch(ops[rule_circuit[k]])[0] @ own[k]) for k in ("S_q0", "S_q1")})

# synthetic exports through the registered evaluator (format of the pinned exporter, constructed here)
rng = np.random.default_rng(20261207)


def export_from(cells_by_id):
    pubs = []
    for cid in ids:
        x = np.asarray(cells_by_id[cid], dtype=np.uint8)
        raw = x.tobytes()
        pubs.append(dict(id=cid, n=int(x.size), cells_b64=base64.b64encode(raw).decode(),
                         cells_sha256=hashlib.sha256(raw).hexdigest(), metadata_id_checked=True))
    return dict(job="PRE", exporter_sha256=reg["pins"]["w10_tools/operator/export_shots.py"], pubs=pubs)


def sample(law, n=2048):
    return rng.choice(256, size=n, p=law / law.sum())


laws = {cid: L.sim_branch(ops[cid])[0] for cid in ids}
base_cells = {cid: sample(laws[cid]) for cid in ids}
v_ok = PJ.evaluate(export_from(base_cells), reg, usage_s=10.0, remaining_after_s=600.0)
cases = dict(noiseless=dict(verdict=v_ok["verdict"], reasons=v_ok["reasons"]))
# faults: replace k shots by fault cells produced by this verifier's simulator
fault_cell = dict(
    S_leak=("KF0", sticky_cells[1]),
    S_q0=("CALZ", modal(L.sim_branch(inject_after_measure(ops["CALZ"], 2, [("x", CTRL)]))[0])),
    S_q1=("CALT", modal(L.sim_branch(inject_after_measure(ops["CALT"], 2, [("x", CTRL)]))[0])))
for r, (cid, cell) in fault_cell.items():
    thr = int(blk["rules"][r]["count_threshold"])
    for k in (thr, thr + 1):
        cells = {c: v.copy() for c, v in base_cells.items()}
        cells[cid][:k] = cell
        ev = PJ.evaluate(export_from(cells), reg, usage_s=10.0, remaining_after_s=600.0)
        cases[f"{r}_{k}"] = dict(circuit=cid, n_fault=k, threshold=thr, verdict=ev["verdict"], reasons=ev["reasons"],
                                 count=ev["statistics"].get(r, {}).get("count"))
# record-bit permutation of CALT (u bits 1 <-> 2 swapped is invisible on 85? check) and a wrong-cell CALZ
cells = {c: v.copy() for c, v in base_cells.items()}
cells["CALZ"][:] = own_cell("10000000")
cases["CALZ_all_wrong_cell"] = dict(verdict=PJ.evaluate(export_from(cells), reg, 10.0, 600.0)["verdict"],
                                    reasons=PJ.evaluate(export_from(cells), reg, 10.0, 600.0)["reasons"])
exp_reason = {r: blk["rules"][r]["reason"] for r in blk["rules"]}
c6["evaluator_cases"] = cases
c6["evaluator_ok"] = (cases["noiseless"]["verdict"] == "START"
                      and all(cases[f"{r}_{int(blk['rules'][r]['count_threshold'])}"]["verdict"] == "START"
                              for r in fault_cell)
                      and all(cases[f"{r}_{int(blk['rules'][r]['count_threshold']) + 1}"]["verdict"] == "DO_NOT_START"
                              and exp_reason[r] in cases[f"{r}_{int(blk['rules'][r]['count_threshold']) + 1}"]["reasons"]
                              for r in fault_cell)
                      and cases["CALZ_all_wrong_cell"]["verdict"] == "DO_NOT_START")
out["C6"] = c6

# ---------------------------------------------------------------- C7  circuits used for the thresholds
c7 = {}
try:
    sys.path.insert(0, L.rp("w13_campaign_v4_1/protocol"))
    spec = importlib.util.spec_from_file_location("p1_prejob_ro", L.rp("w13_campaign_v4_1/protocol/p1_prejob.py"))
    P1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P1)
    co = P1.circuit_ops()

    def norm(lst):
        res = []
        for o in lst:
            if o[0] == "if":
                res.append(("if", tuple(o[1]), [tuple(x) if x[0] != "rz" else ("rz", x[1], float(x[2])) for x in o[2]]))
            elif o[0] == "measure":
                res.append(("measure", o[1], tuple(o[2])))
            elif o[0] == "rz":
                res.append(("rz", o[1], float(o[2])))
            else:
                res.append(tuple(o))
        return res
    c7 = {cid: L.ops_equal(norm(co[cid]), ops[cid], 1e-15) for cid in ids}
    c7["vendored_physlib_equals_kf_gap"] = (L.sha256_file(L.rp("w13_campaign_v4_1/protocol/vendor/physics_physlib.py"))
                                            == L.sha256_file(L.rp("kf_gap/physics/physlib.py")))
except Exception as e:  # noqa: BLE001
    c7 = dict(error=f"{type(e).__name__}: {e}"[:300])
out["C7"] = c7

# ---------------------------------------------------------------- C8  transpile
c8 = {}
try:
    import qiskit.qasm3 as Q3
    from qiskit import transpile
    from qiskit.providers.fake_provider import GenericBackendV2
    edges = []
    for row0 in (0, 20):
        edges += [(row0 + i, row0 + i + 1) for i in range(15)]
    edges += [(3, 16), (16, 23), (7, 17), (17, 27), (11, 18), (18, 31), (15, 19), (19, 35)]
    cmap = [[a, b] for a, b in edges] + [[b, a] for a, b in edges]
    be = GenericBackendV2(36, basis_gates=["cz", "rz", "sx", "x", "id"], coupling_map=cmap, control_flow=True, seed=7)
    for cid, text in texts.items():
        qc = Q3.loads(text)
        for lvl in (0, 1):
            t = transpile(qc, backend=be, initial_layout=list(range(qc.num_qubits)), optimization_level=lvl,
                          seed_transpiler=11, qubits_initially_zero=False)
            isa = Q3.dumps(t)
            oi, _ = L.parse_qasm_qiskit(isa, list(range(36)))
            # map physical -> local 0..4 of PHYS (any other used qubit is a failure)
            used = set()

            def collect(lst):
                for o in lst:
                    if o[0] == "if":
                        collect(o[2])
                    else:
                        used.update(q for q in o[1:3] if isinstance(q, int))
            collect(oi)
            # rebuild with the PHYS placement for the simulator
            p2l = {p: i for i, p in enumerate(PHYS)}

            def remap(lst):
                res = []
                for o in lst:
                    if o[0] == "if":
                        res.append(("if", o[1], remap(o[2])))
                    elif o[0] == "rz":
                        res.append(("rz", p2l[o[1]], o[2]))
                    elif o[0] == "cz":
                        res.append(("cz", p2l[o[1]], p2l[o[2]]))
                    elif o[0] == "measure":
                        res.append(("measure", p2l[o[1]], o[2]))
                    else:
                        res.append((o[0], p2l[o[1]]))
                return res
            ok_used = used <= set(PHYS)
            law = L.sim_branch(remap(oi))[0] if ok_used else None
            exp = next(int(p["expected_cell"]) for p in blk["pubs"] if p["id"] == cid)
            nb_ops = sum(1 for o in oi if o[0] != "if" and o[0] in ("x", "sx", "rz") and o[1] in (2, 4, 16))
            c8[f"{cid}_L{lvl}"] = dict(cz_in=L.flatten_count(ops[cid], "cz"), cz_out=L.flatten_count(oi, "cz"),
                                       used_phys=sorted(used), used_ok=ok_used,
                                       tvd_expected=(L.tvd(law, L.point_mass(exp)) if law is not None else None),
                                       ops_on_neighbours=nb_ops)
    c8["all_ok"] = all(v["cz_in"] == v["cz_out"] and v["used_ok"] and v["tvd_expected"] is not None
                       and v["tvd_expected"] <= 1e-12 for k, v in c8.items() if isinstance(v, dict))
    c8["calzxt_neighbour_ops_kept"] = all(c8[f"CALZXT_L{lvl}"]["ops_on_neighbours"] >= 3 for lvl in (0, 1))
except Exception as e:  # noqa: BLE001
    c8 = dict(error=f"{type(e).__name__}: {e}"[:300])
out["C8"] = c8

# ---------------------------------------------------------------- verdict
ok = (c1["ids_ok"] and c1["shots_ok"] and c1["outside_campaign"] and c1["module_pin_ok"] and c1["expected_cells_ok"]
      and all(f["sha_ok"] and f["pin_ok"] and f["package_copy_body_equal"] for f in c1["files"].values())
      and all(v["parse_equal"] and v["meas_on_control"] and v["n_meas"] == 8 and v["record_order_ok"]
              and v["cz_on_t5_edges"] and v["cz_touch_control"] and v["cond_on_control"] for v in c2.values())
      and c2["KF0"]["n_cz"] == 330 and all(c2[k]["n_cz"] == 0 for k in PATTERNS)
      and set(c2["KF0"]["used_phys"]) <= set(PHYS) and c2["CALZ"]["used_phys"] == [3] and c2["CALT"]["used_phys"] == [3]
      and c2["CALZXT"]["used_phys"] == sorted([3] + out["control_neighbours_phys"])
      and all(c3.values()) and all(c3_rev1.values()) and all(v["ok"] for v in c5.values())
      and c4["n_removed"] == 4 and all(c4["blocks_equal_after_kick_removal"]) and c4["full_ops_equal_after_kick_removal"]
      and c4["kf0_block_identity_max_dev"] < TOL and c4["template_problems_kf0"] == 0 and c4["skeleton_equal"]
      and all(stats_equal.values()) and inj_ok and c6["evaluator_ok"]
      and all(c6["sticky_cells_flagged"]) and c6["kf0_noiseless_mass_on_leak_cells"] < 1e-12
      and all(v < 1e-12 for v in c6["cal_noiseless_counts"].values())
      and all(c7.get(i) is True for i in ids) and c7.get("vendored_physlib_equals_kf_gap") is True
      and c8.get("all_ok") is True and c8.get("calzxt_neighbour_ops_kept") is True)
out["prejob_circuits_ok"] = bool(ok)
out["reg_v41_sha256_end"] = L.sha256_file(L.REG_V41)
out["sec"] = round(time.time() - t0, 1)
L.dumpj(out, os.path.join(L.OUT, "h1_c_prejob.json"))
print("C1", json.dumps(L._clean({k: c1[k] for k in ("ids_ok", "shots_ok", "outside_campaign", "module_pin_ok",
                                                     "expected_cells_own", "expected_cells_ok")})))
print("C1 files", json.dumps(L._clean(c1["files"])))
print("C2", json.dumps(L._clean({k: {kk: v[kk] for kk in ("parse_equal", "used_phys", "n_cz", "cz_on_t5_edges",
                                                          "meas_on_control", "record_order_ok")} for k, v in c2.items()})))
print("C3", json.dumps(L._clean(out["C3"])))
print("C4", json.dumps(L._clean(c4)))
print("C5", json.dumps(L._clean(c5)))
print("C6 stats", stats_equal, "inj_ok", inj_ok, "sticky", c6["sticky_cells_flagged"], "kf0 leak mass",
      c6["kf0_noiseless_mass_on_leak_cells"], c6["cal_noiseless_counts"])
print("C6 eval", json.dumps(L._clean(cases)))
print("C7", json.dumps(L._clean(c7)))
print("C8", json.dumps(L._clean(c8)))
print("prejob_circuits_ok", ok, "sec", out["sec"])
