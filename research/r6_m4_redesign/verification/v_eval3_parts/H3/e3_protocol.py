"""e3_protocol.py -- H3: own Monte Carlo of the registered campaign-v4 protocol on own exact laws.

Usage: python -I e3_protocol.py SCENARIO CHUNK_INDEX TRIALS [BATCH]
  writes out/proto/<SCENARIO>__<CHUNK_INDEX>.json (aggregates only; per-key values in key order; no file IDs)

Protocol implemented from the frozen campaign_v4.json (sha256 checked) and prereg v3 (sha256 checked):
  Job A (gate): PUBs and shot counts read from campaign["jobs"][A]; per table own rule S v3 (h3lib.RuleS3) +
    registered order guard (z, frac); CAL tables: canary (modal cell = pattern cell) + order guard.
    STOP if: canary failure; a KAT certifies k^-1 (SWAP_ALARM) or another wrong key (PIPELINE_ERROR); KF certified by
    rule S (before the guard), KF independence e-value >= 1/alpha2, or KF order guard; any order-guard flag in Job A.
    RUN_B iff both KATs PASS, else STOP (no second attempt registered).
  Job B: PUBs read from campaign["jobs"][B].  INVALID if canary failure, a replica KAT certifies a wrong key, KF replica
    alarm, or an order-guard flag on a non-target PUB.  VALID_WITH_WARNING if a replica KAT is not certified.
    Target certified iff rule S certifies and the target's order guard does not flag.
  Campaign success = gate RUN_B, Job B valid (incl. VALID_WITH_WARNING), all 10 targets CERTIFIED_CORRECT, n_false = 0.
Rows are i.i.d. draws from the exact law in acquisition order (row index t; D0 = t mod 8 < 2).
Simulation roles: KAT circuits are simulated by key (2, 3); targets by key 1..10.  Which file ID carries which key is
irrelevant for i.i.d. sampling and is not used.
"""
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402

R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CAMP = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
# campaign_v4.json revisions seen during this verification (same jobs, PUBs, shots, gate; rev 1 adds the strict replica
# rule "INVALID if a replica KAT is not certified").  Both outcome tables are computed in every run.
CAMP_SHAS = {"a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2": "rev0",
             "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a": "rev1"}
PREREG = os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")
PREREG_SHA = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def sampler(p):
    cdf = np.cumsum(p)
    cdf /= cdf[-1]

    def draw(rng, T, N):
        u = rng.random((T, N))
        return np.minimum(np.searchsorted(cdf, u, side="right"), 255).astype(np.int64)
    return draw


def counts(cells, mask0):
    T = cells.shape[0]
    off = (np.arange(T) * 256)[:, None]
    full = np.bincount((cells + off).ravel(), minlength=T * 256).reshape(T, 256)
    c0 = cells[:, mask0]
    d0 = np.bincount((c0 + off).ravel(), minlength=T * 256).reshape(T, 256)
    return full, d0


def modal_ok(cells, pat):
    T = cells.shape[0]
    off = (np.arange(T) * 256)[:, None]
    c = np.bincount((cells + off).ravel(), minlength=T * 256).reshape(T, 256)
    return np.argmax(c, axis=1) == pat, c[:, pat] / cells.shape[1]


