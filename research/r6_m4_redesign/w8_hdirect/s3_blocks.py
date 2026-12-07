"""s3_blocks.py -- H1 block exactness: cut every stage block out of the DELIVERED QASM3 files and verify it by two
code paths, plus mutation tests (must be rejected) and positive controls.

Expected behaviour (referee side, key read from referee_sealed/; own EC arithmetic): Q = [d]G, stage constants
[8,4,2,1]G / [8,4,2,1]Q, lexicographic frames.  Placement: inferred from the blocks (all 24 tried), must be unique.
  b-stage blocks: SPEC section 2 on ALL 32 basis states with one global phase (labels 11..15 among themselves).
  a-stage blocks: SPEC section 8 on the reachable-domain columns 2|D_k| (D_k from G by the referee formula), one
                  global phase; other columns unconstrained.
Path 1: own unitary (w8lib.full_unitary: product of dense kron-built gate matrices), column check.
Path 2: mqt.qcec 3.12 (construction and alternating checkers run separately; simulation / ZX off; no permutation
        elision; with ancillary qubits qcec's alternating checker falls back to the construction checker -- qcec
        prints a warning -- so for a-stage blocks both entries are construction-checker results), against an own reference circuit built from multi-controlled-X transpositions (verified classically
        on all 32 basis states before use):
          b-stage: block  vs  REF(full 32-state permutation; completion of 11..15 = the one stored with the library
                   block, i.e. the CLAIMED completion), full-space equivalence;
          a-stage: (ENC ; block)  vs  (ENC ; REF) with the register qubits beyond the first log2|D_k| bits declared
                   ANCILLARY (input |0>) in both circuits.  ENC is a classical permutation that maps the
                   2^j ancilla-free inputs onto the domain labels, so qcec checks exactly the domain columns, with one
                   global phase (qcec semantics verified in this script on small cases: relative phases on the
                   ancilla-free subspace are detected, changes outside it are ignored).
Mutations (each must be rejected by BOTH paths): delete first CZ; rz(0.3) on a register qubit whose bit varies among
the expected outputs (relative phase);
rz(0.3) on the control; x on a register qubit appended (wrong label); checked against the WRONG constant
(C + G for a-stages, C + Q... i.e. the next point for b-stages); CZ on a non-edge pair (layout check, path 1).
Positive controls (must PASS): append cz;cz on an edge; prepend cz(3,4) to an a-stage block (acts only on labels
12..15, outside every domain) -- the same insertion makes a b-stage block FAIL (phases on 12..15 must equal the
global phase in the full check), which shows the domain restriction is really applied.
KF blocks: identity on the register + virtual kick on the control, all 32 basis states (path 1 + qcec vs a
reference made of the kick alone).
Outputs: out/s3_blocks.json (aggregates; per-file rows only by role and sorted, no key)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_blocks.py
"""
import itertools
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kf_build as K  # noqa: E402
import w8lib as L  # noqa: E402

OK = {"equivalent", "equivalent_up_to_global_phase"}
LIB = json.load(open(os.path.join(HERE, "lib", "lib_hdirect_T5_by_table.json")))
COMP_BY_SHA = {}
for _tk, _slot in LIB["entries"].items():
    for _dk, _pl in _slot.items():
        for _pk, _e in _pl.items():
            COMP_BY_SHA.setdefault(_e["ops_sha256"], []).append((_tk, _dk, _pk, _e))


# ------------------------------------------------------------------ reference circuits
def transposition_gates(x, y, n=5):
    """Classical reversible gates swapping basis states x <-> y (others fixed)."""
    D = x ^ y
    p = (D & -D).bit_length() - 1
    if (x >> p) & 1:
        x, y = y, x
    V = [("cx", p, q) for q in range(n) if q != p and (D >> q) & 1]
    pol = [("x", q) for q in range(n) if q != p and not (x >> q) & 1]
    return V + pol + [("mcx", [q for q in range(n) if q != p], p)] + pol + V[::-1]


def perm_gates(perm, n=5):
    """|j> -> |perm[j]>: every cycle (c0 -> c1 -> ... -> c_{m-1} -> c0) as the transpositions (c0 c1), (c0 c2), ...,
    (c0 c_{m-1}) applied in this time order."""
    gates = []
    seen = set()
    for s in range(1 << n):
        if s in seen or perm[s] == s:
            seen.add(s)
            continue
        cyc = [s]
        while perm[cyc[-1]] != s:
            cyc.append(perm[cyc[-1]])
        seen.update(cyc)
        for j in range(1, len(cyc)):
            gates += transposition_gates(cyc[0], cyc[j], n)
    return gates


