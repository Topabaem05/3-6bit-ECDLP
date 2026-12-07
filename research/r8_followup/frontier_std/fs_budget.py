"""fs_budget.py -- the r = 11 hardware-standard campaign (v4.1 PUB composition, v4.2 PRE-inside cap accounting)
generalised to prime r.  Arithmetic only (R5 billing model = ASSUMPTION, SPEC section 6).

PUB composition (campaign v4.1, `jobs` block), r-generalised:
  PRE (calibration pre-job, v4.1 block calibration_prejob): KF0, CALZ, CALT, CALZXT x 2,048 shots      (4 PUBs)
  A   (gate):    KAT k=2, KAT k=3, KF  x N;  CALA, CALB x 8,192 (MCM readout calibration);  CALC, CALD x 2,048 (7 PUBs)
  B   (targets): r-1 targets, replica KAT k=2, k=3, KF replica x N;  CALA..CALD canaries x 2,048     (r+6 PUBs)
  r = 11, N = 8,192 gives A 45,056 shots / 7 PUBs and B 114,688 / 17, exactly the registration.
R5 model (registration `budget.models`): base = 2 s overhead + shots x (250 us + duration); pessimistic = 5 s
overhead + shots x (500 us + pessimistic duration), overhead per job or per PUB.
Durations: target, KAT, KF = the design's circuit length (KF is timing-matched); pessimistic / base = 86.2 / 42.7
(registered r = 11 values); CAL base 10.0 us, pessimistic 29.2 us x (ma + mb) / 8 (8 -> 10 MCM cycles for (5,5)).
PRE: KF0 has the target length, CALZ/CALT/CALZXT the CAL length (as the v4.1 pre-job cost block).

Caps (H-D7 item 2, v4.2 PART caps variant P generalised): the pre-job is INSIDE the 480 s hard budget with cap 35 s;
the remainder is split between A and B with the same per-shot break-even c* under the pessimistic per-PUB overhead:
    c* = (480 - 10 - 35 - 5 (n_A + n_B)) / (S_A + S_B),   cap_j = floor(5 n_j + S_j c*)      (j = A, B)
so cap_PRE + cap_A + cap_B <= 470 s (10 s safety).  r = 11, N = 8,192 reproduces v4.2-P (c* 1.9719 ms, A 123, B 311).
Variant S (v4.2 selected; probes P1 21 + P1b 10 + P2 14 s reserved too) and the v4.1 accounting (PRE outside) are also
reported.  "Binding c*" = min over jobs of (cap_j - 5 n_j) / S_j after the floor (PRE: (35 - 20) / 8,192).
Hard-budget feasibility (criterion H4 as at r = 11): every job's pessimistic per-PUB R5 cost <= its cap and the
base / pessimistic expected costs of the full path <= 480 s.
"""
from __future__ import annotations

import math

LIMIT = 480.0
SAFETY = 10.0
PRE_CAP = 35.0
PROBE_RESERVE_S = 21.0 + 10.0 + 14.0
OVH = dict(base=2.0, pess=5.0)
REP = dict(base=250e-6, pess=500e-6)
PESS_RATIO = 86.2 / 42.7
CAL_US = dict(base=10.0, pess=29.2)
N_CAL_A = 8192
N_CANARY = 2048
N_PRE = 2048
R5_RECORD_MS = (1.03, 1.28)
V42_SELECT_MS = 1.5


def jobs(r, N, ma=4, mb=4):
    """list of (name, [(role, shots), ...])."""
    A = [("kat", N), ("kat", N), ("kf", N), ("cal", N_CAL_A), ("cal", N_CAL_A), ("cal", N_CANARY), ("cal", N_CANARY)]
    B = [("target", N)] * (r - 1) + [("kat", N), ("kat", N), ("kf", N)] + [("cal", N_CANARY)] * 4
    PRE = [("kf", N_PRE), ("cal", N_PRE), ("cal", N_PRE), ("cal", N_PRE)]
    return dict(PRE=PRE, A=A, B=B)


def durations(base_us, ma=4, mb=4):
    """role -> {base, pess} circuit length in seconds."""
    cal_f = (ma + mb) / 8.0
    d = {}
    for role in ("target", "kat", "kf"):
        d[role] = dict(base=base_us * 1e-6, pess=base_us * PESS_RATIO * 1e-6)
    d["cal"] = dict(base=CAL_US["base"] * cal_f * 1e-6, pess=CAL_US["pess"] * cal_f * 1e-6)
    return d


