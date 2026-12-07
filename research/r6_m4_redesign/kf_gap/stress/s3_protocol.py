"""s3_protocol.py -- whole FROZEN campaign-v4 protocol under key-free dependence noise (kf_gap / stress, part 1).

SIMULATION ONLY.  Each trial is one campaign along the registered graph A -> gate -> B -> referee, simulated with the
w11 frozen-protocol simulator (w11_campaign_v4/w11sim.py, read-only import; its identity with the pinned analyst /
referee tools is tested in w11 s2b_chain_check.py): per-shot records in row order from the noisy law of EVERY PUB
(targets, KAT k = 2, 3 in A and as replicas in B, KF in A and B, CALA..CALD), rule S v3 on (full, D0, D1) with the
registered index split, order guard, bit-order canary, KAT verdicts, gate_decision, job_b_validity with the strict
replica rule (revision 1), referee outcome.  The same noise law applies to every PUB of both jobs (the KAT circuits see
the SAME noise as the targets).
Counterfactual Job B: B is drawn for EVERY trial (independent of A, as on hardware); the reported protocol outcome uses
B only where the gate said RUN_B.  This gives, per trial, which defences would have blocked a raw false certification:
  KAT_A (a gate KAT not PASS), KF_A (KF certification / independence reject / KF order guard), CAN_A (canary),
  OG_A (any order-guard flag in A), REP_B (replica KAT wrong or not certified), KF_B (KF replica alarm), CAN_B, OG_B
  (order guard on a non-target PUB of B).
FALSE_CERTIFICATION reaching the referee = gate RUN_B and Job B valid and >= 1 target certified with a wrong key.
Outputs: out/s3/<setting>__<variant>__<eps>.json (one per cell, aggregated; per-key values in KEY order; no file IDs).
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B s3_protocol.py <setting> <variants,...|ALL>
         <eps,...|GRID> <trials> [workers] [tag]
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

WS = S.WS
CHUNK = 250
_CTX = {}
DEF = ["KAT_A", "KF_A", "CAN_A", "OG_A", "REP_B", "KF_B", "CAN_B", "OG_B"]


def ctx():
    if not _CTX:
        c, sha = WS.load_campaign()
        _CTX.update(c=c, sha=sha, laws=WS.Laws("x1"), rs=S.rule())
    return _CTX


def make_law_fn(spec, eps, setting, laws):
    nl = S.NoisyLaws(spec, eps, setting)

    def law_fn(cid, role, job, st):
        assert st == setting
        if role in ("target", "kat"):
            return nl.law(role, laws.key(cid))          # key resolved in memory only
        if role == "kf":
            return nl.law("kf", None)
        if role == "cal":
            return nl.law("cal", cid)
        raise ValueError(role)
    return law_fn


def task(args):
    setting, variant, eps, T, tag = args
    X = ctx()
    c, laws, rs = X["c"], X["laws"], X["rs"]
    spec = S.spec_by_variant(variant)
    law_fn = make_law_fn(spec, eps, setting, laws)
    rng = np.random.default_rng(S.seed_of(tag))
    J = WS.jobs_of(c)
    resA, _ = WS.simulate_job(c, J["A"], laws, setting, T, rng, rs, law_fn)
    g = WS.gate_arrays(c, J["A"], resA, laws, T)
    resB, _ = WS.simulate_job(c, J["B"], laws, setting, T, rng, rs, law_fn)      # counterfactual: every trial
    vb = WS.job_b_arrays(c, J["B"], resB, laws, T)
    kf_id = next(p["id"] for p in J["A"]["pubs"] if p["role"] == "kf")
    kat_ok_A = np.ones(T, bool)
    for k, v in g["kat_v"].items():
        kat_ok_A &= v == 0
    D = dict(KAT_A=~kat_ok_A, KF_A=g["kf_alarm"], CAN_A=g["canary_fail"], OG_A=g["order_guard"],
             REP_B=vb["replica_wrong"] | vb["replica_not_cert"], KF_B=vb["kf_alarm"], CAN_B=vb["canary_fail"],
             OG_B=vb["og_nontarget"])
    raw_false = vb["n_false"] > 0
    run_b = g["run_b"]
    valid_b = ~vb["invalid"]
    fc_rep = run_b & valid_b & raw_false
    # sanity: the defence decomposition reproduces the registered gate / validity logic
    blocked = np.zeros(T, bool)
    for k in DEF:
        blocked |= D[k]
    assert np.array_equal(~blocked, run_b & valid_b), "defence decomposition differs from gate/validity logic"
    out = dict(T=T, run_b=int(run_b.sum()), valid_b_cf=int(valid_b.sum()), fc_reported=int(fc_rep.sum()),
               raw_false_cf=int(raw_false.sum()), raw_false_cf_n_targets=int(vb["n_false"].sum()),
               success=int((run_b & valid_b & (vb["n_ok"] == vb["n_targets"]) & ~raw_false).sum()))
    out["defence_fires"] = {k: int(D[k].sum()) for k in DEF}
    out["defence_fires_given_raw_false"] = {k: int((D[k] & raw_false).sum()) for k in DEF}
    nfire = sum(D[k].astype(int) for k in DEF)
    out["sole_blocker_given_raw_false"] = {k: int((D[k] & (nfire == 1) & raw_false).sum()) for k in DEF}
    kat_fam = D["KAT_A"] | D["REP_B"]
    kf_fam = D["KF_A"] | D["KF_B"]
    oth = D["CAN_A"] | D["OG_A"] | D["CAN_B"] | D["OG_B"]
    out["fc_if_kf_gate_removed"] = int((raw_false & ~kat_fam & ~oth).sum())
    out["fc_if_kat_gate_and_replicas_removed"] = int((raw_false & ~kf_fam & ~oth).sum())
    out["fc_if_only_canary_and_order_guard"] = int((raw_false & ~oth).sum())
    out["gate_stop_reasons"] = {k: int(g[k].sum()) for k in ("canary_fail", "swap", "pipe", "kf_alarm", "order_guard",
                                                             "kat_not_certified")}
    out["kat_verdict_counts_A"] = {str(k): [int((g["kat_v"][k] == i).sum()) for i in range(4)] for k in (2, 3)}
    out["kat_verdict_counts_B"] = {str(k): [int((vb["kat_v"][k] == i).sum()) for i in range(4)] for k in (2, 3)}
    rA = resA[kf_id]
    out["kf_A"] = dict(alarm=int(g["kf_alarm"].sum()), indep_reject=int(rA["indep"].sum()),
                       rule_s_cert=int(rA["cert_s"].sum()), og=int(rA["og"].sum()),
                       log_EI_max=float(np.max(rA["log_EI"])), log_EI_median=float(np.median(rA["log_EI"])),
                       pair_margin_max=float(np.max(rA["pair_margin"])))
    out["kf_B_alarm"] = int(vb["kf_alarm"].sum())
    out["per_key_false_cf"] = [int(vb["per_key_false"][d].sum()) for d in S.KEYS]
    out["per_key_false_reported"] = [int((vb["per_key_false"][d] & run_b & valid_b).sum()) for d in S.KEYS]
    out["per_key_ok_cf"] = [int(vb["per_key_ok"][d].sum()) for d in S.KEYS]
    # certified wrong keys (which key) over targets, counterfactual (key-indexed histogram, no IDs)
    hist = np.zeros(11, int)
    for p in J["B"]["pubs"]:
        if p["role"] == "target":
            d = laws.key(p["id"])
            ck = resB[p["id"]]["cert_key"]
            m = (ck != 0) & (ck != d)
            hist += np.bincount(ck[m], minlength=11)
    out["wrong_key_hist_cf"] = hist.tolist()
    return (setting, variant, eps), out


def merge(parts):
    tot = {}
    for o in parts:
        for k, v in o.items():
            if isinstance(v, dict):
                d = tot.setdefault(k, {})
                for kk, vv in v.items():
                    if isinstance(vv, list):
                        d[kk] = [a + b for a, b in zip(d.get(kk, [0] * len(vv)), vv)]
                    elif kk.startswith("log_EI_max") or kk.startswith("pair_margin_max"):
                        d[kk] = max(d.get(kk, -np.inf), vv)
                    elif kk.startswith("log_EI_median"):
                        d.setdefault("_med", []).append(vv)
                    else:
                        d[kk] = d.get(kk, 0) + vv
            elif isinstance(v, list):
                tot[k] = [a + b for a, b in zip(tot.get(k, [0] * len(v)), v)]
            else:
                tot[k] = tot.get(k, 0) + v
    if "_med" in tot.get("kf_A", {}):
        tot["kf_A"]["log_EI_median_of_chunk_medians"] = float(np.median(tot["kf_A"].pop("_med")))
        tot["kf_A"].pop("log_EI_median", None)
    T = tot["T"]
    k = tot["fc_reported"]
    tot["p_fc_reported"] = k / T
    tot["wilson95_fc_reported"] = S.wilson(k, T)
    tot["upper95_one_sided_cp"] = S.clopper_pearson_upper(k, T)
    tot["p_raw_false_cf"] = tot["raw_false_cf"] / T
    tot["p_run_b"] = tot["run_b"] / T
    return tot


def main():
    setting = sys.argv[1]
    variants = [s["variant"] for s in S.family_specs()] if sys.argv[2] == "ALL" else sys.argv[2].split(",")
    eps_list = S.EPS_GRID if sys.argv[3] == "GRID" else [float(x) for x in sys.argv[3].split(",")]
    T = int(sys.argv[4])
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    tag = sys.argv[6] if len(sys.argv) > 6 else "main"
    os.makedirs(os.path.join(S.OUT, "s3"), exist_ok=True)
    t0 = time.time()
    c, csha = WS.load_campaign()
    jobs = []
    for v in variants:
        for e in eps_list:
            fn = os.path.join(S.OUT, "s3", f"{setting}__{v}__{S.eps_tag(e)}__{tag}.json")
            if os.path.exists(fn):
                continue
            for i in range(0, T, CHUNK):
                jobs.append((setting, v, e, min(CHUNK, T - i), f"s3|{tag}|{csha[:16]}|{setting}|{v}|{S.eps_tag(e)}|{i}"))
    by = {}
    with Pool(nw) as pool:
        for key, out in pool.imap_unordered(task, jobs, chunksize=1):
            by.setdefault(key, []).append(out)
            setting_, v, e = key
            n_done = sum(o["T"] for o in by[key])
            if n_done == T:
                tot = merge(by[key])
                tot.update(setting=setting_, variant=v, eps=e, tag=tag, campaign_sha256=csha,
                           spec=S.spec_by_variant(v), N_T=S.N_T,
                           note="aggregated counts; per-key lists in KEY order 1..10; no file IDs")
                S.dumpj(tot, os.path.join(S.OUT, "s3", f"{setting_}__{v}__{S.eps_tag(e)}__{tag}.json"))
                print(f"{setting_} {v} eps={e} T={T} FC_reported={tot['fc_reported']} "
                      f"W95={[round(x, 5) for x in tot['wilson95_fc_reported']]} raw_false_cf={tot['raw_false_cf']} "
                      f"run_b={tot['run_b']} fires={tot['defence_fires']} "
                      f"fc_noKF={tot['fc_if_kf_gate_removed']} fc_noKAT={tot['fc_if_kat_gate_and_replicas_removed']} "
                      f"wrongkeys={tot['wrong_key_hist_cf']} t={time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
