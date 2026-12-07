"""p2b_reference.py -- two classical reference channels built from the exact base laws (out/p2_base_laws.npz):

 (a) COPY (the F1b channel moved to OUR geometry): with prob eps the b-record copies the a-record (v := u), i.e.
       Q_eps(u, v) = (1 - eps) Q(u, v) + eps * Q_a(u) * 1[v = u].
     Not a hardware mechanism of this circuit (no physical path copies four record bits); it shows how far the
     physical mechanisms of p2 are from the F1b law, and what the delivered KF can see of such a law.
 (b) DRIFT within a job: a 50/50 mixture over shots of two noise settings (each shot i.i.d. from the mixture).
     A mixture of two noisy laws of the same circuit; for KF it is a mixture of (near-)product laws.
Metrics as in p2 (class-(ii) margin per key, wrong-key advantage, KF / KF0 MI, n1*MI, KF key advantage).
Output: out/p2b_reference.json, out/p2b_reference_laws.npz.  Run: python -I p2b_reference.py
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402
import p2_laws as Q2  # noqa: E402

EPS = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3]
DRIFT = [("K-good", "K-median-x2.5"), ("K-median", "K-median-x2"), ("K-median", "K-mcm5"), ("K-good", "K-mcm5")]


def copy_law(L, eps):
    L = np.asarray(L, float).reshape(16, 16)
    C = np.zeros((16, 16))
    pa = L.sum(1)
    C[np.arange(16), np.arange(16)] = pa
    return (1 - eps) * L + eps * C


def metrics(rs, laws):
    per = []
    for d in range(1, 11):
        L = laws[d]
        m, j = rs.margins(L.ravel(), d)
        wa, wk = Q2.wrong_adv(rs, L, d)
        per.append(dict(key=d, margin=m, competitor=j, f_maximiser=P.f_maximiser(rs, L), wrong_adv=wa,
                        wrong_adv_key=wk, MI=P.mi(L)))
    w = min(per, key=lambda r: r["margin"])
    wa = max(per, key=lambda r: r["wrong_adv"])
    out = dict(summary=dict(min_margin=w["margin"], min_margin_key=w["key"], min_margin_competitor=w["competitor"],
                            n_negative=int(sum(r["margin"] < 0 for r in per)), max_wrong_adv=wa["wrong_adv"],
                            max_wrong_adv_true_key=wa["key"], max_wrong_adv_wrong_key=wa["wrong_adv_key"],
                            KAT2_margin=per[1]["margin"], KAT3_margin=per[2]["margin"]),
               per_key_in_key_order=per)
    for v in ("KF", "KF0"):
        out[v] = Q2.kf_metrics(rs, laws[v], 0.0)
    return out


def main():
    rs, _ = P.import_rule()
    B = np.load(os.path.join(HERE, "out", "p2_base_laws.npz"))

    def base(s):
        d = {k: B[f"base|{s}|key{k}"] for k in range(1, 11)}
        d["KF"] = B[f"base|{s}|KF"]
        d["KF0"] = B[f"base|{s}|KF0"]
        return d

    res = dict(copy=[], drift=[])
    laws_out = {}
    b = base("K-median")
    for eps in EPS:
        laws = {k: copy_law(v, eps) for k, v in b.items()}
        r = metrics(rs, laws)
        r.update(name=f"copy|eps={eps:g}", setting="K-median")
        res["copy"].append(r)
        for k, v in laws.items():
            laws_out[f"copy|eps={eps:g}|{k if isinstance(k, str) else 'key%d' % k}"] = v
        s = r["summary"]
        print(f"copy eps={eps:<6g} min {s['min_margin']:+.4f} (k{s['min_margin_key']}->{s['min_margin_competitor']}) "
              f"neg {s['n_negative']} wadv {s['max_wrong_adv']:+.4f} ({s['max_wrong_adv_true_key']}->"
              f"{s['max_wrong_adv_wrong_key']}) | KF MI {r['KF']['MI']:.2e} n1I {r['KF']['n1_MI']:.2f} "
              f"adv {r['KF']['key_adv']:+.2e}/{r['KF']['key_adv_key']} | KF0 MI {r['KF0']['MI']:.2e}", flush=True)
    for s1, s2 in DRIFT:
        a, c = base(s1), base(s2)
        laws = {k: 0.5 * a[k] + 0.5 * c[k] for k in a}
        r = metrics(rs, laws)
        r.update(name=f"drift|{s1}+{s2}")
        res["drift"].append(r)
        for k, v in laws.items():
            laws_out[f"drift|{s1}+{s2}|{k if isinstance(k, str) else 'key%d' % k}"] = v
        s = r["summary"]
        print(f"drift {s1}+{s2}: min {s['min_margin']:+.4f} neg {s['n_negative']} | KF MI {r['KF']['MI']:.2e} "
              f"n1I {r['KF']['n1_MI']:.3f} adv {r['KF']['key_adv']:+.2e} | KF0 MI {r['KF0']['MI']:.2e}", flush=True)
    with open(os.path.join(HERE, "out", "p2b_reference.json"), "w") as f:
        json.dump(res, f, indent=1)
    np.savez_compressed(os.path.join(HERE, "out", "p2b_reference_laws.npz"), **laws_out)


if __name__ == "__main__":
    main()
