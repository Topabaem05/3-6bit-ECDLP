"""s5_prejob.py -- checker: the four calibration pre-job circuits (KF0, CALZ, CALT, CALZXT) outside dmsim.
Parts:
  V   validation of the own Aer leakage/non-QND model (pjlib) against the exact physlib.PhysBranchDM law on a
      leakage-sensitive test circuit with strong parameters, plus 3 negative controls (exact-law sensitivity reported)
  X   exact laws (physlib, read-only) for 4 circuits x 9 settings x {nominal, corner C*}; own rule vectors h (checked
      against the pinned prejob_v41 vectors); exact 2,048-shot sum distributions; re-derived thresholds
      (max over settings of the 0.995 quantile at the corner) vs the registered 92 / 193 / 192
  R   own Aer runs of the 72 configs (nominal: cklib 'ck' construction; corner: pjlib) -> out/aer_pre/<mech>/<set>/<circ>/
      args: SHOTS CHUNK WORKER NWORKERS
  A   analysis of an Aer data set ('mine' or 'prod' = the producer's v_h7plus/out/aer_pre counts, read to compare):
      law TVD/chi^2 vs exact, modal cell, per-shot rule means (z vs exact), P(sum > registered threshold) with a
      parametric bootstrap CI, Aer-based thresholds
Run: python -I s5_prejob.py V | X | R SHOTS CHUNK W NW | A mine|prod
"""
import glob
import zlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402
import pjlib as PJ  # noqa: E402
from s3_points import load_chunk  # noqa: E402

sys.path.append(os.path.join(K.R6, "kf_gap", "physics"))
sys.path.append(os.path.join(K.R6, "w13_campaign_v4_1", "protocol"))
CAMP = os.path.join(K.R6, "w13_campaign_v4_1", "campaign_v4_1.json")
SETS9 = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
         "K-median-x2.5"]
CIRCS = ["KF0", "CALZ", "CALT", "CALZXT"]
MECH = ["nominal", "corner"]
RULES = {"S_leak": "KF0", "S_q0": "CALZ", "S_q1": "CALT"}
NSHOT, ALPHA = 2048, 0.005
OUTD = os.path.join(HERE, "out", "prejob")
MY_PRE = os.path.join(HERE, "out", "aer_pre")
PROD_PRE = os.path.join(K.R6, "verification", "v_h7plus", "out", "aer_pre")


def physlib():
    import physlib as PL
    return PL


def settings9():
    PL = physlib()
    return {s: dict(PL.SETTINGS[s]) for s in SETS9}


def circuits():
    camp = json.load(open(CAMP))
    out = {}
    for p in camp["calibration_prejob"]["pubs"]:
        f = os.path.join(K.R6, p["circuit"])
        assert K.sha256_file(f) == p["sha256"], p["id"]
        out[p["id"]] = K.parse_qasm(f)
    return out, camp


# ------------------------------------------------------------------ own rule vectors (cell = 16 u + v)
def bits_of_cell():
    B = np.zeros((256, 8), int)
    for x in range(256):
        u, v = x >> 4, x & 15
        for i in range(4):
            B[x, i] = (u >> i) & 1          # cycle i = ca[i]
            B[x, 4 + i] = (v >> i) & 1      # cycle 4+i = cb[i]
    return B


def h_vectors():
    B = bits_of_cell()
    u, v = np.arange(256) >> 4, np.arange(256) & 15
    h = {"S_leak": (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(int)}
    for r, pat, pos in (("S_q0", "00000000", range(1, 7)), ("S_q1", "10101010", (1, 3, 5))):
        e = B ^ np.array([int(ch) for ch in pat])
        h[r] = sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(int) for i in pos)
    return h


def sum_pmf(p_h, n=NSHOT, cap=600):
    """pmf of the sum of n iid draws with per-shot pmf p_h on 0..len-1, truncated at cap (exact below cap)."""
    out = np.array([1.0])
    base = np.asarray(p_h, float)
    while n:
        if n & 1:
            out = np.convolve(out, base)[:cap]
        n >>= 1
        if n:
            base = np.convolve(base, base)[:cap]
    return out


def tail_gt(pmf, k):
    return float(pmf[k + 1:].sum())


