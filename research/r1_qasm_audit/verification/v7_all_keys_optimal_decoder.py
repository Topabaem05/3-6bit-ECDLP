"""V7 (extension; tests the ROBUSTNESS of R1-G6a against the decoder choice).

R1 used an eta-model decoder (eta*P_d + (1-eta)*U) because no circuits exist for d != 7.
Here hypothetical gate-level circuits for ALL keys d' = 1..10 are assembled from the file's
OWN stage blocks: the 8 stages contain controlled adders of [m]G for m in {8,4,2,1,1,6,3,7};
the inverse (reversed, daggered) block of +[m]G is a controlled adder of +[11-m]G with the
same CZ / sx counts (sx^dagger = rz(pi) sx rz(pi), rz virtual), so m = 5, 9, 10 come from the
inverses of 6, 2, 1. Corrections rz(-pi/2^(i-t)) are re-inserted before the final H.
Checks: key 7 rebuild == original item list; noiseless rebuild of every key == ideal(d').
Then, with the SAME (assumed) noise model as R1 (v6 implementation), the noisy distributions
Q_d' of all 10 keys are simulated and the OPTIMAL noise-aware ML decoder (exact Q_d' models)
is evaluated: KL(Q_d* || Q_d), shots for expected gap = tau, Monte-Carlo P(ML), P(cert),
P(false cert) at 8,192 shots, for every true key d*.
ASSUMPTION: the hypothetical circuits for d' != 7 have the same architecture/noise as the file.
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402
import v6_noise_indep as S  # noqa: E402

items = json.load(open(os.path.join(V.HERE, "flat_items.json")))
ms_idx = [i for i, x in enumerate(items) if x[0] == "m"]
blocks, starts = [], [0] + [m + 1 for m in ms_idx[:-1]]
for s in range(8):
    seg = items[starts[s]:ms_idx[s]]
    blocks.append([x for x in seg if x[0] == "u"])
STAGE_M = [8, 4, 2, 1, 1, 6, 3, 7]


def ctrl_positions(blk):
    return [i for i, x in enumerate(blk) if 0 in x[3]]


H3 = [("rz", math.pi / 2), ("sx", None), ("rz", math.pi / 2)]
for b in blocks:
    cp = ctrl_positions(b)
    first = [(b[i][1], b[i][2][0] if b[i][2] else None) for i in cp[:3]]
    last = [(b[i][1], b[i][2][0] if b[i][2] else None) for i in cp[-3:]]
    assert all(f[0] == h[0] and (h[1] is None or abs(f[1] - h[1]) < 1e-12) for f, h in zip(first, H3)), first
    assert all(f[0] == h[0] and (h[1] is None or abs(f[1] - h[1]) < 1e-12) for f, h in zip(last, H3)), last


def dagger_block(blk):
    """Reverse + dagger. Returns (items, insertion index before the image of the initial H)."""
    cp = ctrl_positions(blk)
    h_orig = set(cp[:3])
    out, ins = [], None
    for i in range(len(blk) - 1, -1, -1):
        x = blk[i]
        if i == cp[2] and ins is None:
            ins = len(out)       # corrections go right before dagger(initial H)
        if x[1] == "rz":
            out.append(["u", "rz", [-x[2][0]], x[3]])
        elif x[1] == "sx":
            q = x[3]
            out += [["u", "rz", [math.pi], q], ["u", "sx", [], q], ["u", "rz", [math.pi], q]]
        elif x[1] in ("cz", "x"):
            out.append(list(x))
        else:
            raise ValueError(x)
    assert ins is not None and h_orig
    return out, ins


LIB = {}
for s, m in enumerate(STAGE_M):          # direct blocks; cb blocks preferred for m in {1,6,3,7}
    if m not in LIB or s >= 4:
        b = blocks[s]
        LIB[m] = ("direct", s, [list(x) for x in b], ctrl_positions(b)[-3])
for m in range(1, 11):
    if m not in LIB:
        src = 11 - m
        s = [k for k, mm in enumerate(STAGE_M) if mm == src][-1]
        out, ins = dagger_block(blocks[s])
        LIB[m] = ("inverse_of_stage", s, out, ins)


def build(d):
    out = []
    for s in range(8):
        reg, i = ("ca", s) if s < 4 else ("cb", s - 4)
        m = STAGE_M[s] if s < 4 else ((1 << (3 - i)) * d) % 11
        kind, src, blk, ins = LIB[m] if s >= 4 else ("direct", s, [list(x) for x in blocks[s]], ctrl_positions(blocks[s])[-3])
        corr = [["if", f"{reg}[{t}]", [["u", "rz", [-math.pi / 2 ** (i - t)], [0]]]] for t in range(i)]
        out += blk[:ins] + corr + blk[ins:]
        out += [["m", 0, f"{reg}[{i}]"], ["if", f"{reg}[{i}]", [["u", "x", [], [0]]]]]
    return out


res = {"library": {m: dict(kind=v[0], source_stage=v[1], n_cz=sum(1 for x in v[2] if x[1] == "cz")) for m, v in sorted(LIB.items())}}
res["key7_rebuild_identical_to_file"] = (json.dumps(build(7)) == json.dumps(items))

# noiseless validation for every key
noiseless = {}
for d in range(1, 11):
    S.items = build(d)
    pr = S.run(0, 0, 0, None, None, **S.FAST)
    noiseless[d] = V.tvd(S.to_uv(pr), V.ideal(d))
res["noiseless_tvd_rebuild_vs_ideal"] = noiseless
assert max(noiseless.values()) < 1e-10, noiseless

SETTINGS = {
    "A_additive_fast_e2=1e-3_ro=1e-2_T1=300_T2=200(best additive grid point)":
        dict(e1=2e-4, e2=1e-3, e_ro=0.01, T1=300e-6, T2=200e-6, **S.FAST),
    "B_additive_fast_e2=2e-3_ro=1e-2_T1=300_T2=200":
        dict(e1=2e-4, e2=2e-3, e_ro=0.01, T1=300e-6, T2=200e-6, **S.FAST),
    "C_additive_slow_e2=3e-3_ro=2e-2_T1=150_T2=100":
        dict(e1=2e-4, e2=3e-3, e_ro=0.02, T1=150e-6, T2=100e-6, **S.SLOW),
    "D_budgeted_fast_e2=1e-3_ro=1e-2_T1=300_T2=200(best budgeted grid point)": None,   # filled below
    "E_hypothetical_fast_e2=5e-4_ro=1e-2_T1=300_T2=200":
        dict(e1=2e-4, e2=5e-4, e_ro=0.01, T1=300e-6, T2=200e-6, **S.FAST),
    "F_hypothetical_fast_e2=2e-4_ro=1e-2_T1=300_T2=200":
        dict(e1=2e-4, e2=2e-4, e_ro=0.01, T1=300e-6, T2=200e-6, **S.FAST),
}


def r_relax(t, T1, T2):
    g = 1 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    return 2.0 / 3.0 * (1 - (2 - g + 2 * c) / 4)


T1, T2 = 300e-6, 200e-6
SETTINGS["D_budgeted_fast_e2=1e-3_ro=1e-2_T1=300_T2=200(best budgeted grid point)"] = dict(
    e1=max(0.0, 2e-4 - r_relax(32e-9, T1, T2)), e2=max(0.0, 1e-3 - 2 * r_relax(68e-9, T1, T2)),
    e_ro=0.01, T1=T1, T2=T2, **S.FAST)

rng = np.random.default_rng(777)
TRIALS = 2000
SHOTS = 8192
out_set = {}
for name, prm in SETTINGS.items():
    t0 = time.time()
    Q = {}
    for d in range(1, 11):
        S.items = build(d)
        Q[d] = S.to_uv(S.run(**prm)).ravel()
        Q[d] = Q[d] / Q[d].sum()
    logQ = np.log(np.stack([Q[d] for d in range(1, 11)]))
    umarg_dev = max(float(np.abs(Q[d].reshape(16, 16).sum(1) - Q[7].reshape(16, 16).sum(1)).max()) for d in range(1, 11))
    per_key = {}
    for ds in range(1, 11):
        kl = {d: float(Q[ds] @ (logQ[ds - 1] - logQ[d - 1])) for d in range(1, 11) if d != ds}
        dmin = min(kl, key=kl.get)
        cnt = rng.multinomial(SHOTS, Q[ds], size=TRIALS)
        LL = cnt @ logQ.T
        o = np.argsort(LL, 1)
        best = o[:, -1] + 1
        gap = LL[np.arange(TRIALS), o[:, -1]] - LL[np.arange(TRIALS), o[:, -2]]
        ok = best == ds
        per_key[ds] = dict(KL_min=kl[dmin], closest=dmin, shots_expected_gap_tau=V.TAU / kl[dmin],
                           p_ml_8192=float(ok.mean()), p_cert_8192=float((ok & (gap >= V.TAU)).mean()),
                           p_false_cert_8192=float((~ok & (gap >= V.TAU)).mean()))
    # eta-model decoder for comparison (eta fitted on Q7 by least squares projection)
    P7 = V.ideal(7).ravel()
    U = np.full(256, 1 / 256)
    w = P7 - U
    eta_ls = float((Q[7] - U) @ w / (w @ w))
    out_set[name] = dict(params={k: v for k, v in prm.items()}, seconds=round(time.time() - t0, 1),
                         u_marginal_max_dev_across_keys=umarg_dev,
                         tvd_uniform_Q7=V.tvd(Q[7], U), eta_ls_Q7=eta_ls,
                         d7=per_key[7],
                         min_over_keys_p_cert_8192=min(v["p_cert_8192"] for v in per_key.values()),
                         max_over_keys_p_cert_8192=max(v["p_cert_8192"] for v in per_key.values()),
                         min_over_keys_shots_tau=min(v["shots_expected_gap_tau"] for v in per_key.values()),
                         max_over_keys_shots_tau=max(v["shots_expected_gap_tau"] for v in per_key.values()),
                         max_over_keys_p_false_cert=max(v["p_false_cert_8192"] for v in per_key.values()),
                         per_key=per_key)
    print(name, json.dumps({k: v for k, v in out_set[name].items() if k != "per_key"}, default=float), flush=True)
res["settings"] = out_set
json.dump(res, open(os.path.join(V.HERE, "out_v7_all_keys.json"), "w"), indent=1, default=float)
print("saved")
