"""c5_margins.py -- independent exact recomputation of the stress track's margin table (section 2) for the record-copy
families that can be written as record maps: copy_id (v <- u), copy_neg (v <- -u), copy_rev (v <- bitrev4(u)),
copy_mul2 (v <- 2u), copy_mul10 (v <- 10u).  Grid eps = 0, 0.0025, ..., 0.5 (as the stress track).
first_wrong : first eps where some key d is not a weak f-maximiser of its own noisy law
kat_loss    : first eps where key 2 or key 3 is not a weak f-maximiser of its own noisy law
window      : eps where some target d not in {2,3} has lost, while 2 and 3 still hold
Usage: python -I -B c5_margins.py out/c5_margins.json"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import clib as C  # noqa: E402


def bitrev4(u):
    return int(f"{u:04b}"[::-1], 2)


FAM = {"copy_id": lambda u: u, "copy_neg": lambda u: -u, "copy_rev": bitrev4, "copy_mul2": lambda u: 2 * u,
       "copy_mul10": lambda u: 10 * u}
EPS = np.round(np.arange(0, 0.50001, 0.0025), 4)


def main(outp):
    rs = C.MyRuleS()
    res = {}
    for setting in ("K-median", "K-layered", "K-median-x1.5", "K-good"):
        P = C.laws_keyed_from_w8(setting) if setting == "K-median-x1.5" else C.laws(setting)[0]
        res[setting] = {}
        for name, g in FAM.items():
            cm = C.cellmap_v_from_u(g)
            E0, E1 = P @ rs.f.T, C.push(P, cm) @ rs.f.T
            lost = np.zeros((len(EPS), 10), bool)
            attract = {}
            for i, e in enumerate(EPS):
                Ef = (1 - e) * E0 + e * E1
                for d in C.KEYS:
                    own = Ef[d - 1, d - 1]
                    lost[i, d - 1] = own < Ef[d - 1].max() - 1e-12
                    if lost[i, d - 1] and str(d) not in attract:
                        attract[str(d)] = [float(e), int(np.argmax(Ef[d - 1])) + 1]
            anyl = lost.any(1)
            katl = lost[:, 1] | lost[:, 2]
            win = lost[:, [0, 3, 4, 5, 6, 7, 8, 9]].any(1) & ~katl
            f = lambda m: float(EPS[np.argmax(m)]) if m.any() else None  # noqa: E731
            res[setting][name] = dict(first_wrong=f(anyl), kat_loss=f(katl),
                                      window=[float(EPS[win].min()), float(EPS[win].max())] if win.any() else None,
                                      first_loss_and_attractor_by_key=attract)
    with open(outp, "w") as fh:
        json.dump(res, fh, indent=1)
    for s, v in res.items():
        for n, r in v.items():
            print(s, n, r["first_wrong"], r["kat_loss"], r["window"])


if __name__ == "__main__":
    main(sys.argv[1])
