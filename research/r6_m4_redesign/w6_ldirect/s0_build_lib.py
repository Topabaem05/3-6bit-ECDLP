"""s0_build_lib.py -- OFFLINE construction of the table-keyed synthesis library used by compile_strict.py.

Input : W4's verified L-direct block cache ../w4_eval/out/lib_w1a_cache.json (480 W1a blocks; sha256 recorded),
        layout T5 only (240 blocks = 10 nonzero translations x 24 register assignments).
Output: lib/lib_ldirect_T5_by_table.json  -- entries keyed by the EC translation TABLE (11 lexicographic images,
        "t0,t1,...,t10"), then by register assignment "q0,q1,q2,q3".  Each entry: ops, cz, cz_depth,
        completion_c0 / completion_c1 (images of labels 11..15, extracted from the block's exact unitary),
        ops_sha256.  No point coordinates, no multiple index k, no '[k]G' names, no W1a inverse-of fields.
        lib/lib_provenance_offline.json -- table key -> W4 cache entry (point, W1a fields).  NOT read by the compiler.
        lib/LIB_SHA256 -- sha256 of the library file (pinned in compile_strict.py).
Every block is re-verified here on all 32 basis states with w6lib.own_unitary (one global phase, used labels exact,
labels 11..15 among themselves, CZ on T5 edges only, native gates only).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s0_build_lib.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

SRC = os.path.join(L.R6, "w4_eval", "out", "lib_w1a_cache.json")
OUT = os.path.join(HERE, "lib", "lib_ldirect_T5_by_table.json")
PROV = os.path.join(HERE, "lib", "lib_provenance_offline.json")


def main():
    src_sha = L.sha256_file(SRC)
    raw = json.load(open(SRC))
    entries = {}
    prov = {}
    worst = 0.0
    n = 0
    for idx, b in enumerate(raw):
        if b["layout"] != "T5":
            continue
        assert b["control"] == L.CONTROL and b["frame_in"] == list(range(16)) and b["frame_out"] == list(range(16))
        ops = L.to_ops(b["ops"])
        for o in ops:
            assert o[0] in L.NATIVE, o
            if o[0] == "cz":
                assert tuple(sorted(o[1:])) in L.T5_EDGES, o
        C = tuple(b["constant"]["point"])
        table = L.v_table(C)                      # offline: from the block's own constant point
        rq = list(b["register_qubits"])
        U = L.own_unitary(ops)
        t0, t1 = L.extract_completion(U, L.CONTROL, rq)
        full0 = list(range(11)) + t0[11:]
        full1 = table + t1[11:]
        chk = L.spec_check(U, full0, full1, L.CONTROL, rq)
        assert chk["ok"], (idx, chk)
        assert t1[:11] == table and t0[:11] == list(range(11)), idx
        worst = max(worst, chk["max_abs_dev"])
        key = ",".join(map(str, table))
        akey = ",".join(map(str, rq))
        ops_json = [list(o) for o in b["ops"]]
        e = dict(ops=ops_json, cz=L.cz_count(ops), cz_depth=L.cz_depth(ops), completion_c0=t0[11:],
                 completion_c1=t1[11:], ops_sha256=L.sha256_bytes(json.dumps(ops_json).encode()),
                 verified_max_abs_dev=chk["max_abs_dev"])
        assert e["cz"] == b["cz"] and e["cz_depth"] == b["cz_depth"]
        entries.setdefault(key, {})
        assert akey not in entries[key]
        entries[key][akey] = e
        prov.setdefault(key, {})[akey] = dict(w4_cache_index=idx, point=list(C), w1a_method=b.get("w1a_method"),
                                               w1a_cid=b.get("w1a_cid"), w1a_origin=b.get("w1a_origin"),
                                               w1a_inverse_of=b.get("w1a_inverse_of"))
        n += 1
    assert n == 240 and len(entries) == 10 and all(len(v) == 24 for v in entries.values())
    lib = dict(
        format="R6/W6b table-keyed L-direct block library v1",
        layout="T5", control=L.CONTROL, edges=sorted(L.T5_EDGES), frames="identity (lexicographic)",
        key="EC translation table on lexicographic labels 0..10 ('t0,...,t10'), then register assignment 'q0,q1,q2,q3'",
        completion_note="labels 11..15 are never populated; each block carries its own completion (SPEC section 2), "
                        "completion_c0/c1 = images of 11..15 for control 0/1",
        source=dict(file="research/r6_m4_redesign/w4_eval/out/lib_w1a_cache.json", sha256=src_sha,
                    origin="W1a lowered candidates via W4 lib_w1a() (best per constant, layout, assignment)"),
        n_blocks=n, max_abs_dev=worst,
        entries={k: entries[k] for k in sorted(entries)},
    )
    with open(OUT, "w") as fh:
        json.dump(lib, fh, indent=0, sort_keys=False)
    sha = L.sha256_file(OUT)
    with open(os.path.join(HERE, "lib", "LIB_SHA256"), "w") as fh:
        fh.write(sha + "\n")
    L.dumpj(dict(note="OFFLINE provenance only; compile_strict.py never opens this file.", library_sha256=sha,
                 entries=prov), PROV)
    print("blocks", n, "tables", len(entries), "max dev", worst, "sha256", sha)


if __name__ == "__main__":
    main()