def quantile(pmf, alpha=ALPHA):
    tail = np.concatenate([pmf[::-1].cumsum()[::-1][1:], [0.0]])     # tail[k] = P(S > k)
    return int(np.argmax(tail <= alpha))


def per_shot_pmf(L, h):
    L = np.asarray(L, float).ravel()
    L = L / L.sum()
    return np.bincount(h, weights=L, minlength=h.max() + 1)


# ------------------------------------------------------------------ parts
def part_V():
    PL = physlib()
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    ops = [("sx", 0), ("sx", 2), ("x", 1), ("cz", 1, 0), ("cz", 1, 2), ("x", 1), ("cz", 1, 0),
           ("measure", 1, ("ca", 0)), ("if", ("ca", 0), [("x", 1)])]
    ops += [("x", 1), ("cz", 1, 0), ("cz", 1, 3), ("sx", 0)] + H + [("cz", 1, 0)] + H
    ops += [("measure", 1, ("ca", 1)), ("if", ("ca", 1), [("x", 1)])]
    ops += H + [("cz", 1, 2), ("sx", 2), ("cz", 1, 2)] + H + [("if", ("ca", 0), [("rz", 1, -math.pi / 2)])]
    ops += [("measure", 1, ("ca", 2)), ("if", ("ca", 2), [("x", 1)])]
    ops += [("x", 1), ("cz", 1, 0), ("x", 1), ("cz", 1, 2)] + H + [("cz", 1, 0)] + H
    ops += [("measure", 1, ("ca", 3)), ("if", ("ca", 3), [("x", 1)])]
    ops += [("measure", 1, ("cb", 0)), ("if", ("cb", 0), [("x", 1)])]
    ops += [("x", 1), ("measure", 1, ("cb", 1)), ("if", ("cb", 1), [("x", 1)])]
    prm = dict(e2=0.02, e1=0.005, e_ro=0.08, T1=20e-6, T2=12e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    ex = dict(pL_cz=0.06, q0=0.05, q1=0.08)
    nz = PL.dmsim.Noise(**prm)

    def exact(**ov):
        e = dict(ex)
        e.update(ov)
        return PL.p256_to_uv(PL.PhysBranchDM(nz, PL.PhysExtra(**e)).run_ops(ops).probs256())
    P = exact()
    sens = {"no_leak_dephase": exact(leak_cz="none"), "p21_half": exact(p21=0.5), "no_decay": exact(T_L=math.inf)}
    rows = []
    for variant, seed, shots in (("ok", 101, 400_000), ("ok", 5_000_000_101, 400_000), ("no_leak_dephase", 201, 400_000),
                                 ("p21_half", 301, 400_000), ("no_decay", 401, 400_000)):
        qc = PJ.build_aer_phys(ops, prm, ex, variant=variant)
        t0 = time.time()
        C, md = PJ.aer_counts7(qc, shots, seed)
        obs, q99, p = K.tvd_null_p(C, P, R=400, seed=seed % 1000)
        x2, df, pc = K.chi2_pooled(C, P)
        row = dict(variant=variant, seed=seed, shots=shots, tvd=obs, null_q99=q99, null_p=p, chi2=x2, df=df,
                   chi2_p=pc, seconds=round(time.time() - t0, 1))
        if variant != "ok":
            row["exact_tvd_variant_vs_model"] = K.tvd(sens[variant], P)
            o2, q2, p2 = K.tvd_null_p(C, sens[variant], R=400, seed=7)
            row["vs_variant_exact"] = dict(tvd=o2, null_p=p2)
        rows.append(row)
        print("V", row, flush=True)
    K.dumpj(dict(params=prm, extra=ex, rows=rows), os.path.join(OUTD, "V_validate.json"))


def part_X():
    PL = physlib()
    circ, camp = circuits()
    S9 = settings9()
    h = h_vectors()
    import prejob_v41 as PV
    same = {r: bool(np.array_equal(h[r], PV.STATS[r]())) for r in RULES}
    laws = {}
    for m in MECH:
        for s in SETS9:
            for cid in CIRCS:
                ex = PL.PhysExtra(**PJ.CORNER) if m == "corner" else None
                laws[(m, s, cid)] = PL.law(circ[cid], s, extra=ex)
                np.save(os.path.join(OUTD, "laws", f"{m}__{s}__{cid}.npy"), laws[(m, s, cid)])
    # also check nominal physlib == dmsim (own wrapper) on KF0 / CALZ
    chk = max(float(np.abs(laws[("nominal", s, c)] - K.dmsim_law(circ[c], S9[s])).max()) for s in SETS9 for c in CIRCS)
    reg = {r: int(camp["calibration_prejob"]["rules"][r]["count_threshold"]) for r in RULES}
    rows, thr = [], {}
    for r, cid in RULES.items():
        q = {}
        for m in MECH:
            for s in SETS9:
                ph = per_shot_pmf(laws[(m, s, cid)], h[r])
                pm = sum_pmf(ph)
                mean = float((np.arange(ph.size) * ph).sum())
                var = float((np.arange(ph.size) ** 2 * ph).sum()) - mean ** 2
                rows.append(dict(mech=m, setting=s, circuit=cid, rule=r, per_shot_mean=mean, per_shot_var=var,
                                 P_exceed_registered=tail_gt(pm, reg[r]), q995=quantile(pm)))
                if m == "corner":
                    q[s] = quantile(pm)
        thr[r] = dict(registered=reg[r], rederived=max(q.values()), argmax_settings=[s for s in q if q[s] == max(q.values())],
                      per_setting=q)
    modal = {f"{m}|{s}|{c}": int(np.argmax(laws[(m, s, c)].ravel())) for (m, s, c) in laws}
    exp_cell = {p["id"]: int(p["expected_cell"]) for p in camp["calibration_prejob"]["pubs"]}
    modal_ok = sum(modal[k] == exp_cell[k.split("|")[2]] for k in modal)
    out = dict(h_same_as_pinned=same, nominal_physlib_vs_dmsim_maxabs=chk, thresholds=thr, rows=rows,
               modal_ok=f"{modal_ok}/{len(modal)}")
    K.dumpj(out, os.path.join(OUTD, "X_exact.json"))
    print("X", same, chk, {r: (v["registered"], v["rederived"], v["argmax_settings"]) for r, v in thr.items()},
          out["modal_ok"])


def part_R(shots, chunk, w, W):
    circ, _ = circuits()
    S9 = settings9()
    tasks = []
    ci = 0
    for m in MECH:
        for s in SETS9:
            for cid in CIRCS:
                for ch in range(shots // chunk):
                    tasks.append((ci, m, s, cid, ch))
                ci += 1
    tasks.sort(key=lambda t: (t[4], t[0]))
    mine = [t for i, t in enumerate(tasks) if i % W == w]
    cache = {}
    t_start = time.time()
    for ci, m, s, cid, ch in mine:
        d = os.path.join(MY_PRE, m, s, cid)
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, f"c{ch:04d}.npy")
        if os.path.exists(f):
            continue
        if (m, s, cid) not in cache:
            cache[(m, s, cid)] = (PJ.build_aer_phys(circ[cid], S9[s], PJ.CORNER) if m == "corner"
                                  else K.build_aer(circ[cid], S9[s]))
        t0 = time.time()
        seed = 9_300_000_000_000 + ci * 10_000_000_000 + ch * 1_000_000
        if m == "corner":
            C, md = PJ.aer_counts7(cache[(m, s, cid)], chunk, seed)
        else:
            C, md = K.aer_counts(cache[(m, s, cid)], chunk, seed)
        assert int(C.sum()) == chunk
        np.save(f + ".tmp.npy", C)
        os.replace(f + ".tmp.npy", f)
        print(m, s, cid, ch, f"{time.time() - t0:.1f}s total {time.time() - t_start:.0f}s", flush=True)


def part_A(which, B=400):
    root = MY_PRE if which == "mine" else PROD_PRE
    circ, camp = circuits()
    h = h_vectors()
    reg = {r: int(camp["calibration_prejob"]["rules"][r]["count_threshold"]) for r in RULES}
    exp_cell = {p["id"]: int(p["expected_cell"]) for p in camp["calibration_prejob"]["pubs"]}
    rng = np.random.default_rng(12345 if which == "mine" else 54321)
    rows, rule_rows = [], []
    q_aer = {r: {} for r in RULES}
    for m in MECH:
        for s in SETS9:
            for cid in CIRCS:
                L = np.load(os.path.join(OUTD, "laws", f"{m}__{s}__{cid}.npy"))
                fs = sorted(glob.glob(os.path.join(root, m, s, cid, "c*.npy")))
                if not fs:
                    continue
                C = sum(load_chunk(f) for f in fs)
                M = int(C.sum())
                obs, q99, p = K.tvd_null_p(C, L, R=400, seed=zlib.crc32(f"{which}|{m}|{s}|{cid}".encode()))
                x2, df, pc = K.chi2_pooled(C, L)
                rows.append(dict(mech=m, setting=s, circuit=cid, M=M, tvd=obs, tvd_ratio=obs / q99, tvd_p=p, chi2=x2,
                                 df=df, chi2_p=pc, modal_ok=int(np.argmax(C.ravel())) == exp_cell[cid]))
                for r, rc in RULES.items():
                    if rc != cid:
                        continue
                    pe = per_shot_pmf(L, h[r])
                    pa = per_shot_pmf(C, h[r])
                    k = np.arange(max(pe.size, pa.size))
                    pe = np.pad(pe, (0, k.size - pe.size))
                    pa = np.pad(pa, (0, k.size - pa.size))
                    me, ma = float(k @ pe), float(k @ pa)
                    ve = float(k ** 2 @ pe) - me ** 2
                    z = (ma - me) / math.sqrt(ve / M) if ve > 0 else 0.0
                    pm_a = sum_pmf(pa)
                    pm_e = sum_pmf(pe)
                    Pa, Pe = tail_gt(pm_a, reg[r]), tail_gt(pm_e, reg[r])
                    cnt = np.round(pa * M).astype(np.int64)
                    boots = []
                    for _ in range(B):
                        pb = rng.multinomial(M, cnt / cnt.sum()) / M
                        boots.append(tail_gt(sum_pmf(pb), reg[r]))
                    lo, hi = np.quantile(boots, [0.025, 0.975])
                    if m == "corner":
                        q_aer[r][s] = quantile(pm_a)
                    rule_rows.append(dict(mech=m, setting=s, circuit=cid, rule=r, M=M, mean_aer=ma, mean_exact=me, z=z,
                                          P_exceed_aer=Pa, P_exceed_exact=Pe, boot95=[float(lo), float(hi)],
                                          exact_in_boot=bool(lo <= Pe <= hi), q995_aer=quantile(pm_a),
                                          q995_exact=quantile(pm_e)))
                print(which, m, s, cid, M, round(obs / q99, 3), round(p, 3), flush=True)
    from scipy.stats import chi2 as CH, combine_pvalues
    z = np.array([r["z"] for r in rule_rows])
    big = [r for r in rule_rows if r["P_exceed_exact"] > 1e-9]
    summ = dict(n_configs=len(rows), tvd_max_ratio=max(r["tvd_ratio"] for r in rows),
                tvd_min_p=min(r["tvd_p"] for r in rows), tvd_bonf=min(1.0, min(r["tvd_p"] for r in rows) * len(rows)),
                chi2_min_p=min(r["chi2_p"] for r in rows),
                chi2_fisher_p=float(combine_pvalues([r["chi2_p"] for r in rows], method="fisher")[1]),
                modal_ok=f"{sum(r['modal_ok'] for r in rows)}/{len(rows)}",
                rule_n=len(z), rule_sum_z2=float((z ** 2).sum()), rule_sum_z2_p=float(CH.sf((z ** 2).sum(), len(z))),
                rule_max_abs_z=float(np.abs(z).max()), n_exceed_gt_1e9=len(big),
                n_exact_in_boot=sum(r["exact_in_boot"] for r in big),
                thresholds_aer={r: max(v.values()) if v else None for r, v in q_aer.items()},
                thresholds_aer_per_setting=q_aer)
    K.dumpj(dict(which=which, summary=summ, configs=rows, rules=rule_rows), os.path.join(OUTD, f"A_{which}.json"))
    print("A", which, json.dumps({k: v for k, v in summ.items() if k != "thresholds_aer_per_setting"}))


if __name__ == "__main__":
    os.makedirs(os.path.join(OUTD, "laws"), exist_ok=True)
    part = sys.argv[1]
    if part == "V":
        part_V()
    elif part == "X":
        part_X()
    elif part == "R":
        part_R(int(float(sys.argv[2])), int(float(sys.argv[3])), int(sys.argv[4]), int(sys.argv[5]))
    elif part == "A":
        part_A(sys.argv[2])
