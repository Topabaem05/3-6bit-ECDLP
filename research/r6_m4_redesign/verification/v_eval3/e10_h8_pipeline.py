"""e10_h8_pipeline.py -- V-eval3 H8 (pipeline errors), own protocol engine (v3proto) and own laws.
Error types (each as 'AB' = present in both jobs, and 'B' = appears only after the gate):
  E1 G<->Q compile swap   real swapped circuits: X1's compiler (object under test) called with (G, Q) exchanged,
                          own density-matrix laws (K-median, K-layered); KF and CAL unchanged
  E2 ca<->cb transposition (export)        E3 MSB-first per register        E4 whole 8-bit record reversed
  E5 registers counted separately (rows not joined)   E6 b-phase sign error modelled as v -> -v mod 16 (d -> -d)
  E7 rows grouped by outcome (sorted)
  STAGE one target compiled with ONE wrong stage constant [m]C_s (compiler rules otherwise unchanged); dangerous
        cases (noisy extreme key != true key) simulated WITHOUT the delivery audit; the registered audit
        (X3 circuit_audit.audit_qasm_text on the emitted QASM, and an own noiseless check) must alarm.
  PERM  record-bit permutations: exact canary coverage over all 40,319 non-identity permutations (CALA+CALB vs
        CALA..CALD) and campaigns for CALA/CALB-invisible permutations (K-good).
Usage: python -I e10_h8_pipeline.py n_workers trials
"""
import importlib.util
import itertools
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L
import v3proto as VP

_RULE = None


def rule():
    global _RULE
    if _RULE is None:
        _RULE = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    return _RULE


def load_compiler():
    spec = importlib.util.spec_from_file_location("ch_ut", os.path.join(L.W8, "compile_hdirect.py"))
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    return cm


def base_laws(setting):
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    return {k.split("|")[0]: L.cell_law(z[k]) for k in z.files if not k.startswith("dur_") and k.endswith("|" + setting)}


# ------------------------------------------------------------------ transforms
def bitrev4(a):
    return ((a & 1) << 3) | ((a & 2) << 1) | ((a & 4) >> 1) | ((a & 8) >> 3)


def x_to_bits(x):
    u, v = x >> 4, x & 15
    return [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]


def bits_to_x(b):
    u = sum(b[i] << i for i in range(4))
    v = sum(b[4 + i] << i for i in range(4))
    return (u << 4) | v


def perm_table(pi):
    """cell map for the record permutation new_bit[i] = old_bit[pi[i]]."""
    tab = np.zeros(256, np.uint8)
    for x in range(256):
        b = x_to_bits(x)
        tab[x] = bits_to_x([b[pi[i]] for i in range(8)])
    return tab


def tf_cells(fn):
    tab = np.array([fn(x) for x in range(256)], np.uint8)
    return lambda rows, p: tab[rows]


TF = {
    "E2_transpose": tf_cells(lambda x: ((x & 15) << 4) | (x >> 4)),
    "E3_msb_first": tf_cells(lambda x: (bitrev4(x >> 4) << 4) | bitrev4(x & 15)),
    "E4_record_reversed": tf_cells(lambda x: (bitrev4(x & 15) << 4) | bitrev4(x >> 4)),
}


def tf_e5(rows, p):
    rng = np.random.default_rng(int(rows[:, :64].sum()) + 17)
    u = rows >> 4
    v = rows & 15
    out = np.empty_like(rows)
    for i in range(rows.shape[0]):
        out[i] = (u[i][rng.permutation(rows.shape[1])] << 4) | v[i][rng.permutation(rows.shape[1])]
    return out


def tf_e7(rows, p):
    return np.sort(rows, axis=1)


TF["E5_registers_separate"] = tf_e5
TF["E7_rows_grouped"] = tf_e7


def law_e6(laws):
    out = dict(laws)
    for k, p in laws.items():
        if k.startswith(("target", "kat")) or k == "kf":
            P = p.reshape(16, 16)
            out[k] = P[:, (-np.arange(16)) % 16].ravel().copy()
    return out


# ------------------------------------------------------------------ jobs
def swap_ops(d):
    cm = load_compiler()
    Q = L.ec_mul(d, L.G)
    res = cm.compile_public(7, 2, 6, Q, L.G)
    return L.ops_from_json(__import__("json").loads(__import__("json").dumps(res["ops"])))


def law_job(arg):
    kind, d, setting, extra = arg
    if kind == "swap":
        ops = swap_ops(d)
    else:
        ops = extra
    P, _ = L.dm_law(ops, setting)
    tv = L.tvd(L.sv_law(ops), L.IDEAL[L.INV[d]]) if kind == "swap" else None
    return kind, d, setting, P, (L.cz_count(ops), tv)


