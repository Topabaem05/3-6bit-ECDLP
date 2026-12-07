"""p1_prejob.py -- calibration PRE-JOB of campaign v4.1 (H-D6 item 3): circuits, exact laws, statistics, pass rules,
thresholds, false 'do not start' rates and power, budget.  Simulation only (nothing is submitted anywhere).

Circuits (all key-free; control $3 and, for CALZXT, its T5 neighbours $2, $4, $16; record ca[0..3] cb[0..3]):
  KF0     W8 diagnostic KF without kicks (kf_build.build_kf(0, 0)): ideal point mass at (0, 0); 330 CZ on the control
  CALZ    8 cycles of [measure; if (bit) x] on the control, pattern 00000000
  CALT    pattern 10101010 (cycle i: x if p_i = 1; measure; if (bit) x)
  CALZXT  CALZ with x on the three register neighbours of the control first (register -> control crosstalk)
2,048 shots each, one IBM job "PRE" OUTSIDE the campaign (same placement, same day, before Job A).

Statistics (per-shot integer functions h(x) of the 8-bit record, summed over the 2,048 shots; record bit i = cycle i):
  S_leak  (KF0)   h = 1[u in {8, 12, 14, 15} and v = 15]          sticky 1s of a leaked control (|2> reads 1, the
                                                                   conditional X does not act)        rule: pL_cz <= 1e-3
  S_q0    (CALZ)  h = # isolated record errors at cycles 1..6     a 0 -> 1 flip after a correct 0 gives ONE error; an
                                                                   assignment error gives an error PAIR  rule: q0 <= 1 %
  S_q1    (CALT)  h = # isolated errors at the 0-positions 1,3,5  a 1 -> 0 flip after a correct 1 (then the reset X sets
                                                                   1) gives one error at the next 0      rule: q1 <= 2 %
  report only: CALT isolated errors at 1-positions (q0 cross-check), CALT sticky (measurement leakage), CALZ error rate
  and carry, CALZXT - CALZ error rate (kappa), KF0 c_ab = P(cb0 = 1 | ca3 = 1).
Thresholds: the 'in-region corner' C* = (pL_cz = 1e-3 [base leakage model], q0 = 1 %, q1 = 2 %) on top of each SPEC
setting's dmsim noise; for each rule the count threshold k_r = max over the 9 settings of the (1 - alpha_pre) quantile of
the EXACT distribution of sum h at C* (alpha_pre = 0.005 per rule).  DO_NOT_START iff count > k_r for any rule, or the
modal-cell sanity check fails, or the job is incomplete.  Exact: sum of 2,048 i.i.d. integer h -> convolution power.
Output: out/p1_prejob.json, circuits/*.qasm, out/p1_prejob_thresholds.json (read by prejob_v41.py through the fragment).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B p1_prejob.py
"""
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402

spec = importlib.util.spec_from_file_location("physlib_vendored", os.path.join(V.VENDOR, "physics_physlib.py"))
P = importlib.util.module_from_spec(spec)
sys.modules["physlib_vendored"] = P
spec.loader.exec_module(P)
import compile_hdirect as CH  # noqa: E402  (w8, read-only; physlib put W8 on sys.path)
import w8lib as W8L  # noqa: E402

E = P.PhysExtra
INF = math.inf
NSHOT = 2048
ALPHA_PRE = 0.005
PRE_IDS = ["KF0", "CALZ", "CALT", "CALZXT"]
PATTERNS = {"CALZ": "00000000", "CALT": "10101010", "CALZXT": "00000000"}
BITS = np.array([[((x >> 4) >> i) & 1 for i in range(4)] + [((x & 15) >> i) & 1 for i in range(4)]
                 for x in range(256)])           # record bit i (cycle i) of cell x = 16 u + v
