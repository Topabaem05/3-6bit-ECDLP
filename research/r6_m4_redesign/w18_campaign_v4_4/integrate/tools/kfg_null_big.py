"""kfg_null_big.py -- KF-G v4.4 honest false-STOP at scale (simulation only): T tables per honest SPEC KF law, N = 8192.
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B kfg_null_big.py [T]   Output: ../out/kfg_null_big.json"""
import json, os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import kfg_eval as E
def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    t0 = time.time(); rng = np.random.default_rng(424242); H = E.honest_laws(); out = {}
    for s, P in H.items():
        le = E.log_e_v44(E.tables(P, 8192, T, rng))
        out[s] = dict(tables=T, alarms=int((le >= E.THR).sum()), logE_max=float(le.max()), logE_q999=float(np.quantile(le, 0.999)))
        print(s, out[s], round(time.time() - t0, 1), flush=True)
    tot = sum(v["tables"] for v in out.values())
    res = dict(per_law=out, total_tables=tot, total_alarms=sum(v["alarms"] for v in out.values()), threshold=E.THR,
               wilson_upper95_zero_alarms=3.0 / tot)
    json.dump(res, open(os.path.join(os.path.dirname(HERE), "out", "kfg_null_big.json"), "w"), indent=1, sort_keys=True)
    print(res["total_tables"], res["total_alarms"], res["wilson_upper95_zero_alarms"])
if __name__ == "__main__":
    main()