def stage_ops(arg):
    d, s, m = arg
    cm = load_compiler()
    orig = cm.doubling_chain
    calls = {"n": 0}

    def dc(p, a, P, mm):
        ch = orig(p, a, P, mm)
        reg = calls["n"]
        calls["n"] += 1
        if (s < 4 and reg == 0) or (s >= 4 and reg == 1):
            k = s % 4
            C = ch[k]
            acc = None
            for _ in range(m):
                acc = cm._add_core(p, a, acc, C)
            ch = list(ch)
            ch[k] = acc
        return ch

    cm.doubling_chain = dc
    res = cm.compile_public(7, 2, 6, (1, 3), L.ec_mul(d, L.G))
    ops = L.ops_from_json(__import__("json").loads(__import__("json").dumps(res["ops"])))
    P0 = L.sv_law(ops)
    f = rule().f
    ext0 = int(np.argmax(f @ P0.ravel())) + 1
    spec = importlib.util.spec_from_file_location("x3_audit", os.path.join(L.W10, "referee", "circuit_audit.py"))
    CA = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CA)
    a = CA.audit_qasm_text(cm.emit_qasm3(res["ops"], cm.HEADER), d)
    return d, s, m, ops, L.tvd(P0, L.IDEAL[d]), ext0, bool(a["ok"])


def sim_job(arg):
    name, setting, n, seedtag, mode, payload = arg
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    laws = base_laws(setting)
    jobA, jobB = VP.campaign_jobs(camp, laws)
    tfA = tfB = None
    if mode == "transform":
        tf, where = payload
        tfB = TF[tf]
        tfA = TF[tf] if where == "AB" else None
    elif mode == "perm":
        tab = perm_table(payload)
        tfA = tfB = (lambda rows, p: tab[rows])
    elif mode == "lawswap":
        lawsE, where = payload
        eA, eB = VP.campaign_jobs(camp, lawsE)
        jobB = eB
        if where == "AB":
            jobA = eA
    r = VP.simulate(L.seed_of(seedtag), n, jobA, jobB, rule(), tfA, tfB)
    return name, r


