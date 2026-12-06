"""Goal 2: point-label encoding and oracle correctness of every stage of the QASM file.

For each of the 8 stages the coherent ops before the stage's measurement are collected
(the classically conditioned rz corrections are excluded; they are diagonal on the
control and commute with a controlled permutation). With H_c = exact Hadamard on the
control ($3), C_s := H_c . U_coh . H_c must equal e^{i phi} * CPerm_s, where
CPerm_s |c>|label(P)> = |c>|label(P + c*C_s)>.

Checks:
  * stage points vs public multiples [2^(3-i)]G and [2^(3-i)]Q (Q = (3,2), header)
  * search over all 24 assignments of the 4 label bits to $2,$4,$16,$23
  * max |C_s - e^{i phi} CPerm_s| over the valid subspace (control x labels 0..10)
    and over the full 32-dim space, phase spread of the non-zero entries
  * behaviour on unused labels 11..15
  * SWAP restoration: identity layout at the end of each stage
  * independent equivalence check with mqt.qcec against a gate-level logical reference
    (transformation-based MCT synthesis written here)
"""
import itertools
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1lib as L  # noqa: E402
import numpy as np  # noqa: E402

ops, stages = L.parse_qasm(L.ORIG_QASM)
bounds = [s["op_start"] for s in stages] + [len(ops)]
H1 = L.apply_1q(np.eye(32, dtype=complex), L.HM, L.CTRL)
REG = [0, 2, 3, 4]  # local indices of $2,$4,$16,$23
Qpub = (3, 2)       # public key written in the QASM header

res = {"curve": "E(F_7): y^2=x^3+2x+6", "lex_points": {i + 1: P for i, P in enumerate(L.LEX_POINTS)}}
res["multiples_of_G"] = {k: L.ec_mul(k, L.G_PT) for k in range(1, 11)}
res["d_for_header_Q"] = next(k for k in range(1, 11) if L.ec_mul(k, L.G_PT) == Qpub)
res["d_for_roadmap_Q_5_6"] = next(k for k in range(1, 11) if L.ec_mul(k, L.G_PT) == (5, 6))


def stage_blocks():
    out = []
    for si, st in enumerate(stages):
        seg = ops[bounds[si]:bounds[si + 1]]
        meas = [o[0] for o in seg].index("measure")
        coh = [o for o in seg[:meas] if o[0] != "if"]
        corr = [o for o in seg[:meas] if o[0] == "if"]
        out.append((coh, corr, seg[meas + 1:]))
    return out


BLK = stage_blocks()


def sidx(c, label, sigma):
    idx = c << L.CTRL
    for j in range(4):
        if (label >> j) & 1:
            idx |= 1 << sigma[j]
    return idx


def ideal_cperm(Cpt, sigma, invalid_map=None):
    """32x32 permutation; invalid labels 11..15 mapped by invalid_map (default identity)."""
    M = np.zeros((32, 32), dtype=complex)
    for c in (0, 1):
        for lab in range(16):
            if lab <= 10:
                tgt = L.LABEL_OF[L.ec_add(L.POINT_OF[lab], Cpt)] if c else lab
            else:
                tgt = lab if (c == 0 or invalid_map is None) else invalid_map[lab]
            M[sidx(c, tgt, sigma), sidx(c, lab, sigma)] = 1
    return M


# ---- stage points vs public multiples
stage_rows = []
for si, st in enumerate(stages):
    j = 3 - st["i"]
    base = L.G_PT if st["reg"] == "ca" else Qpub
    expect = L.ec_mul(1 << j, base)
    stage_rows.append(dict(stage=f"{st['reg']}[{st['i']}]", header_label=st["label"], header_point=st["point"],
                           lex_label_of_header_point=L.LABEL_OF[st["point"]],
                           expected=f"[{1 << j}]{'G' if st['reg'] == 'ca' else 'Q'}", expected_point=expect,
                           header_matches_expected=(tuple(st["point"]) == expect),
                           label_is_lexicographic=(L.LABEL_OF[st["point"]] == st["label"])))
res["stage_points"] = stage_rows

# ---- encoding search
Cs = [H1 @ L.unitary_of(coh) @ H1 for coh, _, _ in BLK]
good_sigmas = []
for sigma in itertools.permutations(REG):
    ok = True
    for si, st in enumerate(stages):
        perm = np.abs(Cs[si]).argmax(axis=0)
        for lab in range(11):
            tgt = L.LABEL_OF[L.ec_add(L.POINT_OF[lab], L.POINT_OF[st["label"]])]
            if perm[sidx(1, lab, sigma)] != sidx(1, tgt, sigma) or perm[sidx(0, lab, sigma)] != sidx(0, lab, sigma):
                ok = False
                break
        if not ok:
            break
    if ok:
        good_sigmas.append(sigma)
