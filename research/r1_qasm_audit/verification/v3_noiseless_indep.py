"""V3 (independent check of R1-G3): exact noiseless simulation of the FULL dynamic circuit.

Different path from r1/s3: qiskit-loaded circuit, qiskit Operator for every maximal run of
unitary gates, own branch bookkeeping, different local qubit order, ideal distribution
from QPE amplitudes (vlib.ideal), all 4 bit-order conventions x d=1..10 tested.
Also: TVD between ideal distributions of different keys (how distinguishable they are).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

fp = os.path.join(V.HERE, "flat_items.json")
items = json.load(open(fp)) if os.path.exists(fp) else V.flatten(V.load_qiskit())
BIT = {f"ca[{i}]": i for i in range(4)}
BIT.update({f"cb[{i}]": 4 + i for i in range(4)})


def simulate(items, psi0=None):
    psi = np.zeros((32, 1), complex)
    if psi0 is None:
        psi[0, 0] = 1
    else:
        psi[:, 0] = psi0
    rec = np.zeros(1, dtype=np.int64)
    run = []

    def flush(psi, run):
        if run:
            psi = V.operator_of(run) @ psi
        return psi

    for it in items:
        if it[0] == "u":
            run.append(it)
            continue
        psi = flush(psi, run)
        run = []
        if it[0] == "m":
            q, b = it[1], BIT[it[2]]
            mask1 = ((np.arange(32) >> q) & 1).astype(bool)
            p0 = np.where(mask1[:, None], 0, psi)
            p1 = np.where(mask1[:, None], psi, 0)
            psi = np.concatenate([p0, p1], axis=1)
            rec = np.concatenate([rec, rec | (1 << b)])
        else:
            b = BIT[it[1]]
            sel = ((rec >> b) & 1) == 1
            if sel.any():
                psi[:, sel] = V.operator_of(it[2]) @ psi[:, sel]
    psi = flush(psi, run)
    pr = np.zeros(256)
    np.add.at(pr, rec, (np.abs(psi) ** 2).sum(axis=0))
    return pr


def to_uv(pr, a_lsb=True, b_lsb=True):
    P = np.zeros((16, 16))
    rev = [int(f"{x:04b}"[::-1], 2) for x in range(16)]
    for r in range(256):
        a, b = r & 15, r >> 4
        P[a if a_lsb else rev[a], b if b_lsb else rev[b]] += pr[r]
    return P


res = {}
t0 = time.time()
pr = simulate(items)
res["seconds"] = round(time.time() - t0, 1)
res["total_prob"] = float(pr.sum())
np.save(os.path.join(V.HERE, "v3_noiseless_P256.npy"), pr)

tab = {}
for a_lsb in (True, False):
    for b_lsb in (True, False):
        P = to_uv(pr, a_lsb, b_lsb)
        for d in range(1, 11):
            tab[f"ca_lsb={a_lsb},cb_lsb={b_lsb},d={d}"] = V.tvd(P, V.ideal(d))
best = min(tab, key=tab.get)
res["best_convention"] = best
res["best_tvd"] = tab[best]
res["tvd_lsb_lsb_d7"] = tab["ca_lsb=True,cb_lsb=True,d=7"]
res["tvd_lsb_lsb_d4(=-7 mod 11)"] = tab["ca_lsb=True,cb_lsb=True,d=4"]
res["tvd_lsb_lsb_d8(roadmap Q=(5,6))"] = tab["ca_lsb=True,cb_lsb=True,d=8"]
res["tvd_msb_msb_d7"] = tab["ca_lsb=False,cb_lsb=False,d=7"]
res["second_best"] = sorted(tab.items(), key=lambda kv: kv[1])[1]
P = to_uv(pr)
res["max_abs_cell_diff_vs_ideal_d7"] = float(np.abs(P - V.ideal(7)).max())

# compare with r1's saved noiseless distribution (both are record-indexed ca bits 0..3, cb bits 4..7)
r1p = os.path.join(os.path.dirname(V.HERE), "data_noiseless_P256.npy")
if os.path.exists(r1p):
    res["max_abs_diff_vs_r1_saved_P256"] = float(np.abs(np.load(r1p) - pr).max())

# distinguishability of ideal distributions
Dm = np.array([[V.tvd(V.ideal(a), V.ideal(b)) for b in range(1, 11)] for a in range(1, 11)])
res["ideal_tvd_d7_vs_others"] = {d: float(Dm[6, d - 1]) for d in range(1, 11) if d != 7}
res["ideal_tvd_uniform_vs_d7"] = V.tvd(V.ideal(7), np.full((16, 16), 1 / 256))

# canary: eigenstate |psi_1> of '+G' (own construction using the blind orbit states)
orb = json.load(open(os.path.join(V.HERE, "out_v2_oracle_blind.json")))["orbit_states(k->reg bits, bit j = qubit [$2,$4,$16,$23][j])"]
for kk in (1,):
    psi0 = np.zeros(32, complex)
    for j in range(11):
        psi0[orb[j] << 1] = np.exp(-2j * np.pi * j * kk / 11) / np.sqrt(11)   # control (bit 0) = 0
    Pk = to_uv(simulate(items, psi0))
    single = lambda k: np.outer(V.qpe_prob(k / 11), V.qpe_prob(((k * 7) % 11) / 11))  # noqa: E731
    res[f"canary_k{kk}_tvd_vs_mode_k"] = V.tvd(Pk, single(kk))
    res[f"canary_k{kk}_tvd_vs_mode_minus_k"] = V.tvd(Pk, single(11 - kk))

print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(V.HERE, "out_v3_noiseless.json"), "w"), indent=1)
