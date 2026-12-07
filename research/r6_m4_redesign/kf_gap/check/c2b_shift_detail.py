"""c2b_shift_detail.py -- per-key f-maximisers under single-register record shifts / negations (exact, no sampling).
(u, v) -> (u, a v + b) or (a u + b, v) applied with probability eps.  Prints mu(e) for e = 1..10, KAT-blindness and kappa.
Usage: python -I -B c2b_shift_detail.py out/c2b_shift_detail.json"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import clib as C  # noqa: E402
import c2_exact_scan as X  # noqa: E402

rs = C.MyRuleS()
out = {}
for setting in ("K-median", "K-good", "K-layered", "K-median-x1.5"):
    P = C.laws_keyed_from_w8(setting) if setting == "K-median-x1.5" else C.laws(setting)[0]
    rows = []
    for reg in ("v", "u"):
        for a in (1, 15, 3, 5):
            for b in range(16):
                if a == 1 and b == 0:
                    continue
                cm = C.cellmap_general((lambda u, v, a=a, b=b: (u, a * v + b)) if reg == "v" else
                                       (lambda u, v, a=a, b=b: (a * u + b, v)))
                for eps in (0.6, 0.7, 0.8, 0.9, 1.0):
                    Ef = (1 - eps) * (P @ rs.f.T) + eps * (C.push(P, cm) @ rs.f.T)
                    mask = X.maximiser_masks(Ef[None])
                    an = X.analyse(mask)
                    mu = [[int(j + 1) for j in np.where(mask[0, e])[0]] for e in range(10)]
                    rows.append(dict(map=f"{reg}<-{a}{reg}+{b}", eps=eps, mu=mu, kat_blind=bool(an["kat_blind"][0]),
                                     kappa=[int(x) for x in an["kappa"][0]],
                                     n_wrong_unique=int(sum(1 for e in range(10) if mu[e] != [e + 1] and (e + 1) not in mu[e]))))
    out[setting] = rows
    good = [r for r in rows if r["kat_blind"] and max(r["kappa"]) > 0]
    print(setting, "rows", len(rows), "kat_blind & kappa>0:", len(good))
    for r in sorted(good, key=lambda r: -sum(r["kappa"]))[:8]:
        print("   ", r["map"], r["eps"], "mu", r["mu"], "kappa", r["kappa"])
    eps1 = [r for r in rows if r["eps"] == 1.0 and r["map"].startswith("v<-1v")]
    for r in eps1:
        print("    eps=1", r["map"], "wrong", r["n_wrong_unique"], "kat_blind", r["kat_blind"], "kappa", r["kappa"])
with open(sys.argv[1], "w") as fh:
    json.dump(out, fh)
