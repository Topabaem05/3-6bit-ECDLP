"""V-synth step 2: mqt.qcec equivalence check of every block against a reference circuit built here.

Reference = classical reversible circuit of multi-controlled X gates synthesised from the SPEC target
permutation (EC translation table + frames, computed with vs_lib).  For full-domain blocks the completion
on the unused labels is the one found by s1 (it is checked there to stay inside the unused labels); qcec then
proves block == reference up to ONE global phase on all 32 basis states, i.e. exactness and no relative phase.

R-variant blocks (SPEC section 8): both circuits are prefixed with a classical encoder V that maps
|c>|j>|0..0> (j < 2^k on register bits 0..k-1) to |c>|label D_k[j]>; register bits k..3 are declared
ancillary (input |0>) in qcec.  Equivalence then means: block and reference agree, with one global phase, on
exactly the 2|D_k| domain columns, and nothing is required elsewhere.

Output: out/qcec_check.json
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V  # noqa: E402
from qiskit import QuantumCircuit  # noqa: E402
from qiskit.quantum_info import Operator  # noqa: E402
import numpy as np  # noqa: E402
from mqt.core import load  # noqa: E402
from mqt import qcec  # noqa: E402

GOOD = {"equivalent", "equivalent_up_to_global_phase"}
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


# ---------------------------------------------------------------- reference synthesis
def perm_circuit(perm, n=5, qc=None):
    """Circuit with |x> -> |perm[x]> built from fully controlled X gates (Gray-path transpositions)."""
    if qc is None:
        qc = QuantumCircuit(n)
    seen = [False] * len(perm)

    def flip(g, t):
        ctr = [q for q in range(n) if q != t]
        neg = [q for q in ctr if not (g >> q) & 1]
        for q in neg:
            qc.x(q)
        qc.mcx(ctr, t)
        for q in neg:
            qc.x(q)

    def swap_states(a, b):
        path = [a]
        cur = a
        for t in range(n):
            if ((a ^ b) >> t) & 1:
                cur ^= 1 << t
                path.append(cur)
        steps = []
        for i in range(len(path) - 1):
            t = (path[i] ^ path[i + 1]).bit_length() - 1
            steps.append((path[i], t))
        seq = steps + steps[:-1][::-1]
        for g, t in seq:
            flip(g, t)

    for s in range(len(perm)):
        if seen[s] or perm[s] == s:
            seen[s] = True
            continue
        cyc = [s]
        seen[s] = True
        x = perm[s]
        while x != s:
            cyc.append(x)
            seen[x] = True
            x = perm[x]
        for j in range(1, len(cyc)):
            swap_states(cyc[0], cyc[j])
    return qc


def ops_circuit(ops, n=5, qc=None):
    if qc is None:
        qc = QuantumCircuit(n)
    for op in ops:
        if op[0] == "rz":
            qc.rz(float(op[2]), int(op[1]))
        elif op[0] == "sx":
            qc.sx(int(op[1]))
        elif op[0] == "x":
            qc.x(int(op[1]))
        elif op[0] == "cz":
            qc.cz(int(op[1]), int(op[2]))
        else:
            raise ValueError(op)
    return qc


def full_perm(C, control, rq, fin, fout, comp0, comp1):
    pi = V.translation(C)
    inv_out = [0] * 16
    for f, l in enumerate(fout):
        inv_out[l] = f
    perm = [0] * 32
    for x in range(32):
        c, f = V.split_index(x, control, rq)
        l = fin[f]
        if l <= 10:
            lp = pi[l] if c else l
        else:
            lp = (comp1 if c else comp0)[l - 11]
        perm[x] = V.basis_index(c, inv_out[lp], control, rq)
    assert sorted(perm) == list(range(32))
    return perm


def domain_perm(C, control, rq, D):
    """Permutation equal to the SPEC map on the domain columns, completed arbitrarily."""
    pi = V.translation(C)
    perm = [None] * 32
    used_out = set()
    for x in range(32):
        c, f = V.split_index(x, control, rq)
        if f in D:  # identity frames for R-variant blocks
            y = V.basis_index(c, pi[f] if c else f, control, rq)
            perm[x] = y
            used_out.add(y)
    free = [y for y in range(32) if y not in used_out]
    for x in range(32):
        if perm[x] is None:
            perm[x] = free.pop(0)
    return perm


def encoder_perm(control, rq, D):
    """|c>|j> -> |c>|D[j]| on the register (identity frames), completed arbitrarily."""
    D = sorted(D)
    m = {}
    for j, l in enumerate(D):
        m[j] = l
    rest_in = [f for f in range(16) if f not in m]
    rest_out = [f for f in range(16) if f not in m.values()]
    for a, b in zip(rest_in, rest_out):
        m[a] = b
    perm = [0] * 32
    for x in range(32):
        c, f = V.split_index(x, control, rq)
        perm[x] = V.basis_index(c, m[f], control, rq)
    return perm


def selftest_perm_circuit():
    rng = np.random.default_rng(7)
    worst = 0.0
    for _ in range(5):
        p = list(rng.permutation(32))
        qc = perm_circuit(p)
        U = Operator(qc).data
        P = np.zeros((32, 32))
        for x, y in enumerate(p):
            P[y, x] = 1
        worst = max(worst, float(np.max(np.abs(U - P))))
    return worst


CHECKERS = {
    # NOTE: qcec's simulation checker ignores the ancillary declaration in this setting and races the
    # definitive checkers (found while debugging: it returned not_equivalent for domain-exact R-blocks
    # while the construction and alternating checkers proved equivalence).  We therefore run the two
    # definitive (decision-diagram) checkers separately and require both to agree.
    "construction": dict(run_construction_checker=True, run_alternating_checker=False,
                         run_simulation_checker=False, run_zx_checker=False),
    "alternating": dict(run_construction_checker=False, run_alternating_checker=True,
                        run_simulation_checker=False, run_zx_checker=False),
}


def verify(qc1, qc2, ancillas=()):
    res = {}
    for name, kw in CHECKERS.items():
        a, b = load(qc1), load(qc2)
        for q in ancillas:
            a.set_circuit_qubit_ancillary(q)
            b.set_circuit_qubit_ancillary(q)
        r = qcec.verify(a, b, timeout=120.0, **kw)
        res[name] = str(r.equivalence).split(".")[-1]
    vals = set(res.values())
    if vals <= GOOD:
        return "equivalent_up_to_global_phase" if "equivalent_up_to_global_phase" in vals else "equivalent"
    if vals == {"not_equivalent"}:
        return "not_equivalent"
    return "disagree:" + json.dumps(res)





def main():
    t0 = time.time()
    s1 = json.load(open(os.path.join(OUT, "blocks_check.json")))
    out = {"selftest_perm_circuit_max_dev": selftest_perm_circuit(), "results": {}, "negative_controls": {}}
    print("perm_circuit selftest", out["selftest_perm_circuit_max_dev"])
    # ---------- full-domain blocks
    jobs = []
    for rel, r in s1["w1a"].items():
        jobs.append((rel, json.load(open(os.path.join(R6, rel))), r))
    for rel, r in s1["w1b_lconj"].items():
        jobs.append((rel, json.load(open(os.path.join(R6, rel))), r))
    counts = {}
    for rel, blk, r in jobs:
        perm = full_perm(V.as_point(blk["constant"]["point"]), blk["control"], blk["register_qubits"],
                         blk["frame_in"], blk["frame_out"], r["completion_c0"], r["completion_c1"])
        eq = verify(ops_circuit(blk["ops"]), perm_circuit(perm))
        out["results"][rel] = eq
        counts[eq] = counts.get(eq, 0) + 1
    print("full-domain W1a + W1b L-conj:", counts)
    # ---------- L-merged stage blocks (need completion per stage: recompute via s1-style check)
    cnt2 = {}
    for rel in s1["w1b_lmerged"]:
        blks = json.load(open(os.path.join(R6, rel)))
        res = []
        for blk in blks:
            U = V.unitary([tuple(o) for o in blk["ops"]])
            C = V.as_point(blk["constant"]["point"])
            sc = V.spec_check(U, C, blk["control"], blk["register_qubits"], blk["frame_in"], blk["frame_out"])
            comp0 = [sc["completion"][0][l] for l in range(11, 16)]
            comp1 = [sc["completion"][1][l] for l in range(11, 16)]
            perm = full_perm(C, blk["control"], blk["register_qubits"], blk["frame_in"], blk["frame_out"],
                             comp0, comp1)
            eq = verify(ops_circuit(blk["ops"]), perm_circuit(perm))
            res.append(eq)
            cnt2[eq] = cnt2.get(eq, 0) + 1
        out["results"][rel] = res
    print("L-merged stage blocks:", cnt2)
    # ---------- R-variant blocks
    cnt3 = {}
    for rel, r in s1["w1c"].items():
        blk = json.load(open(os.path.join(R6, rel)))
        ma, k = r["m_a"], r["stage"]
        D = V.domain_D(ma, k)  # own computation from G
        C = V.as_point(blk["constant"]["point"])
        ctl, rq = blk["control"], blk["register_qubits"]
        enc = perm_circuit(encoder_perm(ctl, rq, D))
        c1 = ops_circuit(blk["ops"], qc=enc.copy())
        c2 = perm_circuit(domain_perm(C, ctl, rq, set(D)), qc=enc.copy())
        anc = [rq[i] for i in range(k, 4)]
        eq = verify(c1, c2, anc)
        out["results"][rel] = eq
        cnt3[eq] = cnt3.get(eq, 0) + 1
    print("R-variant blocks:", cnt3)
    out["counts"] = {"full_domain": counts, "lmerged_stages": cnt2, "r_variant": cnt3}
    bad = [k for k, v in out["results"].items()
           if (isinstance(v, list) and any(e not in GOOD for e in v)) or (isinstance(v, str) and v not in GOOD)]
    out["not_equivalent_or_unknown"] = bad
    out["elapsed_s"] = time.time() - t0
    json.dump(out, open(os.path.join(OUT, "qcec_check.json"), "w"), indent=1)
    print("bad:", bad[:10], "elapsed", out["elapsed_s"])


if __name__ == "__main__":
    main()
