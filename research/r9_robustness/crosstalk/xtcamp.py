"""xtcamp.py -- campaign v4.1 end-to-end Monte Carlo on crosstalk laws (simulation only).

Re-uses the registered decision path through the w13 vectorised simulator (read-only import):
  w13_campaign_v4_1/protocol/v41sim.run_batch -> w11sim primitives (rule S v3 decide_batch on full / D0 / D1 with the
  registered index split, order guard, canaries, frozen KF alarm, KAT verdicts, gate, strict-replica Job B validity)
  + KF-G (kfg_v41, Job A STOP / Job B INVALID) + Job B PUB-order randomisation (irrelevant here: the crosstalk noise is
  slot-independent).
The registered Job A / Job B PUB lists are used with SYNTHETIC labels: every delivered ID of a target, KAT or KF is
replaced by a label of this track ("T01".."T10" = targets of keys 1..10, "K02"/"K03" = KAT circuits of keys 2 and 3,
"KF"), so no delivered file ID is touched and no file-ID -> key mapping exists anywhere.  The CAL canary IDs are public
pattern names and are kept.  Roles, shots, order and every protocol constant come from campaign_v4_1.json (sha256
checked).  Laws are 256-cell arrays with cell x = 16 u + v (the registered record convention).
"""
from __future__ import annotations

import copy
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402

PROTO = os.path.join(X.W13, "protocol")
if PROTO not in sys.path:
    sys.path.insert(0, PROTO)
import v41lib as V  # noqa: E402  (check_upstream: sha256 of the frozen upstream files)
import v41sim as S  # noqa: E402


def synthetic_campaign(c):
    c2 = copy.deepcopy(c)
    for job in c2["jobs"]:
        nt, kats = 0, iter([2, 3])
        for p in job["pubs"]:
            if p["role"] == "target":
                nt += 1
                p["id"] = f"T{nt:02d}"
            elif p["role"] == "kat":
                p["id"] = f"K{next(kats):02d}"
            elif p["role"] == "kf":
                p["id"] = "KF"
    for job in c2["jobs"]:
        assert sorted(p["id"] for p in job["pubs"] if p["role"] == "kat") == ["K02", "K03"]
    assert sorted(p["id"] for p in c2["jobs"][1]["pubs"] if p["role"] == "target") == [f"T{d:02d}" for d in X.KEYS]
    return c2


class Src:
    """law source + referee truth for the synthetic labels (key d of 'T0d' / 'K0d' is the label's number)."""
    spec = None

    def __init__(self, laws):
        self.laws = {k: np.asarray(v, float).ravel() / np.sum(v) for k, v in laws.items()}
        self.truth = self

    def key(self, cid):
        return int(cid[1:])

    def law(self, cid, role, job, noisy=None):
        if role in ("target", "kat"):
            return self.laws[f"d{self.key(cid)}"]
        if role == "kf":
            return self.laws["KF"]
        return self.laws[cid]


_CTX = {}


def ctx():
    if not _CTX:
        c, sha = X.load_campaign()
        _CTX.update(c=synthetic_campaign(c), sha=sha, rs=V.WL.rule()[1])
    return _CTX


def run(laws, T, tag):
    """T campaigns (counterfactual Job B drawn for every trial).  Returns the reduced per-trial arrays."""
    k = ctx()
    b = S.run_batch(k["c"], Src(laws), T, tag, k["rs"], counterfactual_B=True)
    o = b["per"]["v41"]
    g = b["gate"]
    red = dict(
        T=T,
        run_b=b["run_b_v41"], run_b_v4=b["run_b_v4"], kfgA=b["kfgA"], kfgA_logE=b["kfgA_logE"],
        g_canary=g["canary"], g_swap=g["swap"], g_pipe=g["pipe"], g_kf_frozen=g["kf_frozen"], g_og=g["og"],
        g_kat_not_cert=g["kat_not_cert"], kat2_v=g["kat_v"][2], kat3_v=g["kat_v"][3],
        valid=o["valid"], n_ok=o["n_ok"], n_false=o["n_false"], kfgB=o["kfgB"], kfgB_logE=o["kfgB_logE"],
        kf_frozenB=o["kf_frozenB"], rep_fail=o["rep_fail"], canaryB=o["canaryB"], ogB=o["ogB"],
        outcome=o["outcome"].astype(str), reported_false=o["reported_false"],
        per_key_ok=np.stack([o["per_key_ok"][d] for d in X.KEYS], 1),
        per_key_false=np.stack([o["per_key_false"][d] for d in X.KEYS], 1),
    )
    return red


def concat(reds):
    out = {}
    for k in reds[0]:
        if k == "T":
            out[k] = sum(r[k] for r in reds)
        else:
            out[k] = np.concatenate([np.asarray(r[k]) for r in reds])
    return out


def upper95(k, n):
    """exact one-sided 95 % Clopper-Pearson upper bound for a binomial proportion."""
    if n == 0:
        return 1.0
    if k == 0:
        return 1.0 - 0.05 ** (1.0 / n)
    from scipy.stats import beta
    return float(beta.ppf(0.95, k + 1, n - k)) if k < n else 1.0


