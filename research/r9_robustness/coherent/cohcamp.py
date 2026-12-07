"""cohcamp.py -- r9 / coherent: end-to-end campaign v4.1 decision path on exact coherent-error laws (simulation only).

The registered decision path is the one of the w13 protocol simulator v41sim.run_batch (read-only import, pinned):
per-shot i.i.d. records in row order, rule S v3 (w9_rules3/rule_s_v3.py + prereg v3, sha256 checked at load), the
order guard, the bit-order canaries CALA..CALD, the KF alarm (rule-S certification / independence / KF order guard),
KAT verdicts (k = 2, 3) and the gate, KF-G (kfg_v41) on the Job A KF PUB and on the Job B KF replica, the strict
replica rule, Job B PUB-order randomisation (irrelevant here: the coherent errors are slot independent), outcomes.
Counterfactual Job B is drawn for every trial (reported outcomes use only RUN_B trials) so that the defence that
blocked each raw false certification can be counted.

Identity of PUBs: the frozen registration campaign_v4_1.json (sha256 checked) is relabelled IN MEMORY: target PUBs
-> 'TGT01'..'TGT10' carrying keys 1..10 (an arbitrary assignment of OUR labels; the delivered IDs and their sealed
keys are never read), KAT PUBs -> 'KAT_2', 'KAT_3', the KF PUB -> 'KF'; CAL IDs unchanged.  Shots, roles, job
structure and every rule constant are the registered ones.

Calibration pre-job (calibration_prejob block, prejob_v41.STATS / thresholds, read from the registration):
P1 modal cell of KF0 / CALZ / CALT / CALZXT, P2 S_leak (KF0), P3 S_q0 (CALZ), P4 S_q1 (CALT); 2,048 shots each;
P0 / P5 (integrity, usage) are assumed to pass.  P(START) by Monte Carlo (multinomial counts, joint per PUB, PUBs
independent) and the three count rules also exactly (convolution power of the per-shot h distribution).
"""
from __future__ import annotations

import copy
import os
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402

W11 = os.path.join(C.R6, "w11_campaign_v4")
for _p in (C.W13P, W11):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import v41lib as V  # noqa: E402  (check_upstream() runs at import: pinned upstream hashes)
import v41sim as S  # noqa: E402
import prejob_v41 as PJ  # noqa: E402

_CTX = {}


def campaign():
    """(relabelled campaign dict, key of each relabelled target/KAT label, rule S object)."""
    if not _CTX:
        if C.sha256_file(C.CAMPAIGN) != C.CAMPAIGN_SHA:
            raise RuntimeError("campaign_v4_1.json sha256 differs from the frozen registration")
        c0 = C.loadj(C.CAMPAIGN)
        c = copy.deepcopy(c0)
        tgt, kat, kf = [], [], []
        for j in c["jobs"]:
            for p in j["pubs"]:
                lst = {"target": tgt, "kat": kat, "kf": kf}.get(p["role"])
                if lst is not None and p["id"] not in lst:
                    lst.append(p["id"])
        assert len(tgt) == 10 and len(kat) == 2 and len(kf) == 1
        relabel, keys = {}, {}
        for i, cid in enumerate(tgt):
            relabel[cid] = f"TGT{i + 1:02d}"
            keys[relabel[cid]] = i + 1
        for cid, k in zip(kat, C.KAT_KEYS):
            relabel[cid] = f"KAT_{k}"
            keys[relabel[cid]] = k
        relabel[kf[0]] = "KF"
        for j in c["jobs"]:
            for p in j["pubs"]:
                p["id"] = relabel.get(p["id"], p["id"])
        del relabel, tgt, kat, kf                         # delivered IDs are not kept
        rs = V.WL.rule()[1]
        _CTX.update(c=c, keys=keys, rs=rs)
    return _CTX["c"], _CTX["keys"], _CTX["rs"]


class Source:
    """LawSource-compatible object for v41sim.run_batch (slot-independent noise; spec None)."""

    def __init__(self, laws, keys):
        self.laws = {k: C.norm(v) for k, v in laws.items()}
        self.keys = keys
        self.spec = None
        self.truth = self

    def key(self, cid):
        return self.keys[cid]

    def noisy(self, cid, role, job):
        return False

    def law(self, cid, role, job, noisy=None):
        if role in ("target", "kat"):
            return self.laws[f"d{self.keys[cid]}"]
        if role == "kf":
            return self.laws["KF"]
        return self.laws[cid]


def run_campaigns(laws, T, tag):
    c, keys, rs = campaign()
    b = S.run_batch(c, Source(laws, keys), T, tag, rs, counterfactual_B=True)
    for k in ("cellsA", "cellsB", "resA"):
        b.pop(k, None)
    return b


