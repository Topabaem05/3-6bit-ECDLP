"""s5_aer.py -- MILESTONE criterion G input: qiskit-aer density_matrix + if_else re-simulation (NOT dmsim) of the 12
delivered OpenQASM 3 files.

Pipeline (V-eval's, imported read-only from verification/v_eval/vlib.py; not edited):
  qiskit.qasm3.loads(file) -> vlib.load_qasm (V-eval walker) -> vlib.aer_circuit: 5-qubit circuit, if_else feed-forward,
  EXPLICIT qiskit-aer noise instructions (depolarizing_error, thermal_relaxation_error) at the V-eval ASAP schedule
  positions, readout error through qiskit_aer NoiseModel ReadoutError; AerSimulator(method='density_matrix').
Speed: Aer's shot branching (shot_branching_enable / shot_branching_sampling_enable) splits the density matrix at each
  mid-circuit measurement instead of re-running every shot; measured below against the per-shot mode.
Validation of the branching mode (in this script):
  (v1) readout-error semantics: H; measure -> ca[0]; if (ca[0]) x; measure -> ca[1] at e_ro = 0.3, branching Aer vs
       exact dmsim (the conditional must act on the RECORDED bit);
  (v2) one delivered file, K-median, per-shot mode (no branching) 100,000 shots vs dmsim law and vs branching run.
Jobs: 12 files x {K-median, K-layered} x 1,000,000 shots; 12 files x K-median x 10,000,000 shots (sharper test);
      12 files x {K-good, K-slow, K-mcm3, K-mcm5, K-median-x1.5, -x2, -x2.5} x 1,000,000 shots (supplementary).
Per job: TVD vs the dmsim law of the same file/setting with a multinomial-null distribution (2,000 draws, same N),
  G-test p-value, W2 decode on the whole table (d_hat, eta_hat at the true key, rule R flag; diagnostic), W2 projection
  eta* of the dmsim law, rule-S g-margin of the empirical table.
Outputs: out/aer_counts.npz ('<ID>|<setting>' 16x16 int counts for 1e6 shots, '<ID>|K-median|1e7' for 1e7 shots),
         out/s5_aer.json (key-free), referee_sealed/s5_aer_referee.json (with keys)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_aer.py
"""
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
sys.path.insert(0, os.path.join(L.R6, "verification", "v_eval"))
import dmsim  # noqa: E402
import decoder as D  # noqa: E402
import vlib as VL  # noqa: E402
from qiskit_aer import AerSimulator  # noqa: E402
from scipy.stats import chi2  # noqa: E402

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
LAWS = np.load(os.path.join(HERE, "out", "laws_dmsim.npz"))
THREADS = int(os.environ.get("W6_THREADS", "10"))
BRANCH = dict(shot_branching_enable=True, shot_branching_sampling_enable=True)
NULL_DRAWS = 2000


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)


def run_aer(qa, prm, shots, seed, branching=True):
    sim = AerSimulator(method="density_matrix", noise_model=VL.aer_noise_model(prm), seed_simulator=seed,
                       max_parallel_threads=THREADS, **(BRANCH if branching else {}))
    t0 = time.time()
    res = sim.run(qa, shots=shots).result()
    dt = time.time() - t0
    meta = res.results[0].metadata
    return VL.counts_to_p256(res.get_counts()), dt, bool(meta.get("shot_branching_enabled", False))


def null_tvd(law, N, rng, draws=NULL_DRAWS):
    p = law.ravel() / law.sum()
    X = rng.multinomial(N, p, size=draws) / N
    return 0.5 * np.abs(X - p[None, :]).sum(1)


def gtest(counts, law):
    c = counts.ravel().astype(float)
    p = law.ravel() / law.sum()
    m = p > 0
    N = c.sum()
    e = N * p[m]
    cc = c[m]
    nz = cc > 0
    G = 2.0 * float(np.sum(cc[nz] * np.log(cc[nz] / e[nz])))
    dof = int(m.sum()) - 1
    return G, dof, float(chi2.sf(G, dof)), float(e.min())


def g_family():
    P = np.stack([D.ideal_joint(j, 4, 4) for j in range(1, 11)])
    return P / P.sum(0, keepdims=True)


GF = g_family()


def g_margin(Q, d):
    m = np.array([(Q * GF[j - 1]).sum() for j in range(1, 11)]) / Q.sum()
    return float(min(m[d - 1] - m[j - 1] for j in range(1, 11) if j != d))


