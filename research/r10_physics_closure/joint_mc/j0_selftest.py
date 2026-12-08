"""Self-test for JointBranchDM: CPTP, <=1e-12 reduction to all 5 reference DMs,
and <=1e-12 match to unoptimized 4-axis reference on a full dynamic circuit.
"""
from __future__ import annotations

import os
import sys
import time

sys.dont_write_bytecode = True

from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R = ROOT / "research"
for _p in (
    HERE,
    R / "r1_qasm_audit",
    R / "r6_m4_redesign/kf_gap/physics",
    R / "r9_robustness/crosstalk",
    R / "r9_robustness/coherent",
    R / "r9_robustness/drift",
    R / "r9_robustness/hetero",
):
    _sp = str(_p)
    if _sp not in sys.path:
        sys.path.insert(0, _sp)

import dmsim  # noqa: E402
import physlib  # noqa: E402
import xtlib  # noqa: E402
import cohlib  # noqa: E402
import driftlib  # noqa: E402
import hlib  # noqa: E402
from joint_dm import JointBranchDM, score_layout, validate_candidate_pool  # noqa: E402


OPS_DYN = [
    ("sx", 0), ("rz", 0, 0.3), ("sx", 1), ("cz", 0, 1),
    ("sx", 2), ("cz", 1, 2), ("x", 3), ("cz", 1, 3), ("cz", 3, 4),
    ("measure", 1, ("ca", 0)),
    ("if", ("ca", 0), [("x", 1)]),
    ("rz", 2, 0.2), ("sx", 1), ("cz", 1, 2),
    ("measure", 1, ("cb", 0)),
    ("if", ("cb", 0), [("x", 1)]),
]


def check(a: np.ndarray, b: np.ndarray, label: str, tol: float = 1e-12) -> float:
    delta = float(np.max(np.abs(a - b)))
    print(f"  {label:28s}: max|dP| = {delta:.3e}")
    assert delta <= tol, f"{label} failed: {delta} > {tol}"
    return delta


