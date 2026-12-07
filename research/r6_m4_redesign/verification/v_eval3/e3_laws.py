"""e3_laws.py -- V-eval3: own exact noisy laws (own branch density matrix, NOT dmsim) of the 13 delivered circuits
(qiskit.qasm3.loads + own walker) and CALA..CALD under the 9 settings.

Output out/e3_laws.npz keyed by ROLE and KEY only:  'target_k<d>|<setting>', 'kat_k<d>|<setting>', 'kf|<setting>',
'<CAL>|<setting>', 'dur_target_k<d>|<setting>' ...  The key of each delivered file is determined here in memory from
its own noiseless law (min TVD to the ideal laws); no ID is written.  Aggregate comparison with X1's dmsim laws.
Usage: python -I e3_laws.py [n_workers]
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L


def job(arg):
    name, path, setting = arg
    ops = L.qasm_ops(open(path).read())
    P, dur = L.dm_law(ops, setting)
    return name, setting, P, dur


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    roles = {c["id"]: c["role"] for c in man["circuits"]}
    label = {}          # in memory only: id -> role label
    kat_ops, tgt_ops = {}, {}
    for cid, role in roles.items():
        ops = L.qasm_ops(open(os.path.join(L.W8, "qasm", cid + ".qasm")).read())
        P0 = L.sv_law(ops)
        if role == "kf":
            label[cid] = "kf"
            continue
        tv = [L.tvd(P0, L.IDEAL[d]) for d in L.KEYS]
        d = int(np.argmin(tv)) + 1
        label[cid] = f"{role}_k{d}"
        (kat_ops if role == "kat" else tgt_ops)[d] = ops
    tasks = [(label[cid], os.path.join(L.W8, "qasm", cid + ".qasm"), s) for cid in roles for s in L.SETTING_ORDER]
    tasks += [(c, L.CAL_FILES[c], s) for c in L.CAL_FILES for s in L.SETTING_ORDER]
    out = {}
    with Pool(nw) as pool:
        for name, s, P, dur in pool.imap_unordered(job, tasks):
            out[f"{name}|{s}"] = P
            out[f"dur_{name}|{s}"] = np.array(dur)
    np.savez(os.path.join(L.V3, "out", "e3_laws.npz"), **out)
    # aggregate comparisons (no IDs)
    ref = np.load(os.path.join(L.W8, "out", "laws_dmsim.npz"))
    mx = 0.0
    for cid in roles:
        for s in L.SETTING_ORDER:
            mx = max(mx, float(np.abs(out[f"{label[cid]}|{s}"] - ref[cid + "|" + s]).max()))
    mxc = 0.0
    for c in ("CALA", "CALB"):
        for s in L.SETTING_ORDER:
            mxc = max(mxc, float(np.abs(out[f"{c}|{s}"] - ref[c + "|" + s]).max()))
    x4 = np.load(os.path.join(L.W11, "out", "cal_laws_x4.npz"))
    summ = dict(n_laws=len([k for k in out if not k.startswith("dur_")]),
                labels_sorted=sorted(set(label.values())),
                kat_ops_equal_target_ops_same_key={str(d): kat_ops[d] == tgt_ops[d] for d in sorted(kat_ops)},
                max_abs_diff_vs_x1_dmsim_13files=mx, max_abs_diff_vs_x1_dmsim_CALA_CALB=mxc,
                x4_cal_npz_keys=sorted(x4.files)[:6],
                cal_modal_is_pattern={c: {s: int(np.argmax(L.cell_law(out[f"{c}|{s}"]))) == L.pattern_cell(L.CAL_PATTERNS[c])
                                          for s in L.SETTING_ORDER} for c in L.CAL_FILES},
                cal_min_pattern_prob=min(float(L.cell_law(out[f"{c}|{s}"])[L.pattern_cell(L.CAL_PATTERNS[c])])
                                         for c in L.CAL_FILES for s in L.SETTING_ORDER),
                durations_us={k: float(out["dur_" + k] * 1e6) for k in ["kf|K-median", "kf|K-slow"]},
                target_duration_us_range_Kmedian=[min(float(out[f"dur_target_k{d}|K-median"]) * 1e6 for d in L.KEYS),
                                                  max(float(out[f"dur_target_k{d}|K-median"]) * 1e6 for d in L.KEYS)],
                wall_s=time.time() - t0)
    # compare CALC/CALD with X4's own laws if available
    try:
        mcd = 0.0
        for c in ("CALC", "CALD"):
            for s in L.SETTING_ORDER:
                for k in x4.files:
                    if k.startswith(c) and s in k and k.endswith(s):
                        mcd = max(mcd, float(np.abs(out[f"{c}|{s}"] - x4[k].reshape(16, 16)).max()))
        summ["max_abs_diff_vs_x4_CALC_CALD"] = mcd
    except Exception as ex:  # noqa
        summ["max_abs_diff_vs_x4_CALC_CALD"] = "n/a: " + repr(ex)
    L.dumpj(summ, os.path.join(L.V3, "out", "e3_laws.json"))
    print(summ)


if __name__ == "__main__":
    main()
