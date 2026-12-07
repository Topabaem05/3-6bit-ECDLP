"""s1b_exact_fine.py -- finer eps grid (0.30 .. 0.50, step 0.005) for the branch-simulated families n3_all and n2f_all,
where s1's coarse grid (0.3, 0.4, 0.5) brackets the first wrong f-maximiser.  SIMULATION ONLY.

Uses s1_exact_laws.job (same StressDM subclass, same circuits).  Writes out/exact_laws_<family>_fine.npz (key / role
indexed) and out/s1b_exact_fine.json: per (family, setting, eps) the f-maximiser of every target (KEY order), the KAT
status, the danger flag (wrong f-maximiser on a target not in {2, 3} while both KAT keys keep theirs) and the
closeness score of s4_cells (min(N g_wrong, N g_KAT) / ln(1/alpha1)).
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B s1b_exact_fine.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402
import s1_exact_laws as E  # noqa: E402

FAMS = ["n3_all", "n2f_all"]
SETTINGS = ["K-median", "K-layered", "K-median-x1.5", "K-good"]
EPS = [round(x, 4) for x in np.arange(0.30, 0.5001, 0.005)]


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    jobs = [(f, s, e) for f in FAMS for s in SETTINGS for e in EPS]
    with Pool(nw) as pool:
        res = pool.map(E.job, jobs, chunksize=2)
    by = {f: {} for f in FAMS}
    for f, d in res:
        by[f].update(d)
    thr = S.rule().thr1
    out = {}
    for f in FAMS:
        np.savez_compressed(os.path.join(S.OUT, f"exact_laws_{f}_fine.npz"), **by[f])
        out[f] = {}
        for st in SETTINGS:
            rows = []
            for e in EPS:
                mp = {d: S.margin_profile(S.norm(by[f][f"d{d}|{st}|{S.eps_tag(e)}"]), d) for d in S.KEYS}
                fmax = [mp[d]["fmax"] for d in S.KEYS]
                kat_ok = all(fmax[k - 1] == k for k in S.KAT_KEYS)
                wrong = [d for d in S.KEYS if fmax[d - 1] != d and d not in S.KAT_KEYS]
                score = None
                if wrong and kat_ok:
                    gw = max(S.N_T * mp[d]["growth_fmax"] for d in wrong)
                    gk = min(S.N_T * mp[k]["growth_true"] for k in S.KAT_KEYS)
                    score = min(gw, gk) / thr
                kf = S.norm(by[f][f"KF|{st}|{S.eps_tag(e)}"])
                rows.append(dict(eps=e, fmax_key_order=fmax, kat_fmax_ok=kat_ok, danger=bool(wrong and kat_ok),
                                 score=score, kf_n_mi=S.N_T * S.mutual_information(kf)))
            dang = [r for r in rows if r["danger"]]
            out[f][st] = dict(rows=rows, first_wrong=next((r["eps"] for r in rows if any(
                r["fmax_key_order"][d - 1] != d for d in S.KEYS)), None),
                first_kat_lost=next((r["eps"] for r in rows if not r["kat_fmax_ok"]), None),
                danger_interval=[dang[0]["eps"], dang[-1]["eps"]] if dang else None,
                max_score=max((r["score"] for r in dang), default=None),
                argmax_eps=max(dang, key=lambda r: r["score"])["eps"] if dang else None)
            print(f, st, "first wrong", out[f][st]["first_wrong"], "kat lost", out[f][st]["first_kat_lost"],
                  "danger", out[f][st]["danger_interval"], "max score", out[f][st]["max_score"], flush=True)
    S.dumpj(dict(families=FAMS, settings=SETTINGS, eps=EPS, results=out, sec=round(time.time() - t0, 1),
                 note="per-key lists in KEY order; no file IDs"), os.path.join(S.OUT, "s1b_exact_fine.json"))


if __name__ == "__main__":
    main()