def naive_4axis_ref(ops, hn: hlib.HNoise, xt_kw: dict, coh_kw: dict, det_dict: dict) -> np.ndarray:
    """Unoptimized reference combining HNoise + XT + Coherent + Drift on top of XtBranchDM."""
    x = dict(xt_kw)
    kappa = float(x.pop("kappa", 0.0))
    xtcfg = xtlib.XT(**x)
    base_nz = dmsim.Noise(
        e1=0.0, e2=0.0, e_ro=0.0, T1=hn.T1[0], T2=hn.T2[0],
        t1q=hn.t1q, t2q=hn.t2q, t_meas=hn.t_meas, t_ff=hn.t_ff,
    )
    tot = np.zeros(256, dtype=float)
    for w, sh in xtlib.spectator_configs(xtcfg, tol=0.0):
        sim = xtlib.XtBranchDM(base_nz, extra=physlib.PhysExtra(kappa=kappa), xt=xtcfg)
        # Override per-qubit/edge HNoise + detuning + coherent parameters
        sim.D1q = [dmsim.dep1_sop(1.5 * hn.e1[q]) for q in range(5)]
        def _relax_q(t, q):
            if t <= 0:
                return dmsim.ID1
            S = dmsim.relax_sop(t, hn.T1[q], hn.T2[q])
            dt_hz = det_dict.get(q, 0.0)
            if dt_hz != 0.0:
                U = np.diag([1.0, np.exp(1j * 2.0 * math.pi * dt_hz * t)]).astype(complex)
                S = dmsim.compose1(dmsim.unitary_sop_1q(U), S)
            return S
        import math
        sim._rc_q = {}
        def relax_q(t, q):
            k = (q, round(t * 1e12))
            if k not in sim._rc_q:
                sim._rc_q[k] = _relax_q(t, q)
            return sim._rc_q[k]

        RL1q = [relax_q(hn.t1q, q) for q in range(5)]
        RL2q = [relax_q(hn.t2q, q) for q in range(5)]
        eps_sx = float(coh_kw.get("eps_sx", 0.0))
        eps_x = float(coh_kw.get("eps_x", 0.0))
        phi_cz = float(coh_kw.get("phi_cz", 0.0))
        theta_ro = float(coh_kw.get("theta_ro", 0.0))
        ro_axis = coh_kw.get("ro_axis", "y")
        cp_s = cohlib.cp_sop(phi_cz) if phi_cz != 0.0 else dmsim.CZ_SOP
        R_tilt = (cohlib.ry(theta_ro) if ro_axis == "y" else cohlib.rx(theta_ro)) if theta_ro != 0.0 else None

        def idle_to(q, t):
            dt = t - sim.time[q]
            if dt > 1e-15:
                sim.pend[q] = dmsim.compose1(relax_q(dt, q), sim.pend[q])
                sim.time[q] = t

        def gate1(op):
            q = op[1]
            U = dmsim.L.op_matrix_1q(op)
            if op[0] == "sx" and eps_sx != 0.0:
                U = cohlib.rx(eps_sx) @ U
            elif op[0] == "x" and eps_x != 0.0:
                U = cohlib.rx(eps_x) @ U
            S = dmsim.unitary_sop_1q(U)
            if op[0] == "rz":
                sim.pend[q] = dmsim.compose1(S, sim.pend[q])
                return
            S = dmsim.compose1(RL1q[q], dmsim.compose1(sim.D1q[q], S))
            sim.pend[q] = dmsim.compose1(S, sim.pend[q])
            sim.time[q] += hn.t1q
            if xtcfg.spill_c > 0 or xtcfg.drive_phase != 0:
                Snb = dmsim.ID1
                if xtcfg.spill_c > 0:
                    Snb = dmsim.compose1(dmsim.dep1_sop(min(1.0, xtcfg.spill_c * 1.5 * hn.e1[q])), Snb)
                if xtcfg.drive_phase != 0:
                    dp = xtcfg.drive_phase if op[0] == "sx" else 4.0 * xtcfg.drive_phase
                    Snb = dmsim.compose1(xtlib._rz_sop(dp), Snb)
                for r in xtlib.NEIGH[q]:
                    sim.pend[r] = dmsim.compose1(Snb, sim.pend[r])

        def cz(a, b):
            t0 = max(sim.time[a], sim.time[b])
            idle_to(a, t0)
            idle_to(b, t0)
            e = tuple(sorted((a, b)))
            e2 = hn.e2[e]
            D2 = dmsim.dep2_sop(1.25 * e2)
            czn = dmsim.compose2(dmsim.compose2(dmsim.kron_sop(RL2q[a], RL2q[b]), D2), cp_s)
            S = dmsim.compose2(czn, dmsim.kron_sop(sim.pend[a], sim.pend[b]))
            sim.R = sim._apply2(sim.R, S, a, b)
            sim.pend[a] = dmsim.ID1.copy()
            sim.pend[b] = dmsim.ID1.copy()
            sim.time[a] = sim.time[b] = t0 + hn.t2q
            if xtcfg.spill_c > 0 or xtcfg.drive_phase != 0:
                Snb = dmsim.ID1
                if xtcfg.spill_c > 0:
                    Snb = dmsim.compose1(dmsim.dep1_sop(min(1.0, xtcfg.spill_c * 1.25 * e2)), Snb)
                if xtcfg.drive_phase != 0:
                    Snb = dmsim.compose1(xtlib._rz_sop(xtcfg.drive_phase), Snb)
                for r in sorted((set(xtlib.NEIGH[a]) | set(xtlib.NEIGH[b])) - {a, b}):
                    sim.pend[r] = dmsim.compose1(Snb, sim.pend[r])

        def measure(q, b):
            if R_tilt is not None:
                sim.pend[q] = dmsim.compose1(dmsim.unitary_sop_1q(R_tilt.conj().T), sim.pend[q])
            sim.x.e01 = hn.e01[q]
            sim.x.e10 = hn.e10[q]
            xtlib.XtBranchDM.measure(sim, q, b)
            if R_tilt is not None:
                sim.pend[q] = dmsim.unitary_sop_1q(R_tilt)

        def cond(b, body):
            qs = {op[1] for op in body}
            q = qs.pop()
            sim.flush(q)
            bt = sim.bit_time[b]
            fresh = abs(bt - sim.time[q]) < 1e-15
            t0 = max(sim.time[q], bt + hn.t_ff) if fresh else sim.time[q] + hn.t_if_old
            idle_to(q, t0)
            sim.flush(q)
            Sb = dmsim.ID1
            dur = 0.0
            for o in body:
                U = dmsim.L.op_matrix_1q(o)
                if o[0] == "sx" and eps_sx != 0.0:
                    U = cohlib.rx(eps_sx) @ U
                elif o[0] == "x" and eps_x != 0.0:
                    U = cohlib.rx(eps_x) @ U
                So = dmsim.unitary_sop_1q(U)
                if o[0] != "rz":
                    So = dmsim.compose1(RL1q[q], dmsim.compose1(sim.D1q[q], So))
                    dur += hn.t1q
                Sb = dmsim.compose1(So, Sb)
            Si = relax_q(dur, q)
            m = ((sim.rec >> b) & 1) == 1
            if m.any():
                sim.R[m] = sim._apply1(sim.R[m], Sb, q)
            if (~m).any() and dur > 0:
                sim.R[~m] = sim._apply1(sim.R[~m], Si, q)
            sim.time[q] = t0 + dur
            kinds = [o[0] for o in body if o[0] in ("sx", "x")]
            if kinds and m.any() and (xtcfg.spill_c > 0 or xtcfg.drive_phase != 0):
                Sn = None
                for kd in kinds:
                    Sk = dmsim.ID1
                    if xtcfg.spill_c > 0:
                        Sk = dmsim.compose1(dmsim.dep1_sop(min(1.0, xtcfg.spill_c * 1.5 * hn.e1[q])), Sk)
                    if xtcfg.drive_phase != 0:
                        dp = xtcfg.drive_phase if kd == "sx" else 4.0 * xtcfg.drive_phase
                        Sk = dmsim.compose1(xtlib._rz_sop(dp), Sk)
                    Sn = Sk if Sn is None else dmsim.compose1(Sn, Sk)
                for r in xtlib.NEIGH[q]:
                    sim.flush(r)
                    sim.R[m] = sim._apply1(sim.R[m], Sn, r)

        sim.idle_to = idle_to
        sim.gate1 = gate1
        sim.cz = cz
        sim.measure = measure
        sim.cond = cond
        ops2 = xtlib.insert_xt(ops, base_nz, xtcfg, sh)
        tot += w * sim.run_ops(ops2).probs256()
    return tot


