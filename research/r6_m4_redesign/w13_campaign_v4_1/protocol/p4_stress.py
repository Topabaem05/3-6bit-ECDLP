"""p4_stress.py -- effect of the v4.1 amendment on the kf_gap stress families (simulation only).

Families (kf_gap/stress + kf_gap/mitigation definitions; exact laws, the same noise on every PUB unless stated):
  copy (copy_id, v <- u), mirror (copy_neg, v <- -u), carry-over (carry_record_all; carry_ff_all = dmsim subclass),
  reset failure (reset_fail_all / reset_fail_cross = dmsim subclass), map:2,8 (v <- 2u + 8), mul10 (copy_mul10,
  v <- 10u), at the points where rev 1 is weakest (kf_gap stress / check worst cells and risk windows);
  positive control: copy on the TARGET PUBs only (no amendment item addresses it; F-C is not adopted);
  slot-dependent noise: copy on the first k Job B SUBMISSION slots (rev 1: fixed registered order = targets first;
  v4.1: random order) -- the effect of item 2.
Every campaign: A -> gate -> counterfactual Job B (always drawn; reported outcomes only for RUN_B), evaluated with
rev 1 and with v4.1 on the SAME samples (slot-dependent noise: separate Job B draws for the two orders).
Output: out/p4_stress.json.  Run: OMP_NUM_THREADS=1 python -I -B p4_stress.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v41lib as V  # noqa: E402
import v41sim as S  # noqa: E402

ALL = ["target", "kat", "kf", "cal"]
POINTS = [
    # name, setting, spec, trials
    ("copy eps=0.20", "K-median", dict(family="map", name="copy_id", eps=0.20), 4000),
    ("mirror eps=0.20", "K-median", dict(family="map", name="copy_neg", eps=0.20), 4000),
    ("copy eps=0.10 (risk window)", "K-layered", dict(family="map", name="copy_id", eps=0.10), 4000),
    ("mirror eps=0.10 (risk window)", "K-layered", dict(family="map", name="copy_neg", eps=0.10), 4000),
    ("carry_record_all eps=0.40", "K-median", dict(family="carry_record", eps=0.40), 4000),
    ("carry_ff_all eps=0.40", "K-median", dict(family="carry_ff_all", eps=0.40), 2000),
    ("carry_ff_all eps=0.45 (risk window)", "K-good", dict(family="carry_ff_all", eps=0.45), 2000),
    ("reset_fail_all eps=0.50", "K-median", dict(family="reset_fail_all", eps=0.50), 2000),
    ("reset_fail_cross eps=0.50", "K-median", dict(family="reset_fail_cross", eps=0.50), 2000),
    ("map:2,8 eps=0.45 (rev-1 worst with canaries)", "K-median", dict(family="map", name="map:2,8", eps=0.45), 10000),
    ("map:2,8 eps=0.50", "K-median", dict(family="map", name="map:2,8", eps=0.50), 4000),
    ("mul10 eps=0.4725 (rev-1 worst)", "K-good", dict(family="map", name="copy_mul10", eps=0.4725), 20000),
    ("mul10 eps=0.3725", "K-median", dict(family="map", name="copy_mul10", eps=0.3725), 10000),
    ("mul10 eps=0.3075", "K-layered", dict(family="map", name="copy_mul10", eps=0.3075), 4000),
    ("positive control: copy eps=0.20 on targets only", "K-median",
     dict(family="map", name="copy_id", eps=0.20, roles=["target"]), 1000),
    ("slot: copy eps=0.20 on Job B slots 0-9", "K-median",
     dict(family="map", name="copy_id", eps=0.20, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000),
    ("slot: copy eps=0.20 on Job B slots 0-4", "K-median",
     dict(family="map", name="copy_id", eps=0.20, roles=ALL, jobs=["B"], b_slots=list(range(5))), 4000),
    ("slot: mul10 eps=0.4725 on Job B slots 0-9", "K-good",
     dict(family="map", name="copy_mul10", eps=0.4725, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000),
]
CHUNK = 500
_C = {}


def ctx():
    if not _C:
        c, sha = V.WS.load_campaign()
        _C.update(c=c, sha=sha, rs=V.WL.rule()[1], truth=V.Truth())
    return _C


def task(a):
    k, T, tag = a
    name, setting, spec, _ = POINTS[k]
    X = ctx()
    b = S.run_batch(X["c"], V.LawSource(setting, spec, X["truth"]), T, tag, X["rs"], counterfactual_B=True)
    for kk in ("cellsA", "cellsB", "resA"):
        b.pop(kk, None)
    return k, b


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    c, sha = V.WS.load_campaign()
    jobs = []
    for k, (name, setting, spec, T) in enumerate(POINTS):
        for i in range(0, T, CHUNK):
            jobs.append((k, min(CHUNK, T - i), f"p4|{sha[:16]}|{name}|{setting}|{i}"))
    with Pool(nw) as pool:
        res = pool.map(task, jobs, chunksize=1)
    by = {}
    for k, b in res:
        by.setdefault(k, []).append(b)
    rows = []
    for k, (name, setting, spec, T) in enumerate(POINTS):
        sm = S.summarize(by[k], name)
        db = S.defence_breakdown(by[k])
        row = dict(point=name, setting=setting, spec={kk: (vv if kk != "b_slots" else f"{min(vv)}-{max(vv)}")
                                                     for kk, vv in spec.items()},
                   trials=sm["trials"],
                   v4=dict(false_cert_campaigns=sm["v4"]["false_cert_campaigns_reported"],
                           wilson95=sm["v4"]["wilson95_false_cert_campaign"], success=sm["v4"]["n_success"],
                           outcomes=sm["v4"]["outcomes"]),
                   v41=dict(false_cert_campaigns=sm["v41"]["false_cert_campaigns_reported"],
                            wilson95=sm["v41"]["wilson95_false_cert_campaign"], success=sm["v41"]["n_success"],
                            outcomes=sm["v41"]["outcomes"]),
                   defences=db, gate_reasons_A=sm["gate_reasons_A"], kfg_logE_A_q=sm["kfg_logE_A_q"])
        rows.append(row)
        print(name, setting, "T", sm["trials"], "FC v4", row["v4"]["false_cert_campaigns"], "v4.1",
              row["v41"]["false_cert_campaigns"], "raw", db["v4"]["raw_false_trials"], db["v41"]["raw_false_trials"],
              "KF-G A/B", round(db["kf_g_A_fire_rate"], 3), round(db["kf_g_B_fire_rate"], 3), flush=True)
    out = dict(campaign_rev1_sha256=sha, points=rows, trials_total=sum(r["trials"] for r in rows),
               sec=round(time.time() - t0, 1),
               note="counterfactual Job B; 'false_cert_campaigns' = reported (gate RUN_B, Job B valid, >= 1 target "
                    "certified with a wrong key); defences count raw false certifications blocked by each defence "
                    "(a raw event can be blocked by several)")
    V.dumpj(out, os.path.join(V.OUT, "p4_stress.json"))
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
