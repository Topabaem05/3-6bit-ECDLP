"""c2_exact_scan.py -- exact (population) scan of key-free record maps against the frame theorem (THEOREM_FRAME.md).

For a record map M and mixing weight eps, the law of circuit e is (1 - eps) P_e + eps M#P_e (same channel on every
circuit, slot-independent).  mu(e) = set of weak f-maximisers (rule S v3 statistic f, tolerance 1e-12).

Per (map, eps):
  label_constant : exists lambda with mu(e) meeting {e, lambda} for every e            (hypothesis of corollary F2)
  kappa(d)       : if mu(d) = {rho d}, rho != 1 (unique wrong maximiser), #{c in 2..10 : mu(c d) = {c rho d}}
                   (W cannot be avoided by the choice of m_f only in this case);  P(W | d) = kappa(d)/9 (corollary F3)
  kat_blind      : 2 in mu(2) and 3 in mu(3) (both KAT circuits keep their own key as a weak maximiser)
Families: G_ab  v <- a u + b (the producers' 256-map family), V_ab  v <- a v + b, U_ab  u <- a u + b,
          swaps (u,v) -> (s1 v, s2 u), and all 8! permutations of the 8 record bits (coarser eps grid).
Settings: K-median, K-good, K-layered, K-median-x1.5.
Usage: python -I -B c2_exact_scan.py out/c2_exact_scan.json
"""
import itertools
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import clib as C  # noqa: E402

EPS = np.round(np.arange(0.01, 1.0001, 0.01), 4)
EPS_PERM = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
TOL = 1e-12


def maximiser_masks(Ef):
    """Ef (..., 10) -> boolean mask of weak maximisers."""
    return Ef >= Ef.max(-1, keepdims=True) - TOL


def analyse(mask):
    """mask (n_eps, 10 [circuit key e], 10 [label]) -> per-eps dict arrays."""
    n = mask.shape[0]
    keys = np.arange(1, 11)
    own = mask[:, np.arange(10), np.arange(10)]                       # e in mu(e)
    flipped = ~own.all(1)
    lc = np.zeros(n, bool)
    for lam in range(10):
        ok = own | mask[:, :, lam]
        lc |= ok.all(1)
    uniq = mask.sum(2) == 1
    arg = mask.argmax(2) + 1                                          # unique maximiser label where uniq
    kappa = np.zeros((n, 10), int)
    for d in keys:
        wrong_unique = uniq[:, d - 1] & (arg[:, d - 1] != d)
        rho = (arg[:, d - 1] * pow(int(d), -1, 11)) % 11
        for c in range(2, 11):
            e = (c * d) % 11
            kappa[:, d - 1] += wrong_unique & uniq[:, e - 1] & (arg[:, e - 1] == (c * rho * d) % 11)
    kat_blind = mask[:, 1, 1] & mask[:, 2, 2]
    return dict(flipped=flipped, label_constant=lc, kappa=kappa, kat_blind=kat_blind)


def scan_family(rs, P, maps, eps):
    """maps: dict name -> cellmap.  returns dict name -> analysis."""
    out = {}
    EfP = P @ rs.f.T                                                   # (10 e, 10 j)
    for name, cm in maps.items():
        Pm = C.push(P, cm)
        EfM = Pm @ rs.f.T
        Ef = (1 - eps)[:, None, None] * EfP[None] + eps[:, None, None] * EfM[None]
        out[name] = analyse(maximiser_masks(Ef))
    return out