res["n_bit_orders_tested"] = 24
res["matching_bit_orders"] = [[L.PHYS[q] for q in s] for s in good_sigmas]
assert len(good_sigmas) == 1
SIG = good_sigmas[0]
res["encoding"] = {"label_bit_to_physical_qubit": {f"bit{j}": L.PHYS[SIG[j]] for j in range(4)},
                   "control": 3, "label0": "O (point at infinity)", "labels1_10": "lexicographic (x,y)"}

# ---- per-stage deviation
valid_cols = [sidx(c, lab, SIG) for c in (0, 1) for lab in range(11)]
rows = []
for si, st in enumerate(stages):
    C = Cs[si]
    perm = np.abs(C).argmax(axis=0)
    # invalid-label behaviour
    inv = {}
    for c in (0, 1):
        for lab in range(11, 16):
            out_idx = perm[sidx(c, lab, SIG)]
            out_c = (out_idx >> L.CTRL) & 1
            out_lab = sum(((out_idx >> SIG[j]) & 1) << j for j in range(4))
            inv[f"c{c}:{lab}"] = (out_c, out_lab)
    inv_map_c1 = {lab: inv[f"c1:{lab}"][1] for lab in range(11, 16)}
    invalid_closed = all(inv[f"c{c}:{lab}"][0] == c and inv[f"c{c}:{lab}"][1] >= 11 for c in (0, 1) for lab in range(11, 16))
    I_id = ideal_cperm(L.POINT_OF[st["label"]], SIG)              # identity on invalid labels
    I_obs = ideal_cperm(L.POINT_OF[st["label"]], SIG, inv_map_c1)  # observed invalid map
    # global phase fitted on the valid subspace
    sub = C[np.ix_(valid_cols, valid_cols)]
    Isub = I_id[np.ix_(valid_cols, valid_cols)]
    ov = np.trace(Isub.conj().T @ sub) / len(valid_cols)
    ph = ov / abs(ov)
    dev_valid = float(np.max(np.abs(sub - ph * Isub)))
    fro_valid = float(np.linalg.norm(sub - ph * Isub))
    ent = np.array([C[perm[j], j] for j in range(32)])
    rel_phase_valid = float(np.max(np.abs(np.angle(ent[valid_cols] / ph))))
    dev_full_obs = float(np.max(np.abs(C - ph * I_obs)))
    dev_full_id = float(np.max(np.abs(C - ph * I_id)))
    rel_phase_all = float(np.max(np.abs(np.angle(ent / ph))))
    coh, corr, after = BLK[si]
    rows.append(dict(stage=f"{st['reg']}[{st['i']}]", C=f"P_{st['label']}{st['point']}",
                     n_coherent_ops=len(coh), n_cz=sum(o[0] == "cz" for o in coh),
                     n_conditional_corrections=len(corr),
                     global_phase_rad=float(np.angle(ph)),
                     max_abs_dev_valid_subspace=dev_valid, frobenius_dev_valid=fro_valid,
                     max_rel_phase_valid_rad=rel_phase_valid,
                     max_abs_dev_full32_vs_observed_invalid_map=dev_full_obs,
                     max_rel_phase_full32_rad=rel_phase_all,
                     max_abs_dev_full32_vs_identity_on_invalid=dev_full_id,
                     invalid_labels_closed=invalid_closed,
                     invalid_map_c1={str(k): int(v) for k, v in inv_map_c1.items()},
                     invalid_identity_c1=all(inv_map_c1[k] == k for k in inv_map_c1),
                     ops_after_measure=str(after)))
res["stages"] = rows
res["swap_restoration_identity_layout_all_stages"] = all(r["max_abs_dev_valid_subspace"] < 1e-9 for r in rows)


# ---- independent check with mqt.qcec
def mmd_synthesis(perm, n):
    """Transformation-based synthesis (Miller-Maslov-Dueck, output side).
    Returns list of (controls_mask, target) MCT gates with positive controls such that
    applying the gates in order to |x> yields |perm[x]>."""
    f = list(perm)
    gates = []  # gates applied on the output side, collected in reverse
    for i in range(1 << n):
        if f[i] == i:
            continue
        y = f[i]
        # step 1: set bits that are 1 in i but 0 in y (controls = 1-bits of y)
        for b in range(n):
            if (i >> b) & 1 and not (y >> b) & 1:
                cm = y
                gates.append((cm, b))
                f = [v ^ (1 << b) if (v & cm) == cm else v for v in f]
                y = f[i]
        # step 2: clear bits that are 1 in y but 0 in i (controls = 1-bits of i)
        for b in range(n):
            if (y >> b) & 1 and not (i >> b) & 1:
                cm = i
                gates.append((cm, b))
                f = [v ^ (1 << b) if (v & cm) == cm else v for v in f]
                y = f[i]
        assert f[i] == i
    assert all(f[x] == x for x in range(1 << n))
    return list(reversed(gates))