def reduce_batches(batches):
    """Aggregates (no IDs) for the registered v4.1 protocol, plus rev 1 for reference."""
    T = sum(b["T"] for b in batches)
    cat = lambda f: np.concatenate([f(b) for b in batches])  # noqa: E731
    sm = S.summarize(batches, "coh")
    db = S.defence_breakdown(batches)
    out = dict(trials=T)
    for proto in ("v41", "v4"):
        run = cat(lambda b: b[f"run_b_{proto}"])
        o = lambda f, p=proto: cat(lambda b: b["per"][p][f])  # noqa: E731
        valid = o("valid")
        oc = o("outcome")
        n_ok = o("n_ok")
        n_false = o("n_false")
        rep = run & valid
        n_ok_rep = np.where(rep, n_ok, 0)
        n_false_rep = np.where(rep, n_false, 0)
        succ = int((oc == "success").sum())
        fc_c = int((oc == "failure-false-certification").sum())
        nfr = int(n_false_rep.sum())
        r = dict(
            p_run_b=float(run.mean()), n_run_b=int(run.sum()),
            p_valid_and_run=float(rep.mean()), p_valid_given_run=float(rep.sum() / max(1, run.sum())),
            n_success=succ, p_success=succ / T, cp95_success=C.clopper_pearson(succ, T),
            outcomes={k: int((oc == k).sum()) for k in ("success", "failure-false-certification", "partial",
                                                        "no-conclusion")},
            expected_correct_certs=float(n_ok_rep.mean()),
            expected_correct_certs_raw_counterfactual=float(n_ok.mean()),
            false_cert_tables_reported=nfr, false_cert_per_campaign=nfr / T,
            false_cert_per_campaign_upper95=C.poisson_upper95(nfr) / T,
            false_cert_campaigns_reported=fc_c, p_false_cert_campaign=fc_c / T,
            p_false_cert_campaign_upper95=C.upper95_one_sided(fc_c, T),
            raw_false_cert_tables_counterfactual=int(n_false.sum()),
            raw_false_cert_campaigns_counterfactual=int((n_false > 0).sum()),
            p_cert_correct_by_key_reported_in_key_order=sm[proto]["p_cert_correct_by_key_in_key_order"],
            p_cert_correct_by_key_raw_in_key_order=[float(cat(lambda b, d=d, p=proto: b["per"][p]["per_key_ok"][d])
                                                          .mean()) for d in C.KEYS],
            p_false_by_key_raw_in_key_order=[float(cat(lambda b, d=d, p=proto: b["per"][p]["per_key_false"][d])
                                                   .mean()) for d in C.KEYS],
            stop_B_reasons_given_run=dict(
                canary=int((run & o("canaryB")).sum()), replica_fail=int((run & o("rep_fail")).sum()),
                kf_frozen=int((run & o("kf_frozenB")).sum()), order_guard_nontarget=int((run & o("ogB")).sum()),
                kf_g=int((run & o("kfgB")).sum()) if proto == "v41" else 0,
                invalid_total=int((run & ~valid).sum())),
            defences_raw_false=db[proto])
        out[proto] = r
    # exclusive attribution of every campaign (v4.1): first stopping defence in a fixed order
    g = {k: cat(lambda b, k=k: b["gate"][k]) for k in ("canary", "swap", "pipe", "kf_frozen", "og", "kat_not_cert")}
    kfgA = cat(lambda b: b["kfgA"])
    run = cat(lambda b: b["run_b_v41"])
    o = lambda f: cat(lambda b: b["per"]["v41"][f])  # noqa: E731
    valid, n_ok, n_false = o("valid"), o("n_ok"), o("n_false")
    lab = np.full(T, "", dtype=object)
    order_A = (("A_canary", g["canary"]), ("A_KAT_wrong_key", g["swap"] | g["pipe"]), ("A_KF_alarm", g["kf_frozen"]),
               ("A_order_guard", g["og"]), ("A_KAT_not_certified", g["kat_not_cert"]), ("A_KF_G", kfgA))
    for nm, m in order_A:
        lab[(lab == "") & ~run & m] = nm
    lab[(lab == "") & ~run] = "A_other"
    order_B = (("B_canary", o("canaryB")), ("B_replica_KAT", o("rep_fail")), ("B_KF_alarm", o("kf_frozenB")),
               ("B_order_guard", o("ogB")), ("B_KF_G", o("kfgB")))
    for nm, m in order_B:
        lab[(lab == "") & run & ~valid & m] = nm
    lab[(lab == "") & run & ~valid] = "B_other_invalid"
    rep = run & valid
    lab[(lab == "") & rep & (n_false > 0)] = "valid_false_certification"
    lab[(lab == "") & rep & (n_ok == 10)] = "success"
    lab[(lab == "") & rep & (n_ok > 0)] = "valid_partial"
    lab[(lab == "") & rep] = "valid_no_certification"
    names = [n for n, _ in order_A] + ["A_other"] + [n for n, _ in order_B] + [
        "B_other_invalid", "valid_false_certification", "success", "valid_partial", "valid_no_certification"]
    out["attribution_v41_exclusive"] = {n: int((lab == n).sum()) for n in names}
    out["n_ok_hist_valid_v41"] = np.bincount(n_ok[rep], minlength=11).tolist()
    out["n_ok_hist_raw_counterfactual_v41"] = np.bincount(n_ok, minlength=11).tolist()
    gA = sm["gate_reasons_A"]
    kat_v = {k: cat(lambda b, k=k: b["gate"]["kat_v"][k]) for k in C.KAT_KEYS}
    out["gate_A"] = dict(
        reasons_counts=gA,
        kat_verdicts={str(k): {nm: int((kat_v[k] == i).sum()) for i, nm in
                               enumerate(("PASS", "SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED"))}
                      for k in C.KAT_KEYS},
        p_kat_gate_stop=float(cat(lambda b: b["gate"]["swap"] | b["gate"]["pipe"] | b["gate"]["kat_not_cert"]).mean()),
        p_canary_stop=float(cat(lambda b: b["gate"]["canary"]).mean()),
        p_kf_frozen_stop=float(cat(lambda b: b["gate"]["kf_frozen"]).mean()),
        p_order_guard_stop=float(cat(lambda b: b["gate"]["og"]).mean()),
        p_kfg_alarm=float(cat(lambda b: b["kfgA"]).mean()),
        kfg_logE_quantiles_50_99_999=sm["kfg_logE_A_q"], kfg_logE_max=sm["kfg_logE_A_max"])
    out["kfg_B_logE_max"] = sm["kfg_logE_B_max"]
    return out