def summarise(res, eps):
    s = dict(n_maps=len(res), n_flip_some_eps=0, n_label_constant_all_eps=0, n_kappa_pos=0, max_kappa_over_9=0.0,
             min_eps_kappa_pos=None, n_kappa_pos_and_kat_blind=0, max_kappa_kat_blind_over_9=0.0,
             min_eps_kappa_pos_kat_blind=None, examples_kappa_pos_kat_blind=[], n_label_constant_where_flipped=0,
             n_not_label_constant_some_flipped_eps=0)
    for name, a in res.items():
        if a["flipped"].any():
            s["n_flip_some_eps"] += 1
        lc_all = bool(a["label_constant"].all())
        s["n_label_constant_all_eps"] += lc_all
        if a["flipped"].any() and a["label_constant"][a["flipped"]].all():
            s["n_label_constant_where_flipped"] += 1
        if (a["flipped"] & ~a["label_constant"]).any():
            s["n_not_label_constant_some_flipped_eps"] += 1
        km = a["kappa"].max(1)
        if (km > 0).any():
            s["n_kappa_pos"] += 1
            s["max_kappa_over_9"] = max(s["max_kappa_over_9"], float(km.max()) / 9)
            e0 = float(eps[np.argmax(km > 0)])
            s["min_eps_kappa_pos"] = e0 if s["min_eps_kappa_pos"] is None else min(s["min_eps_kappa_pos"], e0)
        kb = (km > 0) & a["kat_blind"]
        if kb.any():
            s["n_kappa_pos_and_kat_blind"] += 1
            s["max_kappa_kat_blind_over_9"] = max(s["max_kappa_kat_blind_over_9"], float(km[kb].max()) / 9)
            e0 = float(eps[np.argmax(kb)])
            s["min_eps_kappa_pos_kat_blind"] = e0 if s["min_eps_kappa_pos_kat_blind"] is None else \
                min(s["min_eps_kappa_pos_kat_blind"], e0)
            if len(s["examples_kappa_pos_kat_blind"]) < 12:
                i = int(np.argmax(kb))
                s["examples_kappa_pos_kat_blind"].append(dict(map=name, eps=float(eps[i]),
                                                              kappa_by_key=[int(x) for x in a["kappa"][i]]))
    return s


def named_detail(rs, P, eps):
    """per-eps detail for the maps used in the Monte Carlo files."""
    det = {}
    for name in ("N1_copy", "N2_mirror", "copy_mul10", "map2_8", "vneg", "uneg", "swap", "v3"):
        a = scan_family(rs, P, {name: C.NAMED_MAPS[name]}, eps)[name]
        idx = [i for i in range(len(eps)) if a["flipped"][i]]
        det[name] = dict(first_flip_eps=float(eps[idx[0]]) if idx else None,
                         label_constant_all_eps=bool(a["label_constant"].all()),
                         eps_not_label_constant=[float(eps[i]) for i in range(len(eps)) if not a["label_constant"][i]][:8],
                         max_kappa_over_9=float(a["kappa"].max()) / 9,
                         first_eps_kappa_pos=(float(eps[np.argmax(a["kappa"].max(1) > 0)])
                                              if (a["kappa"].max(1) > 0).any() else None),
                         kat_blind_at_first_kappa=(bool(a["kat_blind"][np.argmax(a["kappa"].max(1) > 0)])
                                                   if (a["kappa"].max(1) > 0).any() else None))
    return det


