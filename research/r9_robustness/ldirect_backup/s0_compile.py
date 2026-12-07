"""s0_compile.py -- per-KEY circuits of both designs from the pinned coordinate-only compilers, checked against the
delivered bundles as an UNLABELLED MULTISET (in memory), noiseless exactness, resources and stage timing.

L-direct: w6_ldirect/compile_strict.py (the L-direct table-keyed compiler; all 8 stages W1a full-domain blocks).
H-direct: w8_hdirect/compile_hdirect.py (comparison design).
Only the coordinates of Q = [d]G (own EC code) are passed.  The delivered ops files (w8_hdirect/ldirect/ops/*.json,
w8_hdirect/ops/*.json) are hashed and compared as sorted multisets; no file ID is associated with any key and no
referee_sealed/ directory is opened.
Output: out/s0_compile.json (KEY order / aggregates only), out/circuits_by_key.json (ops of the per-KEY circuits;
operator/referee-side, never give to an analyst).
Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I -B s0_compile.py
"""
import sys

sys.dont_write_bytecode = True
import glob  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402

L8 = LD.L8


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def delivered_multiset(pattern):
    hs = []
    for f in sorted(glob.glob(pattern)):
        with open(f) as fh:
            o = json.load(fh)
        hs.append(h(LD.ops_canon(L8.to_ops(o["ops"]))))
    return sorted(hs), len(hs)


def main():
    t0 = time.time()
    res = dict(note="KEY order d = 1..10; no file IDs", compilers={})
    circ = {}
    km, ks = L8.SETTINGS["K-median"], L8.SETTINGS["K-slow"]
    for des, name in (("L", "L-direct"), ("H", "H-direct")):
        comp = {d: LD.compile_key(des, d) for d in LD.KEYS}
        ops = {d: comp[d]["ops"] for d in LD.KEYS}
        circ[des] = {f"d{d}": L8.ops_json(ops[d]) for d in LD.KEYS}
        # noiseless exactness vs the ideal Fejer law of the key
        tvd = []
        for d in LD.KEYS:
            P = L8.p256_to_uv(L8.sv_p256(ops[d]))
            tvd.append(L8.tvd(P, L8.fejer_joint(d)))
        # stage structure / timing
        stage_cz = [[s["cz"] for s in comp[d]["stages"]] for d in LD.KEYS]
        mt = np.array([LD.meas_times(ops[d], km)[0] + [LD.meas_times(ops[d], km)[1]] for d in LD.KEYS])
        dur_slow = [LD.meas_times(ops[d], ks)[1] / 1e3 for d in LD.KEYS]
        # multiset comparison with the delivered bundle (targets 10 + KATs k = 2, 3 [+ KF for H-direct])
        mine = [h(LD.ops_canon(ops[d])) for d in LD.KEYS] + [h(LD.ops_canon(ops[k])) for k in LD.KAT_KEYS]
        if des == "L":
            dl, n = delivered_multiset(os.path.join(LD.W8, "ldirect", "ops", "*.json"))
            ms_eq = sorted(mine) == dl
            src = "w8_hdirect/ldirect/ops/*.json (X1 re-delivery of W6b, 10 targets + 2 KATs)"
        else:
            kf_ops, _ = LD.KB.build_kf()
            mine_kf = mine + [h(LD.ops_canon(kf_ops))]
            dl, n = delivered_multiset(os.path.join(LD.W8, "ops", "*.json"))
            ms_eq = sorted(mine_kf) == dl
            src = "w8_hdirect/ops/*.json (X1 delivery, 10 targets + 2 KATs + KF)"
        res["compilers"][name] = dict(
            compiler=("w6_ldirect/compile_strict.py" if des == "L" else "w8_hdirect/compile_hdirect.py"),
            library_sha256=comp[1]["library_sha256"],
            delivered_multiset_equal=bool(ms_eq), delivered_files=n, delivered_source=src,
            noiseless_tvd_max=float(max(tvd)), noiseless_tvd_by_key=tvd,
            cz_by_key=[L8.cz_count(ops[d]) for d in LD.KEYS], cz_depth_by_key=[L8.cz_depth(ops[d]) for d in LD.KEYS],
            stage_cz_by_key=stage_cz, stage_cz_mean=np.mean(stage_cz, 0).round(2).tolist(),
            meas_time_ns_K_median_mean=mt[:, :-1].mean(0).round(1).tolist(),
            meas_time_ns_K_median_min=mt[:, :-1].min(0).round(1).tolist(),
            meas_time_ns_K_median_max=mt[:, :-1].max(0).round(1).tolist(),
            duration_us_K_median=dict(min=float(mt[:, -1].min() / 1e3), max=float(mt[:, -1].max() / 1e3),
                                      mean=float(mt[:, -1].mean() / 1e3)),
            duration_us_K_slow=dict(min=float(min(dur_slow)), max=float(max(dur_slow))),
            register_qubits_by_key=[comp[d]["register_qubits"] for d in LD.KEYS])
        print(name, "multiset equal", ms_eq, "files", n, "TVD max", max(tvd), "CZ", res["compilers"][name]["cz_by_key"],
              "dur", res["compilers"][name]["duration_us_K_median"], flush=True)
        assert ms_eq and max(tvd) < 1e-12
    LD.dumpj(circ, os.path.join(LD.OUT, "circuits_by_key.json"))
    res["sec"] = round(time.time() - t0, 1)
    LD.dumpj(res, os.path.join(LD.OUT, "s0_compile.json"))
    print("done", res["sec"], "s")


if __name__ == "__main__":
    main()
