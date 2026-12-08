"""rules_null_50k.py -- STAT-1: 4 null classes x 50,000 trials (N = 8,192) through the full v4.4 analyst pipeline
(RuleS v4 + kfg_v44 + rule_v44_guards: order_guard frac=0, R3-SW, R3-MG).

Null classes (50,000 trials each; 200,000 trials total):
  1. uniform                 exact i.i.d. U({0..255})
  2. product                 i.i.d. product laws p_a x p_b (Dirichlet(1.0) marginals)
  3. noisy_kf                delivered noisy KF laws (9 honest SPEC corners from laws_dmsim.npz; evaluated with role='kf')
  4. marginal_skewed_product i.i.d. strongly skewed product laws p_a x p_b (Dirichlet(0.25) marginals)

Run: PYTHONDONTWRITEBYTECODE=1 <repo>/.venv/bin/python -I -B rules_null_50k.py
Output: ../out/rules_null_50k.json
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.special import gammaln

HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.dirname(W18)
OUT = os.path.join(W18, "integrate", "out")
sys.path.insert(0, os.path.join(W18, "analyst"))

import kfg_v44 as KG  # noqa: E402
import rule_s_v4 as R4  # noqa: E402
import rule_v44_guards as GD  # noqa: E402

N = 8192
TRIALS_PER_CLASS = int(os.environ.get("RULES_NULL_TRIALS", "50000"))
BATCH = 500
SEED = 440911
KF_SETTINGS = [
    "K-median", "K-layered", "K-good", "K-slow", "K-mcm3",
    "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5",
]


def _load_kf_laws():
    z = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"), allow_pickle=True)
    laws = []
    for s in KF_SETTINGS:
        P = np.clip(z[f"W8Z6UM|{s}"].ravel(), 0, None)
        laws.append((s, P / P.sum()))
    return laws


def _run_batch(args):
    cls_name, batch_idx, T, seed_int, P, role, order_cfg, guards_cfg, alpha_kf = args
    rng = np.random.default_rng(seed_int)
    rs = R4.RuleS(design="H-direct/T5/(4,4)")
    C = np.cumsum(P)
    C[-1] = 1.0
    cells = np.searchsorted(C, rng.random((T, N)), side="right").clip(0, 255)
    folds = np.zeros((T, 4, 256), dtype=np.int64)
    q = N // 4
    for m in range(4):
        sub = cells[:, m * q:(m + 1) * q]
        for i in range(T):
            folds[i, m] = np.bincount(sub[i], minlength=256)
    r = rs.decide_batch(folds, return_pairs=False)
    full = folds.sum(1)
    log_kfg = KG.kfg_log_e(full, lg=gammaln)
    kfg_thr = math.log(1.0 / float(alpha_kf))
    kfg_alarm = log_kfg >= kfg_thr

    og_n = sw_n = mg_n = any_g_n = 0
    cert_after_guards = 0
    cert_after_guards_kfg = 0
    raw_cert = np.asarray(r["certified"], dtype=bool)
    for i in range(T):
        g = GD.all_guards(cells[i], order_cfg, guards_cfg, role=role)
        og_f = bool(g["order_guard"]["flag"])
        sw_f = bool(g["block_homogeneity_guard"]["flag"])
        mg_f = bool(g["marginal_collapse_guard"]["flag"])
        any_f = bool(g["any_flag"])
        og_n += int(og_f)
        sw_n += int(sw_f)
        mg_n += int(mg_f)
        any_g_n += int(any_f)
        if raw_cert[i] and not any_f:
            cert_after_guards += 1
            if not kfg_alarm[i]:
                cert_after_guards_kfg += 1

    log_ei = np.asarray(r["log_EI"], dtype=float)
    # Cap overflow in exp only for safe logging; track max log_EI directly
    sum_ei = float(np.sum(np.exp(np.minimum(log_ei, 500.0))))
    sum_kfg_e = float(np.sum(np.exp(np.minimum(log_kfg, 500.0))))
    return dict(
        cls_name=cls_name,
        tables=T,
        rule_s_raw_certs=int(raw_cert.sum()),
        rule_s_indep_rejects=int(np.asarray(r["indep_reject"], dtype=bool).sum()),
        rule_s_pair_single_pass=int((np.asarray(r["n_pass"]) == 1).sum()),
        sum_E_I=sum_ei,
        max_log_EI=float(log_ei.max()),
        kfg_alarms=int(kfg_alarm.sum()),
        sum_kfg_E=sum_kfg_e,
        max_kfg_log_E=float(log_kfg.max()),
        guard_order=og_n,
        guard_sw=sw_n,
        guard_mg=mg_n,
        guard_any=any_g_n,
        certified_after_guards=cert_after_guards,
        certified_after_guards_and_kfg=cert_after_guards_kfg,
    )


def _wilson95(k, n):
    if n <= 0:
        return [0.0, 1.0]
    z = 1.959963984540054
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def main():
    t0 = time.time()
    camp = json.load(open(os.path.join(W18, "campaign_v4_4_1_DRAFT.json"), encoding="utf-8"))
    order_cfg = camp["order_guard"]
    guards_cfg = camp["guards_v44"]
    alpha_kf = float(camp["kf_g"]["alpha_KF"])

    rng = np.random.default_rng(SEED)
    kf_laws = _load_kf_laws()
    tasks = []
    n_batches = (TRIALS_PER_CLASS + BATCH - 1) // BATCH

    for cls_idx, cls_name in enumerate(("uniform", "product", "noisy_kf", "marginal_skewed_product")):
        rem = TRIALS_PER_CLASS
        for b in range(n_batches):
            t_cur = min(BATCH, rem)
            rem -= t_cur
            if cls_name == "uniform":
                P = np.full(256, 1.0 / 256.0)
                role = "target"
            elif cls_name == "product":
                pa = rng.dirichlet(np.ones(16))
                pb = rng.dirichlet(np.ones(16))
                P = np.outer(pa, pb).ravel()
                role = "target"
            elif cls_name == "noisy_kf":
                _, P = kf_laws[b % len(kf_laws)]
                role = "kf"
            else:
                pa = rng.dirichlet(np.full(16, 0.25))
                pb = rng.dirichlet(np.full(16, 0.25))
                P = np.outer(pa, pb).ravel()
                role = "target"
            seed_int = SEED * 1000 + cls_idx * 10000 + b
            tasks.append((cls_name, b, t_cur, seed_int, P, role, order_cfg, guards_cfg, alpha_kf))

    agg = {
        c: dict(
            tables=0, rule_s_raw_certs=0, rule_s_indep_rejects=0, rule_s_pair_single_pass=0,
            sum_E_I=0.0, max_log_EI=-math.inf, kfg_alarms=0, sum_kfg_E=0.0, max_kfg_log_E=-math.inf,
            guard_order=0, guard_sw=0, guard_mg=0, guard_any=0,
            certified_after_guards=0, certified_after_guards_and_kfg=0,
        )
        for c in ("uniform", "product", "noisy_kf", "marginal_skewed_product")
    }

    workers = min(10, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_run_batch, tasks):
            a = agg[res["cls_name"]]
            for k in ("tables", "rule_s_raw_certs", "rule_s_indep_rejects", "rule_s_pair_single_pass",
                      "kfg_alarms", "guard_order", "guard_sw", "guard_mg", "guard_any",
                      "certified_after_guards", "certified_after_guards_and_kfg"):
                a[k] += res[k]
            a["sum_E_I"] += res["sum_E_I"]
            a["sum_kfg_E"] += res["sum_kfg_E"]
            a["max_log_EI"] = max(a["max_log_EI"], res["max_log_EI"])
            a["max_kfg_log_E"] = max(a["max_kfg_log_E"], res["max_kfg_log_E"])

    classes_out = {}
    for cls_name, a in agg.items():
        T = a["tables"]
        c_ag = a["certified_after_guards"]
        classes_out[cls_name] = dict(
            trials=T,
            rule_s_raw_certs=a["rule_s_raw_certs"],
            rule_s_raw_cert_rate=a["rule_s_raw_certs"] / T,
            rule_s_indep_rejects=a["rule_s_indep_rejects"],
            rule_s_pair_single_pass=a["rule_s_pair_single_pass"],
            mean_E_I=a["sum_E_I"] / T,
            max_log_EI=a["max_log_EI"],
            kfg_alarms=a["kfg_alarms"],
            kfg_alarm_rate=a["kfg_alarms"] / T,
            mean_kfg_E=a["sum_kfg_E"] / T,
            max_kfg_log_E=a["max_kfg_log_E"],
            guards=dict(order=a["guard_order"], sw=a["guard_sw"], mg=a["guard_mg"], any=a["guard_any"]),
            certified_after_guards=c_ag,
            certified_after_guards_rate=c_ag / T,
            certified_after_guards_wilson95=_wilson95(c_ag, T),
            certified_after_guards_and_kfg=a["certified_after_guards_and_kfg"],
            certified_after_guards_and_kfg_rate=a["certified_after_guards_and_kfg"] / T,
            rule_of_three_upper95_if_zero=(3.0 / T if c_ag == 0 else None),
        )
        print(cls_name, classes_out[cls_name], flush=True)

    out = dict(
        format="w18-rules-null-50k/1",
        N=N,
        seed=SEED,
        trials_per_class=TRIALS_PER_CLASS,
        total_trials=sum(v["trials"] for v in classes_out.values()),
        total_raw_certs=sum(v["rule_s_raw_certs"] for v in classes_out.values()),
        total_certified_after_guards=sum(v["certified_after_guards"] for v in classes_out.values()),
        total_certified_after_guards_and_kfg=sum(v["certified_after_guards_and_kfg"] for v in classes_out.values()),
        classes=classes_out,
        seconds=time.time() - t0,
    )
    os.makedirs(OUT, exist_ok=True)
    out_path = os.path.join(OUT, "rules_null_50k.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("WROTE", out_path, "in", round(out["seconds"], 1), "s")


if __name__ == "__main__":
    main()
