"""e2_B_blocks.py -- MILESTONE B: cut every stage block out of the 12 delivered QASM3 files (W6b) and verify SPEC section 2
on ALL 32 basis states with ONE global phase, by two code paths:
  path 1: own 32x32 unitary builder (ev2lib.block_unitary) and own column-by-column check
  path 2: mqt.qcec (alternating checker and construction checker run separately; simulation / ZX checkers OFF;
          elide_permutations / reconstruct_swaps OFF) against an exact reference built here from multi-controlled-X
          transpositions (the reference is itself checked classically on all 32 basis states)
Template check (per stage): H(control) | block | phase corrections if(bit t of same register) rz(-pi/2^(i-t)) | H | measure
| if(bit) x  (conditional reset).  Layout T5 edges (0,1) (1,2) (1,3) (3,4); natives rz, sx, x, cz only.
The register assignment (which local qubit holds label bit 0..3) is inferred: all 24 assignments are tried and the ones
that make all 8 blocks of a file exact are reported (must be exactly one).
Expected permutation: L-direct, identity (lexicographic) frames; constant [2^(3-s)]G (a) / [2^(3-s)]Q (b) with Q = [d]G and
d the file's noiseless key (own simulation, not any sealed list).
Mutation controls (must be rejected by BOTH paths): delete first CZ, rz +0.3 on a register qubit, extra rz(0.3) on the
control, net SWAP of two register qubits, check against a wrong stage constant.
"""
import itertools
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}
CTRL = 1
REGQ = [0, 2, 3, 4]
HOPS = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]


def close(a, b):
    return a[0] == b[0] and a[1] == b[1] and (len(a) < 3 or abs(a[2] - b[2]) < 1e-12)


def cut_stages(ops):
    """returns list of 8 blocks + list of template problems."""
    probs = []
    blocks = []
    i = 0
    for reg in (0, 4):
        for s in range(4):
            if not all(close(ops[i + j], HOPS[j]) for j in range(3)):
                probs.append(f"stage {reg}/{s}: no leading H at {i}")
            i += 3
            m = next(j for j in range(i, len(ops)) if ops[j][0] == "meas")
            seg = ops[i:m]
            if not all(close(seg[-3 + j], HOPS[j]) for j in range(3)):
                probs.append(f"stage {reg}/{s}: no trailing H")
            seg = seg[:-3]
            nif = sum(1 for o in seg if o[0] == "if")
            if nif != s:
                probs.append(f"stage {reg}/{s}: {nif} phase corrections, expected {s}")
            blk = seg[:len(seg) - nif]
            corr = seg[len(seg) - nif:]
            for t, o in enumerate(corr):
                if not (o[0] == "if" and o[1] == reg + t and len(o[2]) == 1 and o[2][0][0] == "rz" and o[2][0][1] == CTRL
                        and abs(o[2][0][2] + math.pi / 2 ** (s - t)) < 1e-12):
                    probs.append(f"stage {reg}/{s}: bad phase correction {o}")
            for o in blk:
                if o[0] not in ("rz", "sx", "x", "cz"):
                    probs.append(f"stage {reg}/{s}: non-native or control-flow op in block {o[0]}")
                if o[0] == "cz" and tuple(sorted(o[1:3])) not in EDGES:
                    probs.append(f"stage {reg}/{s}: CZ off T5 edge {o}")
            if not (ops[m][1] == CTRL and ops[m][2] == reg + s):
                probs.append(f"stage {reg}/{s}: measure {ops[m]}")
            r = ops[m + 1]
            if not (r[0] == "if" and r[1] == reg + s and r[2] == [("x", CTRL)]):
                probs.append(f"stage {reg}/{s}: reset {r}")
            blocks.append(blk)
            i = m + 2
    if i != len(ops):
        probs.append(f"trailing ops {len(ops) - i}")
    return blocks, probs


def idx(c, f, A):
    out = c << CTRL
    for b in range(4):
        out |= ((f >> b) & 1) << A[b]
    return out


def check_block(U, perm, A):
    """SPEC section 2 with identity frames.  Returns (max_dev, completion_ok, control_preserved_on_unused, full_perm)."""
    used = [(c, f) for c in (0, 1) for f in range(11)]
    unused = [(c, f) for c in (0, 1) for f in range(11, 16)]
    tgt = {}
    for c, f in used:
        tgt[idx(c, f, A)] = idx(c, perm[f] if c else f, A)
    j0 = idx(0, 0, A)
    ph = U[tgt[j0], j0]
    ph = ph / abs(ph) if abs(ph) > 1e-9 else 1.0
    unused_idx = {idx(c, f, A) for c, f in unused}
    comp_ok = True
    ctrl_keep = True
    for c, f in unused:
        j = idx(c, f, A)
        col = U[:, j] / ph
        t = int(np.argmax(np.abs(col)))
        if t not in unused_idx:
            comp_ok = False
        if ((t >> CTRL) & 1) != c:
            ctrl_keep = False
        tgt[j] = t
    if sorted(tgt.values()) != list(range(32)):
        comp_ok = False
    Pm = np.zeros((32, 32), complex)
    for j, t in tgt.items():
        Pm[t, j] = 1
    dev = float(np.abs(U - ph * Pm).max())
    return dev, comp_ok, ctrl_keep, tgt