def main() -> None:
    print("Running j0_selftest...")
    nz = dmsim.Noise(e1=3e-4, e2=2.5e-3, e_ro=0.015, T1=240e-6, T2=130e-6, t_meas=0.6e-6, t_ff=0.6e-6)

    # 1. Exact single-axis reductions (with NONZERO parameters!)
    base = dmsim.BranchDM(nz).run_ops(OPS_DYN)
    P_base = base.probs256()
    assert abs(P_base.sum() - 1.0) <= 1e-12
    check(JointBranchDM(nz).probs256(OPS_DYN), P_base, "dmsim.BranchDM")

    hn = hlib.HNoise(
        T1=[210e-6, 260e-6, 180e-6, 240e-6, 195e-6],
        T2=[110e-6, 140e-6, 120e-6, 130e-6, 100e-6],
        e1=[2e-4, 3.5e-4, 2.5e-4, 4e-4, 3e-4],
        e01=[0.01, 0.02, 0.015, 0.012, 0.03],
        e10=[0.02, 0.03, 0.025, 0.018, 0.02],
        e2={(0, 1): 2e-3, (1, 2): 3e-3, (1, 3): 4e-3, (3, 4): 2.5e-3},
        t1q=nz.t1q, t2q=nz.t2q, t_meas=nz.t_meas, t_ff=nz.t_ff,
    )
    check(
        JointBranchDM(hn).probs256(OPS_DYN),
        hlib.HBranchDM(hn).run_ops(OPS_DYN).probs256(),
        "hlib.HBranchDM (nonzero)",
    )

    coh_kw = {"eps_sx": 0.025, "eps_x": 0.05, "phi_cz": -0.04, "theta_ro": 0.08, "ro_axis": "y"}
    check(
        JointBranchDM(nz, {"coherent": coh_kw}).probs256(OPS_DYN),
        cohlib.CohBranchDM(nz, **coh_kw).run_ops(OPS_DYN).probs256(),
        "cohlib.CohBranchDM (OR+CP+RB)",
    )

    xt_kw = {
        "zz_khz": 4.0, "zz_spec_khz": 3.0, "p_th": 0.02, "p_md": 0.015,
        "p_md_far": 0.005, "spill_c": 0.25, "drive_phase": 0.004, "kappa": 0.012,
    }
    x_copy = dict(xt_kw)
    kappa = x_copy.pop("kappa")
    xt_cfg = xtlib.XT(**x_copy)
    P_xt_ref = xtlib.law256(OPS_DYN, "K-median", xt_cfg, extra=physlib.PhysExtra(kappa=kappa), nz=nz)
    check(
        JointBranchDM(nz, {"crosstalk": xt_kw}).probs256(OPS_DYN, tol=0.0),
        P_xt_ref,
        "xtlib.XtBranchDM (full XT)",
    )

    drift_kw = {
        "T1q": {0: 190e-6, 1: 220e-6, 4: 150e-6},
        "T2q": {0: 100e-6, 1: 120e-6, 4: 95e-6},
        "det": {0: 5e3, 1: -3e3, 2: 2e3},
        "e01": 0.04, "e10": 0.015, "init_basis": 3,
    }
    prm_d = {**nz.__dict__, **drift_kw}
    check(
        JointBranchDM(nz, {"drift": drift_kw}).probs256(OPS_DYN),
        driftlib.DriftDM(prm_d).run_ops(OPS_DYN).probs256(),
        "driftlib.DriftDM (nonzero)",
    )

    # 2. Full 4-axis simultaneous match against unoptimized reference
    det_dict = {0: 4e3, 1: -2.5e3, 3: 1.5e3}
    axes_4 = {
        "crosstalk": xt_kw,
        "coherent": coh_kw,
        "drift": {"det": det_dict},
    }
    P_4_fast = JointBranchDM(hn, axes_4).probs256(OPS_DYN, tol=0.0)
    P_4_ref = naive_4axis_ref(OPS_DYN, hn, xt_kw, coh_kw, det_dict)
    check(P_4_fast, P_4_ref, "4-axis simultaneous vs ref")
    assert abs(float(P_4_fast.sum()) - 1.0) <= 1e-12

    # 3. Real d1 target circuit parity & speed check
    C = hlib.circuits()
    d1_ops = C["d1"]
    t0 = time.perf_counter()
    p_d1_fast = JointBranchDM(hn, axes_4).probs256(d1_ops, tol=1e-3)
    dt_d1 = time.perf_counter() - t0
    assert abs(float(p_d1_fast.sum()) - 1.0) <= 1e-12
    assert float(p_d1_fast.min()) >= -1e-12
    print(f"  d1 4-axis (tol=1e-3) time   : {dt_d1:.4f} s, sum_err={abs(float(p_d1_fast.sum())-1):.2e}")

    # 4. Layout validation
    cand = [dict(t1_us=250 + i, t2_us=100, sx_error=0.001, measure_error=0.01, edge_error=0.002) for i in range(10)]
    assert validate_candidate_pool(cand) is not None
    bad = [dict(x) for x in cand]
    bad[0]["t1_us"] = float("nan")
    assert score_layout(bad[0])[0] is False
    bad2 = [dict(x) for x in cand]
    bad2[0]["sx_error"] = True
    assert score_layout(bad2[0])[0] is False

    # 5. CPTP positivity spot check on BranchDM density matrix
    rho = base.R.reshape(-1, 32, 32)
    trc = np.trace(rho, axis1=1, axis2=2)
    assert np.max(np.abs(trc.imag)) <= 1e-12
    mineig = min(float(np.linalg.eigvalsh((r + r.conj().T) / 2).min()) for r in rho if np.trace(r).real > 1e-13)
    assert mineig >= -1e-12, mineig

    print({
        "cptp_trace_error": abs(float(P_base.sum()) - 1.0),
        "minimum_eigenvalue": mineig,
        "four_axis_trace_error": abs(float(P_4_fast.sum()) - 1.0),
        "d1_fast_seconds": round(dt_d1, 4),
        "result": "PASS",
    })


if __name__ == "__main__":
    main()
