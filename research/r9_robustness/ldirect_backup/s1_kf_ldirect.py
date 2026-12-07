"""s1_kf_ldirect.py -- key-free control KF-L for the L-direct backup (the v4.1 procedure requires a KF PUB in Job A and
a KF replica in Job B; no L-direct KF was ever delivered, so this track builds one, SIMULATION ONLY).

Construction = the delivered H-direct KF (w8_hdirect/kf_build.py) with the L-direct timing:
  * same template (compile_strict.assemble == compile_hdirect.assemble), same layout T5, control $3;
  * every oracle block replaced by kf_build.kf_block(n_cz, alpha, ., n_x): CZs all on the control in V/W units with
    x(1) separators, virtual rz(pi) corrections -> exactly e^{i phi} rz(alpha_s)_control (x) I_register;
  * a-stages pure identity (phi_a = 0), b-stages fixed kick alpha_s = 2 pi 2^(3-s) / 32 (phi_b = 1/32), so the ideal
    law is delta(u = 0) x F_16(1/32 - v/16) (product of the register marginals);
  * per-stage CZ counts = the even rounding of the key-averaged L-direct stage CZ counts (total = target median), and
    per-stage x counts fitted greedily so that the K-median ASAP time of every stage measurement matches the
    key-averaged L-direct target value.
Also builds KF0-L (phi_a = phi_b = 0; the pre-job leakage circuit analogue, diagnostic only).
Output: out/kf_ldirect_spec.json (counts), out/kf_ldirect_ops.json (ops of KF-L and KF0-L), out/s1_kf_ldirect.json.
Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I -B s1_kf_ldirect.py
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402
import time  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402

L8, KB = LD.L8, LD.KB


def transpile_counts(ops, levels=(0, 1, 2, 3)):
    """qiskit transpile on the T5 coupling map (basis rz, sx, x, cz, measure, if_else); CZ count per level."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
    from qiskit.transpiler import CouplingMap
    qr = QuantumRegister(5, "q")
    ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    qc = QuantumCircuit(qr, ca, cb)
    reg = {"ca": ca, "cb": cb}

    def g(c, o):
        if o[0] == "rz":
            c.rz(o[2], o[1])
        elif o[0] == "sx":
            c.sx(o[1])
        elif o[0] == "x":
            c.x(o[1])
        else:
            c.cz(o[1], o[2])
    for o in ops:
        if o[0] == "measure":
            qc.measure(o[1], reg[o[2][0]][o[2][1]])
        elif o[0] == "if":
            with qc.if_test((reg[o[1][0]][o[1][1]], 1)):
                for gg in o[2]:
                    g(qc, gg)
        else:
            g(qc, o)
    cm = CouplingMap([list(e) for e in L8.T5_EDGES] + [[b, a] for a, b in L8.T5_EDGES])
    out = {}
    for lv in levels:
        t = transpile(qc, coupling_map=cm, basis_gates=["rz", "sx", "x", "cz", "measure", "if_else"],
                      initial_layout=list(range(5)), optimization_level=lv, seed_transpiler=7,
                      qubits_initially_zero=False)
        n = 0

        def walk(circ):
            nonlocal n
            for ci in circ.data:
                nm = ci.operation.name
                if nm == "cz":
                    n += 1
                elif nm == "if_else":
                    for b in ci.operation.blocks:
                        walk(b)
        walk(t)
        out[str(lv)] = n
    return out


