"""V-synth step 3: negative (and positive) controls for both verification paths.

Each mutation is applied to an in-memory copy of a real producer block; the expected verdict is listed.
Both paths must give the expected verdict: path A = own builder + SPEC check (s1), path B = mqt.qcec (s2).
Output: out/negative_controls.json
"""
import copy
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vs_lib as V  # noqa: E402
import s1_check_blocks as S1  # noqa: E402
import s2_qcec as S2  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def h_ops(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def cx_ops(a, b):
    return h_ops(b) + [("cz", a, b)] + h_ops(b)


def swap_ops(a, b):
    return cx_ops(a, b) + cx_ops(b, a) + cx_ops(a, b)


def path_a(blk, point, domain=None, identity=True):
    r = S1.check_block(blk, expect_point=point, identity_frames=identity, domain=domain)
    return r["ok"], r.get("max_abs_dev"), r["problems"][:3]


def path_b(blk, point, comp, domain=None, k=None):
    probs, _, _ = V.check_ops([tuple(o) for o in blk["ops"]], blk["layout"])
    names = {o[0] for o in blk["ops"]}
    if not names <= {"rz", "sx", "x", "cz"}:
        return "rejected (non-native, not loadable as native circuit)"
    ctl, rq = blk["control"], blk["register_qubits"]
    if domain is None:
        perm = S2.full_perm(point, ctl, rq, blk["frame_in"], blk["frame_out"], comp[0], comp[1])
        eq = S2.verify(S2.ops_circuit(blk["ops"]), S2.perm_circuit(perm))
    else:
        D = sorted(domain)
        enc = S2.perm_circuit(S2.encoder_perm(ctl, rq, D))
        c1 = S2.ops_circuit(blk["ops"], qc=enc.copy())
        c2 = S2.perm_circuit(S2.domain_perm(point, ctl, rq, set(D)), qc=enc.copy())
        eq = S2.verify(c1, c2, [rq[i] for i in range(k, 4)])
    if probs:
        eq += " | edge/native problems: " + "; ".join(probs[:2])
    return eq


def main():
    s1 = json.load(open(os.path.join(OUT, "blocks_check.json")))
    rows = []

    def record(name, expect_ok, a, b):
        a_ok = a[0]
        b_ok = b.startswith("equivalent") and "problems" not in b
        rows.append({"control": name, "expected": "accept" if expect_ok else "reject",
                     "path_A_builder": {"accepted": a_ok, "dev": a[1], "problems": a[2]},
                     "path_B_qcec": b,
                     "both_as_expected": (a_ok == expect_ok) and (b_ok == expect_ok)})

    # ---------------- full-domain targets
    targets = [("w1a_direct/blocks/block_k1_T5.json", 1), ("w1a_direct/blocks/common_path5/block_k2.json", 2),
               ("w1b_conj/blocks/lconj_T5_C5.json", 5)]
    for rel, k in targets:
        blk0 = json.load(open(os.path.join(R6, rel)))
        P = V.mul(k, V.G)
        comp = (s1["w1a"].get(rel) or s1["w1b_lconj"].get(rel))
        comp = (comp["completion_c0"], comp["completion_c1"])
        ctl, rq = blk0["control"], blk0["register_qubits"]
        record(f"{rel}: unmodified", True, path_a(blk0, P), path_b(blk0, P, comp))
        # M1 delete first cz
        b = copy.deepcopy(blk0)
        i = next(j for j, o in enumerate(b["ops"]) if o[0] == "cz")
        del b["ops"][i]
        b["cz"] -= 1
        b["cz_depth"] = V.check_ops([tuple(o) for o in b["ops"]], b["layout"])[2]
        record(f"{rel}: delete one cz", False, path_a(b, P), path_b(b, P, comp))
        # M2 relative phase rz(0.1) on a register qubit
        b = copy.deepcopy(blk0)
        b["ops"].append(["rz", rq[1], 0.1])
        record(f"{rel}: append rz(0.1) on register qubit", False, path_a(b, P), path_b(b, P, comp))
        # M3 relative phase on control
        b = copy.deepcopy(blk0)
        b["ops"].append(["rz", ctl, 0.1])
        record(f"{rel}: append rz(0.1) on control", False, path_a(b, P), path_b(b, P, comp))
        # M3b phase that is global on all used labels? rz(2pi) = -I global phase -> must be accepted
        b = copy.deepcopy(blk0)
        b["ops"].append(["rz", rq[2], 2 * math.pi])
        record(f"{rel}: append rz(2pi) (pure global phase)", True, path_a(b, P), path_b(b, P, comp))
        # M4 swap two register_qubits entries in the metadata
        b = copy.deepcopy(blk0)
        b["register_qubits"] = [rq[1], rq[0], rq[2], rq[3]]
        record(f"{rel}: register_qubits order swapped", False, path_a(b, P), path_b(b, P, comp))
        # M5 wrong constant
        P2 = V.mul(k % 10 + 1, V.G)
        b = copy.deepcopy(blk0)
        b["constant"]["point"] = list(P2)
        record(f"{rel}: wrong constant [{k % 10 + 1}]G", False, path_a(b, P2), path_b(b, P2, comp))
        # M6 net SWAP left over between two register qubits on an edge
        edge = next(tuple(e) for e in V.EDGES[blk0["layout"]] if ctl not in e)
        b = copy.deepcopy(blk0)
        b["ops"] += [list(o) for o in swap_ops(*edge)]
        b["cz"] += 3
        b["cz_depth"] = V.check_ops([tuple(o) for o in b["ops"]], b["layout"])[2]
        record(f"{rel}: trailing SWAP{edge} (net placement change)", False, path_a(b, P), path_b(b, P, comp))
        # M7 cz on a non-edge (equivalent-looking): replace first cz pair with a non-edge pair
        b = copy.deepcopy(blk0)
        non = next((a, c) for a in range(5) for c in range(a + 1, 5) if frozenset((a, c)) not in V.EDGES[b["layout"]])
        b["ops"].append(["cz", non[0], non[1]])
        b["ops"].append(["cz", non[0], non[1]])  # identity pair: unitary unchanged, edge rule broken
        b["cz"] += 2
        b["cz_depth"] = V.check_ops([tuple(o) for o in b["ops"]], b["layout"])[2]
        record(f"{rel}: cz pair on non-edge {non} (unitary unchanged)", False, path_a(b, P), path_b(b, P, comp))
        # M8 non-native gate
        b = copy.deepcopy(blk0)
        b["ops"].insert(0, ["h", 0])
        b["ops"].insert(1, ["h", 0])
        record(f"{rel}: non-native h pair", False, path_a(b, P), path_b(b, P, comp))
        # M9 wrong cz field
        b = copy.deepcopy(blk0)
        b["cz"] += 1
        a = path_a(b, P)
        rows.append({"control": f"{rel}: cz field off by one (metadata only; qcec not applicable)",
                     "expected": "reject", "path_A_builder": {"accepted": a[0], "dev": a[1], "problems": a[2]},
                     "path_B_qcec": "n/a", "both_as_expected": not a[0]})

    # ---------------- L-merged frame-chain control
    rel = "w1b_conj/blocks/lmerged_T5_m22_d3.json"
    blks = json.load(open(os.path.join(R6, rel)))
    b = copy.deepcopy(blks[2])
    fi = b["frame_in"]
    b["frame_in"] = fi[1:] + fi[:1]
    P = V.as_point(b["constant"]["point"])
    sc_ok = S1.check_block(b, expect_point=P, identity_frames=False)["ok"]
    rows.append({"control": f"{rel}: stage b0 frame_in rotated by one", "expected": "reject",
                 "path_A_builder": {"accepted": sc_ok}, "path_B_qcec": "n/a",
                 "both_as_expected": not sc_ok})

    # ---------------- R-variant targets
    rtargets = [("w1c_reachable/blocks/R_ma4_a3_T5_rq0234.json", 4, 3),
                ("w1c_reachable/blocks/R_ma3_a2_path5_rq0143.json", 3, 2),
                ("w1c_reachable/blocks/R_ma2_a0_T5_rq0234.json", 2, 0)]
    for rel, ma, k in rtargets:
        blk0 = json.load(open(os.path.join(R6, rel)))
        P = V.a_constant(ma, k)
        D = set(V.domain_D(ma, k))
        rq, ctl = blk0["register_qubits"], blk0["control"]
        record(f"{rel}: unmodified (domain {sorted(D)})", True, path_a(blk0, P, D), path_b(blk0, P, None, D, k))
        b = copy.deepcopy(blk0)
        i = next(j for j, o in enumerate(b["ops"]) if o[0] == "cz")
        del b["ops"][i]
        b["cz"] -= 1
        b["cz_depth"] = V.check_ops([tuple(o) for o in b["ops"]], b["layout"])[2]
        record(f"{rel}: delete one cz", False, path_a(b, P, D), path_b(b, P, None, D, k))
        b = copy.deepcopy(blk0)
        b["ops"].append(["rz", ctl, 0.1])
        record(f"{rel}: rz(0.1) on control (relative phase on domain)", False, path_a(b, P, D),
               path_b(b, P, None, D, k))
        # phase acting only outside the domain must be ACCEPTED (section 8 semantics):
        # prepend rz on a register bit that is 0 for every domain label (if one exists)
        zero_bits = [i for i in range(4) if all(((l >> i) & 1) == 0 for l in D)]
        if zero_bits:
            b = copy.deepcopy(blk0)
            b["ops"].insert(0, ["rz", rq[zero_bits[0]], 0.7])
            record(f"{rel}: prepend rz(0.7) on register bit {zero_bits[0]} (zero on all domain labels)", True,
                   path_a(b, P, D), path_b(b, P, None, D, k))
            ok_full = S1.check_block(b, expect_point=P, identity_frames=True, domain=None)["ok"]
            rows.append({"control": f"{rel}: same mutated block checked against the FULL domain",
                         "expected": "reject", "path_A_builder": {"accepted": ok_full}, "path_B_qcec": "n/a",
                         "both_as_expected": not ok_full})
        # larger domain (next m_a with same constant) — block is not required there; report verdict
        if k + 1 <= ma:  # m_a+1, k+1 has the same constant and a superset domain
            D2 = set(V.domain_D(ma + 1, k + 1)) if ma + 1 <= 5 else None
            if D2 is not None and D2 != D:
                a = path_a(blk0, P, D2)
                rows.append({"control": f"{rel}: checked on the larger domain D_{k+1}(m_a={ma + 1})={sorted(D2)}",
                             "expected": "informational", "path_A_builder": {"accepted": a[0], "dev": a[1]},
                             "path_B_qcec": "n/a", "both_as_expected": True})

    # ---------------- synthetic unitaries for the dc / completion logic of spec_check
    C = V.mul(3, V.G)
    pi = V.translation(C)
    ctl, rq = 1, [0, 2, 3, 4]

    def perm_unitary(mapping, phases=None):
        U = np.zeros((32, 32), dtype=complex)
        for x in range(32):
            c, f = V.split_index(x, ctl, rq)
            fp = mapping(c, f)
            U[V.basis_index(c, fp, ctl, rq), x] = 1 if phases is None else phases(c, f)
        return U

    def good(c, f):
        if f <= 10:
            return pi[f] if c else f
        return f
    syn = []
    syn.append(("correct permutation, identity completion", True, perm_unitary(good)))
    syn.append(("completion 11<->12 at c=0 and 13->14->15->13 at c=1", True,
                perm_unitary(lambda c, f: ({11: 12, 12: 11}.get(f, good(c, f)) if c == 0
                                           else {13: 14, 14: 15, 15: 13}.get(f, good(c, f))))))
    syn.append(("dc state 11 swapped with used label 0 at c=0", False,
                perm_unitary(lambda c, f: ({11: 0, 0: 11}.get(f, f) if c == 0 else good(c, f)))))
    syn.append(("phase i only on dc column (c=1, label 12)", False,
                perm_unitary(good, lambda c, f: 1j if (c == 1 and f == 12) else 1)))
    syn.append(("global phase e^{0.4i} on all columns", True,
                perm_unitary(good, lambda c, f: np.exp(0.4j))))
    for name, exp, U in syn:
        r = V.spec_check(U, C, ctl, rq, list(range(16)), list(range(16)))
        rows.append({"control": "synthetic: " + name, "expected": "accept" if exp else "reject",
                     "path_A_builder": {"accepted": r["ok"], "dev": r["max_abs_dev"], "problems": r["problems"]},
                     "path_B_qcec": "n/a", "both_as_expected": r["ok"] == exp})

    allok = all(r["both_as_expected"] for r in rows)
    json.dump({"all_as_expected": allok, "rows": rows}, open(os.path.join(OUT, "negative_controls.json"), "w"),
              indent=1, default=str)
    for r in rows:
        print(("OK " if r["both_as_expected"] else "XX ") + r["control"], "| A:", r["path_A_builder"]["accepted"],
              "| B:", r["path_B_qcec"])
    print("ALL AS EXPECTED:", allok)


if __name__ == "__main__":
    main()
