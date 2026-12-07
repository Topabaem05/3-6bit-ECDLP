"""d4_memory.py -- outcome-dependent (adaptive) non-stationarity: shot-to-shot memory and adaptive noise.

Part 1 (exact, no sampling).  Imperfect shot initialisation with memory: a qubit that ENDED the previous shot in |1>
starts the next shot in |1> with probability r (reset failure; IBM init_qubits = True resets every qubit, r is an
ASSUMPTION).  The conditional law of a shot given all earlier shots is then a mixture of the 32 laws L_{d,z}
(z = initial computational basis state).  The class-(ii) set M_d is convex, so if every L_{d,z} with positive mixture
weight lies in M_d, (A0.23) holds in acquisition order for ANY memory rule and any r, and the per-key bound of
Lemma A3.2 stays.  We compute all 32 x 10 laws and their margins (K-median and x2).

Part 2 (Monte Carlo).  The memory chain itself: shot t's initial state = (final state of shot t-1) AND (independent
Bernoulli(r) mask per qubit); sample (record, final state) jointly from J_{d, init}.  r in {0.01, 0.05, 0.2}.
For targets: rule S decisions (false / correct certification) and the order guard; for KF: KF-G and order guard;
for CALA..CALD: canary and order guard.

Part 3 (Monte Carlo).  Adaptive in-family noise: the noise level of shot t is x3 if the previous record had v >= 8
(else x1) -- an outcome-dependent rule.  Conditional laws stay in {x1, x3} (both in M_d), so the bound holds; we
measure what the order guard sees.
Run: OMP_NUM_THREADS=1 python -I -B d4_memory.py <part1|part2|part3>
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402

NAMES = [f"d{d}" for d in D.KEYS] + ["KF", "CALA", "CALB", "CALC", "CALD"]


def _joint_worker(args):
    name, prm, z = args
    C = D.circuits()
    return name, z, D.joint_final(C[name], dict(prm, init_basis=z))


def joints(prm, names=NAMES, procs=2):
    import multiprocessing as mp
    jobs = [(n, prm, z) for n in names for z in range(32)]
    with mp.get_context("spawn").Pool(procs) as pool:
        res = pool.map(_joint_worker, jobs, chunksize=8)
    out = {n: np.zeros((32, 256, 32)) for n in names}
    for n, z, J in res:
        out[n][z] = J
    return out


def part1():
    rs = D.rule()
    res = {}
    for lab, prm in (("K-median", D.BASE), ("x2", D.scaled(2.0))):
        J = joints(prm, [f"d{d}" for d in D.KEYS])
        per = {}
        worst = (np.inf, None)
        for d in D.KEYS:
            ms = []
            for z in range(32):
                L = J[f"d{d}"][z].sum(1)
                m, j = rs.margins(L, d)
                ms.append(m)
                if m < worst[0]:
                    worst = (m, (d, z, j))
            per[d] = dict(min_margin_over_init=min(ms), argmin_init=int(np.argmin(ms)),
                          margin_init0=ms[0], n_init_negative=int(sum(m < 0 for m in ms)), margins=ms)
        # conditional law given the previous final state z_fin (hidden state included in the filtration):
        # sum over subsets s of z_fin of r^|s| (1-r)^(|z_fin|-|s|) L_{d,s};  its margin for every z_fin and r
        mix = {}
        for r in (0.01, 0.05, 0.2, 0.5, 1.0):
            mm = np.inf
            arg = None
            for d in D.KEYS:
                Ls = J[f"d{d}"].sum(2)                     # (32, 256)
                for zf in range(32):
                    w = np.zeros(32)
                    for s in range(32):
                        if s & ~zf:
                            continue
                        k, kz = bin(s).count("1"), bin(zf).count("1")
                        w[s] = r ** k * (1 - r) ** (kz - k)
                    m, j = rs.margins(w @ Ls, d)
                    if m < mm:
                        mm, arg = m, (d, zf, j)
            mix[str(r)] = dict(min_margin=mm, worst=dict(d=arg[0], z_final=arg[1], j=arg[2]))
        # reachable init states under reset failure: subsets of final states with positive probability
        fin_support = {}
        for d in D.KEYS:
            pz = J[f"d{d}"][0].sum(0)
            fin_support[d] = [int(z) for z in range(32) if pz[z] > 1e-12]
        res[lab] = dict(per_key=per, min_margin=worst[0], worst=dict(d=worst[1][0], init=worst[1][1],
                                                                       j=worst[1][2]),
                        conditional_law_margin_by_r=mix,
                        final_state_support_from_init0={d: v for d, v in fin_support.items()},
                        final_control_excited_prob_init0={d: float(J[f"d{d}"][0].sum(0)[[z for z in range(32)
                                                                                         if (z >> 1) & 1]].sum())
                                                          for d in D.KEYS})
    return res


def seq_sample(J, r, N, T, rng):
    """Memory chain.  J (32, 256, 32): joint law of (cell, final state) given the initial state.  Returns cells
    (T, N) int16."""
    flat = J.reshape(32, 256 * 32)
    cdf = np.cumsum(flat, axis=1)
    cdf[:, -1] = 1.0
    z = np.zeros(T, np.int64)
    cells = np.empty((T, N), np.int16)
    for t in range(N):
        mask = np.zeros(T, np.int64)
        for q in range(5):
            mask |= (rng.random(T) < r).astype(np.int64) << q
        init = z & mask
        U = rng.random(T)
        out = np.empty(T, np.int64)
        for s in np.unique(init):
            m = init == s
            out[m] = np.searchsorted(cdf[s], U[m], side="right")
        out = np.minimum(out, 256 * 32 - 1)
        cells[:, t] = out // 32
        z = out % 32
    return cells


def part2(T=400):
    rs = D.rule()
    J = joints(D.BASE)
    res = {}
    for r in (0.01, 0.05, 0.2):
        rng = np.random.default_rng(D.seed_of(f"d4-part2-{r}"))
        row = {}
        for name in NAMES:
            n = 2048 if name in ("CALC", "CALD") else 8192
            cells = seq_sample(J[name], r, n, T, rng)
            if name.startswith("CAL"):
                v = D.analyse_tables(cells, "cal", D.pattern_cell(name), rs)
                row[name] = dict(og_flags=int(v["og"].sum()), canary_fail=int((~v["canary_ok"]).sum()),
                                 og_excess_max=float(v["og_excess"].max()))
            elif name == "KF":
                v = D.analyse_tables(cells, "kf", None, rs)
                row[name] = dict(og_flags=int(v["og"].sum()), kfg_alarms=int((v["kfg"] >= np.log(1e3)).sum()),
                                 kfg_max=float(v["kfg"].max()), indep_reject=int(v["indep"].sum()),
                                 cert_s=int(v["cert_s"].sum()), og_excess_max=float(v["og_excess"].max()))
            else:
                d = int(name[1:])
                v = D.analyse_tables(cells, "target", None, rs)
                row[name] = dict(og_flags=int(v["og"].sum()), cert_correct=int((v["key"] == d).sum()),
                                 false_s=int(((v["key_s"] != 0) & (v["key_s"] != d)).sum()),
                                 og_excess_max=float(v["og_excess"].max()))
        tg = [row[f"d{d}"] for d in D.KEYS]
        res[str(r)] = dict(per_circuit=row, T=T, targets_false_s=sum(x["false_s"] for x in tg),
                           targets_og_flags=sum(x["og_flags"] for x in tg),
                           targets_p_cert_correct_min=min(x["cert_correct"] for x in tg) / T)
        print("r", r, "false", res[str(r)]["targets_false_s"], "OG target flags", res[str(r)]["targets_og_flags"],
              "KF", row["KF"], flush=True)
    return res


def part3(T=400):
    rs = D.rule()
    L1 = D.law_set(D.scaled(1.0))
    L3 = D.law_set(D.scaled(3.0))
    res = {}
    rng = np.random.default_rng(D.seed_of("d4-part3"))
    for name in NAMES:
        n = 2048 if name in ("CALC", "CALD") else 8192
        C = D.cdfs([L1[name], L3[name]])
        s = np.zeros(T, np.int64)
        cells = np.empty((T, n), np.int16)
        for t in range(n):
            U = rng.random(T)
            x = np.where(s == 0, np.searchsorted(C[0], U, side="right"), np.searchsorted(C[1], U, side="right"))
            x = np.minimum(x, 255)
            cells[:, t] = x
            s = ((x & 15) >= 8).astype(np.int64)
        role = "cal" if name.startswith("CAL") else ("kf" if name == "KF" else "target")
        v = D.analyse_tables(cells, role, D.pattern_cell(name) if role == "cal" else None, rs)
        r = dict(og_flags=int(v["og"].sum()), og_excess_max=float(v["og_excess"].max()),
                 og_excess_median=float(np.median(v["og_excess"])))
        if role == "target":
            d = int(name[1:])
            r.update(cert_correct=int((v["key"] == d).sum()),
                     false_s=int(((v["key_s"] != 0) & (v["key_s"] != d)).sum()))
        if role == "kf":
            r.update(kfg_alarms=int((v["kfg"] >= np.log(1e3)).sum()), kfg_max=float(v["kfg"].max()))
        if role == "cal":
            r.update(canary_fail=int((~v["canary_ok"]).sum()))
        res[name] = r
        print(name, r, flush=True)
    return dict(per_circuit=res, T=T, rule="severity x3 iff the previous record has v >= 8, else x1")


def main():
    part = sys.argv[1]
    t0 = time.time()
    res = dict(part1=part1, part2=part2, part3=part3)[part]()
    out = dict(result=res, seconds=time.time() - t0)
    D.dumpj(out, os.path.join(D.OUT, f"d4_{part}.json"))
    if part == "part1":
        for k, v in res.items():
            print(k, "min margin over all (key, init state)", v["min_margin"], v["worst"])
    print("seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
