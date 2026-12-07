"""h1_b_blocks.py -- V-eval3 / H1: stage blocks cut from the DELIVERED QASM3 files, three code paths.

  path 1: own 32x32 unitary builder (h1lib.block_unitary, row-tensor application)
  path 2: mqt.qcec 3.12 -- b-blocks: full 32-state equivalence against an own MCX-transposition reference
          permutation circuit; a-blocks: an own classical encoder ENC (inputs with the ancillary register qubits = 0
          -> the 2|D_k| reachable-domain columns) is prepended to block and reference, and the non-free register
          qubits are declared AncillaRegister (qcec then compares exactly the ancilla-0 inputs with one global phase;
          semantics validated by own small tests V1-V5 below)
  path 3: qiskit.quantum_info.Operator of the block (second independent builder)
Spec: SPEC section 2 (b-stages: all 32 basis states, one global phase; labels 11..15 only among themselves,
control preserved) and SPEC section 8 (a-stages: domain columns only, one global phase).
Expected stage constants: a-stage s -> [2^(3-s)]G, b-stage s -> [2^(3-s)]Q with Q = [d]G, d inferred in memory by
this verifier's noiseless simulation (TVD <= 1e-12 to the ideal law of d).  Placement inferred per file (24
candidates).  Mutations / positive controls with classically determined expected verdicts.  KF blocks: register
identity x control rz(alpha_s).  Library audit: all 318 blocks implement the translation their table key names.
No file-ID -> key mapping is written; results are aggregated by stage type / role.
"""
import collections
import glob
import itertools
import json
import math
import os
import sys
import time
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402

warnings.filterwarnings("ignore")
from qiskit import QuantumCircuit, QuantumRegister, AncillaRegister  # noqa: E402
from qiskit.quantum_info import Operator  # noqa: E402
from mqt import qcec  # noqa: E402

TOL = 1e-9
PI = math.pi
QCEC_CFG = dict(run_alternating_checker=True, run_construction_checker=True, run_simulation_checker=False,
                run_zx_checker=False, elide_permutations=False, reconstruct_swaps=False, timeout=60.0)
H_OPS = [("rz", H.CTRL, PI / 2), ("sx", H.CTRL), ("rz", H.CTRL, PI / 2)]
PLACEMENTS = [list(p) for p in itertools.permutations([0, 2, 3, 4])]


# ---------------------------------------------------------------------- template cutting
def same_op(a, b):
    if a[0] != b[0] or len(a) != len(b):
        return False
    if a[0] == "rz":
        return a[1] == b[1] and abs(a[2] - b[2]) < 1e-15
    if a[0] == "if":
        return a[1] == b[1] and len(a[2]) == len(b[2]) and all(same_op(x, y) for x, y in zip(a[2], b[2]))
    return tuple(a) == tuple(b)


def cut_stages(ops):
    issues = []
    stages = []
    pos = 0
    for reg in ("ca", "cb"):
        for i in range(4):
            j = pos
            while j < len(ops) and ops[j][0] != "measure":
                j += 1
            if j + 1 >= len(ops):
                issues.append("missing measure %s%d" % (reg, i))
                return stages, issues
            seg = ops[pos:j]
            if tuple(ops[j]) != ("measure", H.CTRL, (reg, i)):
                issues.append("measure %s%d: %r" % (reg, i, ops[j]))
            if not same_op(ops[j + 1], ("if", (reg, i), [("x", H.CTRL)])):
                issues.append("reset %s%d: %r" % (reg, i, ops[j + 1]))
            if not all(same_op(a, b) for a, b in zip(seg[:3], H_OPS)):
                issues.append("first H %s%d" % (reg, i))
            if not all(same_op(a, b) for a, b in zip(seg[-3:], H_OPS)):
                issues.append("last H %s%d" % (reg, i))
            mid = seg[3:-3]
            k = len(mid)
            while k > 0 and mid[k - 1][0] == "if":
                k -= 1
            blk, corr = mid[:k], mid[k:]
            exp_corr = [("if", (reg, t), [("rz", H.CTRL, -PI / 2 ** (i - t))]) for t in range(i)]
            if len(corr) != len(exp_corr) or not all(same_op(a, b) for a, b in zip(corr, exp_corr)):
                issues.append("phase corrections %s%d" % (reg, i))
            for o in blk:
                if o[0] not in ("rz", "sx", "x", "cz"):
                    issues.append("non-native op in block %s%d: %r" % (reg, i, o[0]))
                if o[0] == "cz" and tuple(sorted(o[1:])) not in H.EDGES:
                    issues.append("off-edge cz %s%d" % (reg, i))
            stages.append(dict(reg=reg, i=i, block=blk))
            pos = j + 2
    if pos != len(ops):
        issues.append("trailing ops: %d" % (len(ops) - pos))
    return stages, issues


