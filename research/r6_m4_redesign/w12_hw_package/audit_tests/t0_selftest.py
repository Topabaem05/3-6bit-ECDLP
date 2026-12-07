"""t0_selftest.py -- self tests of the audit-test machinery before it is used (no IDs in the output).

 1. synthetic heavy-hex graph: 156 qubits, 176 edges, max degree 3, connected, bipartite, contains the delivery T5
    edges; equal to the W5 fixture graph (independent construction, cross-check only).
 2. own QASM3 parser == qiskit.qasm3.loads (converted with from_qiskit) on the 13 delivered + 4 CAL files.
 3. own emitter round trip: parse(emit(parse(t))) == parse(t); the registered audit gives the same verdict on t and
    on emit(parse(t)).
 4. own exact law of every pinned circuit vs its expected law (key / KF product + KF formula / CAL pattern);
    registered audit on the delivered files: 13/13 ok.
 5. instrument distance: pinned vs itself = 0; target vs the other targets > tol (positive controls).
 6. pinned rule S v3: the noiseless population-limit key of every ideal key law is the key.
 7. the w8 compiler (pinned) reproduces every delivered target / KAT from (G, Q) exactly, and kf_build.build_kf()
    reproduces the delivered KF exactly (needed for compile-level fault injection).
Output: out/t0_selftest.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t0_selftest.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import common as C  # noqa: E402
import hwmodel as H  # noqa: E402
import isa_audit as A  # noqa: E402


def main():
    t0 = time.time()
    res = {}
    cfg = A.load_config()
    camp = C.campaign()
    # 1 graph
    E = H.heavy_hex_156()
    gp = H.graph_props(E)
    V5 = C.load_mod(os.path.join(C.W5, "w5lib.py"), "w5lib_w12")
    E5 = sorted(tuple(sorted(e)) for e in V5.heron_r2_like_edges())
    pinned_edges = [tuple(sorted((H.PINNED_PHYS[a], H.PINNED_PHYS[b]))) for a, b in H.T5_LOCAL_EDGES]
    res["graph"] = dict(gp, equal_to_w5_fixture=(E == E5), contains_delivery_t5=all(e in set(E) for e in pinned_edges),
                        n_t5_embeddings=len(H.t5_embeddings(E)))
    ok_graph = (gp["n"] == 156 and gp["edges"] == 176 and gp["max_degree"] == 3 and gp["connected"] and gp["bipartite"]
                and res["graph"]["contains_delivery_t5"])
    # 2 parser vs qiskit
    import qiskit.qasm3 as Q3
    truth = C.sealed_truth()
    texts = C.delivered_texts()
    cals = C.cal_texts()
    allt = dict(texts)
    allt.update(cals)
    nparse, nemit, nreg_same = 0, 0, 0
    reg = C.registered_audit()
    for cid, t in allt.items():
        p_own = A.parse_qasm3(t)
        p_q = A.from_qiskit(Q3.loads(t))
        nparse += A.programs_equal(p_own, p_q)
        em = A.emit_qasm3(p_own)
        nemit += A.programs_equal(A.parse_qasm3(em), p_own)
        if cid in truth:
            k = truth[cid]["key"]
            r1 = reg.audit_qasm_text(t, k)
            r2 = reg.audit_qasm_text(em, k)
            nreg_same += (r1["ok"] == r2["ok"] and abs(r1["tvd_nearest"] - r2["tvd_nearest"]) < 1e-13)
        else:
            nreg_same += 1
    res["parser"] = dict(n=len(allt), own_equals_qiskit_loader=nparse, emitter_roundtrip_exact=nemit,
                         registered_same_on_emitted=nreg_same)
    # 4 laws
    law_rows = []
    reg_ok = 0
    kf_formula_tvd = None
    for cid, t in texts.items():
        v = truth[cid]
        spec = dict(role=v["role"], key=v["key"])
        pin = A.PinnedRef(t, cfg, spec)
        if v["role"] in ("target", "kat"):
            dev = A.tvd(pin.law, A.ideal_key_law(v["key"]))
        else:
            dev = A.product_tvd(pin.law)
            KB = C.kf_builder()
            kf_formula_tvd = A.tvd(pin.law, np.asarray(KB.kf_ideal_law()).ravel())
        law_rows.append(dict(role=v["role"], key=v["key"], dev=dev))
        reg_ok += bool(reg.audit_qasm_text(t, v["key"])["ok"])
    cal_rows = []
    for name, t in cals.items():
        spec = dict(role="cal", pattern_cell=C.pattern_cell(camp["calibration"]["patterns"][name]))
        pin = A.PinnedRef(t, cfg, spec)
        cal_rows.append(dict(name=name, p_pattern=float(pin.law[spec["pattern_cell"]])))
    res["laws"] = dict(max_dev_target_kat=max(r["dev"] for r in law_rows if r["role"] != "kf"),
                       kf_product_tvd=[r["dev"] for r in law_rows if r["role"] == "kf"][0],
                       kf_vs_kf_build_formula_tvd=kf_formula_tvd,
                       cal_min_p_pattern=min(r["p_pattern"] for r in cal_rows),
                       registered_audit_delivered_ok=reg_ok, n=len(texts))
    # 5 instrument
    tg = sorted([(v["key"], cid) for cid, v in truth.items() if v["role"] == "target"])
    pins = {d: A.PinnedRef(texts[cid], cfg, dict(role="target", key=d)) for d, cid in tg}
    self_d = max(A.instrument_distance(p.inst, p.inst) for p in pins.values())
    cross = min(A.instrument_distance(pins[a].inst, pins[b].inst) for a in pins for b in pins if a < b)
    res["instrument"] = dict(self_distance_max=self_d, min_cross_distance_between_targets=cross)
    # 6 rule S limit
    rs = C.rule_s()
    lim_ok = sum(int(np.argmax(rs.f @ A.ideal_key_law(d))) + 1 == d for d in range(1, 11))
    res["rule_s_limit_key_of_ideal_laws_correct"] = lim_ok
    # 7 compiler reproduction
    CH = C.compiler()
    nrep = 0
    ntg = 0
    for cid, v in truth.items():
        if v["role"] in ("target", "kat"):
            ntg += 1
            ops = CH.compile_public(7, 2, 6, (1, 3), v["Q"])["ops"]
            nrep += A.programs_equal(A.parse_qasm3(CH.emit_qasm3(ops, CH.HEADER)), A.parse_qasm3(texts[cid]))
        elif v["role"] == "kf":
            KB = C.kf_builder()
            ops, _ = KB.build_kf()
            kf_same = A.programs_equal(A.parse_qasm3(CH.emit_qasm3(ops, CH.HEADER)), A.parse_qasm3(texts[cid]))
    res["compiler_reproduces"] = dict(targets_kats=nrep, n=ntg, kf=bool(kf_same))
    res["ok"] = bool(ok_graph and nparse == len(allt) and nemit == len(allt) and nreg_same == len(allt)
                     and res["laws"]["max_dev_target_kat"] < 1e-12 and res["laws"]["kf_product_tvd"] < 1e-12
                     and kf_formula_tvd < 1e-12 and res["laws"]["cal_min_p_pattern"] > 1 - 1e-12
                     and reg_ok == len(texts) and self_d < 1e-12 and cross > 1e-3 and lim_ok == 10
                     and nrep == ntg and kf_same)
    res["sec"] = round(time.time() - t0, 1)
    C.dumpj(res, os.path.join(C.OUT, "t0_selftest.json"))
    print({k: v for k, v in res.items()})


if __name__ == "__main__":
    main()
