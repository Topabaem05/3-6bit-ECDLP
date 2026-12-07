"""s1_validate.py -- checker pre-checks (own code).
A  settings: own SPEC values == w8lib.SETTINGS == physlib.SETTINGS (3 settings used here; physlib all 9 for pre-job)
B  compiled per-key circuits (pinned compiler, keyed by Q) == delivered files, in memory only (counts printed, no IDs)
C  dmsim laws of own compiled circuits == w8 laws_dmsim.npz entries (matched in memory by minimal TVD; no mapping kept)
D  own Aer construction 'ck' vs dmsim on a readout/feed-forward-sensitive test circuit with strong noise,
   3 seeds far apart, plus negative controls 'wrong_post' and 'no_ff'
E  Aer seed handling: seed s vs s + 2**32 (is the seed reduced mod 2^32?), seed s vs s+1 (adjacent-seed overlap)
F  timing of one 100k-shot run of a real target circuit (K-median, key 5)
Run: python -I s1_validate.py [A,B,C,D,E,F]
"""
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402

OUT = os.environ.get("CK_OUT", os.path.join(HERE, "out", "s1_validate.json"))


def test_ops():
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    ops = [("x", 1), ("sx", 0), ("cz", 0, 1), ("measure", 1, ("ca", 0)), ("if", ("ca", 0), [("x", 1)])]
    ops += H + [("cz", 1, 2), ("sx", 2), ("cz", 1, 3)] + H
    ops += [("if", ("ca", 0), [("rz", 1, -math.pi / 2)])] + H
    ops += [("measure", 1, ("ca", 1)), ("if", ("ca", 1), [("x", 1)])]
    ops += [("x", 1), ("cz", 0, 1), ("sx", 3), ("cz", 3, 4)] + H
    ops += [("if", ("ca", 1), [("rz", 1, -math.pi / 2)]), ("if", ("ca", 0), [("rz", 1, -math.pi / 4)])] + H
    ops += [("measure", 1, ("ca", 2)), ("if", ("ca", 2), [("x", 1)])]
    ops += [("measure", 1, ("ca", 3)), ("if", ("ca", 3), [("x", 1)])]
    ops += [("sx", 0), ("measure", 0, ("cb", 0)), ("measure", 2, ("cb", 1)), ("measure", 4, ("cb", 2))]
    return ops


