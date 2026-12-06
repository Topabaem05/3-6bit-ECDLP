"""s7_resources.py -- resource table per delivered file: CZ, CZ depth, sx/x count, duration (dmsim ASAP, K-median and
K-slow timings), compared with W4's evaluated L-direct / T5 / (4,4) and H-direct / T5 / (4,4) circuits of the same key.
Outputs: referee_sealed/s7_resources_by_id.json (per ID, with key), out/s7_resources.json (per key and ranges only;
         the per-ID CZ counts would partition the keys, so they are not placed in out/)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_resources.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
import dmsim  # noqa: E402

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
W4OPS = os.path.join(L.R6, "w4_eval", "circuits", "ops")


def duration_us(ops, setting):
    p = L.SETTINGS[setting]
    nz = dmsim.Noise(e1=0.0, e2=0.0, e_ro=0.0, T1=p["T1"], T2=p["T2"], t1q=p["t1q"], t2q=p["t2q"], t_meas=p["t_meas"],
                     t_ff=p["t_ff"])
    sim = dmsim.BranchDM(nz).run_ops(ops)
    return max(sim.time) * 1e6


def res(ops):
    return dict(cz=L.cz_count(ops), cz_depth=L.cz_depth(ops), n_sx_x=L.n_sx_x(ops),
                duration_us_K_median=duration_us(ops, "K-median"), duration_us_K_slow=duration_us(ops, "K-slow"))


def main():
    by_id = {}
    by_key = {}
    for cid, info in sorted(SEALED["circuits"].items()):
        k = info["key"]
        ops = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        r = res(ops)
        r["stage_cz"] = [s["cz"] for s in info["stages"]]
        r["role"] = info["role"]
        r["key"] = k
        by_id[cid] = r
        if info["role"] == "target":
            w4l = L.to_ops(json.load(open(os.path.join(W4OPS, f"L-direct_T5_m44_d{k}.json")))["ops"])
            w4h = L.to_ops(json.load(open(os.path.join(W4OPS, f"H-direct_T5_m44_d{k}.json")))["ops"])
            by_key[k] = dict(W6b=dict((kk, v) for kk, v in r.items() if kk not in ("role", "key")),
                             W4_L_direct=res(w4l), W4_H_direct=res(w4h),
                             identical_to_W4_L_direct=L.ops_exact_equal(ops, w4l))
            print(k, r["cz"], r["cz_depth"], f"{r['duration_us_K_median']:.2f}", "| W4 L", by_key[k]["W4_L_direct"]["cz"],
                  "| H", by_key[k]["W4_H_direct"]["cz"], by_key[k]["W4_H_direct"]["cz_depth"],
                  f"{by_key[k]['W4_H_direct']['duration_us_K_median']:.2f}", flush=True)

    def rng(src, f):
        v = [by_key[k][src][f] for k in by_key]
        return [min(v), max(v)]
    ranges = {src: {f: rng(src, f) for f in ("cz", "cz_depth", "n_sx_x", "duration_us_K_median", "duration_us_K_slow")}
              for src in ("W6b", "W4_L_direct", "W4_H_direct")}
    L.dumpj(dict(warning="REFEREE ONLY", by_id=by_id), os.path.join(HERE, "referee_sealed", "s7_resources_by_id.json"))
    L.dumpj(dict(by_key={str(k): v for k, v in sorted(by_key.items())}, ranges=ranges,
                 all_identical_to_W4_L_direct=all(v["identical_to_W4_L_direct"] for v in by_key.values()),
                 note="KAT files are op-identical to the targets of the same key (k = 3, 2)."),
            os.path.join(HERE, "out", "s7_resources.json"))
    print(json.dumps(ranges, indent=1))


if __name__ == "__main__":
    main()