CORNER = dict(pL_cz=1e-3, q0=0.01, q1=0.02)
MECHS = [
    ("nominal", {}),
    ("corner C* (pL_cz 1e-3, q0 1%, q1 2%)", CORNER),
    ("leak_cz 1e-3 only", dict(pL_cz=1e-3)),
    ("nonQND 1%/2% only", dict(q0=0.01, q1=0.02)),
    ("leak_cz 3e-4", dict(pL_cz=3e-4)),
    ("nonQND 0.5%/1%", dict(q0=0.005, q1=0.01)),
    ("physics plausible bundle", dict(q0=0.005, q1=0.01, pL_cz=3e-4, pL_meas=1e-3, kappa=1e-3, stark=0.05,
                                      p_init_c=0.01, p_init_r=0.01)),
    ("physics pessimistic bundle", dict(q0=0.01, q1=0.02, pL_cz=1e-3, pL_meas=3e-3, kappa=3e-3, stark=0.1,
                                        p_init_c=0.02, p_init_r=0.02)),
    ("leak_cz 1e-3 worst", dict(pL_cz=1e-3, p21=1.0, T_L=INF)),
    ("leak_cz 2e-3", dict(pL_cz=2e-3)),
    ("leak_cz 3e-3", dict(pL_cz=3e-3)),
    ("leak_cz 3e-3 worst", dict(pL_cz=3e-3, p21=1.0, T_L=INF)),
    ("leak_cz 1e-2", dict(pL_cz=1e-2)),
    ("leak_cz 1e-2 worst (class-ii break K-median)", dict(pL_cz=1e-2, p21=1.0, T_L=INF)),
    ("leak_cz 1.5e-2 (class-ii break K-median)", dict(pL_cz=1.5e-2)),
    ("nonQND 1.5%/3%", dict(q0=0.015, q1=0.03)),
    ("nonQND 2%/4%", dict(q0=0.02, q1=0.04)),
    ("nonQND 3.3%/6.3% (Rudinger)", dict(q0=0.033, q1=0.063)),
    ("nonQND 10%/10%", dict(q0=0.1, q1=0.1)),
    ("leak_meas 1e-3 worst", dict(pL_meas=1e-3, p21=1.0, T_L=INF)),
    ("leak_meas 1e-2 worst", dict(pL_meas=1e-2, p21=1.0, T_L=INF)),
    ("leak_meas 3e-2 worst", dict(pL_meas=3e-2, p21=1.0, T_L=INF)),
    ("crosstalk kappa 1e-2", dict(kappa=1e-2)),
    ("crosstalk kappa 3e-2", dict(kappa=3e-2)),
    ("physics extreme bundle", dict(q0=0.033, q1=0.063, pL_cz=3e-3, pL_meas=1e-2, p21=1.0, T_L=INF, kappa=1e-2,
                                    stark=0.2, p_init_c=0.05, p_init_r=0.05)),
]
IN_REGION = {"nominal", "corner C* (pL_cz 1e-3, q0 1%, q1 2%)", "leak_cz 1e-3 only", "nonQND 1%/2% only",
             "leak_cz 3e-4", "nonQND 0.5%/1%", "physics plausible bundle"}


def cal_ops(pattern, prep_neighbours=False):
    C = P.CONTROL
    ops = [("x", q) for q in P.NEIGHBOURS] if prep_neighbours else []
    for i, ch in enumerate(pattern):
        reg, j = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", C))
        ops.append(("measure", C, (reg, j)))
        ops.append(("if", (reg, j), [("x", C)]))
    return ops


def circuit_ops():
    return {"KF0": P.kf_ops("KF0"), "CALZ": cal_ops("00000000"), "CALT": cal_ops("10101010"),
            "CALZXT": cal_ops("00000000", True)}


def pattern_cell(bits):
    return V.WL.pattern_cell(bits)


# ------------------------------------------------------------------------------------------ per-shot functions
def h_leak(x):
    u, v = x >> 4, x & 15
    return int(u in (8, 12, 14, 15) and v == 15)


def h_iso(pattern, positions):
    pt = np.array([int(c) for c in pattern])

    def f(x):
        e = BITS[x] ^ pt
        return int(sum(e[i] and not e[i - 1] and not e[i + 1] for i in positions))
    return f


H = {"S_leak": ("KF0", h_leak, 1, "pL_cz <= 1e-3"),
     "S_q0": ("CALZ", h_iso("00000000", range(1, 7)), 6, "q0 <= 1 %"),
     "S_q1": ("CALT", h_iso("10101010", (1, 3, 5)), 3, "q1 <= 2 %")}
