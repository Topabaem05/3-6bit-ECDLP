"""s2_blocks.py -- MILESTONE criterion B on the 12 DELIVERED files (cut out of the QASM3 text, not taken from the library).

For every delivered file: qiskit.qasm3.loads -> own walker (w6lib.load_qasm_ops) -> cut the 8 stage blocks with the
stage-template check (leading H, block, phase corrections, H, measure, conditional reset).  Each cut block is checked
  path 1 (own unitary builder w6lib.own_unitary): native gates only, every CZ on a T5 edge, all 32 basis states map
         |c>|f> -> e^{i phi}|c>|tab_c(f)> with ONE global phase phi, tab_1 = EC translation table of the stage point
         (computed here from the sealed Q by the verifier's own EC code), tab_0 = identity on labels 0..10,
         labels 11..15 only among themselves (completion extracted from the block), same register qubits before and
         after (placement restored).  The register assignment is INFERRED (all 24 tried) and must be unique and equal
         for the 8 blocks of a circuit and equal to the sealed one.
  path 2 (mqt.qcec): cut block vs an independent reference circuit (multi-controlled-X network of the full 32-state
         permutation), construction checker and alternating checker run separately (simulation checker disabled);
         both must return equivalent / equivalent_up_to_global_phase.
Mutation controls (must FAIL on both paths): first CZ deleted, wrong stage constant, relative phase rz(0.3) on a
register qubit, register SWAP appended (placement not restored), off-edge CZ, used/unused label mixing in the spec.
Positive controls (must PASS): identity pairs cz;cz and x;x inserted.
Output: out/s2_blocks.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_blocks.py
"""
import itertools
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402
from qiskit import QuantumCircuit  # noqa: E402
from mqt.core import load  # noqa: E402
from mqt import qcec  # noqa: E402

GOOD = {"equivalent", "equivalent_up_to_global_phase"}
SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
ASSIGNS = [list(p) for p in itertools.permutations([0, 2, 3, 4])]


# ------------------------------------------------------------------ path 1
def check_block(ops, table, rq):
    native = all(o[0] in L.NATIVE for o in ops)
    edges = all(tuple(sorted(o[1:])) in L.T5_EDGES for o in ops if o[0] == "cz")
    qrange = all(0 <= o[1] <= 4 for o in ops) and all(0 <= o[2] <= 4 for o in ops if o[0] == "cz")
    U = L.own_unitary(ops)
    t0, t1 = L.extract_completion(U, L.CONTROL, rq)
    comp_ok = all(x >= 11 for x in t0[11:]) and all(x >= 11 for x in t1[11:]) and -1 not in t0 + t1
    full0 = list(range(11)) + [x if x >= 11 else 11 for x in t0[11:]]
    full1 = list(table) + [x if x >= 11 else 11 for x in t1[11:]]
    sc = L.spec_check(U, full0, full1, L.CONTROL, rq)
    ok = native and edges and qrange and comp_ok and sc["ok"]
    return dict(ok=bool(ok), native=native, edges=edges, completion_ok=bool(comp_ok), max_abs_dev=sc["max_abs_dev"],
                full_c0=full0, full_c1=full1), U


def spec_dev_only(U, table, rq):
    t0, t1 = L.extract_completion(U, L.CONTROL, rq)
    full0 = list(range(11)) + [x if x >= 11 else 11 for x in t0[11:]]
    full1 = list(table) + [x if x >= 11 else 11 for x in t1[11:]]
    return L.spec_check(U, full0, full1, L.CONTROL, rq)


# ------------------------------------------------------------------ path 2 (reference = MCX network, own code)
def perm_circuit(perm, n=5):
    qc = QuantumCircuit(n)
    done = [False] * len(perm)

    def flip(state, t):  # X on qubit t controlled on all other qubits being equal to 'state'
        ctr = [q for q in range(n) if q != t]
        zeros = [q for q in ctr if not (state >> q) & 1]
        for q in zeros:
            qc.x(q)
        qc.mcx(ctr, t)
        for q in zeros:
            qc.x(q)

    def transpose(a, b):  # |a> <-> |b> through a Gray path
        path = [a]
        cur = a
        for t in range(n):
            if ((a ^ b) >> t) & 1:
                cur ^= 1 << t
                path.append(cur)
        steps = [(path[i], (path[i] ^ path[i + 1]).bit_length() - 1) for i in range(len(path) - 1)]
        for s, t in steps + steps[:-1][::-1]:
            flip(s, t)

    for s in range(len(perm)):
        if done[s] or perm[s] == s:
            done[s] = True
            continue
        cyc = [s]
        done[s] = True
        x = perm[s]
        while x != s:
            cyc.append(x)
            done[x] = True
            x = perm[x]
        # cycle (c0 c1 ... cm): apply transpositions (c0 cm) ... (c0 c1) right-to-left => x -> perm[x]
        for j in range(1, len(cyc)):
            transpose(cyc[0], cyc[j])
    return qc


