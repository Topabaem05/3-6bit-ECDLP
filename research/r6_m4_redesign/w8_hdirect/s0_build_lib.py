"""s0_build_lib.py -- OFFLINE construction of the table-keyed H-direct block library used by compile_hdirect.py.

Sources (read-only):
  * W4's verified W1a block cache  ../w4_eval/out/lib_w1a_cache.json  (layout T5: 10 nonzero translations x 24
    register placements = 240 full-domain L-direct blocks; the b-stages of H-direct and the a3 fallback of W4).
  * W1c R-variant a-stage blocks   ../w1c_reachable/blocks/R_ma4_a{0..3}_T5_rq*.json  (78 blocks: a0..a2 x 24
    placements, a3 x 6 placements; exact only on the reachable domain, SPEC section 8).
  These are exactly the two dictionaries W4's compile_stage_blocks('H-direct', 'T5', Q, 4, 4) reads.
Output: lib/lib_hdirect_T5_by_table.json  entries[table][domain][placement]
          table     = 't0,...,t10'  EC translation images of the lexicographic labels 0..10 (11 ints)
          domain    = 'full' (exact on all 32 basis states, completion of 11..15 stored) or the sorted
                      lexicographic labels of the register support on which the block is exact ('l1,l2,...')
          placement = 'q0,q1,q2,q3' (register_qubits: local qubit of register bit j)
        Each entry: ops, cz, cz_depth, ops_sha256, verified_max_abs_dev, and for 'full' completion_c0/completion_c1.
        NO point coordinates, NO multiple index k, NO '[k]G' names, NO stage names, NO W1a/W1c inverse-of fields.
        lib/lib_provenance_offline.json  -- table/domain/placement -> source file / cache index / constant point.
                                            NOT read by the compiler.
        lib/LIB_SHA256                   -- sha256 of the library (pinned in compile_hdirect.py).
Every block is re-verified here with w8lib.full_unitary (own kron-product builder):
  full blocks on all 32 basis states (one global phase, used labels exact, 11..15 among themselves);
  domain blocks on their 2|D| domain columns (one global phase).  Also checks that every W1c domain equals the
  reachable domain D_k computed from G (referee-side formula) and that the D_k chain is the one the compiler derives.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s0_build_lib.py
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w8lib as L  # noqa: E402

SRC_W1A = os.path.join(L.R6, "w4_eval", "out", "lib_w1a_cache.json")
SRC_W1C = sorted(glob.glob(os.path.join(L.R6, "w1c_reachable", "blocks", "R_ma4_a*_T5_rq*.json")))
OUT = os.path.join(HERE, "lib", "lib_hdirect_T5_by_table.json")
PROV = os.path.join(HERE, "lib", "lib_provenance_offline.json")


def main():
    entries, prov = {}, {}
    worst_full = worst_dom = 0.0
    n_full = n_dom = 0
    # ---------------- W1a full-domain blocks (T5)
    raw = json.load(open(SRC_W1A))
    for idx, b in enumerate(raw):
        if b["layout"] != "T5":
            continue
        assert b["control"] == L.CONTROL and b["frame_in"] == list(range(16)) and b["frame_out"] == list(range(16))
        ops = L.to_ops(b["ops"])
        assert L.native_ok(ops) and L.edges_ok(ops)
        C = tuple(b["constant"]["point"])
        table = L.v_table(C)                       # offline only: from the block's own constant
        rq = list(b["register_qubits"])
        U = L.full_unitary(ops)
        t0, t1 = L.extract_completion(U, L.CONTROL, rq)
        assert t0[:11] == list(range(11)) and t1[:11] == table, idx
        chk = L.check_full(U, table, t0[11:], t1[11:], L.CONTROL, rq)
        assert chk["ok"], (idx, chk)
        worst_full = max(worst_full, chk["max_abs_dev"])
        tk, pk = ",".join(map(str, table)), ",".join(map(str, rq))
        oj = [list(o) for o in b["ops"]]
        e = dict(ops=oj, cz=L.cz_count(ops), cz_depth=L.cz_depth(ops), completion_c0=t0[11:], completion_c1=t1[11:],
                 ops_sha256=L.sha256_bytes(json.dumps(oj).encode()), verified_max_abs_dev=chk["max_abs_dev"])
        assert e["cz"] == b["cz"] and e["cz_depth"] == b["cz_depth"]
        slot = entries.setdefault(tk, {}).setdefault("full", {})
        assert pk not in slot
        slot[pk] = e
        prov.setdefault(tk, {}).setdefault("full", {})[pk] = dict(source="w4_eval/out/lib_w1a_cache.json",
                                                                  index=idx, point=list(C), w1a_cid=b.get("w1a_cid"),
                                                                  w1a_inverse_of=b.get("w1a_inverse_of"))
        n_full += 1
    assert n_full == 240 and len(entries) == 10 and all(len(v["full"]) == 24 for v in entries.values())
    # ---------------- W1c R-variant a-stage blocks (m_a = 4, T5)
    dom_ref = L.v_reachable_domains(4)
    for f in SRC_W1C:
        b = json.load(open(f))
        assert b["layout"] == "T5" and int(b["m_a"]) == 4 and b["control"] == L.CONTROL
        assert b["frame_in"] == list(range(16)) and b["frame_out"] == list(range(16))
        k = int(b["stage"][1:])
        dom = sorted(int(x) for x in b["domain"])
        assert dom == dom_ref[k], (f, dom, dom_ref[k])
        ops = L.to_ops(b["ops"])
        assert L.native_ok(ops) and L.edges_ok(ops)
        C = tuple(b["constant"]["point"])
        assert C == L.v_mul(2 ** (3 - k), L.G)           # offline consistency of the W1c stage constant
        table = L.v_table(C)
        rq = list(b["register_qubits"])
        U = L.full_unitary(ops)
        chk = L.check_domain(U, table, dom, L.CONTROL, rq)
        assert chk["ok"], (f, chk)
        worst_dom = max(worst_dom, chk["max_abs_dev"])
        tk, dk, pk = ",".join(map(str, table)), ",".join(map(str, dom)), ",".join(map(str, rq))
        oj = [list(o) for o in b["ops"]]
        e = dict(ops=oj, cz=L.cz_count(ops), cz_depth=L.cz_depth(ops),
                 ops_sha256=L.sha256_bytes(json.dumps(oj).encode()), verified_max_abs_dev=chk["max_abs_dev"])
        assert e["cz"] == b["cz"]
        slot = entries[tk].setdefault(dk, {})
        assert pk not in slot
        slot[pk] = e
        prov[tk].setdefault(dk, {})[pk] = dict(source=os.path.relpath(f, L.R6), point=list(C), stage=b["stage"],
                                              m_a=4)
        n_dom += 1
    assert n_dom == 78, n_dom
    lib = dict(
        format="R6/W8 table-keyed H-direct block library v1",
        layout="T5", control=L.CONTROL, edges=sorted(L.T5_EDGES), frames="identity (lexicographic) in and out",
        key=("entries[table][domain][placement]; table = 't0,...,t10' (EC translation images of lexicographic labels "
             "0..10); domain = 'full' (exact on all 32 basis states, SPEC section 2) or sorted register labels "
             "'l1,l2,...' (exact only on those inputs, SPEC section 8); placement = register_qubits 'q0,q1,q2,q3'"),
        completion_note="labels 11..15 are never populated; full blocks carry their completion (images of 11..15 "
                        "for control 0 / 1); domain blocks are unconstrained outside their domain",
        sources=dict(w1a_cache=dict(file="research/r6_m4_redesign/w4_eval/out/lib_w1a_cache.json",
                                    sha256=L.sha256_file(SRC_W1A)),
                     w1c_blocks=dict(files=len(SRC_W1C), pattern="research/r6_m4_redesign/w1c_reachable/blocks/"
                                                                 "R_ma4_a*_T5_rq*.json",
                                     sha256_of_sorted_concatenation=L.sha256_bytes(
                                         b"".join(open(f, "rb").read() for f in SRC_W1C)))),
        n_blocks_full=n_full, n_blocks_domain=n_dom, max_abs_dev_full=worst_full, max_abs_dev_domain=worst_dom,
        entries={tk: {dk: entries[tk][dk] for dk in sorted(entries[tk])} for tk in sorted(entries)},
    )
    with open(OUT, "w") as fh:
        json.dump(lib, fh, indent=0)
    sha = L.sha256_file(OUT)
    with open(os.path.join(HERE, "lib", "LIB_SHA256"), "w") as fh:
        fh.write(sha + "\n")
    L.dumpj(dict(note="OFFLINE provenance only; compile_hdirect.py never opens this file.", library_sha256=sha,
                 entries=prov), PROV)
    # leak self-check of the library text: no coordinates / names / multiples
    txt = json.dumps(lib["entries"])
    bad = [s for s in ("point", "G\"", "]G", "constant", "stage", "inverse", "w1a", "w1c", "m_a", "multiple", "name")
           if s in txt]
    print("full blocks", n_full, "domain blocks", n_dom, "max dev full", worst_full, "domain", worst_dom)
    print("domain keys", sorted({dk for tk in entries for dk in entries[tk] if dk != "full"}))
    print("forbidden substrings in library entries:", bad)
    print("sha256", sha)


if __name__ == "__main__":
    main()