REPORT = {"CALT_iso_at_1_positions": ("CALT", h_iso("10101010", (2, 4, 6)), 3),
          "CALT_sticky3": ("CALT", None, None)}


def h_pmf(law, h):
    vals = np.array([h(x) for x in range(256)])
    pmf = np.zeros(vals.max() + 1)
    np.add.at(pmf, vals, law)
    return pmf


def conv_power(pmf, n):
    """pmf of the sum of n i.i.d. copies (exact, repeated squaring with renormalisation)."""
    out = np.array([1.0])
    base = np.asarray(pmf, float)
    while n:
        if n & 1:
            out = np.convolve(out, base)
            out = np.clip(out, 0, None)
            out /= out.sum()
        n >>= 1
        if n:
            base = np.convolve(base, base)
            base = np.clip(base, 0, None)
            base /= base.sum()
    return out


def quantile_count(pmf_sum, alpha):
    """smallest k with P(S > k) <= alpha."""
    tail = 1.0 - np.cumsum(pmf_sum)
    return int(np.argmax(tail <= alpha))


def report_stats(laws):
    out = {}
    Lz, Lt, Lx, Lk = (np.asarray(laws[k]) for k in ("CALZ", "CALT", "CALZXT", "KF0"))
    for name, L, pat in (("CALZ", Lz, "00000000"), ("CALT", Lt, "10101010"), ("CALZXT", Lx, "00000000")):
        pt = np.array([int(c) for c in pat])
        e = BITS ^ pt
        err = float(L @ e.mean(1))
        ne = float(L @ e[:, :7].sum(1))
        nee = float(L @ (e[:, :7] * e[:, 1:]).sum(1))
        out[f"{name}_err_rate"] = err
        out[f"{name}_carry"] = nee / ne if ne > 0 else None
    out["CALZXT_minus_CALZ_err"] = out["CALZXT_err_rate"] - out["CALZ_err_rate"]
    pt = np.array([int(c) for c in "10101010"])
    st = sum(((BITS[:, i] == 1) & (BITS[:, i + 1] == 1) & (BITS[:, i + 2] == 1)).astype(float)
             for i in range(6) if pt[i + 2] == 0)
    nst = sum(1 for i in range(6) if pt[i + 2] == 0)
    out["CALT_sticky3"] = float(Lt @ st) / nst
    out["CALT_iso_at_1_positions"] = float(Lt @ np.array([h_iso("10101010", (2, 4, 6))(x) for x in range(256)])) / 3
    ca3 = BITS[:, 3] == 1
    cb0 = BITS[:, 4] == 1
    out["KF0_c_ab"] = float(Lk[ca3 & cb0].sum() / Lk[ca3].sum()) if Lk[ca3].sum() > 0 else None
    return out


def modal_fail_prob(law, expect, n, rng, draws=4000):
    cnt = rng.multinomial(n, law, size=draws)
    return float((cnt.argmax(1) != expect).mean())