# ---------------------------------------------------------------------- spec of a block
def col_index(c, f, rq):
    x = c << H.CTRL
    for i in range(4):
        if (f >> i) & 1:
            x |= 1 << rq[i]
    return x


def decode(x, rq):
    c = (x >> H.CTRL) & 1
    f = sum(((x >> rq[i]) & 1) << i for i in range(4))
    return c, f


def check_unitary(U, C, domain, rq):
    """domain None -> full (SPEC section 2), else list of labels (SPEC section 8).  Returns dict."""
    tr = H.translation(C)
    cons = []
    for c in (0, 1):
        for f in (range(11) if domain is None else domain):
            fo = tr[f] if c else f
            cons.append((col_index(c, f, rq), col_index(c, fo, rq)))
    x0, y0 = cons[0]
    a0 = U[y0, x0]
    dev = 0.0
    for x, y in cons:
        col = U[:, x].copy()
        dev = max(dev, abs(col[y] - a0))
        col[y] = 0
        dev = max(dev, float(np.abs(col).max()))
    comp_ok = True
    comp = {}
    if domain is None:
        for c in (0, 1):
            for f in range(11, 16):
                x = col_index(c, f, rq)
                col = U[:, x].copy()
                y = int(np.argmax(np.abs(col)))
                cy, fy = decode(y, rq)
                if cy != c or fy < 11:
                    comp_ok = False
                dev = max(dev, abs(col[y] - a0))
                col[y] = 0
                dev = max(dev, float(np.abs(col).max()))
                comp[x] = y
    return dict(dev=dev, ok=(dev < TOL and comp_ok), comp_ok=comp_ok, comp=comp, phase=a0)


def qiskit_circuit(ops, n=5):
    qc = QuantumCircuit(n)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
        else:
            raise ValueError(o)
    return qc


# ---------------------------------------------------------------------- own classical permutation synthesis
def transposition_gates(a, b):
    path = [a]
    cur = a
    for q in range(5):
        if ((a ^ b) >> q) & 1:
            cur ^= 1 << q
            path.append(cur)
    taus = []
    for g0, g1 in zip(path[:-1], path[1:]):
        t = (g0 ^ g1).bit_length() - 1
        ctrls = [(q, (g0 >> q) & 1) for q in range(5) if q != t]
        taus.append(("mcx", ctrls, t))
    return taus + taus[-2::-1]


def perm_gates(perm):
    seq = []
    seen = [False] * 32
    for s in range(32):
        if seen[s]:
            continue
        cyc = [s]
        seen[s] = True
        x = perm[s]
        while x != s:
            cyc.append(x)
            seen[x] = True
            x = perm[x]
        for i in range(len(cyc) - 2, -1, -1):
            seq.append((cyc[i], cyc[i + 1]))
    gates = []
    for a, b in seq:
        gates += transposition_gates(a, b)
    return gates


def classical_run(gates, x):
    for g in gates:
        _, ctrls, t = g
        if all(((x >> q) & 1) == v for q, v in ctrls):
            x ^= 1 << t
    return x


def gates_to_qiskit(qc, gates, qmap):
    for _, ctrls, t in gates:
        neg = [qmap[q] for q, v in ctrls if v == 0]
        for q in neg:
            qc.x(q)
        qc.mcx([qmap[q] for q, v in ctrls], qmap[t])
        for q in neg:
            qc.x(q)