STRONG = dict(e2=0.03, e1=0.01, e_ro=0.3, T1=20e-6, T2=10e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


def main(parts):
    res = {}
    if os.path.exists(OUT):
        import json
        res = json.load(open(OUT))
    if "A" in parts:
        import w8lib
        sys.path.insert(0, os.path.join(K.R6, "kf_gap", "physics"))
        import physlib
        bad = []
        for s in K.SETS3:
            for k, v in K.SETTINGS[s].items():
                for name, ref in (("w8lib", w8lib.SETTINGS[s]), ("physlib", physlib.SETTINGS[s])):
                    if abs(ref[k] - v) > 1e-15 * max(1, abs(v)):
                        bad.append((s, k, name, v, ref[k]))
        res["A_settings"] = dict(mismatches=bad, settings=K.SETTINGS)
        print("A", bad)
    if "B" in parts or "C" in parts:
        ops = {d: K.compile_key(d) for d in range(1, 11)}
        m = K.manifest()
        delivered = []
        for c in m["circuits"]:
            p = os.path.join(K.W8, c["file"])
            assert K.sha256_file(p) == c["sha256"]
            delivered.append((c["role"], K.parse_qasm(p)))
        nb = {}
        keys_by_role = {}
        for role, o in delivered:
            hits = [d for d in ops if K.ops_equal(o, ops[d])]
            nb.setdefault(role, []).append(len(hits))
            if len(hits) == 1:
                keys_by_role.setdefault(role, set()).add(hits[0])
        res["B_identity"] = dict(n_exact_matches_per_file_by_role=nb,
                                 key_sets={r: sorted(v) for r, v in keys_by_role.items()},
                                 note="every delivered target/kat file equals exactly one compiled key circuit; "
                                      "kf matches none (key-free); no file ID recorded")
        print("B", res["B_identity"])
    if "C" in parts:
        Z = np.load(os.path.join(K.W8, "out", "laws_dmsim.npz"))
        kf = K.kf_ops()
        rows = []
        for s in K.SETS3:
            ref = [np.asarray(Z[k]) for k in Z.files if k.endswith("|" + s) or k.endswith(s) and "|" in k]
            if not ref:
                ref = [np.asarray(Z[k]) for k in Z.files if s in k.split("|")]
            for name, o in [(f"k{d}", ops[d]) for d in range(1, 11)] + [("kf", kf)]:
                t0 = time.time()
                P = K.dmsim_law(o, s)
                dt = time.time() - t0
                diffs = [float(np.abs(P - r.reshape(16, 16)).max()) for r in ref if r.size == 256]
                rows.append(dict(setting=s, circuit=name, min_maxabs_vs_w8_laws=min(diffs) if diffs else None,
                                 n_ref=len(diffs), seconds=round(dt, 2)))
                np.save(os.path.join(HERE, "out", "laws", f"{s}__{name}.npy"), P)
                print("C", s, name, rows[-1]["min_maxabs_vs_w8_laws"], round(dt, 1), flush=True)
        res["C_laws"] = rows
    if "D" in parts:
        ops = test_ops()
        P = K.dmsim_law(ops, STRONG)
        rows = []
        for variant, seeds, shots in (("ok", (11, 4_000_000_011, 9_000_000_011), 400_000),
                                      ("wrong_post", (21,), 400_000), ("no_ff", (31,), 400_000)):
            qc = K.build_aer(ops, STRONG, variant=variant)
            tot = np.zeros((16, 16), np.int64)
            for sd in seeds:
                t0 = time.time()
                C, md = K.aer_counts(qc, shots, sd)
                tot += C
                obs, q99, p = K.tvd_null_p(C, P, R=400, seed=sd % 1000)
                x2, df, pc = K.chi2_pooled(C, P)
                rows.append(dict(variant=variant, seed=sd, shots=shots, tvd=obs, null_q99=q99, null_p=p, chi2=x2,
                                 df=df, chi2_p=pc, seconds=round(time.time() - t0, 1),
                                 shot_branching=bool(md.get("shot_branching_enabled", False))))
                print("D", rows[-1], flush=True)
            if len(seeds) > 1:
                obs, q99, p = K.tvd_null_p(tot, P, R=400, seed=5)
                x2, df, pc = K.chi2_pooled(tot, P)
                rows.append(dict(variant=variant + "_pooled", shots=int(tot.sum()), tvd=obs, null_q99=q99, null_p=p,
                                 chi2=x2, df=df, chi2_p=pc))
                print("D", rows[-1], flush=True)
        res["D_aer_semantics"] = dict(strong=STRONG, rows=rows,
                                      exact_vs_noiseless_tvd=K.tvd(P, K.dmsim_law(ops, dict(STRONG, e2=0, e1=0, e_ro=0,
                                                                                          T1=1e9, T2=1e9))))
    if "E" in parts:
        ops = test_ops()
        qc = K.build_aer(ops, STRONG)
        a, _ = K.aer_counts(qc, 20000, 123)
        b, _ = K.aer_counts(qc, 20000, 123 + 2 ** 32)
        c, _ = K.aer_counts(qc, 20000, 124)
        d, _ = K.aer_counts(qc, 20000, 123 + 10 ** 9)
        res["E_seeds"] = dict(L1_s_vs_s_plus_2pow32=int(np.abs(a - b).sum()), L1_s_vs_s_plus_1=int(np.abs(a - c).sum()),
                              L1_s_vs_s_plus_1e9=int(np.abs(a - d).sum()))
        print("E", res["E_seeds"])
    if "F" in parts:
        o = K.compile_key(5)
        qc = K.build_aer(o, K.SETTINGS["K-median"])
        t0 = time.time()
        C, md = K.aer_counts(qc, 100_000, 77)
        res["F_timing"] = dict(shots=100_000, seconds=round(time.time() - t0, 2), n_instructions=len(qc.data),
                               shot_branching=bool(md.get("shot_branching_enabled", False)))
        print("F", res["F_timing"])
    K.dumpj(res, OUT)


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "out", "laws"), exist_ok=True)
    main(sys.argv[1].split(",") if len(sys.argv) > 1 else list("ABCDEF"))
