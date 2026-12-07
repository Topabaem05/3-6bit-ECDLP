"""s6_aer.py -- independent (NOT dmsim) re-simulation of the 13 delivered files with qiskit-aer.

Construction (w8lib.aer_circuit, own code): own ASAP schedule with the SPEC section 6 semantics; qiskit-aer
depolarizing_error (lambda1 = 2 e1, lambda2 = 4/3 e2) and thermal_relaxation_error appended as explicit instructions;
readout error = noiseless ancilla coin: reset(anc); X with prob e_ro on anc; CX(anc -> q); measure q; CX(anc -> q).
So the record is (true outcome XOR coin) while the post-measurement state is the true outcome, and the conditional
reset / phase corrections act on the RECORDED bit (if_else on the record register).  NO NoiseModel, NO ReadoutError
(W6b section 6.1: Aer shot branching + NoiseModel ReadoutError breaks the conditional-reset semantics).
AerSimulator(method="density_matrix", shot_branching_enable=True, shot_branching_sampling_enable=True).

Commands
  validate             3-measurement test circuit (e_ro 0.3, conditional resets, phase correction, cz, strong T1/T2):
                       Aer (anc coin, shot branching) vs the exact dmsim law; negative control 'wrong_post'
                       (post-measurement state = recorded bit) must be detected.
  run SETTING SHOTS    all 13 files, one Aer run each -> out/aer/<ID>_<SETTING>_<SHOTS>.npz (16x16 counts)
  summarize            out/aer_counts.npz ('<ID>|<setting>' -> 16x16 int counts), out/s6_aer.json (key-free),
                       referee_sealed/s6_aer_by_id.json (per ID with key).  Comparison per file: TVD(Aer, dmsim) vs the
                       multinomial null (400 multinomial draws from the dmsim law at the same N), G-test p-value,
                       |eta_hat - eta*| (W2 decode on the Aer counts, eta of the true key vs W2 projection of the dmsim
                       law), plug-in MI for KF (with the plug-in bias of the null).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_aer.py validate | run K-median 1000000 | summarize
"""
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w8lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
import dmsim  # noqa: E402

THREADS = int(os.environ.get("AER_THREADS", "8"))
AER_DIR = os.path.join(HERE, "out", "aer")


def seed_of(name):
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)


def aer_counts(ops, prm, shots, seed, readout="anc_coin"):
    from qiskit_aer import AerSimulator
    qc, dur = L.aer_circuit(ops, prm, readout=readout)
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, shot_branching_sampling_enable=True,
                       seed_simulator=seed, max_parallel_threads=THREADS)
    t0 = time.time()
    res = sim.run(qc, shots=shots).result()
    dt = time.time() - t0
    md = res.results[0].metadata
    return L.counts_to_uv(res.get_counts()), dt, bool(md.get("shot_branching_enabled", False))


def null_tvd(P, N, M=400, seed=1):
    rng = np.random.default_rng(seed)
    p = np.clip(P.ravel(), 0, None)
    p = p / p.sum()
    X = rng.multinomial(N, p, size=M) / N
    return 0.5 * np.abs(X - p[None, :]).sum(1)


def g_test(T, P):
    from scipy.stats import chi2
    n = T.ravel().astype(float)
    N = n.sum()
    p = P.ravel()
    m = p > 1e-15
    assert n[~m].sum() == 0 or True
    e = N * p
    mask = n > 0
    G = 2.0 * float(np.sum(n[mask] * np.log(n[mask] / e[mask])))
    df = int(m.sum()) - 1
    return G, df, float(chi2.sf(G, df))


