"""s0b_stage_errors.py -- PRE-FREEZE screen of the "one stage constant wrong" compile error (task item 5 / H8).

Simulation only; no target data exist; nothing is submitted anywhere.

Error model (a compiler bug that is a key-free rule, so it can hit one circuit or every circuit):
  stage s (a0..a3, b0..b3) uses the constant [m]C_s instead of C_s, m = 2..10 (every wrong non-zero constant, because
  the group is cyclic of prime order 11).  The buggy compiler otherwise behaves like X1's compile_hdirect.compile_public:
  translation tables from the (wrong) constants, reachable domains from the (wrong) a-stage tables, library lookup
  (domain-exact block if present, else full block), a-only placement rule, package template.
  8 stages x 9 multipliers x 10 keys = 720 erroneous circuits (KAT circuits = target circuits of keys 2 and 3).

For every erroneous circuit (referee side, key-indexed, NO file IDs):
  * noiseless record law (own branch state-vector of X1's w8lib) -> TVD to the ideal law of the true key, nearest key;
  * exact noisy laws (dmsim) in K-median, K-layered, K-good -> rule-S-v3 population limit key argmax_j E[f_j], its lead
    over the runner-up, and the true-key class-(ii) margin min_j E[f_d - f_j];
  * X3's registered delivery audit (w10_tools/referee/circuit_audit.audit_qasm_text) on the emitted OpenQASM 3 text.
Classification per (stage, m):
  single-target error: dangerous if the true key is not the limit key (rule S would converge to a wrong key);
  systematic error (all circuits): "KAT-invisible" if both KAT limit keys stay (2 -> 2, 3 -> 3) in a setting.
Outputs: out/s0b_stage_errors.json (aggregates, per-key values in KEY order only), out/stage_error_laws.npz
         (key-indexed laws 's<stage>|m<m>|d<key>|<setting>'; no IDs).
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s0b_stage_errors.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402

SETS = ["K-median", "K-layered", "K-good"]
G = (1, 3)
STAGES = ["a0", "a1", "a2", "a3", "b0", "b1", "b2", "b3"]


def _mods():
    sys.path.insert(0, L.W8)
    import w8lib as W8L
    CH = L.load_mod(os.path.join(L.W8, "compile_hdirect.py"), "compile_hdirect_s0b")
    AU = L.load_mod(os.path.join(L.W10, "referee", "circuit_audit.py"), "circuit_audit_s0b")
    return W8L, CH, AU


def scalar(CH, m, C):
    R = C
    for _ in range(m - 1):
        R = CH.ec_add(7, 2, R, C)
    return R


def build_ops(CH, consts_a, consts_b):
    """compile_public with the constants given (the buggy compiler)."""
    p, a, b = 7, 2, 6
    points = CH.enumerate_points(p, a, b)
    labels = {P: i for i, P in enumerate(points)}
    tables_a = [CH.translation_table(p, a, points, labels, C) for C in consts_a]
    tables_b = [CH.translation_table(p, a, points, labels, C) for C in consts_b]
    doms, _ = CH.reachable_domains(tables_a, labels[CH.O])
    lib = CH.load_library()
    ent_a = [CH.lookup_a(lib, t, D) for t, D in zip(tables_a, doms)]
    ent_b = [CH.lookup_b(lib, t) for t in tables_b]
    cost, assign, pk = CH.choose_placement(ent_a, "a-only")
    blocks = [CH._ops(e[pk][1]["ops"]) for e in ent_a + ent_b]
    used_domain = [e[pk][0] for e in ent_a]
    return CH.assemble(blocks[:4], blocks[4:]), used_domain


def job(d):
    W8L, CH, AU = _mods()
    S, rs = L.rule()
    Q = W8L.v_mul(d, G)
    consts_a0 = CH.doubling_chain(7, 2, CH.mkpt(*G), 4)
    consts_b0 = CH.doubling_chain(7, 2, CH.mkpt(*Q), 4)
    # sanity: the unmodified constants reproduce compile_public exactly
    ref = CH.compile_public(7, 2, 6, G, Q)["ops"]
    ops0, _ = build_ops(CH, consts_a0, consts_b0)
    same_as_compiler = W8L.ops_exact_equal(ops0, ref)
    ideal = {k: W8L.fejer_joint(k).ravel() for k in range(1, 11)}
    rows, laws = [], {}
    for s in range(8):
        for m in range(2, 11):
            ca, cb = list(consts_a0), list(consts_b0)
            if s < 4:
                ca[s] = scalar(CH, m, ca[s])
            else:
                cb[s - 4] = scalar(CH, m, cb[s - 4])
            ops, used_dom = build_ops(CH, ca, cb)
            p0 = W8L.p256_to_uv(W8L.sv_p256(ops)).ravel()
            tv = {k: 0.5 * float(np.abs(p0 - ideal[k]).sum()) for k in range(1, 11)}
            near = min(tv, key=tv.get)
            txt = CH.emit_qasm3(ops, CH.HEADER)
            au = AU.audit_qasm_text(txt, d)
            row = dict(stage=STAGES[s], m=m, d=d, tvd_true=tv[d], nearest_key=near, tvd_nearest=tv[near],
                       implements_other_key_exactly=bool(near != d and tv[near] < 1e-9),
                       audit_ok=bool(au["ok"]), audit_tvd_sealed=float(au["tvd_sealed"]),
                       a_domains_used=used_dom, cz=W8L.cz_count(ops), lim={})
            for st in SETS:
                P, _ = W8L.dm_law(ops, st)
                P = np.clip(P.ravel(), 0, None)
                P = P / P.sum()
                laws[f"s{STAGES[s]}|m{m}|d{d}|{st}"] = P
                Ef = rs.f @ P
                j = int(np.argmax(Ef))
                srt = np.sort(Ef)
                row["lim"][st] = dict(limit_key=j + 1, lead=float(srt[-1] - srt[-2]),
                                      true_margin=float(rs.margins(P, d)[0]))
            rows.append(row)
    return d, same_as_compiler, rows, laws


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    t0 = time.time()
    with Pool(nw) as pool:
        res = pool.map(job, range(1, 11))
    rows = [r for _, _, rr, _ in res for r in rr]
    laws = {k: v for _, _, _, lw in res for k, v in lw.items()}
    same = all(s for _, s, _, _ in res)
    np.savez_compressed(os.path.join(L.OUT, "stage_error_laws.npz"), **laws)
    by = {}
    for r in rows:
        by.setdefault((r["stage"], r["m"]), {})[r["d"]] = r
    per_err = []
    for (stg, m), dd in sorted(by.items(), key=lambda kv: (STAGES.index(kv[0][0]), kv[0][1])):
        e = dict(stage=stg, m=m)
        for st in SETS:
            lim = [dd[d]["lim"][st]["limit_key"] for d in range(1, 11)]
            e[st] = dict(limit_key_by_true_key_in_key_order=lim,
                         n_targets_wrong_limit=sum(lim[d - 1] != d for d in range(1, 11)),
                         kat_limits_preserved=bool(lim[1] == 2 and lim[2] == 3),
                         min_lead_of_wrong_limit=min([dd[d]["lim"][st]["lead"] for d in range(1, 11)
                                                      if lim[d - 1] != d], default=None))
        e["audit_alarm_all_keys"] = all(not dd[d]["audit_ok"] for d in range(1, 11))
        e["min_tvd_true"] = min(dd[d]["tvd_true"] for d in range(1, 11))
        e["n_keys_implementing_other_key_exactly"] = sum(dd[d]["implements_other_key_exactly"] for d in range(1, 11))
        per_err.append(e)
    summ = {}
    for st in SETS:
        single_dangerous = [r for r in rows if r["lim"][st]["limit_key"] != r["d"]]
        sys_invisible = [e for e in per_err if e[st]["kat_limits_preserved"]]
        sys_inv_dangerous = [e for e in sys_invisible if e[st]["n_targets_wrong_limit"] > 0]
        summ[st] = dict(n_circuits=len(rows), single_target_dangerous=len(single_dangerous),
                        single_target_dangerous_by_stage={s: sum(1 for r in single_dangerous if r["stage"] == s)
                                                          for s in STAGES},
                        systematic_errors=len(per_err), systematic_kat_invisible=len(sys_invisible),
                        systematic_kat_invisible_and_dangerous=len(sys_inv_dangerous),
                        min_lead_dangerous=min([r["lim"][st]["lead"] for r in single_dangerous], default=None))
    out = dict(purpose="pre-freeze screen of one-stage-constant-wrong compile errors (decides the registered defence)",
               error_model="stage s uses [m]C_s instead of C_s (m = 2..10); buggy compiler = compile_hdirect rules",
               n_circuits=len(rows), unmodified_constants_reproduce_compile_public=same,
               audit=dict(tool="w10_tools/referee/circuit_audit.audit_qasm_text (tol 1e-9)",
                          alarms=sum(not r["audit_ok"] for r in rows), circuits=len(rows),
                          min_tvd_true=min(r["tvd_true"] for r in rows),
                          n_implementing_another_key_exactly=sum(r["implements_other_key_exactly"] for r in rows)),
               settings=SETS, summary=summ, per_error=per_err,
               decision=("REGISTER the pre-submission referee delivery audit (exact noiseless law vs sealed key, also on "
                         "the transpiled ISA circuits) as a MANDATORY gate step: one-stage-wrong errors that keep the KATs "
                         "can make rule S converge to a wrong key"),
               note="per-key lists are in KEY order 1..10; no file IDs; laws key-indexed",
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s0b_stage_errors.json"))
    for st in SETS:
        print(st, summ[st], flush=True)
    print("audit alarms", out["audit"], "| same as compiler", same, "| sec", out["sec"])


if __name__ == "__main__":
    main()
