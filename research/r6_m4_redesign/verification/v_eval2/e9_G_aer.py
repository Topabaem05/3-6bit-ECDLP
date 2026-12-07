"""e9_G_aer.py -- MILESTONE G: independent re-simulation outside dmsim.
  validate : stress test of MY qiskit-aer construction (ev2lib.aer_circuit2: own schedule, explicit Aer channels,
             readout error by an ancilla coin -- quantum and classical variants -- with and without shot branching)
             against the exact law of a small dynamic circuit with e_ro = 0.3 and large gate / T1 / T2 errors.
  run ID SETTING SHOTS SEED : own Aer density_matrix + if_else run of a delivered file; per-shot memory -> counts,
             order check, and DIRECT rule-S decisions on disjoint tables cut from the (randomly permuted) shot list.
  analyze  : for own runs and for W6b's 120 Aer tables (out/aer_counts.npz): TVD vs the dmsim law (W6b laws_dmsim.npz)
             with a simulated multinomial null, W2 eta_hat (true key) vs eta* (projection of the dmsim law), and rule-S
             P(certified) from the Aer law vs from the dmsim law with PAIRED sampling (common uniforms, 10^4 tables)
             at the campaign N (6,144 / 8,192) plus a sensitivity N (2,048 / 3,072 where P is mid-range).
All rule-S decisions use the own implementation ev2lib.MyRuleS."""
import glob
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE + "/out/aer2"
KEYS = json.load(open(HERE + "/out/e3_C.json"))["summary"]["id_to_key"]
NS_DIRECT = (2048, 3072, 6144, 8192)


def prm_of(s):
    if s.startswith("K-median-x"):
        return L.degraded(float(s.split("x")[-1]))
    return L.SET[s]


def validate():
    from qiskit_aer import AerSimulator
    prm = dict(L.SET["K-median"], e_ro=0.3, e2=0.03, e1=0.01, T1=20e-6, T2=10e-6)
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    ops = (H + [("cz", 0, 1), ("sx", 0), ("cz", 1, 3)] + H + [("meas", 1, 0), ("if", 0, [("x", 1)])] + H
           + [("cz", 1, 2), ("if", 0, [("rz", 1, -math.pi / 2)])] + H + [("meas", 1, 1), ("if", 1, [("x", 1)])] + H
           + [("cz", 0, 1), ("if", 0, [("rz", 1, -math.pi / 4)]), ("if", 1, [("rz", 1, -math.pi / 2)])] + H
           + [("meas", 1, 4), ("if", 4, [("x", 1)])])
    p_ex, _ = L.dm_law(ops, prm)
    rows = []
    for coin in ("quantum", "classical", "wrong_post"):
        qc, _ = L.aer_circuit2(ops, prm, coin=coin)
        for sb in ((True, False) if coin != "wrong_post" else (True,)):
            shots = 400000 if sb else 40000
            sim = AerSimulator(method="density_matrix", shot_branching_enable=sb, seed_simulator=77)
            t0 = time.time()
            r = sim.run(qc, shots=shots, memory=True).result()
            cells = L.memory_to_cells(r.get_memory())
            rec = (cells // 16) + 16 * (cells % 16)
            p = np.bincount(rec, minlength=256) / shots
            tv = L.tvd(p, p_ex)
            rng = np.random.default_rng(3)
            null = np.array([L.tvd(rng.multinomial(shots, p_ex) / shots, p_ex) for _ in range(400)])
            rows.append(dict(coin=coin, shot_branching=sb, shots=shots, tvd=tv, null_q99=float(np.quantile(null, 0.99)),
                             p_value=float(np.mean(null >= tv)), seconds=time.time() - t0))
            print(rows[-1], flush=True)
    L.dump(dict(test="3 MCM + conditional resets + phase corrections, e_ro=0.3, e2=0.03, e1=0.01, T1=20us, T2=10us",
                rows=rows), HERE + "/out/e9_validate.json")


def run(fid, setting, shots, seed):
    from qiskit_aer import AerSimulator
    os.makedirs(OUT, exist_ok=True)
    ops, _ = L.load_qasm2(L.ROOT + f"/w6_ldirect/qasm/{fid}.qasm")
    qc, dur = L.aer_circuit2(ops, prm_of(setting), coin="quantum")
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, seed_simulator=seed,
                       max_parallel_threads=int(os.environ.get("AER_THREADS", "2")))
    t0 = time.time()
    cells_all = []
    per = 500000
    for i in range(0, shots, per):
        r = sim.run(qc, shots=min(per, shots - i), memory=True, seed_simulator=seed + i).result()
        cells_all.append(L.memory_to_cells(r.get_memory()).astype(np.int16))
    cells = np.concatenate(cells_all).astype(np.int64)
    el = time.time() - t0
    counts = np.bincount(cells, minlength=256)
    # order check in Aer memory order: adjacent-equal fraction vs expectation sum p^2
    p = counts / counts.sum()
    adj = float(np.mean(cells[1:] == cells[:-1]))
    exp_adj = float((p ** 2).sum())
    rng = np.random.default_rng(seed + 99)
    perm = cells[rng.permutation(len(cells))]
    rs = L.MyRuleS()
    direct = {}
    for N in NS_DIRECT:
        nt = len(perm) // N
        tabs = [rs.cells_to_tables(perm[j * N:(j + 1) * N]) for j in range(nt)]
        full = np.array([t[0] for t in tabs])
        d0 = np.array([t[1] for t in tabs])
        d1 = np.array([t[2] for t in tabs])
        r = rs.decide(full, d0, d1)
        direct[N] = r["cert_key"]
    np.savez_compressed(f"{OUT}/{fid}_{setting}.npz", counts=counts, **{f"direct_{N}": v for N, v in direct.items()})
    info = dict(fid=fid, setting=setting, shots=int(len(cells)), seconds=el, duration_us=dur * 1e6, adjacent_equal=adj,
                adjacent_equal_expected_iid=exp_adj, seed=seed)
    L.dump(info, f"{OUT}/{fid}_{setting}.json")
    print(info, flush=True)