def add_ops(qc, ops, qmap):
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], qmap[o[1]])
        elif o[0] == "sx":
            qc.sx(qmap[o[1]])
        elif o[0] == "x":
            qc.x(qmap[o[1]])
        elif o[0] == "cz":
            qc.cz(qmap[o[1]], qmap[o[2]])


def full_perm(C, rq, comp=None):
    """spec permutation on 32 states: translation on labels 0..10 for c = 1, identity for c = 0; labels 11..15
    by the given completion (column -> row) or identity."""
    tr = H.translation(C)
    perm = list(range(32))
    for c in (0, 1):
        for f in range(16):
            x = col_index(c, f, rq)
            if f <= 10:
                perm[x] = col_index(c, tr[f] if c else f, rq)
            elif comp is not None:
                perm[x] = comp[x]
    assert sorted(perm) == list(range(32))
    return perm


def qcec_check(blk, C, domain, rq, comp):
    """returns (equivalence string, reference verified classically)"""
    perm = full_perm(C, rq, comp if domain is None else None)
    gates = perm_gates(perm)
    ref_ok = all(classical_run(gates, x) == perm[x] for x in range(32))
    if domain is None:
        qmap = {q: q for q in range(5)}
        A = QuantumCircuit(5)
        add_ops(A, blk, qmap)
        B = QuantumCircuit(5)
        gates_to_qiskit(B, gates, qmap)
    else:
        s = int(round(math.log2(len(domain))))
        free = [H.CTRL] + rq[:s]
        anc = rq[s:]
        # encoder: (c, a on rq[:s], zeros on rq[s:]) -> (c, label domain[a])
        enc = {}
        for c in (0, 1):
            for a in range(2 ** s):
                xin = col_index(c, a, rq)
                enc[xin] = col_index(c, domain[a], rq)
        rest_in = [x for x in range(32) if x not in enc]
        rest_out = [y for y in range(32) if y not in set(enc.values())]
        for x, y in zip(rest_in, rest_out):
            enc[x] = y
        enc_perm = [enc[x] for x in range(32)]
        eg = perm_gates(enc_perm)
        ref_ok = ref_ok and all(classical_run(eg, x) == enc_perm[x] for x in range(32))
        qr = QuantumRegister(len(free), "q")
        ar = AncillaRegister(len(anc), "anc")
        order = free + anc
        A = QuantumCircuit(qr, ar)
        B = QuantumCircuit(qr, ar)
        allq = list(qr) + list(ar)
        qmap = {loc: allq[order.index(loc)] for loc in range(5)}
        gates_to_qiskit(A, eg, qmap)
        add_ops(A, blk, qmap)
        gates_to_qiskit(B, eg, qmap)
        gates_to_qiskit(B, gates, qmap)
    r = qcec.verify(A, B, **QCEC_CFG)
    return str(r.equivalence).split(".")[-1], ref_ok


def qcec_ok(s):
    return s in ("equivalent", "equivalent_up_to_global_phase")


def qcec_semantics_tests():
    def mk(build):
        q = QuantumRegister(2, "q")
        a = AncillaRegister(2, "anc")
        qc = QuantumCircuit(q, a)
        build(qc, q, a)
        return qc
    tests = [
        ("V1 differs only on ancilla != 0 (cz anc-q)", lambda qc, q, a: qc.cz(a[0], q[0]), True),
        ("V1b differs only on ancilla != 0 (cx anc->q)", lambda qc, q, a: qc.cx(a[1], q[1]), True),
        ("V2 relative phase inside subspace (rz 0.3)", lambda qc, q, a: qc.rz(0.3, q[1]), False),
        ("V3 permutation inside subspace (x)", lambda qc, q, a: qc.x(q[0]), False),
        ("V4 global phase -1 (x z x z)", lambda qc, q, a: (qc.x(q[0]), qc.z(q[0]), qc.x(q[0]), qc.z(q[0])), True),
        ("V4b rz on ancilla (phase only on subspace)", lambda qc, q, a: qc.rz(1.4, a[0]), True),
        ("V5 leaves subspace (cx q->anc)", lambda qc, q, a: qc.cx(q[0], a[0]), False),
    ]
    out = []
    for name, b, exp in tests:
        r = str(qcec.verify(mk(lambda qc, q, a: None), mk(b), **QCEC_CFG).equivalence).split(".")[-1]
        out.append(dict(test=name, result=r, expected_equivalent=exp, as_expected=(qcec_ok(r) == exp)))
    return out


