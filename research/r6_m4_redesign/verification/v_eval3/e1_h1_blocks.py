"""e1_h1_blocks.py -- V-eval3 H1(b)(c)(d): stage blocks cut from the DELIVERED QASM3, noiseless TVD, KF.

Path 1: own unitary (v3lib.block_unitary, tensor-reshape state propagation).
Path 2: qiskit.quantum_info.Operator (independent library code path).
Path 3: mqt.qcec for every b-stage block against an own reference permutation circuit (MCX transposition network,
        classically checked on all 32 basis states before use); qcec result must be equivalent(_up_to_global_phase).
Expected actions are computed referee-side from E(F_7) arithmetic: a-stage s (constant [2^(3-s)]G) exact on the
reachable-domain columns D_s (SPEC section 8, ONE global phase), b-stage s (constant [2^(3-s)]Q) exact on all 32
basis states (SPEC section 2, labels 11..15 permuted among themselves, same global phase).  The register placement
and the key of each file are found by search (24 placements x 10 keys must give exactly one consistent pair).
No ID -> key relation is written; only aggregates.
"""
import itertools
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

PLACEMENTS = list(itertools.permutations([0, 2, 3, 4]))
TOL = 1e-9


def cut_stages(ops):
    """Return (stages [dict(reg, i, block)], problems).  Template: H(c) block ifs H(c) measure(c) if-x(c)."""
    probs = []
    stages = []
    pos = 0
    Hc = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]

    def isH(seg):
        return len(seg) == 3 and seg[0][:2] == ("rz", 1) and abs(seg[0][2] - math.pi / 2) < 1e-12 and \
            seg[1] == ("sx", 1) and seg[2][:2] == ("rz", 1) and abs(seg[2][2] - math.pi / 2) < 1e-12

    meas = [k for k, o in enumerate(ops) if o[0] == "measure"]
    order = [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    if [ops[k][2] for k in meas] != order:
        probs.append("measurement order")
    for n, m in enumerate(meas):
        reg, i = order[n]
        seg = ops[pos:m]
        if ops[m][1] != 1:
            probs.append("measure not on control")
        if not isH(seg[:3]):
            probs.append(f"stage {n}: no leading H")
        if not isH(seg[-3:]):
            probs.append(f"stage {n}: no trailing H")
        ifs = seg[-3 - i:-3] if i else []
        for t, o in enumerate(ifs):
            ok = o[0] == "if" and o[1] == (reg, t) and len(o[2]) == 1 and o[2][0][:2] == ("rz", 1) and \
                abs(o[2][0][2] + math.pi / 2 ** (i - t)) < 1e-12
            if not ok:
                probs.append(f"stage {n}: phase correction {t}")
        block = seg[3:len(seg) - 3 - i]
        if any(o[0] in ("measure", "if") for o in block):
            probs.append(f"stage {n}: dynamic op inside block")
        nxt = ops[m + 1] if m + 1 < len(ops) else None
        if not (nxt and nxt[0] == "if" and nxt[1] == (reg, i) and nxt[2] == [("x", 1)]):
            probs.append(f"stage {n}: no conditional reset")
        stages.append(dict(reg=reg, i=i, block=block))
        pos = m + 2
    if pos != len(ops):
        probs.append("trailing ops")
    for o in ops:
        if o[0] == "cz" and tuple(sorted(o[1:])) not in L.T5_EDGES:
            probs.append("cz off T5 edge")
        if o[0] == "if" and any(oo[1] != 1 for oo in o[2]):
            probs.append("conditional body not on control")
    return stages, probs


def idx(c, f, rq):
    return (c << 1) | sum(((f >> b) & 1) << rq[b] for b in range(4))


def check_block(U, rq, table, domain):
    """max deviation of U from the SPEC action (one global phase).  domain None = all 32 states (completion free)."""
    cols, tgt = [], []
    labs = range(11) if domain is None else domain
    for c in (0, 1):
        for f in labs:
            cols.append(idx(c, f, rq))
            tgt.append(idx(c, table[f] if c else f, rq))
    ph = U[tgt[0], cols[0]]
    ph = ph / abs(ph) if abs(ph) > 1e-12 else 1.0
    dev = 0.0
    for col, tg in zip(cols, tgt):
        e = np.zeros(32, complex)
        e[tg] = ph
        dev = max(dev, float(np.abs(U[:, col] - e).max()))
    comp = None
    if domain is None:
        comp = {}
        upper = [idx(c, f, rq) for c in (0, 1) for f in range(11, 16)]
        for c in (0, 1):
            for f in range(11, 16):
                col = idx(c, f, rq)
                k = int(np.argmax(np.abs(U[:, col])))
                fk = None
                for g in range(11, 16):
                    if idx(c, g, rq) == k:
                        fk = g
                if fk is None:
                    dev = max(dev, 1.0)
                    continue
                e = np.zeros(32, complex)
                e[k] = ph
                dev = max(dev, float(np.abs(U[:, col] - e).max()))
                comp[(c, f)] = fk
        for c in (0, 1):
            if sorted(comp.get((c, f), -1) for f in range(11, 16)) != list(range(11, 16)):
                dev = max(dev, 1.0)
    return dev, comp


def qiskit_unitary(block):
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator
    qc = QuantumCircuit(5)
    for o in block:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
    return Operator(qc).data, qc


def perm_circuit(perm):
    """QuantumCircuit with |x> -> |perm[x]> (5 qubits, little-endian) from MCX transpositions."""
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(5)
    cur = list(range(32))
    seq = []
    for x in range(32):
        if cur[x] != perm[x]:
            a, b = cur[x], perm[x]
            seq.append((a, b))
            for z in range(32):
                if cur[z] == a:
                    cur[z] = b
                elif cur[z] == b:
                    cur[z] = a
    for a, b in seq:
        diff = [j for j in range(5) if ((a >> j) & 1) != ((b >> j) & 1)]
        if (a >> diff[0]) & 1:
            a, b = b, a
        k = diff[0]
        for j in diff[1:]:
            qc.cx(k, j)
        ctrl = [j for j in range(5) if j != k]
        zeros = [j for j in ctrl if not (a >> j) & 1]
        for j in zeros:
            qc.x(j)
        qc.mcx(ctrl, k)
        for j in zeros:
            qc.x(j)
        for j in reversed(diff[1:]):
            qc.cx(k, j)
    return qc


def main():
    from mqt import qcec
    from qiskit.quantum_info import Operator
    t0 = time.time()
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    D = L.reachable()
    a_tab = [L.trans_table(C) for C in L.stage_constants(L.G)[0]]
    res = dict(files=0, template_problems=0, blocks_checked=0, a_blocks=0, b_blocks=0, path1_pass=0, path2_pass=0,
               path1_max_dev_a=0.0, path1_max_dev_b=0.0, path2_max_dev_a=0.0, path2_max_dev_b=0.0,
               path_agree_max=0.0, unique_placement_key=0, qcec={}, qcec_perm_classical_ok=0, mutations={},
               kf={}, noiseless={}, structure={})
    keys_found = []
    placements_found = set()
    mut = {}
    mut_files = 0
    tv_max = {"A_qasm_own_sv": 0.0, "B_qasm_own_dm_noiseless": 0.0, "C_opsjson_own_sv": 0.0, "AvsC": 0.0}
    for c in man["circuits"]:
        txt = open(os.path.join(L.W8, c["file"])).read()
        ops = L.qasm_ops(txt)
        opsj = L.ops_from_json(json.load(open(os.path.join(L.W8, "ops", c["id"] + ".json")))["ops"]
                               if isinstance(json.load(open(os.path.join(L.W8, "ops", c["id"] + ".json"))), dict)
                               else json.load(open(os.path.join(L.W8, "ops", c["id"] + ".json"))))
        stages, probs = cut_stages(ops)
        res["files"] += 1
        res["template_problems"] += len(probs)
        Ps = L.sv_law(ops)
        Pdm = L.NoisyDM(None).run(ops).law()
        Pj = L.sv_law(opsj)
        if c["role"] == "kf":
            # KF: blocks = register identity x control rz(alpha); law = product of marginals
            kfdev1 = kfdev2 = 0.0
            alphas = []
            for st in stages:
                U1 = L.block_unitary(st["block"])
                U2, _ = qiskit_unitary(st["block"])
                for U, which in ((U1, 1), (U2, 2)):
                    a = np.angle(U[2, 2] / U[0, 0])
                    ph = U[0, 0]
                    Rz = np.diag([1, np.exp(1j * a)])
                    E = np.zeros((32, 32), complex)
                    for i in range(32):
                        E[i, i] = ph * (Rz[1, 1] if (i >> 1) & 1 else 1)
                    dv = float(np.abs(U - E).max())
                    if which == 1:
                        kfdev1 = max(kfdev1, dv)
                        alphas.append(float(a))
                    else:
                        kfdev2 = max(kfdev2, dv)
            ref = L.kf_ideal()
            prod = np.outer(Ps.sum(1), Ps.sum(0))
            res["kf"] = dict(template_problems=len(probs), blocks=len(stages),
                             max_dev_identity_x_control_rz_path1=kfdev1, path2=kfdev2,
                             control_kick_over_2pi=[round(a / (2 * math.pi), 6) for a in alphas],
                             tvd_noiseless_vs_claimed_ideal=L.tvd(Ps, ref),
                             tvd_noiseless_vs_product_of_own_marginals=L.tvd(Ps, prod),
                             mutual_information_noiseless=L.mutual_info(Ps),
                             cz_total=L.cz_count(ops), cz_per_stage=[L.cz_count(s["block"]) for s in stages],
                             uses_qubit_local4=any(4 in o[1:3] for o in ops if o[0] == "cz"),
                             cz_edges=sorted({tuple(sorted(o[1:])) for o in ops if o[0] == "cz"}))
            tv_max["A_qasm_own_sv"] = max(tv_max["A_qasm_own_sv"], L.tvd(Ps, ref))
            tv_max["B_qasm_own_dm_noiseless"] = max(tv_max["B_qasm_own_dm_noiseless"], L.tvd(Pdm, ref))
            tv_max["C_opsjson_own_sv"] = max(tv_max["C_opsjson_own_sv"], L.tvd(Pj, ref))
            tv_max["AvsC"] = max(tv_max["AvsC"], L.tvd(Ps, Pj))
            continue
        U1s = [L.block_unitary(st["block"]) for st in stages]
        U2s = [qiskit_unitary(st["block"])[0] for st in stages]
        for U1, U2 in zip(U1s, U2s):
            res["path_agree_max"] = max(res["path_agree_max"], float(np.abs(U1 - U2).max()))
        # a-stage consistent placements
        good = []
        for rq in PLACEMENTS:
            if all(check_block(U1s[s], rq, a_tab[s], D[s])[0] < TOL for s in range(4)):
                good.append(rq)
        hits = []
        for rq in good:
            for d in L.KEYS:
                Qp = L.ec_mul(d, L.G)
                b_tab = [L.trans_table(C) for C in L.stage_constants(Qp)[1]]
                if all(check_block(U1s[4 + s], rq, b_tab[s], None)[0] < TOL for s in range(4)):
                    hits.append((rq, d))
        res["unique_placement_key"] += int(len(hits) == 1)
        if len(hits) != 1:
            continue
        rq, d = hits[0]
        keys_found.append((c["role"], d))
        placements_found.add(rq)
        Qp = L.ec_mul(d, L.G)
        b_tab = [L.trans_table(C) for C in L.stage_constants(Qp)[1]]
        for s in range(8):
            tab = a_tab[s] if s < 4 else b_tab[s - 4]
            dom = D[s] if s < 4 else None
            d1, comp = check_block(U1s[s], rq, tab, dom)
            d2, _ = check_block(U2s[s], rq, tab, dom)
            res["blocks_checked"] += 1
            kind = "a" if s < 4 else "b"
            res[kind + "_blocks"] += 1
            res["path1_pass"] += int(d1 < TOL)
            res["path2_pass"] += int(d2 < TOL)
            res[f"path1_max_dev_{kind}"] = max(res[f"path1_max_dev_{kind}"], d1)
            res[f"path2_max_dev_{kind}"] = max(res[f"path2_max_dev_{kind}"], d2)
            if kind == "b":
                perm = list(range(32))
                for cc in (0, 1):
                    for f in range(16):
                        perm[idx(cc, f, rq)] = idx(cc, (tab[f] if cc else f) if f <= 10 else comp[(cc, f)], rq)
                ref = perm_circuit(perm)
                Ur = Operator(ref).data
                okc = all(abs(Ur[perm[x], x] - 1) < 1e-12 for x in range(32))
                res["qcec_perm_classical_ok"] += int(okc)
                _, qb = qiskit_unitary(stages[s]["block"])
                r = qcec.verify(qb, ref)
                eq = str(r.equivalence)
                res["qcec"][eq] = res["qcec"].get(eq, 0) + 1
        # mutation tests on two files
        if mut_files < 2:
            mut_files += 1
            for s in range(8):
                tab = a_tab[s] if s < 4 else b_tab[s - 4]
                dom = D[s] if s < 4 else None
                blk = stages[s]["block"]
                labs = dom if dom is not None else list(range(11))
                outs = [tab[f] for f in labs] + list(labs)
                vb = [b for b in range(4) if len({(o >> b) & 1 for o in outs}) > 1][0]
                first_cz = [k for k, o in enumerate(blk) if o[0] == "cz"][0]
                wrongC = L.ec_add(L.stage_constants(L.G)[0][s] if s < 4 else L.stage_constants(Qp)[1][s - 4], L.G)
                muts = {
                    "delete_first_cz": (blk[:first_cz] + blk[first_cz + 1:], tab),
                    "rz0.3_register_varying_bit": (blk + [("rz", rq[vb], 0.3)], tab),
                    "rz0.3_control": (blk + [("rz", 1, 0.3)], tab),
                    "x_register": (blk + [("x", rq[vb])], tab),
                    "wrong_stage_constant(C+G)": (blk, L.trans_table(wrongC)),
                }
                for name, (mb, mt) in muts.items():
                    U = L.block_unitary(mb)
                    dv, _ = check_block(U, rq, mt, dom)
                    U2, _ = qiskit_unitary(mb)
                    dv2, _ = check_block(U2, rq, mt, dom)
                    key = name
                    m = mut.setdefault(key, [0, 0])
                    m[0] += int(dv > TOL and dv2 > TOL)
                    m[1] += 1
                # off-edge CZ: unitary may be unaffected (cz;cz), so the layout check must reject
                offe = blk + [("cz", 0, 4), ("cz", 0, 4)]
                bad = any(o[0] == "cz" and tuple(sorted(o[1:])) not in L.T5_EDGES for o in offe)
                m = mut.setdefault("off_edge_cz_pair(layout check)", [0, 0])
                m[0] += int(bad)
                m[1] += 1
        ref_law = L.IDEAL[d]
        tv_max["A_qasm_own_sv"] = max(tv_max["A_qasm_own_sv"], L.tvd(Ps, ref_law))
        tv_max["B_qasm_own_dm_noiseless"] = max(tv_max["B_qasm_own_dm_noiseless"], L.tvd(Pdm, ref_law))
        tv_max["C_opsjson_own_sv"] = max(tv_max["C_opsjson_own_sv"], L.tvd(Pj, ref_law))
        tv_max["AvsC"] = max(tv_max["AvsC"], L.tvd(Ps, Pj))
        # also: the key from blocks equals the key nearest in law
        res.setdefault("key_from_blocks_equals_key_from_law", 0)
        res["key_from_blocks_equals_key_from_law"] += int(int(np.argmin([L.tvd(Ps, L.IDEAL[k]) for k in L.KEYS])) + 1 == d)
        res.setdefault("nearest_other_key_tvd_min", 1.0)
        res["nearest_other_key_tvd_min"] = min(res["nearest_other_key_tvd_min"],
                                               min(L.tvd(Ps, L.IDEAL[k]) for k in L.KEYS if k != d))
    res["mutations"] = {k: f"{v[0]}/{v[1]} rejected" for k, v in mut.items()}
    res["noiseless_max_tvd"] = tv_max
    res["targets_cover_keys"] = sorted(d for r, d in keys_found if r == "target") == L.KEYS
    res["kat_keys"] = sorted(d for r, d in keys_found if r == "kat")
    res["n_distinct_placements"] = len(placements_found)
    res["wall_s"] = time.time() - t0
    L.dumpj(res, os.path.join(L.V3, "out", "e1_h1_blocks.json"))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
