"""s5_aer.py -- MILESTONE criterion G input: qiskit-aer density_matrix + if_else re-simulation (NOT dmsim) of the 12
delivered OpenQASM 3 files.

Pipeline: qiskit.qasm3.loads(file) -> V-eval walker vlib.load_qasm -> V-eval vlib.aer_circuit (5 qubits, if_else
feed-forward, EXPLICIT qiskit-aer noise instructions depolarizing_error / thermal_relaxation_error at the V-eval ASAP
schedule positions).  vlib is imported read-only (not edited).
Readout (assignment) error -- two implementations:
  'nm'  : V-eval's original: qiskit_aer NoiseModel ReadoutError, per-shot execution (correct, ~3.4 ms/shot here).
  'anc' : this track: every measure is replaced by  reset(anc); pauli_error X(e_ro) on anc; cx anc->q; measure q;
          cx anc->q  (6th qubit, noiseless cx).  This is the exact assignment-error channel (record = m xor f,
          post-measurement state |m>, conditional reset acting on the RECORDED bit) as an explicit Aer channel, and it
          makes Aer's shot branching usable (density matrix split at each mid-circuit measurement).
FINDING (validated below, 'v1'): Aer shot branching combined with NoiseModel ReadoutError does NOT apply the assignment
  error to the bit that drives the conditional (TVD 0.26 from the exact law in a 3-measurement test at e_ro = 0.3), so
  'nm' is never run with branching.  'anc' + branching and both per-shot modes agree with the exact law.
Subcommands:
  validate            timing probe, v1 (semantics test, 4 modes), v2 (one delivered file, K-median: 'nm' per-shot
                      120,000 shots vs dmsim and vs 'anc' branching)          -> out/aer/validation.json
  run SETTING SHOTS   all 12 files with 'anc' + branching; one npz per job in out/aer/ (restartable)
  summarize           out/aer_counts.npz ('<ID>|<setting>' 1e6-shot tables, '<ID>|K-median|1e7'), out/s5_aer.json
                      (key-free), referee_sealed/s5_aer_referee.json (with keys)
Run: P=/Users/topamini/code/양자연구/.venv/bin/python; $P -I s5_aer.py validate; $P -I s5_aer.py run K-median 1000000;
     $P -I s5_aer.py run K-layered 1000000; $P -I s5_aer.py run K-median 10000000; (supplementary settings 1000000);
     $P -I s5_aer.py summarize
"""
import glob
import hashlib
import json
import math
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
from qiskit import QuantumCircuit, QuantumRegister  # noqa: E402
from qiskit_aer import AerSimulator  # noqa: E402
from qiskit_aer.noise import pauli_error  # noqa: E402
from scipy.stats import chi2  # noqa: E402

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
IDS = sorted(SEALED["circuits"])
AERDIR = os.path.join(HERE, "out", "aer")
THREADS = int(os.environ.get("W6_THREADS", "10"))
BRANCH = dict(shot_branching_enable=True, shot_branching_sampling_enable=True)
NULL_DRAWS = 2000
SUPP = ["K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)


def with_anc(qc, e):
    """Replace every measure of a vlib.aer_circuit by the ancilla assignment-error construction."""
    cr = qc.cregs[0]
    new = QuantumCircuit(QuantumRegister(5, "q"), QuantumRegister(1, "anc"), cr)
    anc = new.qubits[5]
    flip = pauli_error([("X", e), ("I", 1 - e)])
    for inst in qc.data:
        qs = [new.qubits[qc.find_bit(q).index] for q in inst.qubits]
        cs = [new.clbits[qc.find_bit(c).index] for c in inst.clbits]
        if inst.operation.name == "measure":
            new.reset(anc)
            new.append(flip, [anc])
            new.cx(anc, qs[0])
            new.measure(qs[0], cs[0])
            new.cx(anc, qs[0])
        else:
            new.append(inst.operation, qs, cs)
    return new


def build(ops_v, prm, mode):
    qa, dur = VL.aer_circuit(ops_v, prm)
    if mode == "anc":
        return with_anc(qa, prm["e_ro"]), None, dur
    return qa, VL.aer_noise_model(prm), dur


def run_aer(qc, nm, shots, seed, branching):
    sim = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=seed, max_parallel_threads=THREADS,
                       **(BRANCH if branching else {}))
    t0 = time.time()
    res = sim.run(qc, shots=shots).result()
    dt = time.time() - t0
    return VL.counts_to_p256(res.get_counts()), dt, bool(res.results[0].metadata.get("shot_branching_enabled", False))


