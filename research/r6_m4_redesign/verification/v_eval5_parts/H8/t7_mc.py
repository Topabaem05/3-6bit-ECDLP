"""t7_mc.py -- Monte Carlo of the registered v4.2 procedure (own emulation, pinned rule S as SUT) under honest noise,
record faults, kf_gap common-mode stress families and the non-common families (target-only, circuit-dependent,
Job B slot-bound, KF-only).  Reports, per scenario, false certifications REACHING THE REFEREE under v4.2 (valid Job B,
false after the duplicate-key block), and the same sample under v4.1 (no block) and rev 1 (no KF-G); the randomisation
p-value distribution (joint claim J: p <= 1e-6) with J-and-false co-occurrence.

Usage: python -I -B t7_mc.py selfcheck | run [--only NAME,..] [--procs 6] [--chunk 500]
Outputs: out/t7_selfcheck.json, out/t7_mc.json (scenario aggregates; no ID, no key per ID).
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import math
import os
import sys
import time
import zlib
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402

J_LEVEL = Fraction(1, 10 ** 6)


def M(name, kind, eps=None, scope="all", setting="K-median", T=1000, **kw):
    fam = None if kind is None else dict(kind=kind, name=name if kind == "mix" else None, eps=eps, scope=scope, **kw)
    if kind == "npz":
        fam["family"] = name
    return dict(setting=setting, fam=fam, T=T, group=kw.get("group_label"))


SCEN = {
    # honest noise (assumed model)
    "honest/K-median": dict(setting="K-median", fam=None, T=5000, group="honest"),
    "honest/K-layered": dict(setting="K-layered", fam=None, T=3000, group="honest"),
    "honest/K-median-x1.5": dict(setting="K-median-x1.5", fam=None, T=3000, group="honest"),
    "honest/K-good": dict(setting="K-good", fam=None, T=2000, group="honest"),
}


def add(key, group, setting, T, kind, name, eps, scope="all", **kw):
    fam = dict(kind=kind, eps=eps, scope=scope, **kw)
    if kind == "mix":
        fam["name"] = name
    else:
        fam["family"] = name
        fam["eps"] = eps
    SCEN[key] = dict(setting=setting, fam=fam, T=T, group=group)


# record / pipeline faults (deterministic record permutations, all jobs or Job B only)
for nm in ("transpose", "msb", "rev8", "rot8p"):
    add(f"record/{nm}/all", "record", "K-median", 500, "mix", nm, 1.0)
    add(f"record/{nm}/B-only", "record", "K-median", 500, "mix", nm, 1.0, jobs=["B"])
# kf_gap common-mode stress families (every PUB of both jobs)
add("common/copy_mul10/0.4725/K-good", "common", "K-good", 10000, "mix", "copy:10", 0.4725)
add("common/copy_mul10/0.3725/K-median", "common", "K-median", 5000, "mix", "copy:10", 0.3725)
add("common/copy_mul10/0.3075/K-layered", "common", "K-layered", 3000, "mix", "copy:10", 0.3075)
add("common/map2,8/0.45/K-median", "common", "K-median", 10000, "mix", "map:2,8", 0.45)
add("common/map2,8/0.50/K-median", "common", "K-median", 2000, "mix", "map:2,8", 0.5)
add("common/copy_id/0.20/K-median", "common", "K-median", 2000, "mix", "copy:1", 0.2)
add("common/copy_id/0.10/K-layered", "common", "K-layered", 2000, "mix", "copy:1", 0.1)
add("common/copy_neg/0.20/K-median", "common", "K-median", 2000, "mix", "copy:15", 0.2)
add("common/copy_neg/0.10/K-layered", "common", "K-layered", 2000, "mix", "copy:15", 0.1)
add("common/copy_rev/0.20/K-median", "common", "K-median", 1000, "mix", "copy:rev", 0.2)
add("common/copy_mul2/0.1625/K-layered", "common", "K-layered", 2000, "mix", "copy:2", 0.1625)
add("common/vneg/0.70/K-median", "common", "K-median", 1000, "mix", "vneg", 0.7)
add("common/u5/0.80/K-median", "common", "K-median", 1000, "mix", "u5", 0.8)
add("common/vplus5/0.70/K-median", "common", "K-median", 1000, "mix", "vplus5", 0.7)
add("common/point0/0.10/K-median", "common", "K-median", 1000, "mix", "point0", 0.1)
add("common/point0/0.30/K-median", "common", "K-median", 1000, "mix", "point0", 0.3)
add("common/n2f_all/0.4000/K-median", "common", "K-median", 2000, "npz", "n2f_all", "0.4000")
add("common/n2f_all/0.5000/K-good", "common", "K-good", 1000, "npz", "n2f_all", "0.5000")
add("common/n2f_cross/0.5000/K-median", "common", "K-median", 1000, "npz", "n2f_cross", "0.5000")
add("common/n3_all/0.5000/K-median", "common", "K-median", 2000, "npz", "n3_all", "0.5000")
add("common/n3_all/0.3000/K-layered", "common", "K-layered", 1000, "npz", "n3_all", "0.3000")
add("common/n3_cross/0.5000/K-median", "common", "K-median", 1000, "npz", "n3_cross", "0.5000")
# non-common families (outside the class assumption; known limitation of v4.1 / v4.2 gates)
add("target-only/copy_id/0.20/K-median", "target-only", "K-median", 2000, "mix", "copy:1", 0.2, scope="targets")
add("target-only/copy_id/0.30/K-median", "target-only", "K-median", 1000, "mix", "copy:1", 0.3, scope="targets")
add("target-only/copy_id/0.10/K-median", "target-only", "K-median", 1000, "mix", "copy:1", 0.1, scope="targets")
add("target-only/copy_mul10/0.4725/K-good", "target-only", "K-good", 1000, "mix", "copy:10", 0.4725, scope="targets")
add("target-only/n3_all/0.5000/K-median", "target-only", "K-median", 1000, "npz", "n3_all", "0.5000", scope="targets")
add("target-only/vneg/0.62/K-median", "target-only", "K-median", 1000, "mix", "vneg", 0.62, scope="targets")
add("circuit-dep/C2_vneg/0.62/K-median", "circuit-dep", "K-median", 2000, "mix", "vneg", 0.62, scope="keys_not_kat")
add("slots/0-9/copy_id/0.20/K-median", "slots", "K-median", 2000, "mix", "copy:1", 0.2, scope="slots",
    slots=list(range(10)))
add("slots/0-4/copy_id/0.20/K-median", "slots", "K-median", 2000, "mix", "copy:1", 0.2, scope="slots",
    slots=list(range(5)))
add("slots/0-9/copy_mul10/0.4725/K-good", "slots", "K-good", 2000, "mix", "copy:10", 0.4725, scope="slots",
    slots=list(range(10)))
add("kf-only/copy_id/0.30/K-median", "kf-only", "K-median", 500, "mix", "copy:1", 0.3, scope="kf")


def work(args):
    key, chunk, T = args
    import mclib as MC
    sc = SCEN[key]
    seed = [zlib.crc32(key.encode()), chunk, 20261208]
    rng = np.random.default_rng(seed)
    rs = MC.load_rule()
    laws = MC.Laws()
    out = MC.run_batch(rs, laws, sc["setting"], sc["fam"], T, rng)
    o, o1 = out["o"], out["o_rev1"]
    v = out["valid"]
    lab = o["label"]
    p = o["p"]
    J = np.array([pi is not None and pi <= J_LEVEL for pi in p])
    rows = dict(
        n=T, runA=int(out["runA"].sum()), runA_rev1=int(out["runA_rev1"].sum()), validB=int(v.sum()),
        success=sum(l == "success" for l in lab), partial=sum(l == "partial" for l in lab),
        partial_dup=sum(l == "partial (DUPLICATE_KEY)" for l in lab),
        failure=sum(l == "failure-false-certification" for l in lab),
        no_conclusion=sum(l == "no-conclusion" for l in lab),
        v42_campaigns_false=int((v & (o["false_b"] > 0)).sum()), v42_false_total=int(o["false_b"][v].sum()),
        v41_campaigns_false=int((v & (o["raw_false"] > 0)).sum()), v41_false_total=int(o["raw_false"][v].sum()),
        rev1_campaigns_false=int(((out["runA_rev1"] & out["vB_rev1"]) & (o1["raw_false"] > 0)).sum()),
        raw_false_any_job_B=int((o["raw_false"] > 0).sum()),
        dup_campaigns=int((v & (o["blocked"] > 0)).sum()),
        dup_removed_false=int((((o["raw_false"] - o["false_b"]))[v]).sum()),
        J=int(J.sum()), J_with_false_after_block=int((J & (o["false_b"] > 0)).sum()),
        J_with_dup=int((J & (o["blocked"] > 0)).sum()),
        J_with_false_removed_by_block=int((J & ((o["raw_false"] - o["false_b"]) > 0)).sum()),
        kfgA=int(out["kfgA"].sum()), kfgB=int(out["kfgB"].sum()), canaryA=int(out["canA"].sum()),
        canaryB=int(out["canB"].sum()), kfA=int(out["kfA"].sum()), kfB=int(out["kfB"].sum()), ogA=int(out["ogA"].sum()),
        ogB=int(out["ogB"].sum()),
        katA_not_pass=int((out["katA"] != 0).any(1).sum()), katB_not_pass=int((out["katB"] != 0).any(1).sum()),
        p_min_false=min([float(p[i]) for i in range(T) if p[i] is not None and o["false_b"][i] > 0], default=None),
        p_values_false=[float(p[i]) for i in range(T) if p[i] is not None and o["false_b"][i] > 0][:2000],
        p_values_valid=[float(p[i]) for i in range(T) if p[i] is not None][:2000],
        correct_hist=np.bincount(o["correct"][v], minlength=11).tolist(),
        false_hist=np.bincount(o["false_b"][v], minlength=11).tolist())
    return key, chunk, rows


def merge(rs):
    agg = {}
    for r in rs:
        for k, v in r.items():
            if isinstance(v, list):
                if k.endswith("_hist"):
                    agg[k] = [a + b for a, b in zip(agg.get(k, [0] * len(v)), v)]
                else:
                    agg.setdefault(k, []).extend(v)
            elif v is None:
                agg.setdefault(k, None)
            elif k == "p_min_false":
                agg[k] = v if agg.get(k) is None else min(agg[k], v)
            else:
                agg[k] = agg.get(k, 0) + v
    return agg


def selfcheck():
    """own KF-G / order guard / duplicate block / p-value vs the pinned modules (comparison only)."""
    import mclib as MC
    reg = MC.REG

    def pinned(rel, sha, nm):
        p = os.path.join(L.R6, rel)
        raw = open(p, "rb").read()
        assert L.sha256_bytes(raw) == sha
        spec = importlib.util.spec_from_file_location(nm, p)
        m = importlib.util.module_from_spec(spec)
        exec(compile(raw, p, "exec"), m.__dict__)
        return m
    KG = pinned(reg["kf_g"]["module_file"], reg["kf_g"]["module_sha256"], "kfg_cmp")
    AN = pinned("w10_tools/analyst/analyst.py", reg["analyst"]["module_sha256"], "an_cmp")
    RX = pinned(reg["duplicate_key_block"]["code"].split(":")[0], reg["duplicate_key_block"]["module_sha256"], "rx_cmp")
    laws = MC.Laws()
    rng = np.random.default_rng(99)
    # KF-G and order guard on honest KF, dependent KF, CAL-like, uniform, sorted/grouped orders
    tabs = []
    for setting in ("K-median", "K-layered", "K-good"):
        P = laws.base("KF", setting)
        tabs += [MC.sample(P, 1, 8192, rng)[0] for _ in range(20)]
        for e in (0.02, 0.05, 0.1, 0.3):
            tabs += [MC.sample(MC.F.normalise(MC.F.mix(P, "copy:1", e)), 1, 8192, rng)[0] for _ in range(5)]
    tabs += [rng.integers(0, 256, 8192) for _ in range(10)]
    tabs += [np.sort(MC.sample(laws.base("d5", "K-median"), 1, 8192, rng)[0]) for _ in range(5)]
    tabs += [MC.sample(laws.base("CALA", "K-median"), 1, 2048, rng)[0] for _ in range(5)]
    dk, dflag, og_mis = 0.0, 0, 0
    for x in tabs:
        st = MC.table_stats(x[None, :])
        if len(x) == 8192:
            own = float(MC.kfg_logE(st["d0"], st["d1"])[0])
            ref = KG.kfg_table(x, MC.ALPHA_KF, *MC.SPLIT)
            dk = max(dk, abs(own - ref["log_E"]))
            dflag += int((own >= math.log(1 / MC.ALPHA_KF)) != ref["alarm"])
        og_mis += int(bool(st["og"][0]) != bool(AN.order_guard(x, MC.OG_Z, MC.OG_FRAC)["flag"]))
    # duplicate block and p-value vs pinned rule_v42_extras on random certification vectors
    ids = [f"T{i}" for i in range(10)]
    mism_dup, mism_p, mism_lab, n = 0, 0, 0, 0
    for _ in range(3000):
        truth = dict(zip(ids, rng.permutation(10) + 1))
        cert = {t: int(rng.choice(11, p=[0.15] + [0.085] * 10)) for t in ids}
        if rng.random() < 0.5:
            for t in ids:
                if rng.random() < 0.8:
                    cert[t] = int(truth[t])
        st = RX.target_statuses_v42({t: (cert[t] or None) for t in ids}, {t: int(truth[t]) for t in ids})
        K = np.array([[cert[t] for t in ids]])
        Kb, nb = MC.dup_block(K)
        if int(nb[0]) != int(st["n_blocked"]):
            mism_dup += 1
        corr = sum(1 for i, t in enumerate(ids) if Kb[0, i] and Kb[0, i] == truth[t])
        r = int((Kb[0] > 0).sum())
        p = MC.pvalue(corr, r)
        rp = st.get("randomisation") or {}
        if rp.get("p") not in (f"{p.numerator}/{p.denominator}", str(p)):
            mism_p += 1
        n += 1
    out = dict(time=L.now(), kfg=dict(n_tables=sum(1 for x in tabs if len(x) == 8192), max_abs_diff_logE=dk,
                                      alarm_disagreements=dflag),
               order_guard=dict(n_tables=len(tabs), disagreements=og_mis),
               dup_and_p=dict(n=n, dup_count_mismatches=mism_dup, p_mismatches=mism_p))
    L.dumpj(out, os.path.join(L.OUT, "t7_selfcheck.json"))
    print(out)


def run(only, procs, chunk):
    keys = [k for k in SCEN if not only or any(k.startswith(o) for o in only)]
    tasks = []
    for k in keys:
        T = SCEN[k]["T"]
        for c in range(math.ceil(T / chunk)):
            tasks.append((k, c, min(chunk, T - c * chunk)))
    t0 = time.time()
    res = {}
    with cf.ProcessPoolExecutor(procs) as ex:
        for k, c, rows in ex.map(work, tasks):
            res.setdefault(k, []).append(rows)
            print(f"{k} chunk {c} done ({time.time() - t0:.0f} s)", flush=True)
    agg = {}
    for k in keys:
        a = merge(res[k])
        pv = a.pop("p_values_false", [])
        pvv = a.pop("p_values_valid", [])
        a["p_false_quantiles"] = None if not pv else [float(np.quantile(pv, q)) for q in (0, 0.5, 1)]
        a["p_valid_le_1e-6"] = int(sum(1 for x in pvv if x <= 1e-6))
        a["v42_false_rate_wilson95"] = L.wilson(a["v42_campaigns_false"], a["n"])
        a["v42_false_upper95_if_zero"] = L.upper95_zero(a["n"]) if a["v42_campaigns_false"] == 0 else None
        a.update(group=SCEN[k]["group"], setting=SCEN[k]["setting"], family=SCEN[k]["fam"])
        agg[k] = a
    prev = os.path.join(L.OUT, "t7_mc.json")
    old = L.loadj(prev)["scenarios"] if os.path.exists(prev) else {}
    old.update(agg)
    L.dumpj(dict(time=L.now(), scenarios=old, seconds_last_run=round(time.time() - t0, 1),
                 J_level="1e-6 (exact fraction)", chunk=chunk), prev)
    for k in keys:
        a = agg[k]
        print(f"{k:45s} n={a['n']:6d} runA={a['runA']:6d} valid={a['validB']:6d} succ={a['success']:6d} "
              f"v42F={a['v42_campaigns_false']:5d} v41F={a['v41_campaigns_false']:5d} rev1F={a['rev1_campaigns_false']:5d} "
              f"dup={a['dup_campaigns']:5d} J={a['J']:5d} J&F={a['J_with_false_after_block']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--only", default="")
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--chunk", type=int, default=500)
    a = ap.parse_args()
    if a.cmd == "selfcheck":
        selfcheck()
    else:
        run([x for x in a.only.split(",") if x], a.procs, a.chunk)