def classical_apply(gates, s):
    for g in gates:
        if g[0] == "x":
            s ^= 1 << g[1]
        elif g[0] == "cx":
            if (s >> g[1]) & 1:
                s ^= 1 << g[2]
        elif g[0] == "mcx":
            if all((s >> c) & 1 for c in g[1]):
                s ^= 1 << g[2]
    return s


def perm_gates_checked(perm):
    g = perm_gates(perm)
    assert [classical_apply(g, s) for s in range(32)] == list(perm), "reference construction failed"
    return g


def qk(ops_or_gates, n=5):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(n)
    for o in ops_or_gates:
        k = o[0]
        if k == "rz":
            qc.rz(float(o[2]), o[1])
        elif k == "sx":
            qc.sx(o[1])
        elif k == "x":
            qc.x(o[1])
        elif k == "cz":
            qc.cz(o[1], o[2])
        elif k == "cx":
            qc.cx(o[1], o[2])
        elif k == "mcx":
            qc.mcx(o[1], o[2])
        else:
            raise ValueError(o)
    return qc


def qcec_check(qa, qb, ancillary=()):
    from mqt.core.plugins.qiskit import qiskit_to_mqt
    from mqt.qcec import verify
    out = {}
    for m, kw in (("construction", dict(run_construction_checker=True, run_alternating_checker=False)),
                  ("alternating", dict(run_construction_checker=False, run_alternating_checker=True))):
        a, b = qiskit_to_mqt(qa), qiskit_to_mqt(qb)
        for q in ancillary:
            a.set_circuit_qubit_ancillary(q)
            b.set_circuit_qubit_ancillary(q)
        r = verify(a, b, run_simulation_checker=False, run_zx_checker=False, elide_permutations=False,
                   reconstruct_swaps=False, timeout=120.0, **kw)
        out[m] = str(r.equivalence).split(".")[-1]
    return out


def qcec_ok(r):
    return all(v in OK for v in r.values())


def full_perm32(tab0_16, tab1_16, rq):
    perm = [0] * 32
    for c, tab in ((0, tab0_16), (1, tab1_16)):
        for f in range(16):
            perm[L.basis_index(c, f, L.CONTROL, rq)] = L.basis_index(c, tab[f], L.CONTROL, rq)
    assert sorted(perm) == list(range(32))
    return perm


def encoder_perm(domain, rq):
    """Register permutation x -> label: x < 2^j (high register bits 0) -> sorted(domain)[x]; others -> the remaining
    labels in increasing order.  Control unchanged."""
    dom = sorted(domain)
    nb = len(dom).bit_length() - 1
    assert 2 ** nb == len(dom)
    rest = [l for l in range(16) if l not in dom]
    img = {}
    others = [x for x in range(16) if x >= 2 ** nb]
    for x in range(2 ** nb):
        img[x] = dom[x]
    for x, l in zip(others, rest):
        img[x] = l
    tab = [img[x] for x in range(16)]
    return full_perm32(tab, tab, rq), nb


def path2_b(block_ops, table11, comp0, comp1, rq):
    perm = full_perm32(list(range(11)) + list(comp0), list(table11) + list(comp1), rq)
    ref = perm_gates_checked(perm)
    return qcec_check(qk(block_ops), qk(ref))


def path2_a(block_ops, table11, domain, rq):
    enc_perm, nb = encoder_perm(domain, rq)
    enc = perm_gates_checked(enc_perm)
    ref_perm = full_perm32(list(range(16)), list(table11) + list(range(11, 16)), rq)
    ref = perm_gates_checked(ref_perm)
    anc = [rq[j] for j in range(nb, 4)]
    return qcec_check(qk(enc + list(block_ops)), qk(enc + ref), ancillary=anc)