def null_tvd(law, N, rng, draws=NULL_DRAWS):
    p = law.ravel() / law.sum()
    X = rng.multinomial(N, p, size=draws) / N
    return 0.5 * np.abs(X - p[None, :]).sum(1)


def gtest(counts, law):
    c = counts.ravel().astype(float)
    p = law.ravel() / law.sum()
    m = p > 0
    e = c.sum() * p[m]
    cc = c[m]
    nz = cc > 0
    G = 2.0 * float(np.sum(cc[nz] * np.log(cc[nz] / e[nz])))
    dof = int(m.sum()) - 1
    return G, dof, float(chi2.sf(G, dof)), float(e.min())


_P = np.stack([D.ideal_joint(j, 4, 4) for j in range(1, 11)])
GF = _P / _P.sum(0, keepdims=True)


def g_margin(Q, d):
    m = np.array([(Q * GF[j - 1]).sum() for j in range(1, 11)]) / Q.sum()
    return float(min(m[d - 1] - m[j - 1] for j in range(1, 11) if j != d))


def analyse(cid, uv, law, rng):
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
                eta_star_true_dmsim=float(pr["eta_star"][d]), eta_diff=float(dec["eta_hat"][d] - pr["eta_star"][d]),
                ruleS_g_margin_aer=g_margin(uv.astype(float), d), ruleS_g_margin_dmsim=g_margin(law, d), key=d)


def laws():
    return np.load(os.path.join(HERE, "out", "laws_dmsim.npz"))


# ------------------------------------------------------------------ validate
def semantics_test():
    prm = dict(e1=0.0, e2=0.0, e_ro=0.3, T1=1e3, T2=1e3, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    ops_d = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2), ("measure", 1, ("ca", 0)),
             ("if", ("ca", 0), [("x", 1)]), ("measure", 1, ("ca", 1)), ("if", ("ca", 1), [("x", 1)]),
             ("rz", 1, 0.0), ("measure", 1, ("ca", 2))]
    pex = dmsim.BranchDM(dmsim.Noise(e_ro=0.3, T1=None, T2=None)).run_ops(ops_d).probs256()
    ops_v = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2), ("meas", 1, 0), ("if", 0, [("x", 1)]),
             ("meas", 1, 1), ("if", 1, [("x", 1)]), ("rz", 1, 0.0), ("meas", 1, 2)]   # vlib op format
    out = {}
    for mode in ("nm", "anc"):
        qc, nm, _ = build(ops_v, prm, mode)
        for br in (False, True):
            N = 400_000 if br else 100_000
            p, dt, flag = run_aer(qc, nm, N, 12345, br)
            z = float(np.max(np.abs(p / N - pex) / np.sqrt(np.maximum(pex * (1 - pex), 1e-12) / N)))
            out[f"{mode}_{'branching' if br else 'per_shot'}"] = dict(shots=N, seconds=dt, branching_flag=flag,
                                                                       tvd=L.tvd(p / N, pex), max_abs_z=z,
                                                                       consistent=bool(z < 5))
    out["exact_law_nonzero"] = {int(r): float(v) for r, v in enumerate(pex) if v > 1e-12}
    return out