def job_cost(pubs, dur, var, mode):
    nsub = 1 if mode == "per_job" else len(pubs)
    return nsub * OVH[var] + sum(n * (REP[var] + dur[role][var]) for role, n in pubs)


def caps(r, N, base_us, ma=4, mb=4, variant="P"):
    J = jobs(r, N, ma, mb)
    dur = durations(base_us, ma, mb)
    nA, nB = len(J["A"]), len(J["B"])
    SA, SB = sum(n for _, n in J["A"]), sum(n for _, n in J["B"])
    if variant == "v4.1":
        reserve = 0.0
    elif variant == "P":
        reserve = PRE_CAP
    elif variant == "S":
        reserve = PRE_CAP + PROBE_RESERVE_S
    else:
        raise ValueError(variant)
    c_rule = (LIMIT - SAFETY - reserve - 5.0 * (nA + nB)) / (SA + SB)
    capA = math.floor(5 * nA + SA * c_rule) if c_rule > 0 else 0
    capB = math.floor(5 * nB + SB * c_rule) if c_rule > 0 else 0
    cost = {j: {f"{v}_{m}": job_cost(J[j], dur, v, m) for v in ("base", "pess") for m in ("per_job", "per_pub")}
            for j in J}
    cA = (capA - 5 * nA) / SA
    cB = (capB - 5 * nB) / SB
    binding = [cA, cB]
    if variant in ("P", "S"):
        binding.append((PRE_CAP - 5 * 4) / (4 * N_PRE))
    c_bind = min(binding)
    c_pess_shot = REP["pess"] + dur["target"]["pess"]          # per-shot pessimistic cost of the N-shot circuits
    pess_ok = (cost["A"]["pess_per_pub"] <= capA) and (cost["B"]["pess_per_pub"] <= capB) and \
              (cost["PRE"]["pess_per_pub"] <= PRE_CAP)
    path_base = sum(cost[j]["base_per_pub"] for j in ("PRE", "A", "B"))
    path_pess = sum(cost[j]["pess_per_pub"] for j in ("PRE", "A", "B"))
    cap_sum = capA + capB + (PRE_CAP if variant in ("P", "S") else 0.0)
    return dict(r=r, N=N, variant=variant, n_pubs=dict(PRE=4, A=nA, B=nB), shots=dict(PRE=4 * N_PRE, A=SA, B=SB),
                c_rule_ms=c_rule * 1e3, caps=dict(PRE=PRE_CAP if variant != "v4.1" else 30.0, A=capA, B=capB),
                cap_sum_incl_pre=cap_sum, cap_sum_ok=bool(cap_sum <= LIMIT - SAFETY + 1e-9 and c_rule > 0),
                c_binding_ms=c_bind * 1e3, c_pess_model_ms=c_pess_shot * 1e3, cost=cost,
                path_base_per_pub_s=path_base, path_pess_per_pub_s=path_pess,
                h4_ok=bool(c_rule > 0 and pess_ok and path_base <= LIMIT and path_pess <= LIMIT and cap_sum <= LIMIT),
                margin_vs_R5_record_upper=c_bind * 1e3 / R5_RECORD_MS[1],
                billing_ge_1p28=bool(c_bind * 1e3 >= R5_RECORD_MS[1]),
                billing_ge_1p5=bool(c_bind * 1e3 >= V42_SELECT_MS))


def n_max(r, base_us, ma=4, mb=4, variant="P", test="h4", step=1024, n_hi=1 << 20):
    """largest N (multiple of step) passing the budget test: 'h4' (pessimistic R5 within caps), 'c1.28', 'c1.5'."""
    def ok(N):
        c = caps(r, N, base_us, ma, mb, variant)
        if test == "h4":
            return c["h4_ok"]
        if test == "c1.28":
            return c["h4_ok"] and c["c_binding_ms"] >= 1.28
        if test == "c1.5":
            return c["h4_ok"] and c["c_binding_ms"] >= 1.5
        raise ValueError(test)
    if not ok(step):
        return 0
    lo, hi = step, step
    while ok(hi) and hi < n_hi:
        lo, hi = hi, hi * 2
    while hi - lo > step:
        mid = (lo + hi) // 2 // step * step
        if mid in (lo, hi):
            break
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo
