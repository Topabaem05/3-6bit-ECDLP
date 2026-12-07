"""t6: independent re-simulation of pipeline errors under the frozen v4 protocol, own code only:
own laws (t0, t4), own rule S v3 (h8lib.MyRuleS), own order guard / canary / referee from the rule TEXT of
campaign_v4.json.  campaign_v4.json was revised during this verification (rev 0 sha256 a3252589..., rev 1 sha256
6763d569...; campaign_v4_revisions.json).  Both revisions are evaluated on the SAME samples:
  rev 0  job_b_validity: replica KAT not certified -> VALID_WITH_WARNING; one pre-submission delivery audit
  rev 1  job_b_validity: replica KAT not certified -> INVALID (strict replica rule); delivery audit before EACH job on
         exactly the submitted circuits.
Gate rules (Job A) are the same in both revisions.

Protocol: Job A = KAT k=2, k=3, KF (8,192 each), CALA, CALB (8,192), CALC, CALD (2,048); gate rules [0]-[5];
Job B = 10 targets (keys 1..10), KAT replicas, KF replica (8,192 each), CALA..CALD (2,048); validity rules; outcome table.
Delivery audit model: own noiseless law of every compiled circuit vs the ideal law of its intended key (TVD > 1e-9).

Trial classes: detected (alarm STOP / INVALID / audit alarm), no_conclusion (KAT not certified without alarm, or valid
Job B without certification), success, partial, false_cert (valid Job B with >= 1 FALSE_CERTIFICATION; must be 0).
Usage: python -I t6_pipeline.py GROUP SCENARIO T SEED [i0:i1]
  GROUP: main | perm | perm_v3ctl | stage_sys | stage_single | circB
Writes out/t6_<GROUP>_<SCENARIO>[_i0-i1].json (aggregates only, no file IDs)."""
import itertools
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

CAMP = json.load(open(H.CAMPAIGN))
CAMP_SHA = H.sha256_file(H.CAMPAIGN)
RULE = H.MyRuleS(early_stop=True)
PATS = CAMP["calibration"]["patterns"]
JA = CAMP["jobs"][0]
JB = CAMP["jobs"][1]
N_T = int(CAMP["N_T"])
Z, FRAC = float(CAMP["order_guard"]["z"]), float(CAMP["order_guard"]["frac"])
KAT_KEYS = list(CAMP["kat_key_set"])
REVS = ("rev0", "rev1")
LK = np.load(os.path.join(H.HERE, "out", "laws_by_key.npz"))
EL = None
if os.path.exists(os.path.join(H.HERE, "out", "error_laws.npz")):
    EL = np.load(os.path.join(H.HERE, "out", "error_laws.npz"))
    EL_LABELS = list(EL["labels"])
    EL_SETS = list(EL["sets"])


def shots_of(job, role, name=None):
    for p in job["pubs"]:
        if p["role"] == role and (name is None or p["id"] == name):
            return int(p["shots"])
    raise KeyError(role)


SH_A = dict(kat=shots_of(JA, "kat"), kf=shots_of(JA, "kf"), **{c: shots_of(JA, "cal", c) for c in PATS})
SH_B = dict(target=shots_of(JB, "target"), kat=shots_of(JB, "kat"), kf=shots_of(JB, "kf"),
            **{c: shots_of(JB, "cal", c) for c in PATS})
assert SH_A["kat"] == SH_A["kf"] == N_T and SH_B["target"] == N_T


# ------------------------------------------------------------------------------------------- laws
class Laws:
    """circuit_error: error label of t4 (or None); circ_jobs: 'AB' (in the delivered files: every job) or 'B'
    (appears only in Job B, e.g. re-transpiled / re-compiled between the jobs); single: only the target with this key.
    audit: model the registered delivery audit (False = data-only, i.e. the audit is assumed to miss the error)."""

    def __init__(self, scn, circuit_error=None, single=None, circ_jobs="AB", audit=True):
        self.scn = scn
        self.T = LK[f"target_by_key|{scn}"]
        self.kf = LK[f"kf|{scn}"]
        self.cal = {c: LK[f"cal|{c}|{scn}"] for c in PATS}
        self.err = None
        self.single = single
        self.circ_jobs = circ_jobs
        self.audit_alarm = {r: False for r in REVS}
        if circuit_error is not None:
            i = EL_LABELS.index(circuit_error)
            self.err = EL["laws"][EL_SETS.index(scn), i]
            tv = EL["tvd_noiseless_vs_intended"][i]
            mismatch = bool((tv > 1e-9).any()) if single is None else bool(tv[single - 1] > 1e-9)
            if audit and mismatch:
                if circ_jobs == "AB":
                    self.audit_alarm = {"rev0": True, "rev1": True}
                else:                                # error introduced after Job A's audit: only rev 1 audits again
                    self.audit_alarm = {"rev0": False, "rev1": True}

    def target(self, k, job="B"):
        if self.err is not None and job in self.circ_jobs and (self.single is None or self.single == k):
            return self.err[k - 1]
        return self.T[k - 1]

    def kat(self, k, job):
        if self.err is not None and self.single is None and job in self.circ_jobs:
            return self.err[k - 1]
        return self.T[k - 1]


def sample(P, T, N, rng):
    c = np.cumsum(P)
    c = c / c[-1]
    return np.searchsorted(c, rng.random((T, N)), side="right").clip(0, 255).astype(np.int64)


PERM_CACHE = {}


def transform(rows, rec, rng):
    if rec is None:
        return rows
    if isinstance(rec, tuple):
        return PERM_CACHE.setdefault(rec, H.perm_cell_map(rec))[rows]
    u, v = rows >> 4, rows & 15
    if rec == "product":
        return 16 * u + rng.permuted(v, axis=1)
    if rec == "sort":
        return np.sort(rows, axis=1)
    if rec == "product+sort":
        return np.sort(16 * u + rng.permuted(v, axis=1), axis=1)
    if rec == "shift":
        return 16 * u + np.roll(v, 1, axis=1)
    raise ValueError(rec)


def analyze(rows):
    full, d0, d1 = RULE.split_counts(rows)
    r = RULE.decide(full, d0, d1)
    g = H.order_guard_rows(rows, Z, FRAC)
    cb = r["cert_key"].astype(int)
    return dict(cert_before=cb, cert=np.where(g, 0, cb), indep=r["indep_reject"], guard=g, d_hat=r["d_hat"])


def verdicts(cert, k):
    v = np.full(cert.shape, "NOT_CERTIFIED", dtype=object)
    v[cert == k] = "PASS"
    v[(cert != 0) & (cert != k)] = "PIPELINE_ERROR"
    v[cert == H.inv_mod(k)] = "SWAP_ALARM"
    return v


def empty():
    return dict(trials=0, detected=0, no_conclusion=0, success=0, partial=0, false_cert=0, n_false_targets_valid=0,
                n_false_raw_invalid=0, reasons={})


# ------------------------------------------------------------------------------------------- one campaign batch
def run_batch(laws, T, rng, rec=None, rec_jobs="AB", canaries=tuple(PATS)):
    out = {r: empty() for r in REVS}
    for r in REVS:
        out[r]["trials"] = T
    if all(laws.audit_alarm.values()):
        for r in REVS:
            out[r]["detected"] = T
            out[r]["reasons"]["DELIVERY_AUDIT"] = T
        return out

    def reason(name, mask, revs=REVS):
        for r in revs:
            out[r]["reasons"][name] = out[r]["reasons"].get(name, 0) + int(np.sum(mask))

    recA = rec if "A" in rec_jobs else None
    recB = rec if "B" in rec_jobs else None
    # ---------------- Job A (identical rules in rev 0 and rev 1)
    a_audit = laws.audit_alarm["rev0"] and laws.audit_alarm["rev1"]
    cal_ok = np.ones(T, bool)
    guard_any = np.zeros(T, bool)
    for c in PATS:
        rows = transform(sample(laws.cal[c], T, SH_A[c], rng), recA, rng)
        if c in canaries:
            cal_ok &= H.canary_ok_rows(rows, PATS[c])
        guard_any |= H.order_guard_rows(rows, Z, FRAC)
    live = np.where(cal_ok)[0]
    stop_alarm = ~cal_ok
    reason("A:CANARY", ~cal_ok)
    kat_ok = np.zeros(T, bool)
    if len(live):
        n = len(live)
        res_k = {k: analyze(transform(sample(laws.kat(k, "A"), n, SH_A["kat"], rng), recA, rng)) for k in KAT_KEYS}
        kf = analyze(transform(sample(laws.kf, n, SH_A["kf"], rng), recA, rng))
        sw = np.zeros(n, bool)
        pe = np.zeros(n, bool)
        allpass = np.ones(n, bool)
        for k in KAT_KEYS:
            v = verdicts(res_k[k]["cert"], k)
            sw |= v == "SWAP_ALARM"
            pe |= v == "PIPELINE_ERROR"
            allpass &= v == "PASS"
        kfal = (kf["cert_before"] != 0) | kf["indep"] | kf["guard"]
        g_all = guard_any[live] | kf["guard"] | res_k[KAT_KEYS[0]]["guard"] | res_k[KAT_KEYS[1]]["guard"]
        alarm = sw | pe | kfal | g_all
        reason("A:SWAP_ALARM", sw)
        reason("A:PIPELINE_ERROR", pe)
        reason("A:KF_ALARM", kfal)
        reason("A:ORDER_GUARD", g_all)
        stop_alarm[live] |= alarm
        kat_ok[live] = (~alarm) & allpass
        reason("A:KAT_NOT_CERTIFIED", (~alarm) & (~allpass))
    for r in REVS:
        out[r]["detected"] += int(stop_alarm.sum())
        out[r]["no_conclusion"] += int(((~stop_alarm) & (~kat_ok)).sum())
    runB = np.where(kat_ok)[0]
    if len(runB) == 0:
        return out
    n = len(runB)
    # rev-specific audit before Job B (rev 1 only, for errors that appear only in Job B)
    for r in REVS:
        if laws.audit_alarm[r] and not a_audit:
            out[r]["detected"] += n
            out[r]["reasons"]["DELIVERY_AUDIT_BEFORE_B"] = n
    revs_B = [r for r in REVS if not (laws.audit_alarm[r] and not a_audit)]
    if not revs_B:
        return out
    # ---------------- Job B
    bad = np.zeros(n, bool)
    repl_nc = np.zeros(n, bool)
    for c in PATS:
        rows = transform(sample(laws.cal[c], n, SH_B[c], rng), recB, rng)
        if c in canaries:
            okc = H.canary_ok_rows(rows, PATS[c])
            bad |= ~okc
            reason("B:CANARY", ~okc, revs_B)
        gc = H.order_guard_rows(rows, Z, FRAC)
        bad |= gc
        reason("B:ORDER_GUARD_NON_TARGET", gc, revs_B)
    for k in KAT_KEYS:
        r = analyze(transform(sample(laws.kat(k, "B"), n, SH_B["kat"], rng), recB, rng))
        v = verdicts(r["cert"], k)
        wrong = (v == "SWAP_ALARM") | (v == "PIPELINE_ERROR")
        bad |= wrong | r["guard"]
        repl_nc |= v == "NOT_CERTIFIED"
        reason("B:REPLICA_KAT_WRONG_KEY", wrong, revs_B)
        reason("B:ORDER_GUARD_NON_TARGET", r["guard"], revs_B)
    kf = analyze(transform(sample(laws.kf, n, SH_B["kf"], rng), recB, rng))
    kfal = (kf["cert_before"] != 0) | kf["indep"] | kf["guard"]
    bad |= kfal
    reason("B:KF_ALARM", kfal, revs_B)
    n_ok = np.zeros(n, int)
    n_bad = np.zeros(n, int)
    for k in range(1, 11):
        r = analyze(transform(sample(laws.target(k, "B"), n, SH_B["target"], rng), recB, rng))
        n_ok += r["cert"] == k
        n_bad += (r["cert"] != 0) & (r["cert"] != k)
    for rv in revs_B:
        b = (bad | repl_nc) if rv == "rev1" else bad
        if rv == "rev1":
            reason("B:REPLICA_KAT_NOT_CERTIFIED_STRICT", repl_nc & ~bad, ["rev1"])
        else:
            reason("B:REPLICA_KAT_NOT_CERTIFIED_WARNING", repl_nc & ~bad, ["rev0"])
        o = out[rv]
        o["detected"] += int(b.sum())
        o["n_false_raw_invalid"] += int(n_bad[b].sum())
        v = ~b
        o["false_cert"] += int(np.sum(v & (n_bad > 0)))
        o["n_false_targets_valid"] += int(n_bad[v].sum())
        o["success"] += int(np.sum(v & (n_bad == 0) & (n_ok == 10)))
        o["partial"] += int(np.sum(v & (n_bad == 0) & (n_ok > 0) & (n_ok < 10)))
        o["no_conclusion"] += int(np.sum(v & (n_bad == 0) & (n_ok == 0)))
    return out