def main():
    t0 = time.time()
    s0 = LD.loadj(os.path.join(LD.OUT, "s0_compile.json"))["compilers"]["L-direct"]
    tgt_cz_mean = np.array(s0["stage_cz_mean"])
    tgt_mt = np.array(s0["meas_time_ns_K_median_mean"])
    km = L8.SETTINGS["K-median"]
    # per-stage CZ: even rounding, then adjust the total to the target median CZ (even)
    cz = [int(2 * round(x / 2)) for x in tgt_cz_mean]
    med = float(np.median(s0["cz_by_key"]))
    while sum(cz) > med + 1:
        i = int(np.argmax(np.array(cz) - tgt_cz_mean))
        cz[i] -= 2
    while sum(cz) < med - 1:
        i = int(np.argmin(np.array(cz) - tgt_cz_mean))
        cz[i] += 2
    # Candidates: the median-CZ vector (total 522) and the 8 vectors with +2 CZ at one stage (total 524; target median
    # 522.5).  For each, x counts fitted greedily stage by stage (x <= CZ, the pinned kf_block constraint) minimising
    # |stage measurement time - key-averaged target time|.  Chosen: smallest max deviation, ties -> smaller total CZ.
    def fit_x(czv):
        nxv = [len(KB._units(n)) + (len(KB._units(n)) % 2) for n in czv]
        for s in range(8):
            best = None
            lo = len(KB._units(czv[s]))
            lo += lo % 2
            for x in range(lo, czv[s] + 1, 2):
                tx = list(nxv)
                tx[s] = x
                ops, _ = LD.build_kf_from_counts(czv, tx)
                err = abs(LD.meas_times(ops, km)[0][s] - tgt_mt[s])
                if best is None or err < best[0] - 1e-9:
                    best = (err, x)
            nxv[s] = best[1]
        ops, _ = LD.build_kf_from_counts(czv, nxv)
        return nxv, float(np.abs(np.array(LD.meas_times(ops, km)[0]) - tgt_mt).max())

    cands = [list(cz)] + [[c + (2 if i == p else 0) for i, c in enumerate(cz)] for p in range(8)]
    fits = []
    for cv in cands:
        nxv, dev = fit_x(cv)
        fits.append((round(dev, 6), sum(cv), cv, nxv))
    fits.sort(key=lambda t: (t[0], t[1]))
    cz, nx = fits[0][2], fits[0][3]
    fit_table = [dict(cz=f[2], x=f[3], max_dev_ns=f[0]) for f in fits]
    spec = dict(cz_per_stage=cz, x_control_per_stage=nx, phi_a=KB.KF_PHI_A, phi_b=KB.KF_PHI_B,
                construction="kf_build.kf_block per stage, compile_strict.assemble template")
    LD.dumpj(spec, LD.KFL_SPEC_FILE)
    ops, blocks = LD.build_kf_l()
    ops0, blocks0 = LD.build_kf_l(0.0, 0.0)
    chk = KB.verify_kf_blocks(blocks)
    chk0 = KB.verify_kf_blocks(blocks0, 0.0, 0.0)
    assert all(r["ok"] and r["edges_ok"] and r["native_ok"] for r in chk + chk0)
    # template identity: compile_strict.assemble == compile_hdirect.assemble
    same_template = LD.ops_canon(LD.CS.assemble(blocks[:4], blocks[4:])) == LD.ops_canon(
        LD.CH.assemble(blocks[:4], blocks[4:]))
    # noiseless laws
    P = L8.p256_to_uv(L8.sv_p256(ops))
    P0 = L8.p256_to_uv(L8.sv_p256(ops0))
    tvd_ideal = L8.tvd(P, KB.kf_ideal_law())
    tvd_ideal0 = L8.tvd(P0, KB.kf_ideal_law(0.0, 0.0))
    mi = L8.mutual_information(P)
    mt = LD.meas_times(ops, km)
    mts = LD.meas_times(ops, L8.SETTINGS["K-slow"])
    tr = transpile_counts(ops)
    res = dict(spec=spec, fit_candidates=fit_table, cz=L8.cz_count(ops), cz_depth=L8.cz_depth(ops), cz_target_median=med,
               cz_targets_min_max=[min(s0["cz_by_key"]), max(s0["cz_by_key"])],
               blocks=chk, blocks_max_abs_dev=max(r["max_abs_dev"] for r in chk),
               kf0_blocks_max_abs_dev=max(r["max_abs_dev"] for r in chk0), same_template_as_hdirect=same_template,
               noiseless_tvd_to_ideal_product=tvd_ideal, noiseless_mi=mi, kf0_noiseless_tvd_to_point_mass=tvd_ideal0,
               stage_meas_time_ns_K_median=dict(kf=np.round(mt[0], 1).tolist(), target_mean=tgt_mt.round(1).tolist(),
                                                target_min=s0["meas_time_ns_K_median_min"],
                                                target_max=s0["meas_time_ns_K_median_max"],
                                                max_abs_diff_vs_target_mean=float(np.abs(np.array(mt[0]) - tgt_mt).max())),
               duration_us_K_median=dict(kf=mt[1] / 1e3, targets=s0["duration_us_K_median"]),
               duration_us_K_slow=dict(kf=mts[1] / 1e3, targets=s0["duration_us_K_slow"]),
               transpile_cz_by_level=tr,
               control_cz=sum(1 for o in ops if o[0] == "cz" and 1 in o[1:]),
               idle_qubit_note="KF-L, like the delivered KF, touches only qubits local 0, 1, 2, 3 ($2, $3, $4, $16); "
                               "$23 idles (all CZs are on the control)")
    LD.dumpj(dict(kf_l=L8.ops_json(ops), kf0_l=L8.ops_json(ops0)), os.path.join(LD.OUT, "kf_ldirect_ops.json"))
    res["sec"] = round(time.time() - t0, 1)
    LD.dumpj(res, os.path.join(LD.OUT, "s1_kf_ldirect.json"))
    print("KF-L cz/stage", cz, "x/stage", nx, "CZ", res["cz"], "max |dt| ns", res["stage_meas_time_ns_K_median"][
        "max_abs_diff_vs_target_mean"], "dur", res["duration_us_K_median"], "slow", res["duration_us_K_slow"]["kf"],
        "TVD ideal", tvd_ideal, "MI", mi, "transpile", tr, "template", same_template, flush=True)


if __name__ == "__main__":
    main()