def main():
    t0 = time.time()
    ops = circuit_ops()
    os.makedirs(os.path.join(HERE, "circuits"), exist_ok=True)
    header = {"KF0": ["R6 campaign v4.1 calibration PRE-JOB circuit KF0 (key-free; W8 KF without kicks, ideal (0,0))",
                      "physical qubits $2,$3,$4,$16,$23 (control $3); native gates rz sx x cz; NOT part of the campaign"],
              "CALZ": ["R6 campaign v4.1 calibration PRE-JOB circuit CALZ: control $3 only; pattern 00000000",
                       "cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset)"],
              "CALT": ["R6 campaign v4.1 calibration PRE-JOB circuit CALT: control $3 only; pattern 10101010",
                       "cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset)"],
              "CALZXT": ["R6 campaign v4.1 calibration PRE-JOB circuit CALZXT: CALZ after x on the T5 neighbours "
                         "$2, $4, $16 of the control $3", "pattern 00000000 (crosstalk kappa: compare with CALZ)"]}
    circ = {}
    for cid, o in ops.items():
        txt = CH.emit_qasm3(o, header[cid])
        path = os.path.join(HERE, "circuits", f"{cid}.qasm")
        with open(path, "w") as fh:
            fh.write(txt)
        back = W8L.load_qasm_ops(path)[0]
        L0 = P.law(o, "K-median")
        L1 = P.law(back, "K-median")
        Lz = P.law(back, "K-median", None, noise_override=dict(e1=0.0, e2=0.0, e_ro=0.0, T1=INF, T2=INF))
        expect = 0 if cid in ("KF0",) else pattern_cell(PATTERNS[cid])
        n_cz = sum(1 for oo in back if oo[0] == "cz")
        circ[cid] = dict(file=f"circuits/{cid}.qasm", sha256=V.sha256_file(path), shots=NSHOT, n_cz=n_cz,
                         n_measure=sum(1 for oo in back if oo[0] == "measure"),
                         reparsed_law_equals_ops_law_Kmedian=float(np.abs(L0 - L1).max()),
                         noiseless_mass_at_expected_cell=float(Lz.ravel()[expect]), expected_cell=expect)
    # ------------------------------------------------------------------ laws over settings x mechanisms
    laws = {}
    for s in V.SETTINGS:
        for mname, kw in MECHS:
            ex = E(**kw)
            laws[(s, mname)] = {cid: V.norm(P.law(o, s, ex).ravel()) for cid, o in ops.items()}
    print("laws", len(laws), round(time.time() - t0, 1), "s", flush=True)
    # ------------------------------------------------------------------ thresholds at C*
    thr = {}
    for r, (cid, h, den, rule) in H.items():
        ks = {}
        for s in V.SETTINGS:
            pm = conv_power(h_pmf(laws[(s, MECHS[1][0])][cid], h), NSHOT)
            ks[s] = quantile_count(pm, ALPHA_PRE)
        k = max(ks.values())
        thr[r] = dict(circuit=cid, rule=rule, count_threshold=k, rate_threshold=k / (den * NSHOT), denominator=den * NSHOT,
                      per_setting_corner_quantile_count=ks, alpha_pre=ALPHA_PRE,
                      definition={"S_leak": "count of shots with u in {8,12,14,15} and v = 15",
                                  "S_q0": "count of isolated record errors (err_i = 1, err_{i-1} = err_{i+1} = 0) at "
                                          "cycles i = 1..6 (pattern 00000000)",
                                  "S_q1": "count of isolated record errors at cycles i = 1, 3, 5 (the 0-positions of "
                                          "pattern 10101010)"}[r])
    # ------------------------------------------------------------------ P(do not start) per (mechanism, setting)
    rng = np.random.default_rng(V.seed_of("p1|modal"))
    table = {}
    for (s, mname), L in laws.items():
        row = dict(mean_rate={}, p_exceed={})
        pno = 1.0
        for r, (cid, h, den, _) in H.items():
            pmf1 = h_pmf(L[cid], h)
            pm = conv_power(pmf1, NSHOT)
            pex = float(max(0.0, 1.0 - pm[: thr[r]["count_threshold"] + 1].sum()))
            row["mean_rate"][r] = float((np.arange(len(pmf1)) * pmf1).sum() / den)
            row["p_exceed"][r] = pex
            pno *= 1.0 - pex
        row["p_do_not_start_rules"] = 1.0 - pno
        row["report"] = report_stats(L)
        if mname in ("nominal", MECHS[1][0], "physics pessimistic bundle", "physics extreme bundle") or \
                s in ("K-median", "K-mcm5", "K-median-x2.5"):
            mf = {cid: modal_fail_prob(L[cid], (0 if cid == "KF0" else pattern_cell(PATTERNS[cid])), NSHOT, rng)
                  for cid in PRE_IDS}
            row["p_modal_cell_fail_mc4000"] = mf
        row["in_region"] = mname in IN_REGION
        table[f"{mname}|{s}"] = row
    # summaries
    def worst(names):
        rows = [(k, v["p_do_not_start_rules"]) for k, v in table.items() if k.split("|")[0] in names]
        return max(rows, key=lambda t: t[1])
    in_reg = {m for m in IN_REGION}
    summ = dict(
        max_false_dns_in_region=dict(zip(("cell", "p"), worst(in_reg))),
        max_false_dns_nominal=dict(zip(("cell", "p"), worst({"nominal"}))),
        max_false_dns_corner=dict(zip(("cell", "p"), worst({MECHS[1][0]}))),
        min_power_leak_1em2=min(table[f"leak_cz 1e-2|{s}"]["p_do_not_start_rules"] for s in V.SETTINGS),
        min_power_leak_3em3=min(table[f"leak_cz 3e-3|{s}"]["p_do_not_start_rules"] for s in V.SETTINGS),
        min_power_nq_rudinger=min(table[f"nonQND 3.3%/6.3% (Rudinger)|{s}"]["p_do_not_start_rules"]
                                  for s in V.SETTINGS),
        pessimistic_bundle_dns={s: table[f"physics pessimistic bundle|{s}"]["p_do_not_start_rules"] for s in V.SETTINGS},
        max_modal_fail_in_region=max(max(v.get("p_modal_cell_fail_mc4000", {"x": 0}).values())
                                     for k, v in table.items() if v["in_region"]))
    # ------------------------------------------------------------------ budget (R5 model, SPEC section 6)
    dur = dict(KF0=dict(base=42.7, pess=86.2), CAL=dict(base=10.0, pess=29.2))
    mod = dict(base=dict(ov=2.0, rep=250e-6), pess=dict(ov=5.0, rep=500e-6))
    cost = {}
    for var in ("base", "pess"):
        per_pub = {cid: mod[var]["ov"] + NSHOT * (mod[var]["rep"] + 1e-6 * dur["KF0" if cid == "KF0" else "CAL"][var])
                   for cid in PRE_IDS}
        cost[var] = dict(per_pub=per_pub, per_pub_total=sum(per_pub.values()),
                         per_job_total=mod[var]["ov"] + sum(v - mod[var]["ov"] for v in per_pub.values()))
    cap_pre = 30
    budget = dict(model="R5 (SPEC section 6, ASSUMPTION): usage = sub-jobs x overhead + shots x (rep_delay + duration)",
                  durations_us=dur, cost_s=cost, cap_s=cap_pre,
                  cap_rule="cap_PRE = 30 s >= 1.2 x pessimistic per-PUB cost (%.2f s); counted against the 600 s "
                           "allowance SEPARATELY from the campaign's 480 s hard budget" % cost["pess"]["per_pub_total"],
                  cap_covers_pess=cap_pre >= cost["pess"]["per_pub_total"])
    out = dict(circuits=circ, shots=NSHOT, alpha_pre=ALPHA_PRE, corner=CORNER, thresholds=thr, summary=summ,
               table=table, budget=budget, settings=V.SETTINGS, mechanisms=[m for m, _ in MECHS],
               in_region_mechanisms=sorted(IN_REGION), sec=round(time.time() - t0, 1),
               note="exact laws from the vendored kf_gap/physics/physlib.py (PhysBranchDM, assumed magnitudes); "
                    "P(exceed) from the exact distribution of the 2,048-shot sum; modal-cell failure by 4,000 "
                    "multinomial draws")
    V.dumpj(out, os.path.join(V.OUT, "p1_prejob.json"))
    V.dumpj(dict(thresholds={r: dict(circuit=v["circuit"], count_threshold=v["count_threshold"],
                                     denominator=v["denominator"], rate_threshold=v["rate_threshold"], rule=v["rule"],
                                     definition=v["definition"]) for r, v in thr.items()},
                 circuits={k: dict(file=v["file"], sha256=v["sha256"], shots=NSHOT, expected_cell=v["expected_cell"])
                           for k, v in circ.items()}, budget=budget, alpha_pre=ALPHA_PRE, corner=CORNER),
             os.path.join(V.OUT, "p1_prejob_thresholds.json"))
    print(json.dumps(dict(circuits=circ, thresholds={r: (v["count_threshold"], round(v["rate_threshold"], 5))
                                                     for r, v in thr.items()}, summary=summ, budget=budget),
                     indent=1, default=V._jd))


if __name__ == "__main__":
    main()