def full_perm(full0, full1, rq):
    perm = [0] * 32
    for c in (0, 1):
        tab = full1 if c else full0
        for f in range(16):
            perm[L.basis_index(c, f, L.CONTROL, rq)] = L.basis_index(c, tab[f], L.CONTROL, rq)
    assert sorted(perm) == list(range(32))
    return perm


def ops_circuit(ops, n=5):
    qc = QuantumCircuit(n)
    for o in ops:
        if o[0] == "rz":
            qc.rz(float(o[2]), o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
        else:
            raise ValueError(o)
    return qc


CHECKERS = {
    "construction": dict(run_construction_checker=True, run_alternating_checker=False, run_simulation_checker=False,
                         run_zx_checker=False),
    "alternating": dict(run_construction_checker=False, run_alternating_checker=True, run_simulation_checker=False,
                        run_zx_checker=False),
}


def qcec_eq(qc1, qc2):
    res = {}
    for name, kw in CHECKERS.items():
        r = qcec.verify(load(qc1), load(qc2), timeout=120.0, **kw)
        res[name] = str(r.equivalence).split(".")[-1]
    return res


def qcec_ok(res):
    return all(v in GOOD for v in res.values())


def selftest_perm_circuit():
    from qiskit.quantum_info import Operator
    rng = np.random.default_rng(11)
    worst = 0.0
    for _ in range(4):
        p = [int(x) for x in rng.permutation(32)]
        U = Operator(perm_circuit(p)).data
        P = np.zeros((32, 32))
        for x, y in enumerate(p):
            P[y, x] = 1
        worst = max(worst, float(np.abs(U - P).max()))
    return worst


# ------------------------------------------------------------------ mutations
def H(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def swap_ops(a, b):  # SWAP from three CX, CX(c,t) = H_t CZ H_t
    out = []
    for c, t in ((a, b), (b, a), (a, b)):
        out += H(t) + [("cz", a, b)] + H(t)
    return out


def mutations(ops, rq):
    first_cz = next(i for i, o in enumerate(ops) if o[0] == "cz")
    reg_edge = next(e for e in sorted(L.T5_EDGES) if e[0] in rq and e[1] in rq)
    off = (0, 2) if (0, 2) not in L.T5_EDGES else (0, 4)
    return {
        "delete_first_cz": ops[:first_cz] + ops[first_cz + 1:],
        "relative_phase_rz0.3_on_register": ops + [("rz", rq[0], 0.3)],
        "register_swap_appended": ops + swap_ops(*reg_edge),
        "off_edge_cz": ops[:first_cz] + [("cz",) + off] + ops[first_cz + 1:],
    }


def main():
    t0 = time.time()
    out = dict(selftest_perm_circuit_max_dev=selftest_perm_circuit(), files={}, mutations=[], positives=[])
    print("perm_circuit selftest", out["selftest_perm_circuit_max_dev"], flush=True)
    n_ok = n_tot = 0
    worst = 0.0
    qcec_counts = {}
    for cid, info in sorted(SEALED["circuits"].items()):
        ops, _ = L.load_qasm_ops(os.path.join(HERE, info["qasm"]))
        stages, problems = L.cut_stages(ops)
        pts = L.v_stage_points(tuple(info["Q"]))
        rows = []
        inferred_sets = []
        for s, st in enumerate(stages):
            table = L.v_table(pts[s])
            # infer the register assignment from the block alone
            U = L.own_unitary(st["ops"])
            passing = [a for a in ASSIGNS if spec_dev_only(U, table, a)["ok"]]
            inferred_sets.append({tuple(a) for a in passing})
            rq = info["register_qubits"]
            r, U = check_block(st["ops"], table, rq)
            perm = full_perm(r["full_c0"], r["full_c1"], rq)
            qres = qcec_eq(ops_circuit(st["ops"]), perm_circuit(perm))
            for v in qres.values():
                qcec_counts[v] = qcec_counts.get(v, 0) + 1
            r.update(stage=st["stage"], n_ops=len(st["ops"]),
                     ops_sha256=L.sha256_bytes(json.dumps([list(o) for o in st["ops"]]).encode()), cz=L.cz_count(st["ops"]), cz_depth=L.cz_depth(st["ops"]),
                     passing_assignments=[list(a) for a in passing], qcec=qres, qcec_ok=qcec_ok(qres),
                     both_paths_ok=bool(r["ok"] and qcec_ok(qres)))
            del r["full_c0"], r["full_c1"]
            rows.append(r)
            n_tot += 1
            n_ok += int(r["both_paths_ok"])
            worst = max(worst, r["max_abs_dev"])
        common = set.intersection(*inferred_sets) if inferred_sets else set()
        out["files"][cid] = dict(template_problems=problems, n_stages=len(stages), stages=rows,
                                 inferred_common_assignment=[list(a) for a in sorted(common)],
                                 sealed_assignment=info["register_qubits"],
                                 assignment_unique_and_equal=(common == {tuple(info["register_qubits"])}),
                                 all_ok=bool(not problems and len(stages) == 8 and all(r["both_paths_ok"] for r in rows)))
        print(cid, "template ok" if not problems else problems, "blocks ok",
              sum(r["both_paths_ok"] for r in rows), "/", len(rows), "assign unique",
              out["files"][cid]["assignment_unique_and_equal"], f"{time.time() - t0:.0f}s", flush=True)
    # ---------------- mutation and positive controls on every stage block of one target and one KAT
    ctrl_ids = [sorted(c for c, v in SEALED["circuits"].items() if v["role"] == "target")[0],
                sorted(c for c, v in SEALED["circuits"].items() if v["role"] == "kat")[0]]
    for cid in ctrl_ids:
        info = SEALED["circuits"][cid]
        ops, _ = L.load_qasm_ops(os.path.join(HERE, info["qasm"]))
        stages, _ = L.cut_stages(ops)
        pts = L.v_stage_points(tuple(info["Q"]))
        rq = info["register_qubits"]
        for s, st in enumerate(stages):
            table = L.v_table(pts[s])
            _, U0 = check_block(st["ops"], table, rq)
            t0c, t1c = L.extract_completion(U0, L.CONTROL, rq)
            good0 = list(range(11)) + t0c[11:]
            good1 = list(table) + t1c[11:]
            perm_good = full_perm(good0, good1, rq)
            for name, mops in mutations(st["ops"], rq).items():
                r, _ = check_block(mops, table, rq)
                q = qcec_eq(ops_circuit(mops), perm_circuit(perm_good))
                out["mutations"].append(dict(id=cid, stage=st["stage"], mutation=name, own_ok=r["ok"],
                                             own_dev=r["max_abs_dev"], edges=r["edges"], qcec=q,
                                             rejected_by_both=bool((not r["ok"]) and not qcec_ok(q))))
            # wrong constant: stage point + G (a different nonzero translation)
            wrongC = L.v_add(pts[s], L.G)
            if wrongC is None:
                wrongC = L.v_add(pts[s], L.v_add(L.G, L.G))
            wt = L.v_table(wrongC)
            r, _ = check_block(st["ops"], wt, rq)
            bad1 = wt + t1c[11:]
            q = qcec_eq(ops_circuit(st["ops"]), perm_circuit(full_perm(good0, bad1, rq)))
            out["mutations"].append(dict(id=cid, stage=st["stage"], mutation="wrong_stage_constant", own_ok=r["ok"],
                                         own_dev=r["max_abs_dev"], qcec=q,
                                         rejected_by_both=bool((not r["ok"]) and not qcec_ok(q))))
            # used/unused mixing in the specification: swap the images of a used label and of label 11
            mix1 = list(good1)
            mix1[10], mix1[11] = mix1[11], mix1[10]
            sc = L.spec_check(U0, good0, mix1, L.CONTROL, rq)
            q = qcec_eq(ops_circuit(st["ops"]), perm_circuit(full_perm(good0, mix1, rq)))
            out["mutations"].append(dict(id=cid, stage=st["stage"], mutation="spec_used_unused_mixing",
                                         own_ok=sc["ok"], own_dev=sc["max_abs_dev"], perm_ok=sc["perm_ok"], qcec=q,
                                         rejected_by_both=bool((not sc["ok"]) and not qcec_ok(q))))
            # positives: identity pairs
            first_cz = next(i for i, o in enumerate(st["ops"]) if o[0] == "cz")
            e = st["ops"][first_cz]
            for name, pops in (("cz_pair_inserted", st["ops"][:first_cz] + [e, e] + st["ops"][first_cz:]),
                               ("x_pair_inserted", [("x", rq[1]), ("x", rq[1])] + st["ops"])):
                r, _ = check_block(pops, table, rq)
                q = qcec_eq(ops_circuit(pops), perm_circuit(perm_good))
                out["positives"].append(dict(id=cid, stage=st["stage"], control=name, own_ok=r["ok"],
                                             own_dev=r["max_abs_dev"], qcec=q, accepted_by_both=bool(r["ok"] and qcec_ok(q))))
        print("controls done", cid, flush=True)
    out["summary"] = dict(
        files=len(out["files"]), blocks_checked=n_tot, blocks_ok_both_paths=n_ok, max_abs_dev=worst,
        all_templates_ok=all(not f["template_problems"] for f in out["files"].values()),
        all_assignments_unique=all(f["assignment_unique_and_equal"] for f in out["files"].values()),
        qcec_result_counts=qcec_counts,
        mutations=len(out["mutations"]), mutations_rejected_by_both=sum(m["rejected_by_both"] for m in out["mutations"]),
        positives=len(out["positives"]), positives_accepted_by_both=sum(p["accepted_by_both"] for p in out["positives"]),
        unique_blocks=len({r["ops_sha256"] for f in out["files"].values() for r in f["stages"]}),
        elapsed_s=time.time() - t0)
    L.dumpj(out, os.path.join(HERE, "out", "s2_blocks.json"))
    print(out["summary"])


if __name__ == "__main__":
    main()