# ------------------------------------------------------------------ path 2: qcec against an MCX reference
def mcx_reference(tgt):
    """list of classical reversible gates realising |j> -> |tgt[j]> (5 qubits)."""
    gates = []
    seen = set()
    for s in range(32):
        if s in seen or tgt[s] == s:
            seen.add(s)
            continue
        cyc = [s]
        while tgt[cyc[-1]] != s:
            cyc.append(tgt[cyc[-1]])
        seen.update(cyc)
        for a in cyc[1:]:
            x, y = cyc[0], a
            D = x ^ y
            p = (D & -D).bit_length() - 1
            if (x >> p) & 1:
                x, y = y, x
            V = [("cx", p, q) for q in range(5) if q != p and (D >> q) & 1]
            pol = [("x", q) for q in range(5) if q != p and not (x >> q) & 1]
            gates += V + pol + [("mcx", [q for q in range(5) if q != p], p)] + pol + V[::-1]
    return gates


def classical_apply(gates, s):
    for g in gates:
        if g[0] == "x":
            s ^= 1 << g[1]
        elif g[0] == "cx":
            if (s >> g[1]) & 1:
                s ^= 1 << g[2]
        elif g[0] == "mcx":
            if all((s >> c) & 1 for c in g[1]):
                s ^= 1 << g[2]
    return s


def qk_block(ops, extra_swap=None):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(5)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        else:
            qc.cz(o[1], o[2])
    if extra_swap:
        qc.swap(*extra_swap)
    return qc


def qk_ref(gates):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(5)
    for g in gates:
        if g[0] == "x":
            qc.x(g[1])
        elif g[0] == "cx":
            qc.cx(g[1], g[2])
        else:
            qc.mcx(g[1], g[2])
    return qc


def qcec_pair(qa, qb, method):
    from mqt import qcec
    kw = dict(run_simulation_checker=False, run_zx_checker=False, run_alternating_checker=(method == "alt"),
              run_construction_checker=(method == "con"), elide_permutations=False, reconstruct_swaps=False,
              timeout=120.0)
    r = qcec.verify(qa, qb, **kw)
    return str(r.equivalence).split(".")[-1]


OKSET = {"equivalent", "equivalent_up_to_global_phase"}


