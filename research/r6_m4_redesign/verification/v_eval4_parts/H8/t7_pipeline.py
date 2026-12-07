"""t7_pipeline.py -- independent re-simulation of pipeline errors and kf_gap stress families under the REGISTERED v4.1
procedure (own emulation h8pipe; identity with the pinned chain: t8_chain.py).
usage: t7_pipeline.py GROUP     GROUP in rec, perm, stress1, stress2, noncommon, honest
Outputs out/t7_<GROUP>.json: per scenario counts (no IDs; keys only by role)."""
import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402
import h8pipe as H  # noqa: E402

GROUP = sys.argv[1]
CHUNK = 250


def run(ctx, name, setting, T, fam=None, where=None, rec=None, scope=("A", "B"), order_mode="random", inc=None,
        ofail=False, kff=None, seed_tag=None):
    rng = np.random.default_rng(L.seed_of(f"t7|{GROUP}|{name}|{setting}|{seed_tag}"))
    w = H.World(ctx, setting, fam, where)
    agg = None
    done = 0
    while done < T:
        t = min(CHUNK, T - done)
        incomplete = {j: np.ones(t, bool) for j in (inc or ())}
        of = np.ones(t, bool) if ofail else None
        o = H.simulate(ctx, w, t, rng, rec, scope, order_mode, incomplete, of, kff)
        agg = H.merge(agg, H.summarise(o))
        done += t
    agg.update(name=name, setting=setting, order_mode=order_mode)
    return agg


