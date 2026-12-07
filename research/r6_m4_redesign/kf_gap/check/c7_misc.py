"""c7_misc.py -- exact checks of THEOREM_FRAME section 7 numbers on the producers' own grid (K-median, eps 0..0.5 step
0.005): label-constant count and max kappa/9 over the 256 maps v <- a u + b (+ N1bit), and the F = 2 joint-statistic
wrong-maximiser fraction for N1 / N2 (proposition J2).  Usage: python -I -B c7_misc.py out/c7_misc.json"""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import clib as C  # noqa: E402
import c2_exact_scan as X  # noqa: E402

rs = C.MyRuleS()
EPS = np.round(np.arange(0, 0.50001, 0.005), 4)
out = {}
for setting in ("K-median", "K-layered", "K-median-x1.5", "K-good"):
    P = C.laws_keyed_from_w8(setting) if setting == "K-median-x1.5" else C.laws(setting)[0]
    maps = {f"map:{a},{b}": C.cellmap_v_from_u(lambda u, a=a, b=b: a * u + b) for a in range(16) for b in range(16)}
    res = X.scan_family(rs, P, maps, EPS)
    # N1bit: each record bit cb[i] <- ca[i] independently with prob eps (not a single map; exact kernel)
    E0 = P @ rs.f.T
    lc_bit = True
    kb = 0
    for i, e in enumerate(EPS):
        Q = P.copy()
        for bit in range(4):
            Qn = np.zeros_like(Q)
            for x in range(256):
                u, v = x >> 4, x & 15
                v2 = (v & ~(1 << bit)) | (((u >> bit) & 1) << bit)
                Qn[:, x] += (1 - e) * Q[:, x]
                Qn[:, 16 * u + v2] += e * Q[:, x]
            Q = Qn
        a = X.analyse(X.maximiser_masks((Q @ rs.f.T)[None]))
        lc_bit &= bool(a["label_constant"][0])
        kb = max(kb, int(a["kappa"][0].max()))
    lc = sum(bool(a["label_constant"].all()) for a in res.values()) + int(lc_bit)
    kmax = max(int(a["kappa"].max()) for a in res.values())
    kpos = sorted([(n, float(EPS[np.argmax(a["kappa"].max(1) > 0)]), int(a["kappa"].max())) for n, a in res.items()
                   if (a["kappa"].max(1) > 0).any()], key=lambda t: t[1])
    # joint statistic F = 2 (proposition J2) for N1, N2
    jw = {}
    for name in ("N1_copy", "N2_mirror"):
        E1 = C.push(P, C.NAMED_MAPS[name]) @ rs.f.T
        wrong = tot = 0
        for e in EPS:
            g = (1 - e) * E0 + e * E1                      # g[circuit e-1, label j-1]
            for d in C.KEYS:
                for c in range(2, 11):
                    e2 = (c * d) % 11
                    sc = [g[d - 1, j - 1] + g[e2 - 1, (c * j) % 11 - 1] for j in C.KEYS]
                    wrong += int(np.argmax(sc)) + 1 != d
                    tot += 1
        jw[name] = wrong / tot
    out[setting] = dict(n_families=257, n_label_constant=lc, max_kappa_over_9=max(kmax, kb) / 9,
                        n_maps_kappa_pos=len(kpos), first_kappa_pos=kpos[:6], N1bit_label_constant=lc_bit,
                        joint2_wrong_fraction=jw)
    print(setting, out[setting])
with open(sys.argv[1], "w") as fh:
    json.dump(out, fh, indent=1)