def validate():
    os.makedirs(AERDIR, exist_ok=True)
    out = dict(timing_probe={})
    rng = np.random.default_rng(7)
    cid = IDS[0]
    prm = L.SETTINGS["K-median"]
    ops_v, _, _ = VL.load_qasm(os.path.join(HERE, SEALED["circuits"][cid]["qasm"]))
    qn, nmn, _ = build(ops_v, prm, "nm")
    qa, nma, _ = build(ops_v, prm, "anc")
    for tag, qc, nm, br, shots in (("nm_per_shot", qn, nmn, False, 2000), ("anc_per_shot", qa, nma, False, 2000),
                                   ("anc_branching", qa, nma, True, 20_000), ("anc_branching", qa, nma, True, 1_000_000)):
        _, dt, flag = run_aer(qc, nm, shots, 1, br)
        out["timing_probe"][f"{tag}_{shots}"] = dict(seconds=dt, branching_flag=flag)
        print("timing", tag, shots, f"{dt:.1f}s", flush=True)
    rate = out["timing_probe"]["nm_per_shot_2000"]["seconds"] / 2000
    out["timing_probe"]["nm_per_shot_projected_s"] = {"1e6 shots per file": rate * 1e6,
                                                      "4e5 shots per file": rate * 4e5,
                                                      "24 jobs x 1e6": rate * 24e6}
    out["v1_semantics_e_ro_0.3"] = semantics_test()
    print("v1", {k: (v["tvd"], v["max_abs_z"]) for k, v in out["v1_semantics_e_ro_0.3"].items() if k != "exact_law_nonzero"},
          flush=True)
    law = laws()[f"{cid}|K-median"]
    p, dt, flag = run_aer(qn, nmn, 120_000, seed_of("v2-nm"), False)
    uv_nm = L.rec_to_uv(p).astype(np.int64)
    r_nm = analyse(cid, uv_nm, law, rng)
    r_nm.update(seconds=dt, branching_flag=flag, mode="nm per-shot (V-eval pipeline unchanged)")
    p2, dt2, flag2 = run_aer(qa, nma, 1_000_000, seed_of("v2-anc"), True)
    uv_anc = L.rec_to_uv(p2).astype(np.int64)
    r_anc = analyse(cid, uv_anc, law, rng)
    r_anc.update(seconds=dt2, branching_flag=flag2, mode="anc + branching")
    # two-sample comparison nm vs anc (pooled-law multinomial null)
    pool = (uv_nm + uv_anc).astype(float)
    pool /= pool.sum()
    t2 = L.tvd(uv_nm / uv_nm.sum(), uv_anc / uv_anc.sum())
    a = rng.multinomial(int(uv_nm.sum()), pool.ravel(), size=NULL_DRAWS) / uv_nm.sum()
    b = rng.multinomial(int(uv_anc.sum()), pool.ravel(), size=NULL_DRAWS) / uv_anc.sum()
    nt2 = 0.5 * np.abs(a - b).sum(1)
    for r in (r_nm, r_anc):
        r.pop("key")
        r.pop("d_hat")
    out["v2_one_file_K-median"] = dict(id=cid, nm_per_shot=r_nm, anc_branching=r_anc,
                                       two_sample=dict(tvd=t2, null_q95=float(np.quantile(nt2, 0.95)),
                                                       null_q99=float(np.quantile(nt2, 0.99)),
                                                       pvalue=float((nt2 >= t2).mean())))
    print("v2", f"nm tvd {r_nm['tvd_vs_dmsim']:.4f} q95 {r_nm['null_q95']:.4f} p {r_nm['null_pvalue']:.2f} ({dt:.0f}s); "
                f"anc tvd {r_anc['tvd_vs_dmsim']:.5f} q95 {r_anc['null_q95']:.5f} p {r_anc['null_pvalue']:.2f}; "
                f"two-sample p {out['v2_one_file_K-median']['two_sample']['pvalue']:.2f}", flush=True)
    L.dumpj(out, os.path.join(AERDIR, "validation.json"))


# ------------------------------------------------------------------ run
def job_path(cid, setting, shots):
    return os.path.join(AERDIR, f"{cid}_{setting}_{shots}.npz")


