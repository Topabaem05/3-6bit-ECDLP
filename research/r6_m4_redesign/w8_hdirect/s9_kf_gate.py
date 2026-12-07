"""s9_kf_gate.py -- diagnostic: how the frozen rule S (v2, design H-direct/T5/(4,4); w6_rigorous/rule_s.py + prereg,
imported read-only, alpha1 = alpha2 = 1e-7) treats the key-free control on its exact dmsim laws at the Job-A size
N = 8,192 (i.i.d. tables, index split as pre-registered).  KF (delivered, phase kick phi = 1/32) and KF0 (pure
identity blocks; diagnostic only) and KF-sym (kick 1/32 in both registers; diagnostic only) under all 9 settings.

Reports per setting: P(KF certifies some key), P(independence test rejects, log E_I >= log 1e7), P(some key passes
all 9 pair tests), max log E_I seen.  This is NOT the H3 campaign simulation (that belongs to the campaign track);
it only checks the KF design choice against the v4 gate rule "STOP if KF certifies or KF independence e-value
>= 1/alpha2".  Key-free output: out/s9_kf_gate.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_kf_gate.py [T]
"""
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w8lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.R6, "w6_rigorous"))
import rule_s as RS  # noqa: E402

N = 8192


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    t0 = time.time()
    rule = RS.RuleS(design="H-direct/T5/(4,4)")
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    kf_id = [c for c, v in sealed["circuits"].items() if v["role"] == "kf"][0]
    laws = np.load(os.path.join(HERE, "out", "laws_dmsim.npz"))
    laws0 = np.load(os.path.join(HERE, "out", "kf0_laws_dmsim.npz"))
    out = dict(N=N, T=T, rule="frozen rule S v2 (w6_rigorous), design H-direct/T5/(4,4)",
               prereg_sha256=RS.file_sha256(RS.PREREG_PATH), thresholds=dict(pair=rule.thr1, indep=rule.thr2),
               per_setting={})
    for s in L.SETTING_ORDER:
        row = {}
        for name, P in (("KF", laws[f"{kf_id}|{s}"]), ("KF0", laws0[f"KF0|{s}"]), ("KFsym", laws0[f"KFsym|{s}"])):
            rng = np.random.default_rng(int(hashlib.sha256(f"{name}|{s}".encode()).hexdigest()[:8], 16))
            full, d0, d1 = RS.sample_split(P.ravel(), N, T, rng, rule.split_num, rule.split_den)
            r = rule.decide_batch(full, d0, d1, return_pairs=False)
            row[name] = dict(p_certify=float(r["certified"].mean()), n_certify=int(r["certified"].sum()),
                             p_indep_reject=float(r["indep_reject"].mean()),
                             n_indep_reject=int(r["indep_reject"].sum()),
                             p_some_key_passes=float((r["n_pass"] >= 1).mean()),
                             most_common_d_hat=int(np.bincount(r["d_hat"]).argmax()),
                             max_log_EI=float(r["log_EI"].max()), median_log_EI=float(np.median(r["log_EI"])),
                             gate_stop_rate=float((r["certified"] | r["indep_reject"]).mean()))
        out["per_setting"][s] = row
        print(s, "KF", {k: row["KF"][k] for k in ("n_certify", "n_indep_reject", "p_some_key_passes",
                                                  "max_log_EI", "gate_stop_rate")},
              "| KF0", {k: row["KF0"][k] for k in ("n_certify", "n_indep_reject", "max_log_EI", "gate_stop_rate")},
              "| KFsym", {k: row["KFsym"][k] for k in ("n_certify", "n_indep_reject", "p_some_key_passes")},
              flush=True)
    # sensitivity of the KF gate to an injected key-free dependence (K-median KF law mixed with a dependent law R):
    #   R = ideal law of key 1 / key 7 (Shor-like u-v dependence) or the KF0 K-median law (readout-coupling type).
    sens = {}
    for base, P in (("KF", laws[f"{kf_id}|K-median"]), ("KFsym", laws0["KFsym|K-median"])):
        for rname, R in (("ideal_key1", L.fejer_joint(1)), ("ideal_key7", L.fejer_joint(7)),
                         ("KF0_K-median", laws0["KF0|K-median"])):
            for eps in (0.01, 0.02, 0.05, 0.1, 0.2):
                Qm = (1 - eps) * P + eps * R
                rng = np.random.default_rng(int(hashlib.sha256(f"sens|{base}|{rname}|{eps}".encode()).hexdigest()[:8],
                                                16))
                full, d0, d1 = RS.sample_split(Qm.ravel(), N, max(200, T // 4), rng, rule.split_num, rule.split_den)
                r = rule.decide_batch(full, d0, d1, return_pairs=False)
                sens[f"{base}|{rname}|{eps}"] = dict(mi=L.mutual_information(Qm), gate_stop_rate=float(
                    (r["certified"] | r["indep_reject"]).mean()), p_certify=float(r["certified"].mean()),
                    most_common_cert_key=int(np.bincount(r["cert_key"]).argmax()))
            print("sensitivity", base, rname, {e: sens[f"{base}|{rname}|{e}"]["gate_stop_rate"]
                                               for e in (0.01, 0.02, 0.05, 0.1, 0.2)}, flush=True)
    out["sensitivity_K_median"] = sens
    out["seconds"] = time.time() - t0
    L.dumpj(out, os.path.join(HERE, "out", "s9_kf_gate.json"))


if __name__ == "__main__":
    main()