def scen_rec(ctx, which):
    S = []
    maps = H.REC_MAPS
    for setting, T in {"rec_med": (("K-median", 500),), "rec_oth": (("K-good", 200), ("K-layered", 200))}[which]:
        S += [("E0_honest", setting, T, {}),
              ("E2_transpose_all", setting, T, dict(rec=("cellmap", maps["transpose"]))),
              ("E3_msb_first_all", setting, T, dict(rec=("cellmap", maps["msb_first"]))),
              ("E4_rev8_all", setting, T, dict(rec=("cellmap", maps["rev8"]))),
              ("E5_product_all", setting, T, dict(rec=("product",))),
              ("E7_sorted_all", setting, T, dict(rec=("sort",))),
              ("E5E7_product_sorted_all", setting, T, dict(rec=("product_sort",))),
              ("ca_rev_all", setting, T, dict(rec=("cellmap", maps["ca_rev"]))),
              ("cb_rev_all", setting, T, dict(rec=("cellmap", maps["cb_rev"]))),
              ("rot_p1_all", setting, T, dict(rec=("cellmap", maps["rot_p1"]))),
              ("rot_m1_all", setting, T, dict(rec=("cellmap", maps["rot_m1"]))),
              ("cb_row_shift_all", setting, T, dict(rec=("cb_shift",))),
              ("E2_transpose_B_only", setting, T, dict(rec=("cellmap", maps["transpose"]), scope=("B",))),
              ("E3_msb_first_B_only", setting, T, dict(rec=("cellmap", maps["msb_first"]), scope=("B",))),
              ("E4_rev8_B_only", setting, T, dict(rec=("cellmap", maps["rev8"]), scope=("B",))),
              ("E5_product_B_only", setting, T, dict(rec=("product",), scope=("B",))),
              ("E7_sorted_B_only", setting, T, dict(rec=("sort",), scope=("B",))),
              ("cb_row_shift_B_only", setting, T, dict(rec=("cb_shift",), scope=("B",))),
              ("E5_product_A_only", setting, T, dict(rec=("product",), scope=("A",))),
              ("E7_sorted_A_only", setting, T, dict(rec=("sort",), scope=("A",))),
              ("truncated_A", setting, T // 5, dict(inc=("A",))),
              ("truncated_B", setting, T // 5, dict(inc=("B",))),
              ("pub_order_check_fails_B", setting, T // 5, dict(ofail=True))]
    return S


def invisible_perms_AB(c):
    """bit permutations (perm[i] = source position of output bit i) that keep CALA and CALB unchanged."""
    pats = [[int(x) for x in c["calibration"]["patterns"][k]] for k in ("CALA", "CALB")]
    out = []
    for perm in itertools.permutations(range(8)):
        if perm == tuple(range(8)):
            continue
        if all([p[perm[i]] for i in range(8)] == p for p in pats):
            out.append(perm)
    return out


def perm_census(c):
    pats = {k: [int(x) for x in v] for k, v in c["calibration"]["patterns"].items()}
    inv_all, inv_ab = 0, 0
    n = 0
    for perm in itertools.permutations(range(8)):
        if perm == tuple(range(8)):
            continue
        n += 1
        same = {k: [p[perm[i]] for i in range(8)] == p for k, p in pats.items()}
        inv_all += all(same.values())
        inv_ab += same["CALA"] and same["CALB"]
    return dict(n_nonidentity=n, invisible_to_all_4_canaries=inv_all, invisible_to_CALA_CALB_only=inv_ab)


def scen_stress1(ctx):
    S0 = [("copy_0.20_all", "K-median", 2000, dict(fam=("map", "copy", 0.20))),
         ("mirror_0.20_all", "K-median", 2000, dict(fam=("map", "mirror", 0.20))),
         ("copy_0.10_all", "K-layered", 2000, dict(fam=("map", "copy", 0.10))),
         ("mirror_0.10_all", "K-layered", 2000, dict(fam=("map", "mirror", 0.10))),
         ("carry_record_0.40_all", "K-median", 2000, dict(fam=("carry", 0.40))),
         ("carry_ff_all_0.40", "K-median", 2000, dict(fam=("exact", "n2f_all", 0.40))),
         ("carry_ff_all_0.45", "K-good", 2000, dict(fam=("exact", "n2f_all", 0.45))),
         ("reset_fail_all_0.50", "K-median", 2000, dict(fam=("exact", "n3_all", 0.50))),
         ("reset_fail_cross_0.50", "K-median", 2000, dict(fam=("exact", "n3_cross", 0.50))),
         ("map2_8_0.50_all", "K-median", 2000, dict(fam=("map", "map2_8", 0.50))),
         ("vneg_0.70_all (C1)", "K-median", 2000, dict(fam=("cellmap", "vneg", 0.70))),
         ("u5_0.80_all (C4)", "K-median", 2000, dict(fam=("cellmap", "u5", 0.80))),
         ("v5_0.70_all (C4)", "K-median", 2000, dict(fam=("cellmap", "v5", 0.70))),
         ("mul10_0.3075_all", "K-layered", 4000, dict(fam=("map", "mul10", 0.3075)))]
    return [(n, s, T // 2, kw) for n, s, T, kw in S0]


def scen_stress2(ctx, which):
    return {"stress2a": [("map2_8_0.45_all (rev-1 worst)", "K-median", 10000, dict(fam=("map", "map2_8", 0.45)))],
            "stress2b": [("mul10_0.4725_all (rev-1 worst)", "K-good", 10000, dict(fam=("map", "mul10", 0.4725)))],
            "stress2c": [("mul10_0.3725_all", "K-median", 5000, dict(fam=("map", "mul10", 0.3725)))]}[which]


def scen_noncommon(ctx):
    tgt = lambda role, k, job, slot: role == "target"                                    # noqa: E731
    c2 = lambda role, k, job, slot: role == "target" and k not in (2, 3)                 # noqa: E731
    s09 = lambda role, k, job, slot: job == "B" and slot <= 9                            # noqa: E731
    s04 = lambda role, k, job, slot: job == "B" and slot <= 4                            # noqa: E731
    kfonly = lambda role, k, job, slot: role == "kf"                                     # noqa: E731
    S = [("POS_copy_0.20_targets_only", "K-median", 1000, dict(fam=("map", "copy", 0.20), where=tgt)),
         ("C2_vneg_0.62_circuits_key_not_2_3", "K-median", 2000, dict(fam=("cellmap", "vneg", 0.62), where=c2)),
         ("slot_copy_0.20_B_slots_0_9", "K-median", 2000, dict(fam=("map", "copy", 0.20), where=s09)),
         ("slot_copy_0.20_B_slots_0_9", "K-median", 1000,
          dict(fam=("map", "copy", 0.20), where=s09, order_mode="registered")),
         ("slot_copy_0.20_B_slots_0_4", "K-median", 2000, dict(fam=("map", "copy", 0.20), where=s04)),
         ("slot_mul10_0.4725_B_slots_0_9", "K-good", 2000, dict(fam=("map", "mul10", 0.4725), where=s09)),
         ("kf_only_copy_0.30", "K-median", 500, dict(fam=("map", "copy", 0.30), where=kfonly))]
    return S


def scen_physics(ctx):
    """pre-job bypassed / not catching: leakage beyond the registered region (class (ii) broken in kf_gap/physics)."""
    return [(f"phys_{v}_prejob_bypassed", "K-median", 500, dict(fam=("phys", v)))
            for v in ("leak_cz_def|pL=0.001", "leak_cz_worst|pL=0.003", "leak_cz_worst|pL=0.01",
                      "leak_cz_worst|pL=0.015", "leak_cz_def|pL=0.015")]


def scen_honest(ctx):
    return [("honest", s, T, {}) for s, T in (("K-median", 1000), ("K-layered", 1000), ("K-median-x1.5", 1000),
                                              ("K-good", 300), ("K-slow", 300), ("K-mcm3", 300), ("K-mcm5", 300),
                                              ("K-median-x2", 300), ("K-median-x2.5", 300))]


def main():
    t0 = time.time()
    ctx = H.Ctx()
    rows = []
    extra = {}
    if GROUP == "perm":
        extra["census"] = perm_census(ctx.c)
        perms = invisible_perms_AB(ctx.c)
        extra["n_perms_invisible_to_CALA_CALB"] = len(perms)
        agg_all, agg_b = None, None
        rng = np.random.default_rng(L.seed_of("t7|perm"))
        w = H.World(ctx, "K-median")
        for i, perm in enumerate(perms):
            m = H.bitperm_map(list(perm))
            o = H.simulate(ctx, w, 20, rng, ("cellmap", m), ("A", "B"))
            agg_all = H.merge(agg_all, H.summarise(o))
            o = H.simulate(ctx, w, 10, rng, ("cellmap", m), ("B",))
            agg_b = H.merge(agg_b, H.summarise(o))
            if i % 100 == 0:
                print(i, time.time() - t0, flush=True)
        agg_all.update(name="perm575_all_jobs x20", setting="K-median")
        agg_b.update(name="perm575_B_only x10", setting="K-median")
        rows = [agg_all, agg_b]
    else:
        if GROUP.startswith("rec"):
            S = scen_rec(ctx, GROUP)
        elif GROUP.startswith("stress2"):
            S = scen_stress2(ctx, GROUP)
        else:
            S = dict(stress1=scen_stress1, noncommon=scen_noncommon, honest=scen_honest,
                     physics=scen_physics)[GROUP](ctx)
        for name, setting, T, kw in S:
            r = run(ctx, name, setting, T, seed_tag=kw.get("order_mode", "random"), **kw)
            rows.append(r)
            print(f"{name:42s} {setting:14s} T={r['T']:6d} v41 false={r['v41_false_reported']} "
                  f"rev1 false={r['rev1_false_reported']} succ={r['v41_success']} stopA={r['stop_v41']} "
                  f"validB={r['v41_validB']} rawB={r['raw_false_campaigns_B']} kfgA={r['A_kfg']} "
                  f"t={time.time() - t0:.0f}s", flush=True)
    out = dict(group=GROUP, registration_sha256=ctx.sha, rows=rows, seconds=time.time() - t0, **extra)
    L.dumpj(out, os.path.join(L.OUT, f"t7_{GROUP}.json"))


if __name__ == "__main__":
    main()