# ---------------------------------------------------------------------- main
def main():
    t0 = time.time()
    res = {}
    res["qcec_semantics"] = qcec_semantics_tests()
    lib = json.load(open(os.path.join(H.W8, "lib", "lib_hdirect_T5_by_table.json")))
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    ideals = {d: H.ideal_law(d) for d in range(1, 11)}
    files = []
    for c in man["circuits"]:
        ops, info = H.load_qasm3(os.path.join(H.W8, "qasm", c["id"] + ".qasm"))
        files.append(dict(id=c["id"], role=c["role"], ops=ops, info=info))
    G = H.G0
    consts_a = [H.ec_mul(2 ** (3 - s), G) for s in range(4)]
    doms = [H.a_domain(s) for s in range(4)]
    template_issues = collections.Counter()
    agg = collections.defaultdict(lambda: collections.Counter())
    maxdev = collections.defaultdict(float)
    qcec_kinds = collections.Counter()
    path_agree = 0.0
    n_valid_plc = []
    plc_equal_compiler = 0
    mut = collections.defaultdict(lambda: collections.Counter())
    pos = collections.defaultdict(lambda: collections.Counter())
    lib_ops = {}
    for tk, slot in lib["entries"].items():
        for dk, pl in slot.items():
            for pk, e in pl.items():
                lib_ops[(tk, dk, pk)] = [tuple(o) for o in e["ops"]]
    # compiler placement (for comparison only, in memory)
    sys.path.insert(0, H.W8)
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch_cmp", os.path.join(H.W8, "compile_hdirect.py"))
    CH = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CH)

    kf_res = None
    for F in files:
        stages, issues = cut_stages(F["ops"])
        for s_ in issues:
            template_issues[s_] += 1
        F["stages"] = stages
        if F["role"] == "kf":
            # register identity x control rz(alpha) ?
            alphas, devs = [], []
            for si, st in enumerate(stages):
                U = H.block_unitary(st["block"])
                d0 = U[0, 0]
                # control bit is local 1: entries with control 1 carry e^{i alpha} relative phase
                diag = np.diag(U) / d0
                off = float(np.abs(U - np.diag(np.diag(U))).max())
                ctrl1 = ((np.arange(32) >> H.CTRL) & 1).astype(bool)
                rel = diag[ctrl1].mean()
                alpha = float(np.angle(rel))
                pred = np.where(ctrl1, np.exp(1j * alpha), 1.0)
                devs.append(max(off, float(np.abs(diag - pred).max())))
                alphas.append(alpha)
                # qiskit second builder
                Uq = Operator(qiskit_circuit(st["block"])).data
                ph = Uq[0, 0] / U[0, 0]
                devs[-1] = max(devs[-1], float(np.abs(Uq - ph * U).max()))
            claimed = [0.0] * 4 + [2 * PI * 2 ** (3 - s) / 32 for s in range(4)]
            claimed_w = [(a + PI) % (2 * PI) - PI for a in claimed]
            kf_res = dict(stages=len(stages), max_dev_register_identity=max(devs),
                          alpha_rad=[round(a, 12) for a in alphas], alpha_claimed=[round(a, 12) for a in claimed_w],
                          alpha_match=bool(np.allclose(alphas, claimed_w, atol=1e-9)),
                          cz_per_stage=[sum(1 for o in st["block"] if o[0] == "cz") for st in stages],
                          template_issues=issues)
            continue
        # key from own noiseless simulation (in memory only)
        Pm = H.law_from_probs256(H.sim_noiseless(F["ops"]))
        tv = sorted((H.tvd(Pm, ideals[d]), d) for d in ideals)
        assert tv[0][0] < 1e-12 and tv[1][0] > 0.5
        d = tv[0][1]
        Q = H.ec_mul(d, G)
        consts_b = [H.ec_mul(2 ** (3 - s), Q) for s in range(4)]
        Us = [H.block_unitary(st["block"]) for st in stages]
        Uqs = [Operator(qiskit_circuit(st["block"])).data for st in stages]
        for U, Uq in zip(Us, Uqs):
            ph = Uq[np.unravel_index(np.argmax(np.abs(U)), U.shape)] / U[np.unravel_index(np.argmax(np.abs(U)),
                                                                                         U.shape)]
            path_agree = max(path_agree, float(np.abs(Uq - ph * U).max()))
        valid = []
        for rq in PLACEMENTS:
            ok = True
            for si in range(8):
                C = consts_a[si] if si < 4 else consts_b[si - 4]
                dom = doms[si] if si < 4 else None
                if not check_unitary(Us[si], C, dom, rq)["ok"]:
                    ok = False
                    break
            if ok:
                valid.append(rq)
        n_valid_plc.append(len(valid))
        comp_res = CH.compile_public(7, 2, 6, G, Q)
        if len(valid) == 1 and valid[0] == comp_res["register_qubits"]:
            plc_equal_compiler += 1
        if not valid:
            continue
        rq = valid[0]
        for si in range(8):
            kind = "a" if si < 4 else "b"
            C = consts_a[si] if si < 4 else consts_b[si - 4]
            dom = doms[si] if si < 4 else None
            blk = stages[si]["block"]
            r1 = check_unitary(Us[si], C, dom, rq)
            r3 = check_unitary(Uqs[si], C, dom, rq)
            q2, ref_ok = qcec_check(blk, C, dom, rq, r1["comp"])
            qcec_kinds[q2] += 1
            agg[kind]["blocks"] += 1
            agg[kind]["path1_own_ok"] += int(r1["ok"])
            agg[kind]["path3_qiskit_ok"] += int(r3["ok"])
            agg[kind]["path2_qcec_ok"] += int(qcec_ok(q2))
            agg[kind]["qcec_reference_classically_verified"] += int(ref_ok)
            agg[kind]["all_three_ok"] += int(r1["ok"] and r3["ok"] and qcec_ok(q2))
            if kind == "b":
                agg[kind]["completion_within_11_15_control_kept"] += int(r1["comp_ok"])
            maxdev[kind + "_path1"] = max(maxdev[kind + "_path1"], r1["dev"])
            maxdev[kind + "_path3"] = max(maxdev[kind + "_path3"], r3["dev"])
            # ------------------ mutations (classically guaranteed wrong) and positive controls
            tr = H.translation(C)
            cols = [(c, f) for c in (0, 1) for f in (range(11) if dom is None else dom)]
            outs = [(c, tr[f] if c else f) for c, f in cols]
            muts = {}
            cz_idx = [k for k, o in enumerate(blk) if o[0] == "cz"]
            muts["M1 delete first CZ"] = blk[:cz_idx[0]] + blk[cz_idx[0] + 1:]
            muts["M2 append X on register qubit"] = blk + [("x", rq[0])]
            muts["M3 append rz(0.3) on control"] = blk + [("rz", H.CTRL, 0.3)]
            vb = [i for i in range(4) if len({(fo >> i) & 1 for _, fo in outs}) > 1]
            muts["M4 append rz(0.3) on varying register bit"] = blk + [("rz", rq[vb[0]], 0.3)]
            Cw = H.ec_add(C, G)
            if Cw is None:
                Cw = H.ec_add(C, H.ec_add(G, G))
            tkw = ",".join(map(str, H.translation(Cw)))
            muts["M5 wrong constant (C+G block)"] = lib_ops[(tkw, "full", ",".join(map(str, rq)))]
            muts["M6 off-edge cz pair (0,4)"] = blk + [("cz", 0, 4), ("cz", 0, 4)]
            for mname, mops in muts.items():
                offedge = any(o[0] == "cz" and tuple(sorted(o[1:])) not in H.EDGES for o in mops)
                Um = H.block_unitary(mops)
                ok1 = check_unitary(Um, C, dom, rq)["ok"] and not offedge
                ok3 = check_unitary(Operator(qiskit_circuit(mops)).data, C, dom, rq)["ok"] and not offedge
                qm, _ = qcec_check(mops, C, dom, rq, r1["comp"])
                ok2 = qcec_ok(qm) and not offedge
                mut[kind + " | " + mname]["n"] += 1
                mut[kind + " | " + mname]["rejected_path1"] += int(not ok1)
                mut[kind + " | " + mname]["rejected_path3"] += int(not ok3)
                mut[kind + " | " + mname]["rejected_qcec"] += int(not ok2)
                mut[kind + " | " + mname]["qcec_alone_rejects"] += int(not qcec_ok(qm))
            # positive controls
            e = [o for o in blk]
            edge_pair = [("cz", 1, 2), ("cz", 1, 2)]
            pcs = {"P1 insert cz;cz on an edge (identity)": (e[:len(e) // 2] + edge_pair + e[len(e) // 2:], True)}
            # P2: prepend cz on the register-register edge (3,4): phase -1 on inputs with both bits set
            b3, b4 = rq.index(3), rq.index(4)
            in_labels = list(range(16)) if dom is None else dom
            hit = any(((f >> b3) & 1) and ((f >> b4) & 1) for f in in_labels)
            pcs["P2 prepend cz(3,4) (acts only where both bits set)"] = ([("cz", 3, 4)] + e, not hit)
            for pname, (pops, expect_accept) in pcs.items():
                ok1 = check_unitary(H.block_unitary(pops), C, dom, rq)["ok"]
                ok3 = check_unitary(Operator(qiskit_circuit(pops)).data, C, dom, rq)["ok"]
                qp, _ = qcec_check(pops, C, dom, rq, r1["comp"])
                key = kind + " | " + pname + (" [expect accept]" if expect_accept else " [expect reject]")
                pos[key]["n"] += 1
                pos[key]["as_expected_path1"] += int(ok1 == expect_accept)
                pos[key]["as_expected_path3"] += int(ok3 == expect_accept)
                pos[key]["as_expected_qcec"] += int(qcec_ok(qp) == expect_accept)
    res["template"] = dict(issues=dict(template_issues), files=len(files))
    res["placement"] = dict(valid_placements_per_file=sorted(collections.Counter(n_valid_plc).items()),
                            unique_and_equal_to_compiler=plc_equal_compiler, files=len(n_valid_plc))
    res["blocks"] = {k_: dict(v) for k_, v in agg.items()}
    res["max_dev"] = dict(maxdev)
    res["path1_vs_path3_max_abs_diff_up_to_phase"] = path_agree
    res["qcec_results"] = dict(qcec_kinds)
    res["mutations"] = {k_: dict(v) for k_, v in sorted(mut.items())}
    res["positive_controls"] = {k_: dict(v) for k_, v in sorted(pos.items())}
    res["kf_blocks"] = kf_res

    # ---------------- library audit: every block implements the translation named by its key
    lib_ok = collections.Counter()
    lib_dev = 0.0
    for (tk, dk, pk), ops in lib_ops.items():
        tr = [int(x) for x in tk.split(",")]
        C = H.POINTS[tr[0]]                     # image of O = the stage point
        assert H.translation(C) == tr
        rq = [int(x) for x in pk.split(",")]
        dom = None if dk == "full" else [int(x) for x in dk.split(",")]
        r = check_unitary(H.block_unitary(ops), C, dom, rq)
        cz_edges = all(tuple(sorted(o[1:])) in H.EDGES for o in ops if o[0] == "cz")
        lib_ok["full" if dom is None else "domain"] += int(r["ok"] and cz_edges)
        lib_ok["n_full" if dom is None else "n_domain"] += 1
        lib_dev = max(lib_dev, r["dev"])
    res["library_audit"] = dict(lib_ok, max_dev=lib_dev,
                                domain_keys=sorted({dk for (tk, dk, pk) in lib_ops if dk != "full"}),
                                own_reachable_domains=[",".join(map(str, d_)) for d_ in doms])
    res["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "out", "h1_b_blocks.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