def main(outp):
    t0 = time.time()
    rs = C.MyRuleS()
    fams = {
        "G_v_from_u (producers' family v <- a u + b)": {f"G{a},{b}": C.cellmap_v_from_u(lambda u, a=a, b=b: a * u + b)
                                                         for a in range(16) for b in range(16)},
        "V_v_from_v (v <- a v + b)": {f"V{a},{b}": C.cellmap_general(lambda u, v, a=a, b=b: (u, a * v + b))
                                      for a in range(16) for b in range(16)},
        "U_u_from_u (u <- a u + b)": {f"U{a},{b}": C.cellmap_general(lambda u, v, a=a, b=b: (a * u + b, v))
                                      for a in range(16) for b in range(16)},
        "swaps ((u,v) -> (s1 v, s2 u))": {f"S{s1},{s2}": C.cellmap_general(lambda u, v, s1=s1, s2=s2: (s1 * v, s2 * u))
                                          for s1 in (1, -1) for s2 in (1, -1)},
    }
    out = dict(eps_grid=[float(EPS[0]), float(EPS[-1]), 0.01], tol=TOL, settings={})
    for setting in ("K-median", "K-good", "K-layered", "K-median-x1.5"):
        P = C.laws_keyed_from_w8(setting) if setting == "K-median-x1.5" else C.laws(setting)[0]
        so = dict(families={}, named=named_detail(rs, P, EPS))
        so["families_eps_le_0.5"] = {}
        half = EPS <= 0.5 + 1e-12
        for fname, maps in fams.items():
            res = scan_family(rs, P, maps, EPS)
            so["families"][fname] = summarise(res, EPS)
            resh = {n: {k: v[half] for k, v in a.items()} for n, a in res.items()}
            so["families_eps_le_0.5"][fname] = summarise(resh, EPS[half])
        # all 8! record-bit permutations (bit i of the record -> position perm[i]); coarse eps grid, vectorised
        perms = np.array(list(itertools.permutations(range(8))))
        cells = np.arange(256)
        bits = np.stack([(cells >> 4 >> i) & 1 for i in range(4)] + [(cells & 15) >> i & 1 for i in range(4)], 1)
        # record bit position p: p<4 -> ca[p], p>=4 -> cb[p-4]; the new record has bit perm[p] = old bit p
        w = np.array([1 << (4 + i) for i in range(4)] + [1 << i for i in range(4)])
        newcell = (bits @ w[perms].T).T                                # (n_perm, 256)
        EfP = P @ rs.f.T
        acc = dict(n_maps=len(perms), n_flip=0, n_kappa_pos=0, n_kappa_pos_kat_blind=0, max_kappa_over_9=0.0,
                   max_kappa_kat_blind_over_9=0.0, min_eps_kappa_pos_kat_blind=None, examples=[])
        for bi in range(0, len(perms), 2000):
            nc = newcell[bi:bi + 2000]
            B = len(nc)
            Pm = np.zeros((B, 10, 256))
            for e in range(10):
                np.add.at(Pm[:, e, :], (np.arange(B)[:, None], nc), P[e][None, :])
            EfM = Pm @ rs.f.T                                          # (B, 10, 10)
            for k, eps in enumerate(EPS_PERM):
                Ef = (1 - eps) * EfP[None] + eps * EfM
                mask = maximiser_masks(Ef)                             # (B, 10, 10)
                a = analyse(mask)
                km = a["kappa"].max(1)
                acc["n_flip"] += int(a["flipped"].sum()) if k == len(EPS_PERM) - 1 else 0
                pos = km > 0
                kb = pos & a["kat_blind"]
                if pos.any():
                    acc["max_kappa_over_9"] = max(acc["max_kappa_over_9"], float(km.max()) / 9)
                if kb.any():
                    acc["max_kappa_kat_blind_over_9"] = max(acc["max_kappa_kat_blind_over_9"], float(km[kb].max()) / 9)
                    acc["min_eps_kappa_pos_kat_blind"] = float(eps) if acc["min_eps_kappa_pos_kat_blind"] is None \
                        else min(acc["min_eps_kappa_pos_kat_blind"], float(eps))
                    for i in np.where(kb)[0][:2]:
                        if len(acc["examples"]) < 8:
                            acc["examples"].append(dict(perm=[int(x) for x in perms[bi + i]], eps=float(eps),
                                                        kappa_by_key=[int(x) for x in a["kappa"][i]]))
                acc.setdefault("_kpos", set()).update((bi + np.where(pos)[0]).tolist())
                acc.setdefault("_kb", set()).update((bi + np.where(kb)[0]).tolist())
        acc["n_kappa_pos"] = len(acc.pop("_kpos"))
        acc["n_kappa_pos_kat_blind"] = len(acc.pop("_kb"))
        acc["n_flip_at_eps1"] = acc.pop("n_flip")
        so["bit_permutations_8fact"] = acc
        out["settings"][setting] = so
        print(setting, f"{time.time() - t0:.0f}s", flush=True)
    out["seconds"] = time.time() - t0
    with open(outp, "w") as fh:
        json.dump(out, fh, indent=1)
    for s, so in out["settings"].items():
        print("==", s)
        for fname, v in so["families"].items():
            print("  ", fname, {k: v[k] for k in ("n_maps", "n_flip_some_eps", "n_label_constant_all_eps", "n_kappa_pos",
                                                  "max_kappa_over_9", "min_eps_kappa_pos", "n_kappa_pos_and_kat_blind",
                                                  "max_kappa_kat_blind_over_9", "min_eps_kappa_pos_kat_blind")})
        for fname, v in so["families_eps_le_0.5"].items():
            print("   [eps<=0.5]", fname, {k: v[k] for k in ("n_maps", "n_flip_some_eps", "n_label_constant_all_eps",
                                                             "n_kappa_pos", "max_kappa_over_9", "min_eps_kappa_pos",
                                                             "n_kappa_pos_and_kat_blind", "max_kappa_kat_blind_over_9")})
        print("   perms", {k: v for k, v in so["bit_permutations_8fact"].items() if k != "examples"})
        for n, v in so["named"].items():
            print("   ", n, v)


if __name__ == "__main__":
    main(sys.argv[1])
