from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research/r1_qasm_audit"))
sys.path.insert(0, str(ROOT / "research/r6_m4_redesign/kf_gap/physics"))
sys.path.insert(0, str(ROOT / "research/r6_m4_redesign/w8_hdirect"))

import dmsim  # noqa: E402
import physlib  # noqa: E402
import w8lib  # noqa: E402
from qutrit_dm import (  # noqa: E402
    QutritLeakageDM,
    cz_cw_unitary_sop,
    relax_ctrl_sop,
    reset_ctrl_sop,
    reset_work_sop,
)


def _choi_psd_check(S: np.ndarray, dim: int, tol: float = 1e-12) -> tuple[float, float]:
    # S has shape (dim, dim, dim, dim) = [ro, co, ri, ci]
    J = S.transpose(0, 2, 1, 3).reshape(dim * dim, dim * dim)
    min_eig = float(np.linalg.eigvalsh(0.5 * (J + J.conj().T)).min())
    pt = np.einsum("aaic->ic", S)
    tr_err = float(np.abs(pt - np.eye(dim)).max())
    assert min_eig >= -tol, f"Choi min eig {min_eig}"
    assert tr_err <= tol, f"Trace-preserving err {tr_err}"
    return min_eig, tr_err


def main():
    # 1. Legacy 8-stage representative selftest
    p = QutritLeakageDM(
        p_leak=0.003, e01=0.02, e10=0.03, p21=0.9, p_residue=0.02, p2_decay=0.08, dephase=0.15
    ).run_eight()
    terr = p.trace_error()
    eig = p.minimum_eigenvalue()
    assert terr <= 1e-12 and eig >= -1e-12, (terr, eig)

    ro = 0.025
    ops = []
    for b in range(8):
        reg = "ca" if b < 4 else "cb"
        i = b if b < 4 else b - 4
        ops.extend([("measure", 1, (reg, i)), ("if", (reg, i), [("x", 1)])])
    nz_simple = dmsim.Noise(e_ro=ro, T1=None, T2=None, t_meas=0.6e-6, t_ff=0.6e-6)
    q = QutritLeakageDM(p_leak=0, e01=ro, e10=ro, p21=1, p_residue=0).run_eight().probabilities()
    b = dmsim.BranchDM(nz_simple).run_ops(ops).probs256()
    d = float(np.max(np.abs(q - b)))
    assert d <= 1e-12, d

    qd = QutritLeakageDM(p_leak=0, e01=ro, e10=ro, p21=1, p_residue=0, dephase=0.5).run_eight().probabilities()
    phys = physlib.PhysBranchDM(nz_simple, physlib.PhysExtra(leak_cz="dephase")).run_ops(ops).probs256()
    dp = float(np.max(np.abs(qd - phys)))
    assert dp <= 1e-12, dp

    # 2. Choi matrix CPTP check on qutrit relaxation and 6x6 CZ superoperators
    for dt in (32e-9, 68e-9, 0.6e-6, 10e-6):
        S_rl = relax_ctrl_sop(dt, 265e-6, 136e-6, 132.5e-6)
        _choi_psd_check(S_rl, 3)
    for mode in ("none", "dephase", ("phase", math.pi / 2)):
        S_cz = cz_cw_unitary_sop(mode).reshape(6, 6, 6, 6)
        _choi_psd_check(S_cz, 6)

    # 3. Full 5-qubit H-direct circuit (W83CG7, d=3, 332 CZs) parity checks under K-median noise
    sealed = json.loads((ROOT / "research/r6_m4_redesign/w8_hdirect/referee_sealed/sealed_manifest.json").read_text())
    info = sealed["circuits"]["W83CG7"]
    circ_ops = w8lib.to_ops(json.loads((ROOT / "research/r6_m4_redesign/w8_hdirect" / info["ops"]).read_text())["ops"])
    rq = info["register_qubits"]
    km = physlib.SETTINGS["K-median"]
    nz_km = dmsim.Noise(**km)

    # 3a. p_leak=0 parity vs dmsim.BranchDM(K-median)
    sim_q0 = QutritLeakageDM(noise=nz_km, p_leak=0.0, e01=None, e10=None, p_residue=0.0).run_ops(circ_ops)
    sim_dm = dmsim.BranchDM(nz_km).run_ops(circ_ops)
    d_km = float(np.max(np.abs(sim_q0.probs256() - sim_dm.probs256())))
    assert d_km <= 1e-12, f"K-median p_leak=0 vs BranchDM delta {d_km}"

    # 3b. p_leak=3e-3, T_L=inf, leak_cz='dephase' parity vs PhysBranchDM
    sim_qp = QutritLeakageDM(
        noise=nz_km, p_leak=3e-3, e01=0.015, e10=0.015, p21=0.9, p_residue=0.0, T_L=math.inf, leak_cz="dephase"
    ).run_ops(circ_ops)
    sim_phys = physlib.PhysBranchDM(
        nz_km, physlib.PhysExtra(pL_cz=3e-3, e01=0.015, e10=0.015, p21=0.9, T_L=math.inf, leak_cz="dephase")
    ).run_ops(circ_ops)
    dp_km = float(np.max(np.abs(sim_qp.probs256() - sim_phys.probs256())))
    assert dp_km <= 1e-12, f"K-median p_leak=3e-3 vs PhysBranchDM delta {dp_km}"

    # 3c. Full qutrit leakage + T_L=T1/2 + phase + p_residue CPTP and rho_work checks
    nz_ideal = dmsim.Noise(e1=0, e2=0, e_ro=0, T1=None, T2=None, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    doms = w8lib.v_reachable_domains(4) + [list(range(11))]
    ideal_res = QutritLeakageDM(noise=nz_ideal, p_leak=0.0).run_ops_staged(circ_ops, rq, doms)
    max_ideal_dkc = max([ideal_res["init_D0c_occ"]] + [abs(s["Dk_plus_1_c_occ"]) for s in ideal_res["stages"]])
    assert max_ideal_dkc <= 1e-12, max_ideal_dkc

    sim_full = QutritLeakageDM(
        noise=nz_km, p_leak=3e-3, e01=0.015, e10=0.015, p21=0.9, p_residue=0.01, T_L=km["T1"] / 2.0,
        leak_cz=("phase", math.pi / 2),
    )
    staged_res = sim_full.run_ops_staged(circ_ops, rq, doms)
    terr_full = sim_full.trace_error()
    eig_full = sim_full.minimum_eigenvalue()
    rho_w = sim_full.work_reduced_dm(rq)
    rw_tr_err = abs(float(np.trace(rho_w).real) - 1.0)
    rw_min_eig = float(np.linalg.eigvalsh(0.5 * (rho_w + rho_w.conj().T)).min())
    assert terr_full <= 1e-12 and eig_full >= -1e-12, (terr_full, eig_full)
    assert rw_tr_err <= 1e-12 and rw_min_eig >= -1e-12, (rw_tr_err, rw_min_eig)

    # 4. id / barrier / reset op CPTP & Choi checks (work q=0 and control q=1, p_residue in {0.0, 0.01})
    for pr in (0.0, 0.01):
        _choi_psd_check(reset_work_sop(pr), 2, tol=1e-13)
        _choi_psd_check(reset_ctrl_sop(pr), 3, tol=1e-13)
        for prep in ([("sx", 0)], [("x", 0)], []):
            s_w = QutritLeakageDM(noise=nz_km, p_leak=0.0, p_residue=pr).run_ops(prep + [("reset", 0)])
            assert s_w.trace_error() <= 1e-13 and s_w.minimum_eigenvalue() >= -1e-13, (
                pr, prep, s_w.trace_error(), s_w.minimum_eigenvalue()
            )
            rw = s_w.work_reduced_dm()
            # Work qubit 0 should have population (1 - pr) in |0> and pr in |1> when prepared in |1>
            if prep == [("x", 0)]:
                p1_w0 = float(sum(np.real(np.diag(rw))[f] for f in range(16) if (f & 1) == 1))
                assert abs(p1_w0 - pr) <= 1e-3, (pr, p1_w0)
        for prep_c in ([("sx", 1)], [("x", 1)], [("x", 1), ("cz", 1, 0)]):
            s_c = QutritLeakageDM(noise=nz_km, p_leak=0.25, p_residue=pr, T_L=math.inf).run_ops(
                prep_c + [("reset", 1)]
            )
            assert s_c.trace_error() <= 1e-13 and s_c.minimum_eigenvalue() >= -1e-13, (
                pr, prep_c, s_c.trace_error(), s_c.minimum_eigenvalue()
            )
            if ("cz", 1, 0) in prep_c:
                p0, p1, p2 = s_c.control_populations()
                assert p2 > 0.2 and abs((p0 + p1 + p2) - 1.0) <= 1e-13, (p0, p1, p2)

    extra_ops = [("id", 1), ("x", 0), ("barrier", [0, 1]), ("reset", 0), ("reset", 1), ("measure", 1, ("ca", 0))]
    sim_extra = QutritLeakageDM(noise=nz_km, p_leak=1e-3, p_residue=0.01).run_ops(extra_ops)
    assert sim_extra.trace_error() <= 1e-13 and sim_extra.minimum_eigenvalue() >= -1e-13

    print(
        {
            "trace_error": terr,
            "minimum_eigenvalue": eig,
            "p0_vs_BranchDM_max_delta": d,
            "dephasing_limit_vs_PhysBranchDM_max_delta": dp,
            "circuit_Kmedian_p0_vs_BranchDM_max_delta": d_km,
            "circuit_Kmedian_leak3e-3_vs_PhysBranchDM_max_delta": dp_km,
            "circuit_full_trace_error": terr_full,
            "circuit_full_min_eig": eig_full,
            "rho_work_trace_error": rw_tr_err,
            "rho_work_min_eig": rw_min_eig,
            "noiseless_max_Dkc_occ": max_ideal_dkc,
            "result": "PASS",
        }
    )


if __name__ == "__main__":
    main()