def merge(a, b):
    if a is None:
        return b
    for r in REVS:
        for k, v in b[r].items():
            if isinstance(v, dict):
                for kk, vv in v.items():
                    a[r][k][kk] = a[r][k].get(kk, 0) + vv
            else:
                a[r][k] += v
    return a


def run(laws, T, rng, chunk=500, **kw):
    acc = None
    left = T
    while left > 0:
        t = min(chunk, left)
        acc = merge(acc, run_batch(laws, t, rng, **kw))
        left -= t
    for r in REVS:
        a = acc[r]
        assert a["detected"] + a["no_conclusion"] + a["success"] + a["partial"] + a["false_cert"] == T, (r, a)
    return acc


# ------------------------------------------------------------------------------------------- error lists
MAIN = [
    ("E0 normal", dict()),
    ("E1 compile G<->Q swap (data only, no audit)", dict(circuit="swap", audit=False)),
    ("E1 compile G<->Q swap (with delivery audit)", dict(circuit="swap", audit=True)),
    ("E2 ca<->cb transposed registers", dict(rec=H.SIG_TRANSPOSE)),
    ("E3 per-register MSB first (reversed register strings)", dict(rec=H.SIG_MSB_FIRST)),
    ("E4 concatenated 8-bit string reversed", dict(rec=H.SIG_STRING_REV)),
    ("E5 registers counted separately (product)", dict(rec="product")),
    ("E6 b-phase sign error (data only, no audit)", dict(circuit="bsign", audit=False)),
    ("E6 b-phase sign error (with delivery audit)", dict(circuit="bsign", audit=True)),
    ("E7 rows grouped by outcome (sorted)", dict(rec="sort")),
    ("E5+E7 product + grouped rows", dict(rec="product+sort")),
    ("ca string reversed only", dict(rec=H.SIG_REV_A_ONLY)),
    ("cb string reversed only", dict(rec=H.SIG_REV_B_ONLY)),
    ("8-bit rotation +1", dict(rec=H.SIG_ROT_P1)),
    ("8-bit rotation -1", dict(rec=H.SIG_ROT_M1)),
    ("cb shifted by one row (row misalignment)", dict(rec="shift")),
    ("E2 transposition in Job B only", dict(rec=H.SIG_TRANSPOSE, rec_jobs="B")),
    ("E4 string reversal in Job B only", dict(rec=H.SIG_STRING_REV, rec_jobs="B")),
    ("E5 product in Job B only", dict(rec="product", rec_jobs="B")),
    ("E7 grouped rows in Job B only", dict(rec="sort", rec_jobs="B")),
]


def limit_maximiser(P):
    e = RULE.f @ P
    o = np.argsort(-e)
    return int(o[0]) + 1, float(e[o[0]] - e[o[1]])


def row_of(name, acc, extra=None):
    d = dict(error=name, **{r: acc[r] for r in REVS})
    if extra:
        d.update(extra)
    return d


