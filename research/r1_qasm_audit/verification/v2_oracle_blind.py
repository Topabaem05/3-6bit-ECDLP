"""V2 (independent check of R1-G2) -- blind structure check of the 8 stage oracles.

Different path from r1/s2: qiskit Operator on the qiskit-loaded circuit, different local
qubit order, and NO prior label hypothesis:
  1. For each stage take the unitary instructions before its measurement (conditional rz
     corrections excluded; they are diagonal on the control). C = H_c U H_c.
  2. Check the off-diagonal control blocks vanish, the c=0 block is e^{i a} * Identity(16)
     (=> layout restored / SWAPs undone), and the c=1 block is e^{i a} * permutation with
     the SAME phase on the reachable states (=> global phase only).
  3. Blind labelling: orbit of |reg=0000> under the c=1 permutation of stage ca[3] defines
     state(k) := Pi_{ca3}^k |0000>. Require an 11-cycle. Then for every stage find m such
     that Pi_s state(k) = state(k+m mod 11) for all k. Expect ca: 8,4,2,1 and
     cb: 8d,4d,2d,d (mod 11) for ONE d -> d is read off the circuit (public Q = [d]G).
  4. Only afterwards compare state(k) with the lexicographic label of [k]G (own curve code)
     under the bit order $2,$4,$16,$23 = label bits 0..3.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

fp = os.path.join(V.HERE, "flat_items.json")
items = json.load(open(fp)) if os.path.exists(fp) else V.flatten(V.load_qiskit())

# ---- split into stages: stage s = items after previous measurement's reset, up to measure s
stages = []
cur = []
for it in items:
    if it[0] == "m":
        stages.append(dict(coh=[x for x in cur if x[0] == "u"], conds=[x for x in cur if x[0] == "if"], meas=it))
        cur = []
    else:
        cur.append(it)
assert len(stages) == 8
# the item right after each measurement is the conditional reset; it lands in `cur` of the next
# stage as an 'if' -> excluded from coh automatically (it is the x reset, applied only to c).

Hc = np.kron(np.eye(16), np.array([[1, 1], [1, -1]]) / np.sqrt(2))  # local 0 = control = LSB in qiskit
res = {"local_order": "0=$3(control) 1=$2 2=$4 3=$16 4=$23 (qiskit little-endian)"}
perms, rows = [], []
for s, st in enumerate(stages):
    U = V.operator_of(st["coh"])
    C = Hc @ U @ Hc
    # index = c + 2*reg
    B = {(a, b): C[a::2, b::2] for a in (0, 1) for b in (0, 1)}  # B[(out_c,in_c)][reg_out, reg_in]
    off = max(np.abs(B[(0, 1)]).max(), np.abs(B[(1, 0)]).max())
    M0, M1 = B[(0, 0)], B[(1, 1)]
    ph0 = np.trace(M0) / 16
    perm = np.abs(M1).argmax(axis=0)
    is_perm = sorted(perm.tolist()) == list(range(16))
    P1 = np.zeros((16, 16), complex)
    P1[perm, np.arange(16)] = 1
    ph = ph0 / abs(ph0)
    dev0 = float(np.abs(M0 - ph * np.eye(16)).max())
    dev1_all = float(np.abs(M1 - ph * P1).max())
    perms.append(perm)
    rows.append(dict(stage=st["meas"][2], n_cz=sum(1 for x in st["coh"] if x[1] == "cz"),
                     n_cond_corrections=len(st["conds"]), offdiag_ctrl_flip_max=float(off),
                     c0_block_dev_from_phase_identity=dev0, c1_is_permutation=is_perm,
                     c1_dev_from_same_phase_perm_all16=dev1_all, global_phase_rad=float(np.angle(ph))))

# ---- blind labelling from stage ca[3] (index 3)
orb = [0]
while True:
    nxt = int(perms[3][orb[-1]])
    if nxt == orb[0]:
        break
    orb.append(nxt)
    if len(orb) > 16:
        break
res["orbit_length_of_reg0_under_ca3"] = len(orb)
res["orbit_states(k->reg bits, bit j = qubit [$2,$4,$16,$23][j])"] = orb
pos = {stt: k for k, stt in enumerate(orb)}
ms = []
for s in range(8):
    found = None
    for m in range(11):
        if all(int(perms[s][orb[k]]) == orb[(k + m) % 11] for k in range(11)):
            found = m
            break
    ms.append(found)
    rows[s]["translation_m_in_units_of_ca3"] = found
    rows[s]["orbit_closed_under_stage"] = all(int(perms[s][x]) in pos for x in orb)
res["translations"] = ms
d_read = ms[7]
res["d_read_from_cb3"] = d_read
res["ca_pattern_ok(8,4,2,1)"] = ms[:4] == [8, 4, 2, 1]
res["cb_pattern_ok(8d,4d,2d,d)"] = ms[4:] == [(8 * d_read) % 11, (4 * d_read) % 11, (2 * d_read) % 11, d_read]

# ---- relative phase on the orbit (valid) states only: phase of M1 entries vs phase of M0
relph = []
for s, st in enumerate(stages):
    U = V.operator_of(st["coh"])
    C = Hc @ U @ Hc
    M0, M1 = C[0::2, 0::2], C[1::2, 1::2]
    ph = np.trace(M0) / abs(np.trace(M0))
    vals = [M1[perms[s][x], x] / ph for x in orb] + [M0[x, x] / ph for x in orb]
    relph.append(float(np.max(np.abs(np.angle(vals)))))
    rows[s]["max_rel_phase_on_valid_states_rad"] = relph[-1]
    rows[s]["min_abs_entry_on_valid_states"] = float(min(abs(v) for v in vals))
    unused = [x for x in range(16) if x not in pos]
    rows[s]["unused_states_map_c1"] = {int(x): int(perms[s][x]) for x in unused}
res["stages"] = rows

# ---- only now: compare with lexicographic label hypothesis
lex = sorted(V.pts_on_curve())
lab = {None: 0}
lab.update({P: i + 1 for i, P in enumerate(lex)})
lex_ok = all(orb[k] == lab[V.mul(k, V.G)] for k in range(11))
res["orbit_equals_lex_label_of_kG_with_bitorder_$2,$4,$16,$23"] = lex_ok
res["kG"] = {k: V.mul(k, V.G) for k in range(11)}
res["Q_header"] = (3, 2)
res["d_such_that_dG=(3,2)"] = [k for k in range(1, 11) if V.mul(k, V.G) == (3, 2)]
res["d_such_that_dG=(5,6)"] = [k for k in range(1, 11) if V.mul(k, V.G) == (5, 6)]
res["max_dev_any_stage"] = max(max(r["c0_block_dev_from_phase_identity"], r["c1_dev_from_same_phase_perm_all16"],
                                   r["offdiag_ctrl_flip_max"]) for r in rows)

# ---- negative controls: drop one CZ (several positions) from stage ca[2]; full criterion must fail
def full_criterion(Cx, s_idx):
    M0, M1 = Cx[0::2, 0::2], Cx[1::2, 1::2]
    off = max(np.abs(Cx[0::2, 1::2]).max(), np.abs(Cx[1::2, 0::2]).max())
    ph = np.trace(M0) / max(abs(np.trace(M0)), 1e-300)
    dev0 = np.abs(M0 - ph * np.eye(16)).max()
    want = np.zeros((16, 16), complex)
    for k in range(11):
        want[orb[(k + ms[s_idx]) % 11], orb[k]] = 1
    dev1 = max(abs(M1[orb[(k + ms[s_idx]) % 11], orb[k]] - ph) for k in range(11))
    return bool(off < 1e-9 and dev0 < 1e-9 and dev1 < 1e-9), float(max(off, dev0, dev1))


neg = []
czpos = [i for i, x in enumerate(stages[2]["coh"]) if x[1] == "cz"]
for j in (0, len(czpos) // 3, len(czpos) // 2, (2 * len(czpos)) // 3, len(czpos) - 1):
    bad = list(stages[2]["coh"])
    del bad[czpos[j]]
    ok, dev = full_criterion(Hc @ V.operator_of(bad) @ Hc, 2)
    neg.append(dict(dropped_cz_index=j, passes_criterion=ok, max_dev=dev))
res["negative_controls_ca2_drop_one_cz"] = neg
res["negative_controls_all_detected"] = all(not n["passes_criterion"] for n in neg)
res["positive_control_criterion_all_stages"] = [full_criterion(Hc @ V.operator_of(st["coh"]) @ Hc, s)[0] for s, st in enumerate(stages)]

print(json.dumps(res, indent=1, default=str))
json.dump(res, open(os.path.join(V.HERE, "out_v2_oracle_blind.json"), "w"), indent=1, default=str)