def readout_semantics_test():
    """(v1): e_ro = 0.3, no other noise (T1 = T2 = 1e3 s ~ off).  Exact law by dmsim vs branching Aer."""
    import math
    prm = dict(e1=0.0, e2=0.0, e_ro=0.3, T1=1e3, T2=1e3, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    ops_d = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2), ("measure", 1, ("ca", 0)),
             ("if", ("ca", 0), [("x", 1)]), ("measure", 1, ("ca", 1)), ("if", ("ca", 1), [("x", 1)]),
             ("rz", 1, 0.0), ("measure", 1, ("ca", 2))]
    sim = dmsim.BranchDM(dmsim.Noise(e_ro=0.3, T1=None, T2=None)).run_ops(ops_d)
    p_exact = sim.probs256()
    ops_v = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2), ("meas", 1, 0), ("if", 0, [("x", 1)]),
             ("meas", 1, 1), ("if", 1, [("x", 1)]), ("rz", 1, 0.0), ("meas", 1, 2)]   # vlib op format
    qa, _ = VL.aer_circuit(ops_v, prm)
    N = 400_000
    out = {}
    for br in (True, False):
        p, dt, flag = run_aer(qa, prm, N if br else 100_000, 12345, branching=br)
        n = p.sum()
        z = np.max(np.abs(p / n - p_exact) / np.sqrt(np.maximum(p_exact * (1 - p_exact), 1e-12) / n))
        out["branching" if br else "per_shot"] = dict(shots=int(n), seconds=dt, branching_flag=flag,
                                                      tvd=L.tvd(p / n, p_exact), max_abs_z=float(z))
    # alternative (wrong) semantics: conditional on the TRUE outcome -> the second record is always 0 before readout
    out["exact_law_nonzero"] = {int(r): float(v) for r, v in enumerate(p_exact) if v > 1e-12}
    return out


def analyse(cid, setting, uv, law, rng):
    d = SEALED["circuits"][cid]["key"]
    N = int(uv.sum())
    t = L.tvd(uv / N, law / law.sum())
    nt = null_tvd(law, N, rng)
    G, dof, pG, emin = gtest(uv, law)
    dec = D.decode(uv, 4, 4)
    pr = D.projection(law, 4, 4)
    return dict(shots=N, tvd_vs_dmsim=t, null_q50=float(np.quantile(nt, 0.5)), null_q95=float(np.quantile(nt, 0.95)),
                null_q99=float(np.quantile(nt, 0.99)), null_pvalue=float((nt >= t).mean()), gtest_G=G, gtest_dof=dof,
                gtest_p=pG, min_expected=emin, d_hat=int(dec["d_hat"]), d_hat_correct=bool(int(dec["d_hat"]) == d),
                certified_R_whole_table=bool(dec["certified_R"]), eta_hat_true_aer=float(dec["eta_hat"][d]),
                eta_star_true_dmsim=float(pr["eta_star"][d]),
                eta_diff=float(dec["eta_hat"][d] - pr["eta_star"][d]),
                ruleS_g_margin_aer=g_margin(uv.astype(float), d), ruleS_g_margin_dmsim=g_margin(law, d), key=d)