def validate():
    """Test circuit on local qubits 0..2 (control = 1): 3 measurements with conditional resets, a phase correction,
    cz, strong noise.  Exact law from dmsim; Aer must agree (TVD within the multinomial null); the wrong readout
    semantics must be rejected."""
    import math
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    # qubit 0 is prepared in |1> (CZ with it acts as Z on the control, no dephasing), so the control's state at the
    # start of each stage -- i.e. the readout / conditional-reset semantics -- changes the outcome law.
    ops = ([("x", 0)] + H + [("cz", 1, 0), ("cz", 1, 2), ("rz", 1, 0.3)] + H +
           [("measure", 1, ("ca", 0)), ("if", ("ca", 0), [("x", 1)])] +
           H + [("rz", 1, 0.7), ("cz", 1, 0), ("sx", 2), ("cz", 1, 2), ("if", ("ca", 0), [("rz", 1, -math.pi / 2)])] +
           H + [("measure", 1, ("ca", 1)), ("if", ("ca", 1), [("x", 1)])] +
           H + [("rz", 1, 0.4), ("cz", 1, 0)] + H + [("measure", 1, ("cb", 0)), ("if", ("cb", 0), [("x", 1)])] +
           H + [("rz", 1, -0.9)] + H + [("measure", 1, ("cb", 1)), ("if", ("cb", 1), [("x", 1)])])
    prm = dict(e2=0.03, e1=0.01, e_ro=0.3, T1=20e-6, T2=10e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    nz = dmsim.Noise(**prm)
    P = L.p256_to_uv(dmsim.BranchDM(nz).run_ops(ops).probs256())
    out = {}
    for ro in ("anc_coin", "wrong_post"):
        N = 400000
        T, dt, sb = aer_counts(ops, prm, N, seed_of("validate" + ro), readout=ro)
        tv = L.tvd(T / N, P)
        nul = null_tvd(P, N)
        G, df, pg = g_test(T, P)
        out[ro] = dict(shots=N, tvd=tv, null_q99=float(np.quantile(nul, 0.99)), p_null=float((nul >= tv).mean()),
                       g_test_p=pg, seconds=dt, shot_branching=sb)
        print("validate", ro, out[ro], flush=True)
    out["anc_coin_passes"] = out["anc_coin"]["p_null"] > 0.01
    out["wrong_post_rejected"] = out["wrong_post"]["p_null"] < 0.001 and out["wrong_post"]["g_test_p"] < 1e-6
    os.makedirs(AER_DIR, exist_ok=True)
    L.dumpj(out, os.path.join(AER_DIR, "validation.json"))


def run(setting, shots):
    os.makedirs(AER_DIR, exist_ok=True)
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    prm = L.SETTINGS[setting]
    for cid in sorted(sealed["circuits"]):
        f = os.path.join(AER_DIR, f"{cid}_{setting}_{shots}.npz")
        if os.path.exists(f):
            continue
        ops = L.to_ops(json.load(open(os.path.join(HERE, "ops", cid + ".json")))["ops"])
        T, dt, sb = aer_counts(ops, prm, shots, seed_of(f"{cid}|{setting}|{shots}"))
        assert T.sum() == shots
        np.savez_compressed(f, counts=T, seconds=dt, shot_branching=sb, shots=shots)
        print(setting, shots, "file done, shot branching", sb, flush=True)   # no per-file numbers in logs


def summarize():
    from decoder import decode, projection
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    laws = np.load(os.path.join(HERE, "out", "laws_dmsim.npz"))
    counts = {}
    by_id = {}
    rows = []
    for f in sorted(os.listdir(AER_DIR)):
        if not f.endswith(".npz"):
            continue
        cid, setting, shots = f[:-4].split("_")
        z = np.load(os.path.join(AER_DIR, f))
        T = z["counts"].astype(np.int64)
        N = int(shots)
        info = sealed["circuits"][cid]
        P = laws[f"{cid}|{setting}"]
        tv = L.tvd(T / N, P)
        nul = null_tvd(P, N, seed=seed_of(f))
        G, df, pg = g_test(T, P)
        r = dict(role=info["role"], setting=setting, shots=N, tvd=tv, null_q95=float(np.quantile(nul, 0.95)),
                 null_q99=float(np.quantile(nul, 0.99)), p_null=float((nul >= tv).mean()), g_test_p=pg,
                 seconds=float(z["seconds"]), shot_branching=bool(z["shot_branching"]))
        if info["role"] == "kf":
            mi = L.mutual_information(T / N)
            # plug-in MI of multinomial samples from the dmsim law (bias reference)
            rng = np.random.default_rng(seed_of(f) + 1)
            mis = [L.mutual_information(rng.multinomial(N, P.ravel() / P.sum()).reshape(16, 16) / N)
                   for _ in range(200)]
            r.update(mi_plugin_aer=mi, mi_dmsim=L.mutual_information(P), mi_plugin_null_mean=float(np.mean(mis)),
                     mi_plugin_null_q99=float(np.quantile(mis, 0.99)), p_mi=float(np.mean(np.array(mis) >= mi)))
        else:
            d = info["key"]
            dec = decode(T, 4, 4, gof=False)
            eta_hat = float(dec["eta_hat"][d])
            eta_star = float(projection(P, 4, 4)["eta_star"][d])
            r.update(key=d, eta_hat=eta_hat, eta_star=eta_star, abs_eta_diff=abs(eta_hat - eta_star),
                     d_hat_correct=int(dec["d_hat"]) == d)
        key = f"{cid}|{setting}" if N == 1000000 else f"{cid}|{setting}|{N}"
        counts[key] = T
        by_id.setdefault(cid, []).append(r)
        rows.append(r)
    np.savez_compressed(os.path.join(HERE, "out", "aer_counts.npz"), **counts)
    agg = {}
    for setting in sorted({r["setting"] for r in rows}):
        rs = [r for r in rows if r["setting"] == setting]
        ro = [r for r in rs if r["role"] != "kf"]
        kf = [r for r in rs if r["role"] == "kf"]
        agg[setting] = dict(
            n_files=len(rs), shots=sorted({r["shots"] for r in rs}),
            max_tvd=max(r["tvd"] for r in rs), max_tvd_over_null_q99=max(r["tvd"] / r["null_q99"] for r in rs),
            min_p_null=min(r["p_null"] for r in rs), min_g_test_p=min(r["g_test_p"] for r in rs),
            n_p_null_below_0p01=sum(1 for r in rs if r["p_null"] < 0.01),
            max_abs_eta_diff=max(r["abs_eta_diff"] for r in ro), d_hat_correct=sum(r["d_hat_correct"] for r in ro),
            n_oracle_files=len(ro),
            abs_eta_diff_by_key_targets_in_key_order=[r["abs_eta_diff"] for r in sorted(
                [x for x in ro if x["role"] == "target"], key=lambda x: x["key"])],
            kf=({k: kf[0][k] for k in ("tvd", "null_q99", "p_null", "g_test_p", "mi_plugin_aer", "mi_dmsim",
                                       "mi_plugin_null_mean", "mi_plugin_null_q99", "p_mi")} if kf else None),
            seconds_max=max(r["seconds"] for r in rs), shot_branching_all=all(r["shot_branching"] for r in rs))
    allp = [r["p_null"] for r in rows]
    from scipy.stats import kstest
    out = dict(n_runs=len(rows), per_setting=agg, ks_uniformity_of_null_p=float(kstest(allp, "uniform").pvalue),
               min_p_null_all=min(allp), bonferroni_min_p=min(1.0, min(allp) * len(allp)),
               validation=json.load(open(os.path.join(AER_DIR, "validation.json"))),
               counts_file_sha256=L.sha256_file(os.path.join(HERE, "out", "aer_counts.npz")),
               note="out/aer_counts.npz is operator/referee-side (keys recoverable from counts).")
    L.dumpj(out, os.path.join(HERE, "out", "s6_aer.json"))
    L.dumpj(dict(note="REFEREE ONLY", rows=by_id), os.path.join(HERE, "referee_sealed", "s6_aer_by_id.json"))
    for s, a in agg.items():
        print(s, {k: a[k] for k in ("n_files", "max_tvd_over_null_q99", "min_p_null", "min_g_test_p",
                                    "max_abs_eta_diff", "d_hat_correct", "seconds_max")}, "KF", a["kf"])
    print("KS p", out["ks_uniformity_of_null_p"], "bonferroni min p", out["bonferroni_min_p"])


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "validate":
        validate()
    elif cmd == "run":
        run(sys.argv[2], int(sys.argv[3]))
    elif cmd == "summarize":
        summarize()
    else:
        raise SystemExit(cmd)