def run(setting, shots):
    os.makedirs(AERDIR, exist_ok=True)
    prm = L.SETTINGS[setting]
    for cid in IDS:
        out = job_path(cid, setting, shots)
        if os.path.exists(out):
            print("skip", cid, setting, shots, flush=True)
            continue
        path = os.path.join(HERE, SEALED["circuits"][cid]["qasm"])
        ops_v, _, _ = VL.load_qasm(path)
        qc, nm, dur = build(ops_v, prm, "anc")
        seed = seed_of(f"{cid}|{setting}|{shots}")
        if shots <= 2_000_000:
            p, dt, flag = run_aer(qc, nm, shots, seed, True)
        else:
            # one 1e7-shot call was killed by the OS (exit 137, memory); sum independent 1e6-shot runs instead
            p, dt, flag = np.zeros(256), 0.0, True
            for c in range(shots // 1_000_000):
                pc, dtc, fc = run_aer(qc, nm, 1_000_000, seed_of(f"{cid}|{setting}|{shots}|chunk{c}"), True)
                p, dt, flag = p + pc, dt + dtc, flag and fc
        assert flag, "shot branching was not enabled"
        np.savez(out, p256=p, shots=shots, seconds=dt, seed=seed, setting=setting, mode="anc+branching",
                 qasm_sha256=L.sha256_file(path), schedule_duration_s=dur)
        print(cid, setting, shots, f"{dt:.1f}s", flush=True)


# ------------------------------------------------------------------ summarize
def summarize():
    rng = np.random.default_rng(20261207)
    LW = laws()
    jobs = {}
    counts = {}
    for f in sorted(glob.glob(os.path.join(AERDIR, "*_*_*.npz"))):
        z = np.load(f)
        cid, setting, shots = os.path.basename(f)[:-4].split("_")
        shots = int(shots)
        uv = L.rec_to_uv(z["p256"]).astype(np.int64)
        key = f"{cid}|{setting}" if shots == 1_000_000 else f"{cid}|{setting}|{shots:.0e}".replace("+0", "")
        counts[key] = uv
        r = analyse(cid, uv, LW[f"{cid}|{setting}"], rng)
        r.update(seconds=float(z["seconds"]), setting=setting, id=cid, seed=int(z["seed"]),
                 qasm_sha256=str(z["qasm_sha256"]), mode=str(z["mode"]))
        jobs[key] = r
    np.savez(os.path.join(HERE, "out", "aer_counts.npz"), **counts)

    def summ(sel):
        rr = [v for k, v in jobs.items() if sel(k)]
        if not rr:
            return None
        return dict(n=len(rr), shots=sorted({x["shots"] for x in rr}), max_tvd=max(x["tvd_vs_dmsim"] for x in rr),
                    max_tvd_over_null_q99=max(x["tvd_vs_dmsim"] / x["null_q99"] for x in rr),
                    min_null_pvalue=min(x["null_pvalue"] for x in rr), min_gtest_p=min(x["gtest_p"] for x in rr),
                    n_null_p_below_001=sum(x["null_pvalue"] < 0.01 for x in rr),
                    max_abs_eta_diff=max(abs(x["eta_diff"]) for x in rr),
                    eta_hat_range=[min(x["eta_hat_true_aer"] for x in rr), max(x["eta_hat_true_aer"] for x in rr)],
                    all_d_hat_correct=all(x["d_hat_correct"] for x in rr),
                    ruleS_g_margin_aer_min=min(x["ruleS_g_margin_aer"] for x in rr),
                    max_seconds=max(x["seconds"] for x in rr))
    summary = {"K-median_1e6": summ(lambda k: k.endswith("|K-median")),
               "K-layered_1e6": summ(lambda k: k.endswith("|K-layered")),
               "K-median_1e7": summ(lambda k: k.endswith("|K-median|1e7"))}
    for s in SUPP:
        summary[f"{s}_1e6"] = summ(lambda k, s=s: k.endswith("|" + s))
    # global multiple-testing view (p-values should look uniform if Aer == dmsim)
    ps = np.array([v["null_pvalue"] for v in jobs.values()])
    from scipy.stats import kstest
    summary["all_jobs"] = dict(n=len(ps), ks_uniform_p=float(kstest(ps, "uniform").pvalue),
                               min_p=float(ps.min()), bonferroni_min_p=float(min(1.0, ps.min() * len(ps))))
    val = json.load(open(os.path.join(AERDIR, "validation.json")))
    keyfree = json.loads(json.dumps(dict(validation=val, summary=summary, jobs=jobs), default=float))
    for v in keyfree["jobs"].values():
        v.pop("key", None)
        v.pop("d_hat", None)
    L.dumpj(keyfree, os.path.join(HERE, "out", "s5_aer.json"))
    L.dumpj(dict(warning="REFEREE ONLY (keys)", validation=val, summary=summary, jobs=jobs),
            os.path.join(HERE, "referee_sealed", "s5_aer_referee.json"))
    print(json.dumps(summary, indent=1))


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
