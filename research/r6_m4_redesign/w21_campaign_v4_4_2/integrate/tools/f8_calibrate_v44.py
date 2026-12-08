"""p1_f8_calibrate.py -- Exact-law calibration & power analysis for Campaign v4.3 P1 probe rule F8 (Decision H-D8 item 1).

Simulation only (no IBM calls, no credentials, no sealed maps, no git).

Statistics (exact integer error counts combined across PRB_PAT [512 shots, pattern 10000111] and
PRB_PATC [1024 shots, pattern 01111000], read from the 8-bit record ca[0..3], cb[0..3]):
  first_1   (den   512) : PRB_PAT cycle 0 errors (prepared |1>; direct e10, zero carry-over)
  first_0   (den  1024) : PRB_PATC cycle 0 errors (prepared |0>; direct e01, zero carry-over)
  pooled_0  (den  5120) : cycles 1..7 prepared-|0> errors summed over PRB_PAT (4 cyc) + PRB_PATC (3 cyc)
                          (identical to sum of analyst.cal_check pooled_cycles_1_7.prepared_0.errors)
  pooled_1  (den  5632) : cycles 1..7 prepared-|1> errors summed over PRB_PAT (3 cyc) + PRB_PATC (4 cyc)
                          (identical to sum of analyst.cal_check pooled_cycles_1_7.prepared_1.errors)
  fresh_0   (den  5120) : cycles 1..7 prepared-|0> carry-stripped errors (err_i = 1 and err_{i-1} = 0)
  fresh_1   (den  5632) : cycles 1..7 prepared-|1> carry-stripped errors (err_i = 1 and err_{i-1} = 0)

Exact count distributions: convolution powers (conv_power) of exact per-shot pmfs from the exact
branch density-matrix law (cross-checked against h3h5lib.Sim, laws_own.npz, and producer dmsim.BranchDM).

Calibration (union-bound alpha_total = 0.01, alpha_each = 0.01 / 6):
  DO_NOT_START              : componentwise max over the 7 in-region SPEC settings + floored sim_region
                              box corners (e_ro=0.05, T1=176.6 us, T2=90.6 us, e1=3.75e-4; nominal & slow).
  CHOOSE_ANOTHER_PLACEMENT  : componentwise max over the 6 control-filter SPEC settings + floored
                              control-filter corners (e_ro=0.03, T1=176.6 us, T2=90.6 us, e1=3.75e-4; nominal & slow).

Output: fix_probe/out/p1_f8_calibration.json
Run:
  PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
    <repo>/.venv/bin/python -I -B integrate/tools/f8_calibrate_v44.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX_DIR = os.path.join(R6_ROOT, "w15_campaign_v4_3", "fix_probe")  # READ-ONLY inputs (vendored laws, QASM, base registration)
R6 = R6_ROOT
sys.path.insert(0, os.path.join(FIX_DIR, "sim", "vendor_h3h5"))
import h3h5lib as L  # noqa: E402

BASE_REG = os.path.join(FIX_DIR, "base", "campaign_v4_2.json")
PROBE_DIR = os.path.join(FIX_DIR, "base", "chain", "guide", "probe_circuits")
LAWS_NPZ = os.path.join(FIX_DIR, "sim", "vendor_h3h5", "laws", "laws_own.npz")

PATS = {"PRB_PAT": "10000111", "PRB_PATC": "01111000"}
NSHOT = {"PRB_PAT": 1024, "PRB_PATC": 1024}   # v4.4: ONE shot count per job (qiskit-ibm-runtime >= 0.52)
F8_KEYS = ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")
F8_DENS = {"first_1": 1024, "first_0": 1024, "pooled_0": 7168, "pooled_1": 7168, "fresh_0": 7168, "fresh_1": 7168}
ALPHA_DNS = 0.01
ALPHA_ADV = 0.01
T1_FLOOR_US = 176.6  # floor(265 / 1.5 * 10) / 10 = 176.6 < 176.6666...
T2_FLOOR_US = 90.6   # floor(136 / 1.5 * 10) / 10 = 90.6  < 90.6666...


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def conv_power(pmf, n):
    """Exact pmf of the sum of n i.i.d. non-negative integer random variables (repeated squaring)."""
    out = np.array([1.0], dtype=float)
    base = np.asarray(pmf, dtype=float)
    while n:
        if n & 1:
            out = np.convolve(out, base)
            out = np.clip(out, 0.0, None)
            out /= out.sum()
        n >>= 1
        if n:
            base = np.convolve(base, base)
            base = np.clip(base, 0.0, None)
            base /= base.sum()
    return out


def h_pmf(law, vals):
    pmf = np.zeros(int(vals.max()) + 1, dtype=float)
    np.add.at(pmf, vals, law)
    pmf = np.clip(pmf, 0.0, None)
    pmf /= pmf.sum()
    return pmf


def quantile_count(pmf, alpha):
    """Smallest integer k with P(S > k) <= alpha (exact tail summation from the top for numerical accuracy)."""
    rev_tail = np.cumsum(pmf[::-1])[::-1]  # rev_tail[i] = P(S >= i)
    # P(S > k) = rev_tail[k + 1] for k + 1 < len(pmf), else 0
    tails = np.empty(len(pmf), dtype=float)
    tails[:-1] = rev_tail[1:]
    tails[-1] = 0.0
    idx = np.where(tails <= alpha)[0]
    return int(idx[0]) if len(idx) else len(pmf) - 1


def tail_prob(pmf, k):
    if k + 1 >= len(pmf):
        return 0.0
    return float(pmf[k + 1:].sum())


def build_cell_vectors():
    bits = L._CELLBITS  # (256, 8), bit i = cycle i
    out = {}
    for cid, pat_s in PATS.items():
        pat = np.array([int(c) for c in pat_s], dtype=int)
        err = (bits ^ pat[None, :]).astype(int)
        c0 = [i for i in range(1, 8) if pat[i] == 0]
        c1 = [i for i in range(1, 8) if pat[i] == 1]
        fresh = err.copy()
        fresh[:, 1:] = err[:, 1:] * (1 - err[:, :-1])
        out[cid] = dict(
            first=err[:, 0],
            p0=err[:, c0].sum(1),
            p1=err[:, c1].sum(1),
            fresh0=fresh[:, c0].sum(1),
            fresh1=fresh[:, c1].sum(1),
        )
    return out


def exact_law_1q(ops, s, e01=None, e10=None, e01_mcm=None, e10_mcm=None, p_reset_fail=0.0, p_init=0.0, q0=0.0, q1=0.0):
    """Exact 1-qubit (2x2) branch density-matrix simulator for single-qubit probe circuits.

    Matches 5-qubit h3h5lib.Sim and producer dmsim.BranchDM to < 1e-15 on nominal SPEC parameters,
    and extends to asymmetric readout (e01, e10), separate MCM readout (cycles 1..7), conditional-X
    reset failure (p_reset_fail), initial-state error (p_init), and post-measurement non-QND flips (q0, q1).
    """
    e01_0 = s["e_ro"] if e01 is None else e01
    e10_0 = s["e_ro"] if e10 is None else e10
    e01_m = e01_0 if e01_mcm is None else e01_mcm
    e10_m = e10_0 if e10_mcm is None else e10_mcm
    rho = np.zeros((1, 2, 2), dtype=complex)
    rho[0, 0, 0] = 1.0 - p_init
    rho[0, 1, 1] = p_init
    rec = np.zeros(1, dtype=np.int64)
    t = 0.0
    bit_t = {}
    lam1 = 2.0 * s["e1"]
    X = np.array([[0, 1], [1, 0]], dtype=complex)
    SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])

    def relax(R, dt):
        if dt <= 0:
            return R
        g = 1.0 - math.exp(-dt / s["T1"])
        coh = math.exp(-dt / s["T2"])
        out = R.copy()
        out[:, 0, 0] = R[:, 0, 0] + g * R[:, 1, 1]
        out[:, 1, 1] = (1.0 - g) * R[:, 1, 1]
        out[:, 0, 1] = coh * R[:, 0, 1]
        out[:, 1, 0] = coh * R[:, 1, 0]
        return out

    def dep1(R):
        if lam1 == 0:
            return R
        tr = R[:, 0, 0] + R[:, 1, 1]
        I2 = np.zeros_like(R)
        I2[:, 0, 0] = 0.5 * tr
        I2[:, 1, 1] = 0.5 * tr
        return (1.0 - lam1) * R + lam1 * I2

    def gate1(R, op):
        if op[0] == "rz":
            ph = np.exp(-0.5j * op[2] * np.array([1.0, -1.0]))
            return R * (ph[:, None] * ph.conj()[None, :])[None], 0.0
        U = X if op[0] == "x" else SX
        return relax(dep1(U @ R @ U.conj().T), s["t1q"]), s["t1q"]

    def nonqnd(R):
        if q0 == 0.0 and q1 == 0.0:
            return R
        out = np.zeros_like(R)
        out[:, 0, 0] = (1.0 - q0) * R[:, 0, 0] + q1 * R[:, 1, 1]
        out[:, 1, 1] = q0 * R[:, 0, 0] + (1.0 - q1) * R[:, 1, 1]
        return out

    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x"):
            rho, d = gate1(rho, op)
            t += d
        elif k == "m":
            bit = op[2]
            e01_c = e01_0 if bit == 0 else e01_m
            e10_c = e10_0 if bit == 0 else e10_m
            R0 = np.zeros_like(rho)
            R0[:, 0, 0] = rho[:, 0, 0]
            R1 = np.zeros_like(rho)
            R1[:, 1, 1] = rho[:, 1, 1]
            R0p = nonqnd(R0)
            R1p = nonqnd(R1)
            rho = np.concatenate([(1.0 - e01_c) * R0p + e10_c * R1p, e01_c * R0p + (1.0 - e10_c) * R1p], axis=0)
            rec = np.concatenate([rec, rec | (1 << bit)])
            t += s["t_meas"]
            bit_t[bit] = t
        elif k == "if":
            bit, body = op[1], op[2]
            bt = bit_t[bit]
            t0 = max(t, bt + s["t_ff"]) if abs(bt - t) < 1e-15 else t
            rho = relax(rho, t0 - t)
            sel1 = ((rec >> bit) & 1) == 1
            dur = sum(s["t1q"] for o in body if o[0] != "rz")
            if sel1.any():
                R_act = rho[sel1].copy()
                for o in body:
                    R_act, _ = gate1(R_act, o)
                if p_reset_fail > 0.0:
                    rho[sel1] = (1.0 - p_reset_fail) * R_act + p_reset_fail * relax(rho[sel1], dur)
                else:
                    rho[sel1] = R_act
            if (~sel1).any() and dur > 0:
                rho[~sel1] = relax(rho[~sel1], dur)
            t = t0 + dur
        else:
            raise ValueError(f"unexpected op {op}")
    tr = np.real(rho[:, 0, 0] + rho[:, 1, 1])
    P = np.zeros(256, dtype=float)
    np.add.at(P, 16 * (rec & 15) + (rec >> 4), tr)
    P = np.clip(P, 0.0, None)
    P /= P.sum()
    return P


def to_r1(ops):
    out = []
    for o in ops:
        if o[0] == "m":
            out.append(("measure", o[1], ("ca" if o[2] < 4 else "cb", o[2] % 4)))
        elif o[0] == "if":
            out.append(("if", ("ca" if o[1] < 4 else "cb", o[1] % 4), [tuple(x) for x in o[2]]))
        else:
            out.append(tuple(o))
    return out


def exact_dists(laws, V):
    p_f1 = conv_power(h_pmf(laws["PRB_PAT"], V["PRB_PAT"]["first"]), NSHOT["PRB_PAT"])
    p_f0 = conv_power(h_pmf(laws["PRB_PATC"], V["PRB_PATC"]["first"]), NSHOT["PRB_PATC"])
    p_p0 = np.convolve(
        conv_power(h_pmf(laws["PRB_PAT"], V["PRB_PAT"]["p0"]), NSHOT["PRB_PAT"]),
        conv_power(h_pmf(laws["PRB_PATC"], V["PRB_PATC"]["p0"]), NSHOT["PRB_PATC"]),
    )
    p_p0 = np.clip(p_p0, 0.0, None)
    p_p0 /= p_p0.sum()
    p_p1 = np.convolve(
        conv_power(h_pmf(laws["PRB_PAT"], V["PRB_PAT"]["p1"]), NSHOT["PRB_PAT"]),
        conv_power(h_pmf(laws["PRB_PATC"], V["PRB_PATC"]["p1"]), NSHOT["PRB_PATC"]),
    )
    p_p1 = np.clip(p_p1, 0.0, None)
    p_p1 /= p_p1.sum()
    p_fr0 = np.convolve(
        conv_power(h_pmf(laws["PRB_PAT"], V["PRB_PAT"]["fresh0"]), NSHOT["PRB_PAT"]),
        conv_power(h_pmf(laws["PRB_PATC"], V["PRB_PATC"]["fresh0"]), NSHOT["PRB_PATC"]),
    )
    p_fr0 = np.clip(p_fr0, 0.0, None)
    p_fr0 /= p_fr0.sum()
    p_fr1 = np.convolve(
        conv_power(h_pmf(laws["PRB_PAT"], V["PRB_PAT"]["fresh1"]), NSHOT["PRB_PAT"]),
        conv_power(h_pmf(laws["PRB_PATC"], V["PRB_PATC"]["fresh1"]), NSHOT["PRB_PATC"]),
    )
    p_fr1 = np.clip(p_fr1, 0.0, None)
    p_fr1 /= p_fr1.sum()
    return dict(first_1=p_f1, first_0=p_f0, pooled_0=p_p0, pooled_1=p_p1, fresh_0=p_fr0, fresh_1=p_fr1)


def joint_mc(laws, V, thr_dns, thr_adv, n_draws=100000, seed=20261208):
    rng = np.random.default_rng(seed)
    c_pat = rng.multinomial(NSHOT["PRB_PAT"], laws["PRB_PAT"], size=n_draws)
    c_patc = rng.multinomial(NSHOT["PRB_PATC"], laws["PRB_PATC"], size=n_draws)
    st = dict(
        first_1=c_pat @ V["PRB_PAT"]["first"],
        first_0=c_patc @ V["PRB_PATC"]["first"],
        pooled_0=c_pat @ V["PRB_PAT"]["p0"] + c_patc @ V["PRB_PATC"]["p0"],
        pooled_1=c_pat @ V["PRB_PAT"]["p1"] + c_patc @ V["PRB_PATC"]["p1"],
        fresh_0=c_pat @ V["PRB_PAT"]["fresh0"] + c_patc @ V["PRB_PATC"]["fresh0"],
        fresh_1=c_pat @ V["PRB_PAT"]["fresh1"] + c_patc @ V["PRB_PATC"]["fresh1"],
    )
    dns = np.zeros(n_draws, dtype=bool)
    adv = np.zeros(n_draws, dtype=bool)
    for k in F8_KEYS:
        dns |= st[k] > thr_dns[k]
        adv |= st[k] > thr_adv[k]
    # Also compute v4.2 old F8 (max of 6 per-circuit cal_check rates > 0.05 / 0.03)
    old_worst = np.maximum.reduce([
        (c_pat @ V["PRB_PAT"]["first"]) / 1024.0,
        (c_pat @ V["PRB_PAT"]["p0"]) / 4096.0,
        (c_pat @ V["PRB_PAT"]["p1"]) / 3072.0,
        (c_patc @ V["PRB_PATC"]["first"]) / 1024.0,
        (c_patc @ V["PRB_PATC"]["p0"]) / 3072.0,
        (c_patc @ V["PRB_PATC"]["p1"]) / 4096.0,
    ])
    old_dns = old_worst > 0.05
    old_adv = old_worst > 0.03
    k_dns, k_adv = int(dns.sum()), int(adv.sum())
    return dict(
        n_draws=n_draws,
        p_dns_mc=k_dns / n_draws,
        p_dns_wilson95=wilson(k_dns, n_draws),
        p_adv_mc=k_adv / n_draws,
        p_adv_wilson95=wilson(k_adv, n_draws),
        v42_old_p_dns_mc=float(old_dns.mean()),
        v42_old_p_adv_mc=float(old_adv.mean()),
    )


def main():
    t0 = time.time()
    reg = json.load(open(BASE_REG))
    reg_sha = sha256_file(BASE_REG)
    ops = {c: L.parse_qasm(os.path.join(PROBE_DIR, f"{c}.qasm")) for c in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC")}
    V = build_cell_vectors()

    # 1. Verify probe QASM sha256 against probe_manifest.json and registration pins
    pm = json.load(open(os.path.join(PROBE_DIR, "probe_manifest.json")))
    qasm_check = {}
    for ent in pm["circuits"]:
        cid = ent["id"]
        p = os.path.join(PROBE_DIR, ent["file"])
        h = sha256_file(p)
        pin_key = f"w14_campaign_v4_2/integrate/chain/guide/probe_circuits/{ent['file']}"
        qasm_check[cid] = dict(sha256=h, matches_manifest=(h == ent["sha256"]),
                               matches_pin=(h == reg["pins"].get(pin_key)))
    assert all(v["matches_manifest"] and v["matches_pin"] for v in qasm_check.values())

    # 2. Cross-check probe exact laws: h3h5lib.Sim vs laws_own.npz vs producer dmsim.BranchDM vs exact_law_1q
    z_npz = np.load(LAWS_NPZ)
    sys.path.insert(0, os.path.join(os.path.dirname(R6), "r1_qasm_audit"))
    import dmsim  # noqa: E402

    diff_npz = 0.0
    diff_dmsim = 0.0
    diff_1q = 0.0
    for s in L.SETTING_ORDER:
        S = L.SETTINGS[s]
        nz = dmsim.Noise(e1=S["e1"], e2=S["e2"], e_ro=S["e_ro"], T1=S["T1"], T2=S["T2"],
                         t1q=S["t1q"], t2q=S["t2q"], t_meas=S["t_meas"], t_ff=S["t_ff"])
        for cid in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC"):
            P_sim, _, _ = L.exact_law(ops[cid], s)
            P_npz = z_npz[f"{cid}|{s}"]
            b = dmsim.BranchDM(nz).run_ops(to_r1(ops[cid]))
            P_dm = dmsim.record_to_uv(b.probs256()).ravel()
            diff_npz = max(diff_npz, float(np.abs(P_sim - P_npz).max()))
            diff_dmsim = max(diff_dmsim, float(np.abs(P_sim - P_dm).max()))
            if cid in ("PRB_PAT", "PRB_PATC"):
                P_1q = exact_law_1q(ops[cid], S)
                diff_1q = max(diff_1q, float(np.abs(P_sim - P_1q).max()))
    assert diff_npz < 1e-14 and diff_dmsim < 1e-14 and diff_1q < 1e-14, (diff_npz, diff_dmsim, diff_1q)

    # 3. Cross-check count vectors against pinned analyst.cal_check on 300 random draws
    an_path = os.path.join(R6, "w10_tools", "analyst", "analyst.py")
    raw_an = open(an_path, "rb").read()
    assert hashlib.sha256(raw_an).hexdigest() == reg["pins"]["w10_tools/analyst/analyst.py"]
    spec = importlib.util.spec_from_file_location("pinned_analyst_cal", an_path)
    AN = importlib.util.module_from_spec(spec)
    exec(compile(raw_an, an_path, "exec"), AN.__dict__)
    rng_chk = np.random.default_rng(777)
    cal_mismatches = 0
    for k in range(300):
        s = L.SETTING_ORDER[k % len(L.SETTING_ORDER)]
        P_pat = z_npz[f"PRB_PAT|{s}"]
        P_patc = z_npz[f"PRB_PATC|{s}"]
        x_pat = rng_chk.choice(256, size=NSHOT["PRB_PAT"], p=P_pat / P_pat.sum())
        x_patc = rng_chk.choice(256, size=NSHOT["PRB_PATC"], p=P_patc / P_patc.sum())
        c_pat = np.bincount(x_pat, minlength=256)
        c_patc = np.bincount(x_patc, minlength=256)
        cc_pat = AN.cal_check(x_pat, [int(b) for b in PATS["PRB_PAT"]])
        cc_patc = AN.cal_check(x_patc, [int(b) for b in PATS["PRB_PATC"]])
        if int(c_pat @ V["PRB_PAT"]["first"]) != cc_pat["first_cycle"]["errors"]:
            cal_mismatches += 1
        if int(c_patc @ V["PRB_PATC"]["first"]) != cc_patc["first_cycle"]["errors"]:
            cal_mismatches += 1
        if int(c_pat @ V["PRB_PAT"]["p0"] + c_patc @ V["PRB_PATC"]["p0"]) != (
            cc_pat["pooled_cycles_1_7"]["prepared_0"]["errors"] + cc_patc["pooled_cycles_1_7"]["prepared_0"]["errors"]
        ):
            cal_mismatches += 1
        if int(c_pat @ V["PRB_PAT"]["p1"] + c_patc @ V["PRB_PATC"]["p1"]) != (
            cc_pat["pooled_cycles_1_7"]["prepared_1"]["errors"] + cc_patc["pooled_cycles_1_7"]["prepared_1"]["errors"]
        ):
            cal_mismatches += 1
    assert cal_mismatches == 0

    # 4. Define calibration corners
    sim_corner = dict(L.SETTINGS["K-median-x1.5"], T1=T1_FLOOR_US * 1e-6, T2=T2_FLOOR_US * 1e-6, e_ro=0.05)
    sim_corner_slow = dict(sim_corner, t_meas=1.6e-6, t_ff=2.0e-6)
    ctrl_corner = dict(L.SETTINGS["K-median-x1.5"], T1=T1_FLOOR_US * 1e-6, T2=T2_FLOOR_US * 1e-6, e_ro=0.03)
    ctrl_corner_slow = dict(ctrl_corner, t_meas=1.6e-6, t_ff=2.0e-6)

    dns_cal_points = [(s, L.SETTINGS[s]) for s in ("K-good", "K-median", "K-layered", "K-slow",
                                                    "K-median-x1.5", "K-mcm3", "K-mcm5")] + [
        ("sim_corner", sim_corner),
        ("sim_corner_slow", sim_corner_slow),
    ]
    adv_cal_points = [(s, L.SETTINGS[s]) for s in ("K-good", "K-median", "K-layered", "K-slow",
                                                    "K-median-x1.5", "K-mcm3")] + [
        ("ctrl_corner", ctrl_corner),
        ("ctrl_corner_slow", ctrl_corner_slow),
    ]

    alpha_dns_each = ALPHA_DNS / len(F8_KEYS)
    alpha_adv_each = ALPHA_ADV / len(F8_KEYS)

    dns_per_point = {}
    thr_dns = {k: 0 for k in F8_KEYS}
    for name, sd in dns_cal_points:
        Lw = {cid: exact_law_1q(ops[cid], sd) for cid in ("PRB_PAT", "PRB_PATC")}
        dd = exact_dists(Lw, V)
        qs = {k: quantile_count(dd[k], alpha_dns_each) for k in F8_KEYS}
        dns_per_point[name] = qs
        for k in F8_KEYS:
            thr_dns[k] = max(thr_dns[k], qs[k])

    adv_per_point = {}
    thr_adv = {k: 0 for k in F8_KEYS}
    for name, sd in adv_cal_points:
        Lw = {cid: exact_law_1q(ops[cid], sd) for cid in ("PRB_PAT", "PRB_PATC")}
        dd = exact_dists(Lw, V)
        qs = {k: quantile_count(dd[k], alpha_adv_each) for k in F8_KEYS}
        adv_per_point[name] = qs
        for k in F8_KEYS:
            thr_adv[k] = max(thr_adv[k], qs[k])

    # Check F5 and F7 at sim_corner_slow
    P_al_corner, _, _ = L.exact_law(ops["PRB_ALIGN"], sim_corner_slow)
    p_eq_corner = float(np.trace(P_al_corner.reshape(16, 16)))
    p_f5_fail_corner = float(conv_power(np.array([1.0 - p_eq_corner, p_eq_corner]), 1024)[:512].sum())
    f7_corner = {}
    for cid, pat_s in PATS.items():
        P_c = exact_law_1q(ops[cid], sim_corner_slow)
        ec = L.pattern_cell(pat_s)
        srt = np.sort(P_c)
        f7_corner[cid] = dict(expected_cell=ec, p_expected=float(P_c[ec]), p_runner_up=float(srt[-2]))

    # 5. Comprehensive power table (exact per-stat tails + exact union bound + 100k joint MC)
    scenarios = [
        # (name, group, setting_dict, kwargs, in_sim_region, in_ctrl_filter)
        ("K-good", "spec_9", L.SETTINGS["K-good"], {}, True, True),
        ("K-median", "spec_9", L.SETTINGS["K-median"], {}, True, True),
        ("K-layered", "spec_9", L.SETTINGS["K-layered"], {}, True, True),
        ("K-slow", "spec_9", L.SETTINGS["K-slow"], {}, True, True),
        ("K-median-x1.5", "spec_9", L.SETTINGS["K-median-x1.5"], {}, True, True),
        ("K-mcm3", "spec_9", L.SETTINGS["K-mcm3"], {}, True, True),
        ("K-mcm5", "spec_9", L.SETTINGS["K-mcm5"], {}, True, False),
        ("K-median-x2", "spec_9", L.SETTINGS["K-median-x2"], {}, False, False),
        ("K-median-x2.5", "spec_9", L.SETTINGS["K-median-x2.5"], {}, False, False),
        # Boundary corners
        ("ctrl_corner(e_ro=0.03,x1.5)", "corner", ctrl_corner, {}, True, True),
        ("ctrl_corner_slow(e_ro=0.03,x1.5,slow)", "corner", ctrl_corner_slow, {}, True, True),
        ("sim_corner(e_ro=0.05,x1.5)", "corner", sim_corner, {}, True, False),
        ("sim_corner_slow(e_ro=0.05,x1.5,slow)", "corner", sim_corner_slow, {}, True, False),
    ]
    # Symmetric e_ro sweep on K-median
    for ero in (0.020, 0.025, 0.035, 0.040, 0.045, 0.055, 0.060, 0.065, 0.070, 0.080, 0.100, 0.150):
        scenarios.append((f"K-median e_ro={ero:.3f}", "sweep_ero_kmed",
                          dict(L.SETTINGS["K-median"], e_ro=ero), {}, ero <= 0.05, ero <= 0.03))
    # Symmetric e_ro sweep on K-median-x1.5
    for ero in (0.030, 0.040, 0.050, 0.060, 0.065, 0.070, 0.080, 0.100):
        scenarios.append((f"x1.5 e_ro={ero:.3f}", "sweep_ero_x15",
                          dict(L.SETTINGS["K-median-x1.5"], e_ro=ero), {}, ero <= 0.05, ero <= 0.03))
    # Asymmetric readout error (e01, e10)
    for e01, e10 in ((0.015, 0.065), (0.015, 0.070), (0.015, 0.080), (0.015, 0.100),
                     (0.065, 0.015), (0.070, 0.015), (0.080, 0.015), (0.100, 0.015)):
        scenarios.append((f"asym e01={e01:.3f},e10={e10:.3f}", "asymmetric_ro",
                          L.SETTINGS["K-median"], dict(e01=e01, e10=e10), False, False))
    # MCM-only degradation (cycle 0 = 0.015, cycles 1..7 = e_mcm)
    for em in (0.040, 0.050, 0.060, 0.065, 0.070, 0.080, 0.100):
        scenarios.append((f"mcm_only c0=0.015,m={em:.3f}", "mcm_only",
                          L.SETTINGS["K-median"], dict(e01=0.015, e10=0.015, e01_mcm=em, e10_mcm=em),
                          em <= 0.05, em <= 0.03))
    # Conditional-X reset failure (on K-median)
    for prf in (0.03, 0.05, 0.07, 0.08, 0.10, 0.15, 0.20):
        scenarios.append((f"reset_fail={prf:.2f}", "reset_fail",
                          L.SETTINGS["K-median"], dict(p_reset_fail=prf), False, False))
    # Bad cycle-0 initialization (on K-median)
    for pi in (0.05, 0.08, 0.10, 0.12, 0.15):
        scenarios.append((f"init_err={pi:.2f}", "init_err",
                          L.SETTINGS["K-median"], dict(p_init=pi), False, False))
    # Post-measurement non-QND flips (on K-median)
    for label, q0, q1 in (("nonQND 1%/2%", 0.01, 0.02), ("nonQND 2%/4%", 0.02, 0.04),
                          ("nonQND 3.3%/6.3% (Rudinger)", 0.033, 0.063),
                          ("nonQND 5%/10%", 0.05, 0.10), ("nonQND 10%/10%", 0.10, 0.10)):
        scenarios.append((label, "nonqnd", L.SETTINGS["K-median"], dict(q0=q0, q1=q1), False, False))

    power_rows = []
    for idx, (name, grp, sd, kw, in_sim, in_ctrl) in enumerate(scenarios):
        Lw = {cid: exact_law_1q(ops[cid], sd, **kw) for cid in ("PRB_PAT", "PRB_PATC")}
        dd = exact_dists(Lw, V)
        means = {k: float((np.arange(len(dd[k])) * dd[k]).sum() / F8_DENS[k]) for k in F8_KEYS}
        tails_dns = {k: tail_prob(dd[k], thr_dns[k]) for k in F8_KEYS}
        tails_adv = {k: tail_prob(dd[k], thr_adv[k]) for k in F8_KEYS}
        ub_dns = min(1.0, sum(tails_dns.values()))
        ub_adv = min(1.0, sum(tails_adv.values()))
        lb_dns = max(tails_dns.values())
        lb_adv = max(tails_adv.values())
        mc = joint_mc(Lw, V, thr_dns, thr_adv, n_draws=100000, seed=20261208 + idx)
        power_rows.append(dict(
            scenario=name, group=grp, in_sim_region=in_sim, in_ctrl_filter=in_ctrl,
            mean_rates={k: round(means[k], 5) for k in F8_KEYS},
            exact_dns_union_bound=ub_dns, exact_dns_max_single=lb_dns,
            exact_adv_union_bound=ub_adv, exact_adv_max_single=lb_adv,
            exact_dns_per_stat={k: tails_dns[k] for k in F8_KEYS},
            exact_adv_per_stat={k: tails_adv[k] for k in F8_KEYS},
            **mc,
        ))

    # Summary checks
    in_sim_rows = [r for r in power_rows if r["in_sim_region"]]
    in_ctrl_rows = [r for r in power_rows if r["in_ctrl_filter"]]
    worst_in_sim_ub = max(in_sim_rows, key=lambda r: r["exact_dns_union_bound"])
    worst_in_sim_mc = max(in_sim_rows, key=lambda r: r["p_dns_mc"])
    worst_in_ctrl_ub = max(in_ctrl_rows, key=lambda r: r["exact_adv_union_bound"])
    kmed_row = next(r for r in power_rows if r["scenario"] == "K-median")
    x15_row = next(r for r in power_rows if r["scenario"] == "K-median-x1.5")

    assert worst_in_sim_ub["exact_dns_union_bound"] <= ALPHA_DNS, worst_in_sim_ub
    assert worst_in_ctrl_ub["exact_adv_union_bound"] <= ALPHA_ADV, worst_in_ctrl_ub

    out = dict(
        script="calib/p1_f8_calibrate.py",
        seconds=round(time.time() - t0, 2),
        base_registration_sha256=reg_sha,
        qasm_verification=qasm_check,
        law_crosscheck=dict(
            max_abs_diff_vs_laws_own_npz=diff_npz,
            max_abs_diff_vs_producer_dmsim=diff_dmsim,
            max_abs_diff_vs_1q_simulator=diff_1q,
            cal_check_mismatches_300=cal_mismatches,
        ),
        sim_region_rounding_fix=dict(
            old_t1_min_us=176.7, new_t1_min_us=T1_FLOOR_US, exact_x15_t1_us=265.0 / 1.5,
            old_t2_min_us=90.7, new_t2_min_us=T2_FLOOR_US, exact_x15_t2_us=136.0 / 1.5,
            sq_error_max=3.75e-4, exact_x15_sq_error=2.5e-4 * 1.5,
        ),
        calibration_design=dict(
            expected_shots=NSHOT,
            expected_patterns=PATS,
            stat_keys=list(F8_KEYS),
            denominators=F8_DENS,
            alpha_dns_total=ALPHA_DNS,
            alpha_dns_per_stat=alpha_dns_each,
            alpha_adv_total=ALPHA_ADV,
            alpha_adv_per_stat=alpha_adv_each,
            dns_calibration_points=[n for n, _ in dns_cal_points],
            adv_calibration_points=[n for n, _ in adv_cal_points],
            dns_per_point_quantiles=dns_per_point,
            adv_per_point_quantiles=adv_per_point,
        ),
        thresholds=dict(
            F8_expected_shots=NSHOT,
            F8_do_not_start_counts=thr_dns,
            F8_do_not_start_rates={k: thr_dns[k] / F8_DENS[k] for k in F8_KEYS},
            F8_other_placement_counts=thr_adv,
            F8_other_placement_rates={k: thr_adv[k] / F8_DENS[k] for k in F8_KEYS},
        ),
        other_p1_checks_at_sim_corner_slow=dict(
            PRB_ALIGN_P_u_eq_v=p_eq_corner,
            PRB_ALIGN_exact_P_F5_fail=p_f5_fail_corner,
            F7_modal_probs=f7_corner,
        ),
        summary=dict(
            worst_in_sim_region_exact_ub=dict(scenario=worst_in_sim_ub["scenario"],
                                              p_dns_ub=worst_in_sim_ub["exact_dns_union_bound"],
                                              p_dns_mc=worst_in_sim_ub["p_dns_mc"]),
            worst_in_sim_region_mc=dict(scenario=worst_in_sim_mc["scenario"],
                                        p_dns_mc=worst_in_sim_mc["p_dns_mc"],
                                        p_dns_ub=worst_in_sim_mc["exact_dns_union_bound"]),
            worst_in_ctrl_filter_exact_ub=dict(scenario=worst_in_ctrl_ub["scenario"],
                                               p_adv_ub=worst_in_ctrl_ub["exact_adv_union_bound"],
                                               p_adv_mc=worst_in_ctrl_ub["p_adv_mc"]),
            K_median=dict(p_dns_mc=kmed_row["p_dns_mc"], p_adv_mc=kmed_row["p_adv_mc"],
                          old_p_dns_mc=kmed_row["v42_old_p_dns_mc"], old_p_adv_mc=kmed_row["v42_old_p_adv_mc"]),
            K_median_x15=dict(p_dns_mc=x15_row["p_dns_mc"], p_adv_mc=x15_row["p_adv_mc"],
                              old_p_dns_mc=x15_row["v42_old_p_dns_mc"], old_p_adv_mc=x15_row["v42_old_p_adv_mc"]),
        ),
        power_table=power_rows,
    )
    OUT_DIR = os.path.join(os.path.dirname(HERE), "out"); os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, "f8_calibration_v44.json")
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(dict(
        seconds=out["seconds"],
        law_crosscheck=out["law_crosscheck"],
        thresholds=out["thresholds"],
        summary=out["summary"],
        other_p1_checks_at_sim_corner_slow=out["other_p1_checks_at_sim_corner_slow"],
        n_power_rows=len(power_rows),
        out_path=out_path,
        out_sha256=sha256_file(out_path),
    ), indent=1))


if __name__ == "__main__":
    main()