def main():
    nw, trials = int(sys.argv[1]), int(sys.argv[2])
    t0 = time.time()
    out = {}
    # ---------------- canary exact coverage
    pats = {k: [int(c) for c in v] for k, v in L.CAL_PATTERNS.items()}
    und_ab = und_all = 0
    invisible_ab = []
    for pi in itertools.permutations(range(8)):
        if pi == tuple(range(8)):
            continue
        moved = {k: any(p[pi[i]] != p[i] for i in range(8)) for k, p in pats.items()}
        if not (moved["CALA"] or moved["CALB"]):
            und_ab += 1
            invisible_ab.append(pi)
        if not any(moved.values()):
            und_all += 1
    out["canary_exact"] = dict(nonidentity_permutations=40319, invisible_with_CALA_CALB=und_ab,
                               invisible_with_CALA_to_CALD=und_all)
    print(out["canary_exact"], flush=True)
    # ---------------- laws for E1 and stage errors
    with Pool(nw) as pool:
        sw = pool.map(law_job, [("swap", d, s, None) for d in L.KEYS for s in ("K-median", "K-layered")])
        st = pool.map(stage_ops, [(d, s, m) for d in L.KEYS for s in (2, 3, 4, 5) for m in range(2, 11)])
    swap_laws = {}
    swap_cz = []
    swap_tv = []
    for kind, d, s, P, (cz, tv) in sw:
        swap_laws.setdefault(s, {})[d] = L.cell_law(P)
        swap_cz.append(cz)
        swap_tv.append(tv)
    out["E1_swap_circuits"] = dict(cz_range=[min(swap_cz), max(swap_cz)],
                                   max_tvd_noiseless_vs_ideal_of_inverse_key=max(swap_tv))
    # stage-error circuits: registered audit (X3 circuit_audit, run in the workers) + own noiseless check
    screen = []
    for d, s, m, ops, tv, ext0, aok in st:
        screen.append(dict(d=d, s=s, m=m, ops=ops, tv=tv, ext0=ext0, audit_ok=aok, own_ok=tv <= 1e-9))
    out["stage_screen"] = dict(cases=len(screen), audit_alarms=sum(not c["audit_ok"] for c in screen),
                               own_check_alarms=sum(not c["own_ok"] for c in screen),
                               audit_and_own_agree=all(c["audit_ok"] == c["own_ok"] for c in screen),
                               passed_audit_cases_with_law_equal_to_correct=sum(c["audit_ok"] and c["tv"] < 1e-12 for c in screen),
                               noiseless_extreme_key_wrong=sum(c["ext0"] != c["d"] for c in screen))
    print(out["stage_screen"], flush=True)
    # noisy laws (K-median) for all audit-alarm cases to find the dangerous ones (noisy extreme key != d)
    cand = [c for c in screen if not c["audit_ok"]]
    with Pool(nw) as pool:
        nl = pool.map(law_job, [("stage", (c["d"], c["s"], c["m"]), "K-median", c["ops"]) for c in cand])
    f = rule().f
    dangerous = []
    for (kind, key, s_, P, _cz), c in zip(nl, cand):
        ext = int(np.argmax(f @ L.cell_law(P))) + 1
        if ext != c["d"]:
            dangerous.append(dict(d=c["d"], s=c["s"], m=c["m"], law=L.cell_law(P), ext=ext))
    out["stage_dangerous_Kmedian"] = dict(n=len(dangerous), stages=sorted({"ab"[c["s"] // 4] + str(c["s"] % 4)
                                                                           for c in dangerous}))
    print(out["stage_dangerous_Kmedian"], flush=True)
    # ---------------- campaign simulations
    tasks = []
    tasks.append(("E0_baseline|K-median", "K-median", trials, "h8|E0", None, None))
    for s in ("K-median", "K-layered"):
        lawsE = dict(base_laws(s))
        for d in L.KEYS:
            lawsE[f"target_k{d}"] = swap_laws[s][d]
        for d in (2, 3):
            lawsE[f"kat_k{d}"] = swap_laws[s][d]
        for where in ("AB", "B"):
            tasks.append((f"E1_swap_{where}|{s}", s, trials, f"h8|E1|{where}|{s}", "lawswap", (lawsE, where)))
    for tf in TF:
        for where in ("AB", "B"):
            tasks.append((f"{tf}_{where}|K-median", "K-median", trials, f"h8|{tf}|{where}", "transform", (tf, where)))
    for tf in ("E2_transpose", "E3_msb_first", "E4_record_reversed"):
        tasks.append((f"{tf}_AB|K-good", "K-good", trials, f"h8|{tf}|AB|good", "transform", (tf, "AB")))
    lawsE6 = law_e6(base_laws("K-median"))
    for where in ("AB", "B"):
        tasks.append((f"E6_bphase_sign_{where}|K-median", "K-median", trials, f"h8|E6|{where}", "lawswap", (lawsE6, where)))
    rng = np.random.default_rng(L.seed_of("h8perm"))
    pick = [invisible_ab[i] for i in rng.choice(len(invisible_ab), 20, replace=False)]
    for i, pi in enumerate(pick):
        tasks.append((f"PERM_invisible_to_CALA_CALB|K-good", "K-good", max(25, trials // 8), f"h8|perm|{i}", "perm", pi))
    for c in dangerous:
        lawsS = dict(base_laws("K-median"))
        lawsS[f"target_k{c['d']}"] = c["law"]
        tasks.append((f"STAGE_one_target_no_audit|K-median", "K-median", max(50, trials // 2),
                      f"h8|stage|{c['d']}|{c['s']}|{c['m']}", "lawswap", (lawsS, "B")))
    res = {}
    with Pool(nw) as pool:
        for name, r in pool.imap_unordered(sim_job, tasks):
            res.setdefault(name, []).append(r)
    camp_out = {}
    for name, parts in res.items():
        m = VP.merge(parts)
        camp_out[name] = dict(trials=m["T"], outcomes=m["outcomes"], stop_at_A=m["stop_at_A"],
                              stop_reasons=m["stop_reasons"], n_invalid_B=m["n_invalid_B"],
                              invalid_reasons=m["invalid_reasons"], false_cert_raw=m["false_cert_raw"],
                              false_cert_valid=m["false_cert_valid"])
        print(name, camp_out[name]["outcomes"], "false raw", m["false_cert_raw"], flush=True)
    out["campaigns"] = camp_out
    stage_name = "STAGE_one_target_no_audit|K-median"
    out["summary"] = dict(
        false_cert_valid_registered_defences={k: v["false_cert_valid"] for k, v in camp_out.items()
                                              if not k.startswith("STAGE")},
        total_false_cert_valid_with_registered_defences=sum(v["false_cert_valid"] for k, v in camp_out.items()
                                                            if not k.startswith("STAGE")),
        stage_without_audit_false_cert_valid=camp_out.get(stage_name, {}).get("false_cert_valid", 0),
        stage_with_audit="every dangerous stage-error circuit raises the registered delivery-audit alarm -> not "
                         "submitted -> no conclusion" if all(not c["audit_ok"] for c in screen if c["tv"] > 1e-9) else "AUDIT GAP")
    out["wall_s"] = time.time() - t0
    L.dumpj(out, os.path.join(L.V3, "out", "e10_h8_pipeline.json"))
    print(out["summary"])


if __name__ == "__main__":
    main()