def paired_pcert(rs, QA, QB, N, T, seed, d):
    """P(certify d) for laws QA (Aer) and QB (dmsim) with common uniforms (paired tables)."""
    rng = np.random.default_rng(seed)
    cA = np.cumsum(np.asarray(QA, float).ravel() / np.sum(QA))
    cB = np.cumsum(np.asarray(QB, float).ravel() / np.sum(QB))
    cA[-1] = cB[-1] = 1.0
    n0, _ = rs.split_sizes(N)
    okA = np.zeros(T, bool)
    okB = np.zeros(T, bool)
    chunk = max(1, 4_000_000 // N)
    for i in range(0, T, chunk):
        m = min(chunk, T - i)
        u = rng.random((m, N))
        res = []
        for c in (cA, cB):
            x = np.searchsorted(c, u, side="right")
            x = np.minimum(x, 255)
            full = np.zeros((m, 256))
            d0 = np.zeros((m, 256))
            for j in range(m):
                full[j] = np.bincount(x[j], minlength=256)
                d0[j] = np.bincount(x[j, :n0], minlength=256)     # exchangeable shots: first n0 = index split
            res.append(rs.decide(full, d0, full - d0)["cert_key"] == d)
        okA[i:i + m], okB[i:i + m] = res
    return float(okA.mean()), float(okB.mean()), int((okA != okB).sum())


def tvd_null(Q, n, rng, reps=200):
    Q = np.asarray(Q, float).ravel()
    Q = Q / Q.sum()
    return np.array([L.tvd(rng.multinomial(n, Q) / n, Q) for _ in range(reps)])


def analyze_one(args):
    src, fid, setting, counts, Ns, T, seed = args
    sys.path.insert(0, L.ROOT + "/w2_decoder")
    import decoder as D
    dm = np.load(L.ROOT + "/w6_ldirect/out/laws_dmsim.npz")[f"{fid}|{setting}"]
    d = KEYS[fid]
    rs = L.MyRuleS()
    rng = np.random.default_rng(seed)
    n = int(counts.sum())
    PA = counts.reshape(16, 16) / n
    tv = L.tvd(PA, dm)
    null = tvd_null(dm, n, rng)
    eta_aer = float(np.asarray(D.decode_batch(counts.reshape(1, 16, 16), 4, 4)["eta"])[0, d - 1])
    eta_star = float(D.projection(dm, 4, 4)["eta_star"][d])
    out = dict(source=src, fid=fid, key=d, setting=setting, shots=n, tvd=tv, tvd_null_q99=float(np.quantile(null, 0.99)),
               tvd_p=float(np.mean(null >= tv)), eta_aer=eta_aer, eta_star_dmsim=eta_star, d_eta=eta_aer - eta_star,
               margin_aer=rs.margins(PA, d)[0], margin_dmsim=rs.margins(dm, d)[0], pcert={})
    for N in Ns:
        pa, pb, disc = paired_pcert(rs, PA, dm, N, T, seed + N, d)
        out["pcert"][str(N)] = dict(aer=pa, dmsim=pb, delta=pa - pb, discordant=disc, T=T)
    return out


def analyze(threads):
    from multiprocessing import Pool
    jobs = []
    seed = 50000
    own = sorted(glob.glob(OUT + "/*.json"))
    for j in own:
        info = json.load(open(j))
        z = np.load(j.replace(".json", ".npz"))
        Ns = (2048, 3072, 6144, 8192) if info["setting"] == "K-median" else (16384, 32768)
        jobs.append(("own", info["fid"], info["setting"], z["counts"], Ns, 10000, seed)); seed += 100
    w6 = np.load(L.ROOT + "/w6_ldirect/out/aer_counts.npz")
    for k in w6.files:
        parts = k.split("|")
        fid, setting = parts[0], parts[1]
        tag = "w6b" + ("_1e7" if len(parts) > 2 else "")
        cnt = w6[k].ravel()      # W6b arrays are 16x16 [u,v] counts -> x = 16u + v
        if setting == "K-median":
            Ns = (3072, 6144, 8192)
        elif setting == "K-layered":
            Ns = (16384, 32768)
        else:
            Ns = ()
        jobs.append((tag, fid, setting, cnt, Ns, 10000, seed)); seed += 100
    with Pool(threads) as pool:
        rows = pool.map(analyze_one, jobs)
    # direct (non-resampled) tables of own runs
    direct = []
    for j in own:
        info = json.load(open(j))
        z = np.load(j.replace(".json", ".npz"))
        d = KEYS[info["fid"]]
        ref = next(r for r in rows if r["source"] == "own" and r["fid"] == info["fid"] and r["setting"] == info["setting"])
        for N in NS_DIRECT:
            ck = z[f"direct_{N}"]
            k = int((ck == d).sum())
            p_ref = ref["pcert"].get(str(N), {}).get("dmsim")
            direct.append(dict(fid=info["fid"], key=d, setting=info["setting"], N=N, tables=len(ck), certified=k,
                               wrong=int(((ck > 0) & (ck != d)).sum()), p_direct=k / len(ck),
                               wilson=L.wilson(k, len(ck)), p_dmsim=p_ref,
                               delta=(k / len(ck) - p_ref) if p_ref is not None else None,
                               adjacent_equal=info["adjacent_equal"], adjacent_expected=info["adjacent_equal_expected_iid"]))
    summ = {}
    for src in ("own", "w6b", "w6b_1e7"):
        for setting in ("K-median", "K-layered"):
            rr = [r for r in rows if r["source"] == src and r["setting"] == setting]
            if not rr:
                continue
            Ns = sorted({int(n) for r in rr for n in r["pcert"]})
            summ[f"{src}|{setting}"] = dict(
                n_tables=len(rr), keys=sorted({r["key"] for r in rr}), max_tvd_ratio=max(r["tvd"] / r["tvd_null_q99"] for r in rr),
                min_tvd_p=min(r["tvd_p"] for r in rr), max_abs_d_eta=max(abs(r["d_eta"]) for r in rr),
                min_margin_aer=min(r["margin_aer"] for r in rr),
                max_abs_dP={str(N): max(abs(r["pcert"][str(N)]["delta"]) for r in rr if str(N) in r["pcert"]) for N in Ns},
                min_P_aer={str(N): min(r["pcert"][str(N)]["aer"] for r in rr if str(N) in r["pcert"]) for N in Ns})
    allw = [r for r in rows if r["source"].startswith("w6b")]
    summ["w6b_all120"] = dict(n=len(allw), max_tvd_ratio=max(r["tvd"] / r["tvd_null_q99"] for r in allw),
                              min_tvd_p=min(r["tvd_p"] for r in allw), max_abs_d_eta=max(abs(r["d_eta"]) for r in allw),
                              min_margin_aer=min(r["margin_aer"] for r in allw))
    dm_ = [x for x in direct if x["setting"] == "K-median"]
    summ["own_direct_K-median"] = {str(N): dict(tables=sum(x["tables"] for x in dm_ if x["N"] == N),
                                                certified=sum(x["certified"] for x in dm_ if x["N"] == N),
                                                wrong=sum(x["wrong"] for x in dm_ if x["N"] == N),
                                                max_abs_delta=max(abs(x["delta"]) for x in dm_ if x["N"] == N),
                                                min_p_direct=min(x["p_direct"] for x in dm_ if x["N"] == N))
                                   for N in NS_DIRECT}
    L.dump(dict(summary=summ, rows=rows, direct=direct), HERE + "/out/e9_G.json")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "validate":
        validate()
    elif cmd == "run":
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    elif cmd == "analyze":
        analyze(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