def main():
    group, scn, T, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    rng_sel = sys.argv[5] if len(sys.argv) > 5 else None
    i0, i1 = (int(a) for a in rng_sel.split(":")) if rng_sel else (0, 10 ** 9)
    tag = f"_{i0}-{i1}" if rng_sel else ""
    rng = np.random.default_rng([seed, int.from_bytes(group.encode()[:8].ljust(8, b"_"), "little") % (2 ** 31),
                                 list(H.SETTINGS).index(scn), i0])
    t0 = time.time()
    res = dict(group=group, scenario=scn, campaign_sha256_read=CAMP_SHA, trials_per_error=T, seed=seed, rows=[],
               subset=[i0, i1])
    if group == "main":
        for name, spec in MAIN[i0:i1]:
            L = Laws(scn, circuit_error=spec.get("circuit"), audit=spec.get("audit", True))
            acc = run(L, T, rng, rec=spec.get("rec"), rec_jobs=spec.get("rec_jobs", "AB"))
            res["rows"].append(row_of(name, acc))
            print(name, {r: [acc[r][k] for k in ("detected", "no_conclusion", "success", "partial", "false_cert")]
                         for r in REVS}, round(time.time() - t0, 1), flush=True)
    elif group == "circB":
        # circuit errors that appear only in Job B (Job A circuits correct): G<->Q swap, b-phase sign, 72 stage errors
        labs = ["swap", "bsign"] + [l for l in EL_LABELS if l.startswith("stage|")]
        for lab in labs[i0:i1]:
            for audit in (False, True):
                L = Laws(scn, circuit_error=lab, circ_jobs="B", audit=audit)
                Tl = T if lab.startswith("stage|") else 10 * T
                acc = run(L, Tl, rng)
                res["rows"].append(row_of(f"{lab} in Job B only " + ("(registered audit)" if audit else "(data only)"), acc,
                                          dict(label=lab, audit=audit)))
            print(lab, {r: [acc[r][k] for k in ("detected", "no_conclusion", "success", "partial", "false_cert")]
                        for r in REVS}, round(time.time() - t0, 1), flush=True)
    elif group in ("perm", "perm_v3ctl"):
        pa = [int(ch) for ch in PATS["CALA"]]
        sig = [s for s in itertools.permutations(range(8)) if s != tuple(range(8)) and all(pa[s[j]] == pa[j] for j in range(8))]
        res["n_sigma"] = len(sig)
        canaries = tuple(PATS) if group == "perm" else ("CALA", "CALB")
        res["canaries"] = list(canaries)
        L = Laws(scn)
        danger = []
        for s in sig:
            inv = np.argsort(H.perm_cell_map(s))
            kat_keep = all(limit_maximiser(L.kat(k, "A")[inv])[0] == k for k in KAT_KEYS)
            wrong = [k for k in range(1, 11) if limit_maximiser(L.target(k)[inv])[0] != k]
            if kat_keep and wrong:
                danger.append(s)
        res["n_dangerous_limit_screen"] = len(danger)
        acc_all = None
        per_sigma_fc = {r: [] for r in REVS}
        for s in sig:
            Ts = T * (5 if (group == "perm_v3ctl" and s in danger) else 1)
            acc = run(L, Ts, rng, rec=s, canaries=canaries)
            acc_all = merge(acc_all, acc)
            for r in REVS:
                if acc[r]["false_cert"]:
                    per_sigma_fc[r].append(dict(sigma=list(s), trials=Ts, false_cert=acc[r]["false_cert"]))
        res["totals"] = acc_all
        res["sigma_with_false_cert"] = {r: len(per_sigma_fc[r]) for r in REVS}
        res["sigma_with_false_cert_list"] = {r: per_sigma_fc[r][:40] for r in REVS}
    elif group == "stage_sys":
        labs = [l for l in EL_LABELS if l.startswith("stage|")][i0:i1]
        for lab in labs:
            for audit in (False, True):
                L = Laws(scn, circuit_error=lab, audit=audit)
                acc = run(L, T, rng)
                res["rows"].append(row_of(lab + (" audit" if audit else " data-only"), acc,
                                          dict(label=lab, audit=audit,
                                               kat_limit_keys=[limit_maximiser(L.kat(k, "A"))[0] for k in KAT_KEYS])))
    elif group == "stage_single":
        labs = [l for l in EL_LABELS if l.startswith("stage|")][i0:i1]
        n_alarm = n_benign = 0
        fc_tables = 0
        tables = 0
        dangerous = []
        for lab in labs:
            i = EL_LABELS.index(lab)
            for k in range(1, 11):
                tv = float(EL["tvd_noiseless_vs_intended"][i, k - 1])
                alarm = tv > 1e-9
                n_alarm += int(alarm)
                n_benign += int(not alarm)
                P = EL["laws"][EL_SETS.index(scn), i, k - 1]
                r = analyze(sample(P, T, N_T, rng))
                nf = int(np.sum((r["cert"] != 0) & (r["cert"] != k)))
                fc_tables += nf
                tables += T
                if nf:
                    dangerous.append(dict(label=lab, key=k, false_cert_tables=nf, of=T, audit_alarm=bool(alarm),
                                          limit_key=limit_maximiser(P)[0]))
        res["single_target"] = dict(circuits=len(labs) * 10, audit_alarms=n_alarm, law_identical_benign=n_benign,
                                    tables=tables, false_cert_tables_data_only=fc_tables,
                                    circuits_with_false_cert_data_only=len(dangerous),
                                    dangerous_all_caught_by_audit=all(d["audit_alarm"] for d in dangerous),
                                    dangerous=dangerous[:60])
    else:
        raise SystemExit("unknown group")
    res["seconds"] = time.time() - t0
    with open(os.path.join(H.HERE, "out", f"t6_{group}_{scn}{tag}.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print("done", group, scn, round(res["seconds"], 1))


if __name__ == "__main__":
    main()