# ============================================================================================ pre-job
def prejob_block():
    c0 = C.loadj(C.CAMPAIGN)
    return c0["calibration_prejob"]


def _conv_power(pmf, n):
    """pmf of the sum of n i.i.d. integer variables with pmf (index = value)."""
    res = np.array([1.0])
    base = np.asarray(pmf, float)
    while n:
        if n & 1:
            res = np.convolve(res, base)
        n >>= 1
        if n:
            base = np.convolve(base, base)
        res = res[:20000]
        base = base[:20000]
    return res


def prejob(laws, n_mc=20000, seed_tag="pre"):
    """P(START) and per-rule flag probabilities of the registered calibration pre-job under these laws."""
    blk = prejob_block()
    rng = np.random.default_rng(C.seed_of(seed_tag))
    shots = {p["id"]: int(p["shots"]) for p in blk["pubs"]}
    expected = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
    rules = blk["rules"]
    pass_pub = {}
    flags = {}
    exact = {}
    expected_stat = {}
    for p in blk["pubs"]:
        cid = p["id"]
        P = C.norm(laws[cid])
        cnt = rng.multinomial(shots[cid], P, size=n_mc)
        ok = np.argmax(cnt, axis=1) == expected[cid]
        flags[f"P1_modal_{cid}"] = float(1 - ok.mean())
        for rn, rule in rules.items():
            if rule["circuit"] != cid:
                continue
            h = PJ.STATS[rn]()
            stat = cnt @ h
            ex = stat > int(rule["count_threshold"])
            flags[rn] = float(ex.mean())
            ok &= ~ex
            pmf = np.bincount(h, weights=P, minlength=int(h.max()) + 1)
            dist = _conv_power(pmf, shots[cid])
            exact[rn] = float(dist[int(rule["count_threshold"]) + 1:].sum())
            expected_stat[rn] = dict(mean_count=float(shots[cid] * (P @ h)), threshold=int(rule["count_threshold"]),
                                     rate=float(shots[cid] * (P @ h)) / float(rule["denominator"]),
                                     rate_threshold=float(rule["rate_threshold"]))
        pass_pub[cid] = float(ok.mean())
        expected_stat[f"p_expected_cell_{cid}"] = float(P[expected[cid]])
        expected_stat[f"modal_cell_of_law_{cid}"] = int(np.argmax(P))
    p_start = float(np.prod(list(pass_pub.values())))
    rep = PJ.report({cid: C.norm(laws[cid]) * shots[cid] for cid in shots})
    return dict(p_start=p_start, p_do_not_start=1 - p_start, pass_by_pub=pass_pub, flag_prob_mc=flags,
                flag_prob_exact_count_rules=exact, expectations=expected_stat, report_only_expected=rep, n_mc=n_mc)