def qcec_semantics_selftest():
    """Small cases fixing the qcec ancillary semantics used for the a-stage path."""
    from qiskit import QuantumCircuit

    def mk(f):
        q = QuantumCircuit(3)
        f(q)
        return q
    I = mk(lambda q: q.id(0))
    cases = {
        "cz(0,2) vs I, anc 2 (acts only outside |anc=0>): expect equivalent": (mk(lambda q: q.cz(0, 2)), [2], True),
        "z(0) vs I, anc 2 (relative phase inside): expect NOT": (mk(lambda q: q.z(0)), [2], False),
        "x(2) vs I, anc 2 (output differs): expect NOT": (mk(lambda q: q.x(2)), [2], False),
        "rz(0.3) on 1 vs I, anc 2: expect NOT": (mk(lambda q: q.rz(0.3, 1)), [2], False),
        "-I vs I: expect equivalent up to global phase": (mk(lambda q: (q.x(0), q.z(0), q.x(0), q.z(0))), [2], True),
        "cz(0,2) vs I, no ancilla: expect NOT": (mk(lambda q: q.cz(0, 2)), [], False),
    }
    out = {}
    for nm, (c, anc, exp) in cases.items():
        r = qcec_check(I, c, anc)
        out[nm] = dict(result=r, as_expected=(qcec_ok(r) == exp))
    return out


# ------------------------------------------------------------------ path 1 with placement inference
def path1(block_ops, stage, table11, domain, comp_claim=None):
    """Returns dict(passing_placements, max_abs_dev at the passing placement, ...)."""
    U = L.full_unitary(block_ops)
    passing = []
    best = None
    for rq in itertools.permutations([0, 2, 3, 4]):
        rq = list(rq)
        if stage.startswith("a"):
            r = L.check_domain(U, table11, domain, L.CONTROL, rq)
        else:
            t0, t1 = L.extract_completion(U, L.CONTROL, rq)
            if -1 in t0[11:] or -1 in t1[11:]:
                continue
            r = L.check_full(U, table11, t0[11:], t1[11:], L.CONTROL, rq)
        if r["ok"]:
            passing.append(rq)
            best = r
    return dict(passing=passing, dev=(best["max_abs_dev"] if best else None),
                native=L.native_ok(block_ops), edges=L.edges_ok(block_ops))