def main():
    scen = sys.argv[1]
    chunk = int(sys.argv[2])
    trials = int(sys.argv[3])
    batch = int(sys.argv[4]) if len(sys.argv) > 4 else 250
    neg = sys.argv[5] if len(sys.argv) > 5 else ""          # negative-control mode (implementation check only)
    t0 = time.time()
    cs = sha(CAMP)
    assert cs in CAMP_SHAS, "campaign_v4.json changed to an unknown revision"
    rev_read = CAMP_SHAS[cs]
    assert sha(PREREG) == PREREG_SHA, "prereg v3 changed"
    camp = json.load(open(CAMP))
    if rev_read == "rev1":
        assert camp["job_b_validity"].get("strict_replica") is True
    prereg = json.load(open(PREREG))
    rs = H.RuleS3(prereg, camp["design"]["rule_design"])
    z, frac = float(camp["order_guard"]["z"]), float(camp["order_guard"]["frac"])
    pats = {k: H.pattern_cell(v) for k, v in camp["calibration"]["patterns"].items()}
    katkeys = list(camp["kat_key_set"])
    jobs = {j["name"]: j for j in camp["jobs"]}
    A, B = jobs["A"], jobs["B"]
    assert B["after"] == {"job": "A", "decision": "RUN_B"}
    assert not camp["second_attempt"]["registered"]
    Z = np.load(os.path.join(HERE, "out", "e1_laws_bykey.npz"))
    if scen in list(Z["scenarios"]):
        seed_idx = H.SCENARIOS.index(scen)
    else:                                   # report-only extra factors (e1b_extra_laws.py)
        Z = np.load(os.path.join(HERE, "out", "e1b_laws_extra.npz"))
        seed_idx = 100 + list(Z["scenarios"]).index(scen)
    si = list(Z["scenarios"]).index(scen)
    assert list(Z["kat_keys"]) == sorted(katkeys)
    calnames = list(Z["cal_names"])

    # simulation assignment of laws to PUB slots (roles only)
    def assign(job):
        slots = []
        kat_i = 0
        tgt_i = 0
        for pub in job["pubs"]:
            role = pub["role"]
            if role == "kat":
                k = sorted(katkeys)[kat_i]
                kat_i += 1
                slots.append(dict(role="kat", key=k, N=int(pub["shots"]), law=Z["kat"][si, sorted(katkeys).index(k)]))
            elif role == "target":
                tgt_i += 1
                slots.append(dict(role="target", key=tgt_i, N=int(pub["shots"]), law=Z["target"][si, tgt_i - 1]))
            elif role == "kf":
                slots.append(dict(role="kf", key=0, N=int(pub["shots"]), law=Z["kf"][si]))
            elif role == "cal":
                slots.append(dict(role="cal", name=pub["id"], N=int(pub["shots"]),
                                  law=Z["cal"][si, calnames.index(pub["id"])], pat=pats[pub["id"]]))
            else:
                raise ValueError(role)
        return slots

    SA, SB = assign(A), assign(B)
    assert sum(s["role"] == "target" for s in SB) == 10 and sum(s["role"] == "kat" for s in SA) == 2
    def swap_uv(L):
        return L.reshape(16, 16).T.reshape(256).copy()

    if neg:
        # deliberately wrong inputs; the registered protocol must turn each into STOP / INVALID / FALSE_CERTIFICATION
        for job_slots in (SA, SB):
            for s in job_slots:
                if neg == "target_wrong_key" and s["role"] == "target" and s["key"] == 1:
                    s["law"] = Z["target"][si, 1]                    # file labelled key 1 actually runs key 2
                if neg == "target_swap" and s["role"] == "target":
                    s["law"] = swap_uv(Z["target"][si, s["key"] - 1])  # ca <-> cb swap on every target (job B only)
                if neg == "kat_swap" and s["role"] == "kat" and s["key"] == 2:
                    s["law"] = swap_uv(Z["kat"][si, 0])
                if neg == "canary_swap" and s["role"] == "cal" and s["name"] == "CALA":
                    s["law"] = Z["cal"][si, calnames.index("CALB")]
                if neg == "kf_keyed" and s["role"] == "kf":
                    s["law"] = Z["target"][si, 4]                    # KF replaced by a keyed circuit
        if neg == "replica_swap":                                     # swap appears only in job B (KAT replicas + targets)
            for s in SB:
                if s["role"] in ("kat", "target"):
                    s["law"] = swap_uv(s["law"])
    for s in SA + SB:
        s["draw"] = sampler(s["law"])
        s["sort_rows"] = bool(neg == "target_grouped_rows" and s["role"] == "target" and s["key"] == 3)

    ss = np.random.SeedSequence(entropy=20261207, spawn_key=(seed_idx, chunk))
    rng = np.random.Generator(np.random.PCG64(ss))

    agg = dict(trials=0, success_rev0=0, success_rev1=0, gate_run_b=0, gate_stop=0, stop_reasons={},
               b_invalid_rev0=0, b_invalid_rev1=0, b_warning_rev0=0, invalid_reasons={}, outcome_rev0={},
               outcome_rev1={}, n_correct_hist_valid_rev0=[0] * 11, false_cert_targets_reported_rev1=0,
               target_cert_correct_by_key=[0] * 10, target_false_by_key=[0] * 10, target_guard_flag=0,
               false_cert_targets_raw=0, false_cert_targets_reported_rev0=0,
               kat_A={"PASS": 0, "NOT_CERTIFIED": 0, "SWAP_ALARM": 0, "PIPELINE_ERROR": 0},
               kat_B={"PASS": 0, "NOT_CERTIFIED": 0, "SWAP_ALARM": 0, "PIPELINE_ERROR": 0},
               kf_alarm_A=0, kf_alarm_B=0, kf_cert_any=0, kf_indep_reject_any=0, kf_max_logEI=-np.inf,
               canary_fail_A=0, canary_fail_B=0, cal_min_modal_frac=1.0, guard_flags_nontarget=0,
               target_min_logEI_min=np.inf, target_min_pairmargin_min=np.inf,
               target_wrong_key_max_pairmin=-np.inf)

    def simulate(slots, T):
        mask = {}
        res = []
        rs_idx, fulls, d0s = [], [], []
        for i, s in enumerate(slots):
            cells = s["draw"](rng, T, s["N"])
            if s.get("sort_rows"):
                cells = np.sort(cells, axis=1)          # outcome-grouped row order (e.g. shot-branching memory)
            flag, worst = H.order_guard_flag(cells, z, frac)
            r = dict(slot=s, flag=flag)
            if s["role"] == "cal":
                ok, fr = modal_ok(cells, s["pat"])
                r["canary_ok"] = ok
                r["modal_frac"] = fr
            else:
                if s["N"] not in mask:
                    mask[s["N"]] = rs.d0_mask(s["N"])
                full, d0 = counts(cells, mask[s["N"]])
                rs_idx.append(i)
                fulls.append(full)
                d0s.append(d0)
            res.append(r)
            del cells
        F = np.concatenate(fulls, 0)
        D = np.concatenate(d0s, 0)
        dec = {k: [] for k in ("cert", "key", "dhat", "LI", "indep", "pmin", "npass", "Lm")}
        for b0 in range(0, F.shape[0], 2000):
            d = rs.decide(F[b0:b0 + 2000], D[b0:b0 + 2000])
            for k in dec:
                dec[k].append(d[k])
        dec = {k: np.concatenate(v) for k, v in dec.items()}
        # wrong-key pair minimum (for diagnostics): recompute pair mins
        for n, i in enumerate(rs_idx):
            sl = slice(n * T, (n + 1) * T)
            res[i].update({k: v[sl] for k, v in dec.items()})
            if slots[i]["role"] == "target":
                Lm = res[i]["Lm"]
                d = slots[i]["key"]
                wrong = np.delete(Lm, d - 1, axis=1).max(1)
                res[i]["wrong_pairmin_max"] = float(wrong.max())
        return res

    done = 0
    while done < trials:
        T = min(batch, trials - done)
        ra = simulate(SA, T)
        # ---- gate
        canary_ok = np.ones(T, bool)
        anyflag = np.zeros(T, bool)
        kat_pass_all = np.ones(T, bool)
        kat_alarm = np.zeros(T, bool)
        kf_alarm = np.zeros(T, bool)
        for r in ra:
            s = r["slot"]
            anyflag |= r["flag"]
            if s["role"] == "cal":
                canary_ok &= r["canary_ok"]
                agg["cal_min_modal_frac"] = min(agg["cal_min_modal_frac"], float(r["modal_frac"].min()))
            elif s["role"] == "kat":
                ck = np.where(r["cert"] & ~r["flag"], r["dhat"], 0)
                for t in range(T):
                    v = H.kat_verdict(int(ck[t]), s["key"])
                    agg["kat_A"][v] += 1
                verd_pass = ck == s["key"]
                wrong = (ck != 0) & (ck != s["key"])
                kat_pass_all &= verd_pass
                kat_alarm |= wrong
            elif s["role"] == "kf":
                al = r["cert"] | r["indep"] | r["flag"]
                kf_alarm |= al
                agg["kf_cert_any"] += int(r["cert"].sum())
                agg["kf_indep_reject_any"] += int(r["indep"].sum())
                agg["kf_max_logEI"] = max(agg["kf_max_logEI"], float(r["LI"].max()))
        agg["kf_alarm_A"] += int(kf_alarm.sum())
        agg["canary_fail_A"] += int((~canary_ok).sum())
        stop = (~canary_ok) | kat_alarm | kf_alarm | anyflag | ~kat_pass_all
        for nm, m in (("canary", ~canary_ok), ("kat_wrong_key", kat_alarm), ("kf_alarm", kf_alarm),
                      ("order_guard", anyflag), ("kat_not_pass", ~kat_pass_all)):
            agg["stop_reasons"][nm] = agg["stop_reasons"].get(nm, 0) + int(m.sum())
        runb = ~stop
        agg["gate_run_b"] += int(runb.sum())
        agg["gate_stop"] += int(stop.sum())
        # ---- job B (simulated for every trial; used only where the gate says RUN_B)
        rb = simulate(SB, T)
        canary_ok = np.ones(T, bool)
        inv_kat = np.zeros(T, bool)
        inv_kf = np.zeros(T, bool)
        inv_guard = np.zeros(T, bool)
        warn = np.zeros(T, bool)
        ncorr = np.zeros(T, int)
        nfalse = np.zeros(T, int)
        tminLI = np.full(T, np.inf)
        for r in rb:
            s = r["slot"]
            if s["role"] == "cal":
                canary_ok &= r["canary_ok"]
                inv_guard |= r["flag"]
                agg["cal_min_modal_frac"] = min(agg["cal_min_modal_frac"], float(r["modal_frac"].min()))
            elif s["role"] == "kat":
                ck = np.where(r["cert"] & ~r["flag"], r["dhat"], 0)
                for t in range(T):
                    agg["kat_B"][H.kat_verdict(int(ck[t]), s["key"])] += 1
                inv_kat |= (ck != 0) & (ck != s["key"])
                warn |= ck == 0
                inv_guard |= r["flag"]
            elif s["role"] == "kf":
                al = r["cert"] | r["indep"] | r["flag"]
                inv_kf |= al
                agg["kf_cert_any"] += int(r["cert"].sum())
                agg["kf_indep_reject_any"] += int(r["indep"].sum())
                agg["kf_max_logEI"] = max(agg["kf_max_logEI"], float(r["LI"].max()))
            elif s["role"] == "target":
                cert = r["cert"] & ~r["flag"]
                agg["target_guard_flag"] += int(r["flag"].sum())
                good = cert & (r["dhat"] == s["key"])
                bad = cert & (r["dhat"] != s["key"])
                ncorr += good
                nfalse += bad
                agg["target_cert_correct_by_key"][s["key"] - 1] += int(good.sum())
                agg["target_false_by_key"][s["key"] - 1] += int(bad.sum())
                tminLI = np.minimum(tminLI, r["LI"])
                agg["target_min_pairmargin_min"] = min(agg["target_min_pairmargin_min"],
                                                       float((r["pmin"] - rs.thr1).min()))
                agg["target_wrong_key_max_pairmin"] = max(agg["target_wrong_key_max_pairmin"],
                                                          r["wrong_pairmin_max"])
        agg["target_min_logEI_min"] = min(agg["target_min_logEI_min"], float(tminLI.min()))
        invalid = (~canary_ok) | inv_kat | inv_kf | inv_guard          # rev 0 rules
        invalid1 = invalid | warn                                        # rev 1: strict replica rule
        agg["canary_fail_B"] += int((~canary_ok).sum())
        agg["kf_alarm_B"] += int(inv_kf.sum())
        agg["guard_flags_nontarget"] += int(inv_guard.sum())
        for nm, m in (("canary", ~canary_ok), ("kat_wrong_key", inv_kat), ("kf_alarm", inv_kf),
                      ("order_guard_nontarget", inv_guard), ("replica_kat_not_certified", warn)):
            agg["invalid_reasons"][nm] = agg["invalid_reasons"].get(nm, 0) + int((m & runb).sum())
        agg["b_invalid_rev0"] += int((invalid & runb).sum())
        agg["b_invalid_rev1"] += int((invalid1 & runb).sum())
        agg["b_warning_rev0"] += int((warn & runb & ~invalid).sum())
        agg["false_cert_targets_raw"] += int(nfalse.sum())
        for rv, inv in (("rev0", invalid), ("rev1", invalid1)):
            valid = runb & ~inv
            agg["false_cert_targets_reported_" + rv] += int((nfalse * valid).sum())
            for t in range(T):
                if not runb[t]:
                    oc = "no-conclusion:gate-stop"
                elif inv[t]:
                    oc = "no-conclusion:B-invalid"
                elif nfalse[t] > 0:
                    oc = "failure-false-certification"
                elif ncorr[t] == 10:
                    oc = "success"
                elif ncorr[t] > 0:
                    oc = "partial"
                else:
                    oc = "no-conclusion:no-certification"
                agg["outcome_" + rv][oc] = agg["outcome_" + rv].get(oc, 0) + 1
                if rv == "rev0" and valid[t]:
                    agg["n_correct_hist_valid_rev0"][int(ncorr[t])] += 1
            succ = valid & (ncorr == 10) & (nfalse == 0)
            agg["success_" + rv] += int(succ.sum())
        agg["trials"] += T
        done += T
    agg["scenario"] = scen
    agg["chunk"] = chunk
    agg["campaign_sha256_at_start_of_run"] = cs
    agg["campaign_revision_read"] = rev_read
    agg["campaign_sha256_at_end_of_run"] = sha(CAMP)
    agg["elapsed_s"] = time.time() - t0
    agg["negative_control"] = neg
    sub = "proto" if not neg else "negctrl"
    os.makedirs(os.path.join(HERE, "out", sub), exist_ok=True)
    tag = f"{scen}__{chunk}" + (f"__{neg}" if neg else "")
    json.dump(agg, open(os.path.join(HERE, "out", sub, tag + ".json"), "w"), indent=1,
              default=lambda o: float(o))
    print(scen, chunk, agg["trials"], "success rev0/rev1", agg["success_rev0"], agg["success_rev1"], "elapsed", round(agg["elapsed_s"], 1))


if __name__ == "__main__":
    main()