def qcec_check():
    from qiskit import QuantumCircuit
    from mqt import qcec
    out = []
    for si, st in enumerate(stages):
        coh = BLK[si][0]
        act = QuantumCircuit(5)
        for o in coh:
            if o[0] == "rz":
                act.rz(o[2], o[1])
            elif o[0] == "sx":
                act.sx(o[1])
            elif o[0] == "x":
                act.x(o[1])
            elif o[0] == "cz":
                act.cz(o[1], o[2])
        Cperm = np.abs(Cs[si]).argmax(axis=0)
        inv_map = {lab: rows[si]["invalid_map_c1"][str(lab)] for lab in range(11, 16)}
        refs = {}
        for name, imap in (("ideal_valid+observed_invalid", inv_map), ("ideal_valid+identity_invalid", None)):
            Mp = ideal_cperm(L.POINT_OF[st["label"]], SIG, imap)
            perm = [int(np.argmax(Mp[:, x])) for x in range(32)]
            gates = mmd_synthesis(perm, 5)
            ref = QuantumCircuit(5)
            ref.h(L.CTRL)
            for cm, t in gates:
                ctr = [b for b in range(5) if (cm >> b) & 1]
                if not ctr:
                    ref.x(t)
                else:
                    ref.mcx(ctr, t)
            ref.h(L.CTRL)
            t0 = time.time()
            r = qcec.verify(act, ref)
            refs[name] = dict(equivalence=str(r.equivalence), n_mct=len(gates), seconds=round(time.time() - t0, 3))
        out.append(dict(stage=f"{st['reg']}[{st['i']}]", **refs))
    return out


try:
    res["qcec"] = qcec_check()
except Exception as e:  # noqa: BLE001
    res["qcec_error"] = repr(e)

# ---- aside: the package's own logical oracles in pillar2 (gate lists copied as DATA, not imported)
P2_DATA = {
    1: [("CX", 0, 2), ("C3X", 0, 2, 3, 4), ("C3X", 0, 1, 4, 3), ("CCX", 0, 2, 3), ("C3X", 0, 1, 3, 2), ("CCX", 0, 2, 4),
        ("CCX", 0, 3, 2), ("CCX", 0, 4, 1), ("C3X", 0, 1, 2, 4), ("CCX", 0, 4, 3), ("CCX", 0, 1, 4), ("CCX", 0, 3, 1)],
    7: [("CX", 0, 4), ("CCX", 0, 4, 3), ("CCX", 0, 3, 2), ("CCX", 0, 3, 1), ("CCX", 0, 1, 4), ("C3X", 0, 2, 4, 3),
        ("C3X", 0, 1, 3, 4), ("CCX", 0, 4, 2), ("CCX", 0, 2, 1), ("C3X", 0, 1, 4, 2), ("CCX", 0, 3, 4)],
}
aside = {}
for k, gl in P2_DATA.items():
    def run(x):
        for g in gl:
            ctr, t = g[1:-1], g[-1]
            if all((x >> c) & 1 for c in ctr):
                x ^= 1 << t
        return x
    found = []
    for order in itertools.permutations([1, 2, 3, 4]):
        for C in [None] + L.LEX_POINTS:
            okk = True
            for lab in range(11):
                x = 1 | sum(((lab >> j) & 1) << order[j] for j in range(4))
                y = run(x)
                tgt = L.LABEL_OF[L.ec_add(L.POINT_OF[lab], C)]
                if y != (1 | sum(((tgt >> j) & 1) << order[j] for j in range(4))):
                    okk = False
                    break
            if okk:
                found.append(dict(bit_order=order, adds_point=C, adds_label=L.LABEL_OF[C]))
    aside[f"pillar2_P7_ORACLES[{k}]"] = found
res["aside_pillar2_logical_oracles"] = aside

print(json.dumps(res, indent=1, default=str, ensure_ascii=False))
with open(os.path.join(L.HERE, "out_s2_oracle.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=str, ensure_ascii=False)