def wilson(k, n):
    return V.wilson(k, n)


def summarize(r):
    T = int(r["T"])
    run = r["run_b"]
    valid_run = run & r["valid"]
    oc = r["outcome"]
    succ = int((oc == "success").sum())
    rep_false = r["reported_false"]
    n_fc_campaigns = int((oc == "failure-false-certification").sum())
    n_fc_tables = int(rep_false.sum())
    # expected number of correct certifications reported per campaign (0 when STOP / INVALID)
    n_ok_rep = np.where(valid_run, r["n_ok"], 0)
    # stop reasons at A (a trial can have several alarms; 'kat_not_certified_only' = no alarm but a KAT not PASS)
    kat_any = r["g_swap"] | r["g_pipe"] | r["g_kat_not_cert"]
    stopA = ~run
    reasonsA = dict(
        KAT_any=int((stopA & kat_any).sum()), KAT_not_certified_only=int((stopA & r["g_kat_not_cert"]).sum()),
        KAT_swap_alarm=int((stopA & r["g_swap"]).sum()), KAT_pipeline_error=int((stopA & r["g_pipe"]).sum()),
        KF_G=int((stopA & r["kfgA"]).sum()), KF_frozen_alarm=int((stopA & r["g_kf_frozen"]).sum()),
        canary=int((stopA & r["g_canary"]).sum()), order_guard=int((stopA & r["g_og"]).sum()),
        KF_G_only=int((stopA & r["kfgA"] & ~kat_any & ~r["g_kf_frozen"] & ~r["g_canary"] & ~r["g_og"]).sum()),
        KAT_only=int((stopA & kat_any & ~r["kfgA"] & ~r["g_kf_frozen"] & ~r["g_canary"] & ~r["g_og"]).sum()))
    invB = run & ~r["valid"]
    reasonsB = dict(replica_KAT=int((invB & r["rep_fail"]).sum()), KF_G=int((invB & r["kfgB"]).sum()),
                    KF_frozen_alarm=int((invB & r["kf_frozenB"]).sum()), canary=int((invB & r["canaryB"]).sum()),
                    order_guard_non_target=int((invB & r["ogB"]).sum()))
    # raw (counterfactual) false certifications: Job B drawn for every trial
    raw = r["n_false"] > 0
    blocked = dict(raw_false_trials=int(raw.sum()), raw_false_tables=int(r["n_false"].sum()),
                   blocked_by_KAT_A=int((raw & kat_any).sum()), blocked_by_KF_G_A=int((raw & r["kfgA"]).sum()),
                   blocked_by_KF_frozen_A=int((raw & r["g_kf_frozen"]).sum()),
                   blocked_by_canary_A=int((raw & r["g_canary"]).sum()), blocked_by_OG_A=int((raw & r["g_og"]).sum()),
                   blocked_by_replica_B=int((raw & r["rep_fail"]).sum()), blocked_by_KF_G_B=int((raw & r["kfgB"]).sum()),
                   blocked_by_KF_frozen_B=int((raw & r["kf_frozenB"]).sum()),
                   blocked_by_canary_B=int((raw & r["canaryB"]).sum()), blocked_by_OG_B=int((raw & r["ogB"]).sum()),
                   not_blocked=int((raw & valid_run).sum()))
    raw_by_key = r["per_key_false"].sum(0).tolist()
    return dict(
        campaigns=T,
        p_run_b=float(run.mean()), p_job_b_valid_given_run=float(valid_run.sum() / max(1, run.sum())),
        p_run_b_and_valid=float(valid_run.mean()),
        p_all10=succ / T, n_all10=succ, wilson95_all10=wilson(succ, T),
        outcomes={o: int((oc == o).sum()) for o in ("success", "failure-false-certification", "partial",
                                                     "no-conclusion")},
        e_correct_reported=float(n_ok_rep.mean()), e_correct_raw_jobB=float(r["n_ok"].mean()),
        false_cert_campaigns=n_fc_campaigns, false_cert_tables=n_fc_tables,
        false_cert_per_campaign=n_fc_tables / T, upper95_false_cert_campaign_rate=upper95(n_fc_campaigns, T),
        upper95_false_cert_table_rate_per_target=upper95(n_fc_tables, 10 * T),
        kat_pass_rate_A={"2": float((r["kat2_v"] == 0).mean()), "3": float((r["kat3_v"] == 0).mean())},
        stop_reasons_A=reasonsA, invalid_reasons_B=reasonsB, raw_false_certifications=blocked,
        raw_false_by_key_in_key_order=raw_by_key,
        p_cert_correct_reported_by_key_in_key_order=(r["per_key_ok"] & valid_run[:, None]).mean(0).tolist(),
        kfg_logE_A_q50_q99_max=[float(np.quantile(r["kfgA_logE"], 0.5)), float(np.quantile(r["kfgA_logE"], 0.99)),
                                float(np.max(r["kfgA_logE"]))],
        kfg_alarm_rate_A=float(r["kfgA"].mean()), kfg_alarm_rate_B_all_trials=float(r["kfgB"].mean()))