def main():
    t0 = time.time()
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    out = dict(qcec_semantics_selftest=qcec_semantics_selftest())
    assert all(v["as_expected"] for v in out["qcec_semantics_selftest"].values()), out["qcec_semantics_selftest"]
    doms = L.v_reachable_domains(4)
    rows = []
    worst = {"a": 0.0, "b": 0.0}
    template_problems = 0
    mut_rows = []
    pos_rows = []
    kf_rows = []
    sample_files = []
    for cid in sorted(sealed["circuits"]):
        info = sealed["circuits"][cid]
        ops, _ = L.load_qasm_ops(os.path.join(HERE, info["qasm"]))
        stages, prob = L.cut_stages(ops)
        template_problems += len(prob)
        if info["role"] == "kf":
            for s, st in enumerate(stages):
                al = K.kf_alphas()[0][s] if s < 4 else K.kf_alphas()[1][s - 4]
                U = L.full_unitary(st["ops"])
                V = L.gate_matrix(("rz", L.CONTROL, al)).conj().T @ U
                ph = V[0, 0] / abs(V[0, 0])
                dev = float(np.abs(V - ph * np.eye(32)).max())
                q2 = qcec_check(qk(st["ops"]), qk([("rz", L.CONTROL, al)]))
                kf_rows.append(dict(stage=st["stage"], own_dev=dev, own_ok=dev < 1e-9, qcec=q2, qcec_ok=qcec_ok(q2),
                                    cz=L.cz_count(st["ops"]), edges=L.edges_ok(st["ops"]),
                                    native=L.native_ok(st["ops"])))
            continue
        Q = tuple(info["Q"])
        consts = L.v_stage_points(Q)
        file_ok = True
        # placement of the file = the placements that make ALL 8 blocks exact (b-blocks fix it uniquely; the a0
        # block alone, exact on 2 columns only, is compatible with several placements)
        p1s = []
        for s, st in enumerate(stages):
            p1s.append(path1(st["ops"], st["stage"], L.v_table(consts[s]), doms[s] if s < 4 else None))
        common = set(map(tuple, p1s[0]["passing"]))
        for p in p1s[1:]:
            common &= set(map(tuple, p["passing"]))
        placements = set(common)
        file_rq = list(list(common)[0]) if len(common) == 1 else None
        for s, st in enumerate(stages):
            stage = st["stage"]
            table = L.v_table(consts[s])
            dom = doms[s] if s < 4 else None
            p1 = p1s[s]
            sha = L.sha256_bytes(json.dumps(L.ops_json(st["ops"])).encode())
            claim = [c for c in COMP_BY_SHA.get(sha, [])]
            rq = file_rq
            if rq is not None:
                U_ = L.full_unitary(st["ops"])
                if stage.startswith("a"):
                    p1 = dict(p1, dev=L.check_domain(U_, table, dom, L.CONTROL, rq)["max_abs_dev"])
                else:
                    t0_, t1_ = L.extract_completion(U_, L.CONTROL, rq)
                    p1 = dict(p1, dev=L.check_full(U_, table, t0_[11:], t1_[11:], L.CONTROL, rq)["max_abs_dev"])
            if stage.startswith("b"):
                ent = [c for c in claim if c[1] == "full"]
                e = ent[0][3] if ent else None
                q2 = path2_b(st["ops"], table, e["completion_c0"], e["completion_c1"], rq) if (e and rq) else {}
            else:
                q2 = path2_a(st["ops"], table, dom, rq) if rq else {}
            ok = bool(rq is not None and list(rq) in p1["passing"] and p1["native"] and p1["edges"] and q2
                      and qcec_ok(q2))
            file_ok &= ok
            worst[stage[0]] = max(worst[stage[0]], p1["dev"] or 1.0)
            rows.append(dict(role=info["role"], stage=stage, n_passing_placements=len(p1["passing"]),
                             own_dev=p1["dev"], qcec=q2, both_paths_ok=ok, cz=L.cz_count(st["ops"]),
                             domain_size=(len(dom) if dom else 32 // 2), library_claim_found=bool(claim)))
            # ---------- mutations / positive controls on the first two target files
            if info["role"] == "target" and len(sample_files) <= 2 and rq:
                if cid not in sample_files:
                    sample_files.append(cid)
                if len(sample_files) > 2:
                    continue
                blk = st["ops"]
                wrong_C = L.v_add(consts[s], L.G if s < 4 else Q)
                wtab = L.v_table(wrong_C)
                first_cz = next(i for i, o in enumerate(blk) if o[0] == "cz")
                # register bit whose value differs among the expected output labels (a register-qubit rz is a
                # relative phase only then; e.g. for a0 both outputs, labels 0 and 10, have bit 0 = 0)
                outs = sorted({table[l] if c else l for c in (0, 1) for l in (dom if dom else range(11))})
                jvar = next(j for j in range(4) if len({(l >> j) & 1 for l in outs}) == 2)
                muts = {
                    "delete_first_cz": blk[:first_cz] + blk[first_cz + 1:],
                    "rz0.3_register_qubit": blk + [("rz", rq[jvar], 0.3)],
                    "rz0.3_control": blk + [("rz", L.CONTROL, 0.3)],
                    "x_register_qubit_appended": blk + [("x", rq[1])],
                    "wrong_constant": blk,
                    "cz_off_edge": blk + [("cz", 0, 2), ("cz", 0, 2)],
                }
                for mn, mops in muts.items():
                    tab = wtab if mn == "wrong_constant" else table
                    U = L.full_unitary(mops)
                    if stage.startswith("a"):
                        r1 = L.check_domain(U, tab, dom, L.CONTROL, rq)
                        own_rej = not (r1["ok"] and L.edges_ok(mops))
                        q = path2_a(mops, tab, dom, rq) if mn != "cz_off_edge" else {"layout": "n/a"}
                    else:
                        t0_, t1_ = L.extract_completion(U, L.CONTROL, rq)
                        if -1 in t0_[11:] or -1 in t1_[11:] or not all(x >= 11 for x in t0_[11:] + t1_[11:]):
                            own_rej = True
                        else:
                            r1 = L.check_full(U, tab, t0_[11:], t1_[11:], L.CONTROL, rq)
                            own_rej = not (r1["ok"] and L.edges_ok(mops))
                        e = [c for c in claim if c[1] == "full"][0][3]
                        q = path2_b(mops, tab, e["completion_c0"], e["completion_c1"], rq) \
                            if mn != "cz_off_edge" else {"layout": "n/a"}
                    qrej = (not qcec_ok(q)) if mn != "cz_off_edge" else None
                    mut_rows.append(dict(stage=stage, mutation=mn, own_rejected=bool(own_rej), qcec=q,
                                         qcec_rejected=qrej,
                                         rejected_by_both=bool(own_rej and (qrej is None or qrej))))
                # positive controls
                pc = {"append_cz_cz_on_edge": blk + [("cz", 3, 4), ("cz", 3, 4)],
                      "prepend_cz34": [("cz", 3, 4)] + blk}
                for pn, pops in pc.items():
                    U = L.full_unitary(pops)
                    if stage.startswith("a"):
                        own_pass = L.check_domain(U, table, dom, L.CONTROL, rq)["ok"]
                        q = path2_a(pops, table, dom, rq)
                    else:
                        t0_, t1_ = L.extract_completion(U, L.CONTROL, rq)
                        e = [c for c in claim if c[1] == "full"][0][3]
                        own_pass = L.check_full(U, table, e["completion_c0"], e["completion_c1"], L.CONTROL,
                                                rq)["ok"]
                        q = path2_b(pops, table, e["completion_c0"], e["completion_c1"], rq)
                    expected = True if (pn == "append_cz_cz_on_edge" or stage.startswith("a")) else False
                    pos_rows.append(dict(stage=stage, control=pn, expected_pass=expected, own_pass=bool(own_pass),
                                         qcec=q, qcec_pass=qcec_ok(q),
                                         as_expected=bool(own_pass == expected and qcec_ok(q) == expected)))
        rows_file_ok = file_ok and len(placements) == 1 and list(list(placements)[0]) == info.get("register_qubits")
        rows.append(dict(role=info["role"], file_summary=True, all_blocks_ok=bool(rows_file_ok),
                         placement_unique_and_equal_compiler=len(placements) == 1 and
                         list(list(placements)[0]) == info.get("register_qubits")))
        print(info["role"], "file ok", rows_file_ok, flush=True)
    blk_rows = [r for r in rows if not r.get("file_summary")]
    out.update(
        n_files_oracle=sum(1 for r in rows if r.get("file_summary")),
        n_blocks=len(blk_rows), n_blocks_a=sum(1 for r in blk_rows if r["stage"].startswith("a")),
        n_blocks_b=sum(1 for r in blk_rows if r["stage"].startswith("b")),
        blocks_both_paths_ok=sum(1 for r in blk_rows if r["both_paths_ok"]),
        files_all_ok=sum(1 for r in rows if r.get("file_summary") and r["all_blocks_ok"]),
        template_problems=template_problems,
        max_own_dev_a_domain=worst["a"], max_own_dev_b_full=worst["b"],
        qcec_results_count={str(k): v for k, v in _count([tuple(sorted(r["qcec"].items())) for r in blk_rows]).items()},
        placement_inference_unique_per_file=all(r["placement_unique_and_equal_compiler"] for r in rows
                                                if r.get("file_summary")),
        blocks_with_several_compatible_placements=sorted({(r["stage"], r["n_passing_placements"]) for r in blk_rows
                                                          if r["n_passing_placements"] != 1}),
        mutations=dict(n=len(mut_rows), rejected_by_both=sum(1 for r in mut_rows if r["rejected_by_both"]),
                       own_rejected=sum(1 for r in mut_rows if r["own_rejected"]),
                       qcec_rejected=sum(1 for r in mut_rows if r["qcec_rejected"]),
                       qcec_applicable=sum(1 for r in mut_rows if r["qcec_rejected"] is not None),
                       by_type={m: sum(1 for r in mut_rows if r["mutation"] == m and r["rejected_by_both"])
                                for m in sorted({r["mutation"] for r in mut_rows})}),
        positive_controls=dict(n=len(pos_rows), as_expected=sum(1 for r in pos_rows if r["as_expected"]),
                               rows=pos_rows),
        kf_blocks=dict(n=len(kf_rows), own_ok=sum(1 for r in kf_rows if r["own_ok"]),
                       qcec_ok=sum(1 for r in kf_rows if r["qcec_ok"]), max_own_dev=max(r["own_dev"] for r in kf_rows),
                       rows=kf_rows),
        block_rows_sorted_by_role_stage=sorted(blk_rows, key=lambda r: (r["role"], r["stage"], r["cz"])),
        mutation_rows=mut_rows, seconds=time.time() - t0)
    L.dumpj(out, os.path.join(HERE, "out", "s3_blocks.json"))
    print({k: out[k] for k in ("n_blocks", "blocks_both_paths_ok", "files_all_ok", "template_problems",
                               "max_own_dev_a_domain", "max_own_dev_b_full", "qcec_results_count",
                               "placement_inference_unique_per_file", "blocks_with_several_compatible_placements")})
    print("mutations", out["mutations"], "positive", out["positive_controls"]["n"],
          out["positive_controls"]["as_expected"], "kf", {k: out["kf_blocks"][k] for k in ("n", "own_ok", "qcec_ok")},
          "sec", round(out["seconds"], 1))


def _count(xs):
    d = {}
    for x in xs:
        d[x] = d.get(x, 0) + 1
    return d


if __name__ == "__main__":
    main()
