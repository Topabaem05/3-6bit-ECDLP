"""s0_prefreeze.py -- PRE-FREEZE design screen of campaign v4 (run BEFORE campaign_v4.json is frozen; no target data exist).

Question (task item 5 / MILESTONE_H H8): can a record-bit permutation that the W7 canary pair (CALA = 01001101,
CALB = its complement) cannot see produce a false certification under v4?  If yes, register a fix before freezing.

Part 1 -- the 575 canary-invisible permutations (4! x 4! - 1: they move bits only among equal pattern values).
  For every such permutation sigma and every setting: the rule-S-v3 population f-maximizer ("limit key") of the
  permuted KAT laws (k = 2, 3) and target laws (d = 1..10), its margin, and the permuted KF law.
  "Dangerous" = both KAT limit keys preserved AND some target has a wrong limit key with positive margin.
  Monte Carlo (N = 8,192) for every dangerous sigma: P(both KATs PASS), P(KF alarm), P(false certification) per key.
Part 2 -- fix: two extra canary circuits CALC = 00011011, CALD = 00100111 (control qubit only, same MCM + conditional-X
  cycles as CALA/CALB).  With CALA, CALC, CALD every record bit position has a distinct 3-bit signature, so ONLY the
  identity permutation preserves all canary patterns: all 40,319 non-identity permutations move at least one modal
  cell.  Exact dmsim laws (9 settings), modal cell = pattern cell check, durations, OpenQASM 3 emission + reparse.
Outputs: out/s0_prefreeze.json (aggregates, key order only), out/cal_laws_x4.npz (CALC/CALD laws; key-free),
         circuits/CALC.qasm, circuits/CALD.qasm
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s0_prefreeze.py [workers] [mc_trials]
"""
import itertools
import math
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402

N = 8192
SCREEN_SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5"]
MC_SETTINGS = ["K-median", "K-good", "K-layered"]


def limit_info(rs, P, d=None):
    Ef = rs.f @ np.asarray(P, float).ravel()
    j = int(np.argmax(Ef))
    srt = np.sort(Ef)
    return j + 1, float(srt[-1] - srt[-2])


def screen(args):
    sig_list, setting = args
    S, rs = L.rule()
    tg, kt, kf = L.key_laws(setting)
    rows = []
    for sigma in sig_list:
        cm = L.perm_cells(sigma)
        kl = {k: limit_info(rs, L.transform_law(kt[k], cm)) for k in (2, 3)}
        tl = {d: limit_info(rs, L.transform_law(tg[d], cm)) for d in range(1, 11)}
        kat_ok = all(kl[k][0] == k for k in (2, 3))
        wrong = sorted(d for d in range(1, 11) if tl[d][0] != d)
        rows.append(dict(sigma=list(sigma), kat_limit={k: kl[k][0] for k in (2, 3)}, kat_preserved=kat_ok,
                         targets_wrong_limit=wrong, wrong_limit_map={d: tl[d][0] for d in wrong},
                         wrong_min_margin=min([tl[d][1] for d in wrong], default=None),
                         dangerous=bool(kat_ok and wrong)))
    return setting, rows