def main():
    t0 = time.time()
    W6B = L.ROOT + "/w6_ldirect/qasm"
    out = dict(files={}, mutations=[], summary={})
    pool_mut = []
    for fid in L.IDS:
        ops, info = L.load_qasm2(f"{W6B}/{fid}.qasm")
        p = L.sv_noiseless(ops)
        d = min(range(1, 11), key=lambda e: L.tvd(p, L.rec_from_uv(L.ideal_uv(e))))
        blocks, probs = cut_stages(ops)
        Q = L.MULT[d]
        consts = [L.mul(c, L.G) for c in (8, 4, 2, 1)] + [L.mul(c, Q) for c in (8, 4, 2, 1)]
        perms = [L.translation_perm(C) for C in consts]
        Us = [L.block_unitary(b) for b in blocks]
        good_A = []
        for A in itertools.permutations(REGQ):
            if all(check_block(U, pm, A)[0] < 1e-9 and check_block(U, pm, A)[1] for U, pm in zip(Us, perms)):
                good_A.append(A)
        A = good_A[0] if good_A else tuple(REGQ)
        rows = []
        for s, (blk, U, pm) in enumerate(zip(blocks, Us, perms)):
            dev, comp, ck, tgt = check_block(U, pm, A)
            ref = mcx_reference(tgt)
            ref_ok = all(classical_apply(ref, j) == tgt[j] for j in range(32))
            qa, qr = qk_block(blk), qk_ref(ref)
            alt = qcec_pair(qa, qr, "alt")
            con = qcec_pair(qa, qr, "con")
            rows.append(dict(stage=("a%d" % s) if s < 4 else ("b%d" % (s - 4)), constant=consts[s], cz=sum(1 for o in blk if o[0] == "cz"),
                             n_ops=len(blk), max_dev=dev, completion_ok=comp, control_kept_on_unused=ck,
                             ref_classical_ok=ref_ok, qcec_alternating=alt, qcec_construction=con,
                             pass_path1=(dev < 1e-9 and comp), pass_path2=(alt in OKSET and con in OKSET and ref_ok)))
            if s in (1, 6):
                pool_mut.append((fid, s, blk, pm, A, perms[(s + 1) % 8], tgt))
        out["files"][fid] = dict(noiseless_key=d, template_problems=probs, n_meas=info["n_meas"], n_if=info["n_if"],
                                 gate_names=info["names"], phys_used=info["phys_used"],
                                 valid_assignments=[list(a) for a in good_A], blocks=rows)
        print(fid, d, "assign", good_A, "probs", len(probs), "maxdev", max(r["max_dev"] for r in rows),
              "qcec", {(r["qcec_alternating"], r["qcec_construction"]) for r in rows}, flush=True)
    # ------------------------------------------------------------------ mutation controls
    for fid, s, blk, pm, A, wrong_pm, tgt in pool_mut:
        ref = mcx_reference(tgt)
        qr = qk_ref(ref)
        czi = next(i for i, o in enumerate(blk) if o[0] == "cz")
        rzi = next(i for i, o in enumerate(blk) if o[0] == "rz" and o[1] != CTRL)
        muts = {
            "delete_first_cz": (blk[:czi] + blk[czi + 1:], None, pm),
            "rz_plus_0.3_register": (blk[:rzi] + [("rz", blk[rzi][1], blk[rzi][2] + 0.3)] + blk[rzi + 1:], None, pm),
            "extra_rz_0.3_control": (blk + [("rz", CTRL, 0.3)], None, pm),
            "net_swap_register": (blk, (A[0], A[2]), pm),
            "wrong_constant": (blk, None, wrong_pm),
        }
        for nm, (mb, sw, ppm) in muts.items():
            U = L.block_unitary(mb)
            if sw:
                S = np.zeros((32, 32))
                for j in range(32):
                    b0, b1 = (j >> sw[0]) & 1, (j >> sw[1]) & 1
                    jj = j & ~(1 << sw[0]) & ~(1 << sw[1]) | (b1 << sw[0]) | (b0 << sw[1])
                    S[jj, j] = 1
                U = S @ U
            dev, comp, ck, tg2 = check_block(U, ppm, A)
            p1_reject = not (dev < 1e-9 and comp)
            if nm == "wrong_constant":
                # path 2: block vs exact reference of the WRONG permutation (same completion rule)
                tw = {}
                for c in (0, 1):
                    for f in range(16):
                        j = idx(c, f, A)
                        tw[j] = idx(c, (ppm[f] if c else f), A) if f < 11 else tgt[j]
                if sorted(tw.values()) != list(range(32)):
                    tw = tgt
                qref = qk_ref(mcx_reference(tw))
            else:
                qref = qr
            qa = qk_block(mb, extra_swap=sw)
            alt = qcec_pair(qa, qref, "alt")
            con = qcec_pair(qa, qref, "con")
            p2_reject = not (alt in OKSET and con in OKSET)
            out["mutations"].append(dict(file=fid, stage=s, mutation=nm, path1_dev=dev, path1_reject=p1_reject,
                                         qcec_alt=alt, qcec_con=con, path2_reject=p2_reject))
    blocks_all = [b for f in out["files"].values() for b in f["blocks"]]
    out["summary"] = dict(
        files=len(out["files"]), blocks=len(blocks_all),
        pass_path1=sum(b["pass_path1"] for b in blocks_all), pass_path2=sum(b["pass_path2"] for b in blocks_all),
        max_dev=max(b["max_dev"] for b in blocks_all),
        control_kept_on_unused=sum(b["control_kept_on_unused"] for b in blocks_all),
        template_problems=sum(len(f["template_problems"]) for f in out["files"].values()),
        unique_assignment_all_files=all(len(f["valid_assignments"]) == 1 for f in out["files"].values()),
        assignments={k: f["valid_assignments"] for k, f in out["files"].items()},
        noiseless_keys={k: f["noiseless_key"] for k, f in out["files"].items()},
        cz_per_file={k: sum(b["cz"] for b in f["blocks"]) for k, f in out["files"].items()},
        mutations=len(out["mutations"]),
        mutations_rejected_path1=sum(m["path1_reject"] for m in out["mutations"]),
        mutations_rejected_path2=sum(m["path2_reject"] for m in out["mutations"]),
        mutations_rejected_both=sum(m["path1_reject"] and m["path2_reject"] for m in out["mutations"]),
        seconds=time.time() - t0)
    L.dump(out, os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e2_B.json"))
    print(out["summary"])


if __name__ == "__main__":
    main()