def main():
    t_start = time.time()
    out = dict(timing_probe={}, validation={}, jobs={})
    ids = sorted(SEALED["circuits"])
    rng = np.random.default_rng(20261207)
    # ---------------- timing probe (first file, K-median)
    ops0, _, _ = VL.load_qasm(os.path.join(HERE, SEALED["circuits"][ids[0]]["qasm"]))
    prm = L.SETTINGS["K-median"]
    qa0, dur0 = VL.aer_circuit(ops0, prm)
    for br, shots in ((False, 2000), (True, 20_000), (True, 1_000_000)):
        _, dt, flag = run_aer(qa0, prm, shots, 1, branching=br)
        out["timing_probe"][f"{'branching' if br else 'per_shot'}_{shots}"] = dict(seconds=dt, flag=flag)
        print("timing", br, shots, f"{dt:.1f}s", flush=True)
    per_shot_rate = out["timing_probe"]["per_shot_2000"]["seconds"] / 2000
    out["timing_probe"]["per_shot_projected_1e6_shots_s"] = per_shot_rate * 1e6
    # ---------------- validation (v1)
    out["validation"]["readout_semantics_e_ro_0.3"] = readout_semantics_test()
    print("v1", {k: v for k, v in out["validation"]["readout_semantics_e_ro_0.3"].items() if k != "exact_law_nonzero"},
          flush=True)
    # ---------------- validation (v2): per-shot mode on one file
    law0 = LAWS[f"{ids[0]}|K-median"]
    p, dt, flag = run_aer(qa0, prm, 100_000, seed_of("v2"), branching=False)
    uv = L.rec_to_uv(p).astype(np.int64)
    r = analyse(ids[0], "K-median", uv, law0, rng)
    r.update(seconds=dt, branching_flag=flag)
    out["validation"]["per_shot_mode_100k"] = r
    print("v2 per-shot 100k", f"tvd {r['tvd_vs_dmsim']:.4f} null95 {r['null_q95']:.4f} p {r['null_pvalue']:.2f} {dt:.0f}s",
          flush=True)
    # ---------------- jobs
    counts = {}
    plan = [(s, 1_000_000) for s in ("K-median", "K-layered")] + [("K-median", 10_000_000)] + \
           [(s, 1_000_000) for s in ("K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
                                     "K-median-x2.5")]
    for s, shots in plan:
        prm = L.SETTINGS[s]
        for cid in ids:
            ops, _, _ = VL.load_qasm(os.path.join(HERE, SEALED["circuits"][cid]["qasm"]))
            qa, dur = VL.aer_circuit(ops, prm)
            job = f"{cid}|{s}" + ("" if shots == 1_000_000 else f"|{shots:.0e}".replace("+0", ""))
            p, dt, flag = run_aer(qa, prm, shots, seed_of(job))
            uv = L.rec_to_uv(p).astype(np.int64)
            counts[job] = uv
            r = analyse(cid, s, uv, LAWS[f"{cid}|{s}"], rng)
            r.update(seconds=dt, branching_flag=flag, schedule_duration_us=dur * 1e6, setting=s, id=cid)
            out["jobs"][job] = r
            print(job, f"{dt:.1f}s tvd {r['tvd_vs_dmsim']:.5f} q95 {r['null_q95']:.5f} p {r['null_pvalue']:.3f} "
                       f"eta {r['eta_hat_true_aer']:.4f}/{r['eta_star_true_dmsim']:.4f} dhat_ok {r['d_hat_correct']}",
                  flush=True)
        np.savez(os.path.join(HERE, "out", "aer_counts.npz"), **counts)
    # ---------------- summaries
    def summ(sel):
        rr = [v for k, v in out["jobs"].items() if sel(k)]
        return dict(n=len(rr), shots=sorted({x["shots"] for x in rr}), max_tvd=max(x["tvd_vs_dmsim"] for x in rr),
                    max_tvd_over_null_q99=max(x["tvd_vs_dmsim"] / x["null_q99"] for x in rr),
                    min_null_pvalue=min(x["null_pvalue"] for x in rr), min_gtest_p=min(x["gtest_p"] for x in rr),
                    n_null_p_below_0.01=sum(x["null_pvalue"] < 0.01 for x in rr),
                    max_abs_eta_diff=max(abs(x["eta_diff"]) for x in rr),
                    all_d_hat_correct=all(x["d_hat_correct"] for x in rr),
                    max_seconds=max(x["seconds"] for x in rr))
    out["summary"] = {
        "K-median_1e6": summ(lambda k: k.endswith("|K-median")),
        "K-layered_1e6": summ(lambda k: k.endswith("|K-layered")),
        "K-median_1e7": summ(lambda k: k.endswith("|K-median|1e7")),
        "supplementary_1e6": summ(lambda k: k.split("|")[1] not in ("K-median", "K-layered")),
        "elapsed_s": time.time() - t_start,
    }
    keyfree = json.loads(json.dumps(out, default=float))
    for v in keyfree["jobs"].values():
        v.pop("key", None)
    keyfree["validation"]["per_shot_mode_100k"].pop("key", None)
    L.dumpj(keyfree, os.path.join(HERE, "out", "s5_aer.json"))
    L.dumpj(dict(warning="REFEREE ONLY (keys)", **out), os.path.join(HERE, "referee_sealed", "s5_aer_referee.json"))
    print(json.dumps(out["summary"], indent=1))


if __name__ == "__main__":
    main()