def mc_sigma(args):
    sigma, setting, T = args
    S, rs = L.rule()
    tg, kt, kf = L.key_laws(setting)
    cm = L.perm_cells(sigma)
    rng = np.random.default_rng(L.seed_of(f"s0mc|{sigma}|{setting}"))

    def certs(P):
        full, d0, d1 = S.sample_split(L.transform_law(P, cm), N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        return r
    r2, r3, rkf = certs(kt[2]), certs(kt[3]), certs(kf)
    gate = (r2["cert_key"] == 2) & (r3["cert_key"] == 3) & ~(rkf["certified"] | rkf["indep_reject"])
    fc = {}
    nfalse_any = np.zeros(T, bool)
    for d in range(1, 11):
        r = certs(tg[d])
        bad = (r["cert_key"] != 0) & (r["cert_key"] != d)
        fc[d] = int(bad.sum())
        nfalse_any |= bad
    return dict(sigma=list(sigma), setting=setting, trials=T, p_kat2_pass=float((r2["cert_key"] == 2).mean()),
                p_kat3_pass=float((r3["cert_key"] == 3).mean()),
                p_kf_alarm=float((rkf["certified"] | rkf["indep_reject"]).mean()),
                p_gate_pass=float(gate.mean()), false_cert_by_key_in_key_order=[fc[d] for d in range(1, 11)],
                p_any_false_cert_given_B=float(nfalse_any.mean()),
                p_campaign_false_cert=float((gate & nfalse_any).mean()), n_campaign_false_cert=int((gate & nfalse_any).sum()))


# ------------------------------------------------------------------ part 2: extra canary circuits
def cal_ops(pattern, control=1):
    ops = []
    for i, ch in enumerate(pattern):
        reg, idx = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", control))
        ops.append(("measure", control, (reg, idx)))
        ops.append(("if", (reg, idx), [("x", control)]))
    return ops


def cal_laws_job(args):
    name, pattern, setting = args
    sys.path.insert(0, L.W8)
    import w8lib as W8L
    P, dur = W8L.dm_law(cal_ops(pattern), setting)
    return name, setting, np.asarray(P, float), dur


def signatures(patterns):
    return [tuple(int(p[i]) for p in patterns) for i in range(8)]


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    t0 = time.time()
    allp = [s for s in itertools.permutations(range(8)) if s != tuple(range(8))]
    pats_w7 = list(L.CAL_PATTERNS_W7.values())
    pats_all = pats_w7 + list(L.CAL_PATTERNS_X4.values())
    cells_w7 = [L.pattern_cell(p) for p in pats_w7]
    cells_all = [L.pattern_cell(p) for p in pats_all]

    def fixes(sigma, cells):
        cm = L.perm_cells(sigma)
        return all(int(cm[c]) == c for c in cells)
    inv_w7 = [s for s in allp if fixes(s, cells_w7)]
    inv_all = [s for s in allp if fixes(s, cells_all)]
    print(f"non-identity permutations {len(allp)}; invisible to CALA/CALB {len(inv_w7)}; invisible to CALA..CALD "
          f"{len(inv_all)}", flush=True)
    sig_all = signatures([L.CAL_PATTERNS_W7["CALA"]] + list(L.CAL_PATTERNS_X4.values()))
    # ---- part 1 screen
    chunks = [inv_w7[i::nw] for i in range(nw)]
    with Pool(nw) as pool:
        res = pool.map(screen, [(c, s) for s in SCREEN_SETTINGS for c in chunks])
    by_set = {}
    for s, rows in res:
        by_set.setdefault(s, []).extend(rows)
    summary = {}
    danger = set()
    for s in SCREEN_SETTINGS:
        rows = by_set[s]
        dang = [r for r in rows if r["dangerous"]]
        for r in dang:
            danger.add(tuple(r["sigma"]))
        summary[s] = dict(n=len(rows), kat_both_preserved=sum(r["kat_preserved"] for r in rows),
                          dangerous=len(dang),
                          dangerous_min_wrong_margin=min([r["wrong_min_margin"] for r in dang], default=None),
                          dangerous_max_wrong_margin=max([r["wrong_min_margin"] for r in dang], default=None),
                          n_wrong_targets_hist={str(k): sum(len(r["targets_wrong_limit"]) == k for r in dang)
                                                for k in range(1, 11)})
        print(s, summary[s], flush=True)
    danger = sorted(danger)
    # ---- MC on dangerous permutations
    mc = []
    if danger:
        with Pool(nw) as pool:
            mc = pool.map(mc_sigma, [(sg, s, T) for sg in danger for s in MC_SETTINGS], chunksize=1)
    mc_tot = {s: dict(n_sigma=sum(1 for m in mc if m["setting"] == s),
                      n_sigma_with_false_cert=sum(1 for m in mc if m["setting"] == s and m["n_campaign_false_cert"] > 0),
                      max_p_campaign_false_cert=max([m["p_campaign_false_cert"] for m in mc if m["setting"] == s],
                                                    default=0.0),
                      total_campaign_false_cert=sum(m["n_campaign_false_cert"] for m in mc if m["setting"] == s),
                      trials_per_sigma=T)
              for s in MC_SETTINGS}
    for s in MC_SETTINGS:
        print("MC", s, mc_tot[s], flush=True)
    worst = sorted(mc, key=lambda m: -m["p_campaign_false_cert"])[:5]
    # ---- part 2: CALC / CALD laws
    jobs = [(nm, pat, s) for nm, pat in {**L.CAL_PATTERNS_W7, **L.CAL_PATTERNS_X4}.items() for s in L.SETTINGS]
    with Pool(nw) as pool:
        cl = pool.map(cal_laws_job, jobs)
    laws = {}
    cal_rows = {}
    x1 = L.x1_laws()
    xcheck = 0.0
    for nm, s, P, dur in cl:
        pat = {**L.CAL_PATTERNS_W7, **L.CAL_PATTERNS_X4}[nm]
        c = L.pattern_cell(pat)
        flat = P.ravel()
        srt = np.sort(flat)
        cal_rows.setdefault(nm, {})[s] = dict(p_pattern_cell=float(flat[c]), modal_is_pattern=bool(int(flat.argmax()) == c),
                                              p_runner_up=float(srt[-2]), duration_us=dur * 1e6)
        if nm in L.CAL_PATTERNS_X4:
            laws[f"{nm}|{s}"] = P
        else:
            xcheck = max(xcheck, float(np.abs(P - np.asarray(x1[f"{nm}|{s}"], float)).max()))
    np.savez_compressed(os.path.join(L.OUT, "cal_laws_x4.npz"), **laws)
    # QASM emission + reparse + noiseless check
    CH = L.load_mod(os.path.join(L.W8, "compile_hdirect.py"), "compile_hdirect_x4")
    sys.path.insert(0, L.W8)
    import w8lib as W8L
    qasm_rows = {}
    for nm, pat in L.CAL_PATTERNS_X4.items():
        hdr = [f"R6/X4 campaign v4 MCM readout calibration + bit-order canary {nm}: control qubit only.",
               f"cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset).  p = {pat} (ca[0..3], cb[0..3]); "
               f"expected noiseless cell x = 16u+v = {L.pattern_cell(pat)}."]
        txt = CH.emit_qasm3(cal_ops(pat), hdr)
        path = os.path.join(HERE, "circuits", nm + ".qasm")
        with open(path, "w") as fh:
            fh.write(txt)
        import qiskit.qasm3 as Q3
        qc = Q3.loads(txt)
        ops_back, _ = W8L.load_qasm_ops(path)
        p256 = W8L.sv_p256(ops_back)
        qasm_rows[nm] = dict(file=f"circuits/{nm}.qasm", sha256=L.sha256_file(path), qiskit_qasm3_loads=True,
                             n_clbits=qc.num_clbits, roundtrip_ops_equal=bool(ops_back == cal_ops(pat)),
                             noiseless_p_pattern_cell=float(W8L.p256_to_uv(p256).ravel()[L.pattern_cell(pat)]))
    out = dict(
        purpose="pre-freeze design screen (no target data exist); decides whether extra canary circuits are registered",
        n_nonidentity_permutations=len(allp), invisible_to_CALA_CALB=len(inv_w7), invisible_to_CALA_to_CALD=len(inv_all),
        signatures_CALA_CALC_CALD=[list(s) for s in sig_all], signatures_distinct=len(set(sig_all)) == 8,
        screen_settings=SCREEN_SETTINGS, screen=summary, n_dangerous_union=len(danger),
        mc_settings=MC_SETTINGS, mc_trials_per_sigma=T, mc_totals=mc_tot,
        mc_worst5=[{k: v for k, v in m.items()} for m in worst],
        decision=("REGISTER CALC + CALD (both Job A and Job B)" if any(v["total_campaign_false_cert"] for v in mc_tot.values())
                  or danger else "no extra canary needed"),
        cal_laws=cal_rows, cal_w7_recomputed_vs_x1_max_abs=xcheck, cal_qasm=qasm_rows,
        note="sigma: new record bit i = old bit sigma[i]; bits 0..3 = ca[0..3], 4..7 = cb[0..3].  Limit key = population "
             "argmax_j E[f_j] of the frozen rule-S statistic.  Per-key counts are in KEY order 1..10.",
        sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s0_prefreeze.json"))
    print("decision:", out["decision"], "| CAL modal ok:",
          all(r["modal_is_pattern"] for v in cal_rows.values() for r in v.values()), "| sec", out["sec"])


if __name__ == "__main__":
    main()
