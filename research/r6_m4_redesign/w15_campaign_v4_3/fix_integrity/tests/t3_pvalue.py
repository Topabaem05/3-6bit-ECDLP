"""t3_pvalue.py -- fix_integrity: the p computation can never abort the per-target verdict (H-D8 item 5; V-eval5 H3H5
finding 3).  Synthetic IDs only (T00..T09); no sealed file, no registration file is read.

J1  rule_v42_extras v3 perm_pvalue_or_not_computed with an injected failure of EVERY kind (17 Exception types + a
    custom one) at three depths (perm_pvalue, null_counts, hit_counts_permanent): returns p = "NOT COMPUTED",
    computed False, error_type = the exception type; the exception MESSAGE appears only for the registered failure
    classes ValueError / ArithmeticError; BaseException (KeyboardInterrupt, SystemExit) still propagates.
    Control: the pinned v4.2 module (v2) aborts on the unregistered types (finding reproduced).
J2  target_statuses_v42 on five campaigns (success, partial r = 8, J and DUP, two false, nothing certified) with every
    failure: statuses, duplicate block, counts and outcome identical to the run without failure.
J3  referee_v42.unseal (v4.3 work copy) with the pinned v4.1 layer replaced by a stub (in memory): (a) failure inside
    the p computation (caught by the rule module), (b) failure that escapes target_statuses_v42 (the rule module's
    perm_pvalue_or_not_computed itself raises: caught by unseal, statuses recomputed with compute_p=False): outcome,
    counts and per-target outcomes identical to the clean run, p = "NOT COMPUTED" with the exception type, public
    summary without the exception text.  (c) a failure of the STATUSES (dup_key_block raises) still stops the verdict
    (fail closed, unchanged).  Control: v4.2 referee_v42 + rule v2 abort on (b) and on an unregistered type in (a).
J4  v2 = v3 on 10,000 random campaigns (with duplicates) when nothing fails (full result dicts equal).
Output: out/t3_pvalue.json.
"""
import hashlib
import importlib.util
import json
import math
import os
import random
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FI = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(FI))
RULE_V3 = os.path.join(FI, "work", "rule", "rule_v42_extras.py")
RULE_V2 = os.path.join(R6, "w14_campaign_v4_2", "integrate", "rule", "rule_v42_extras.py")
REF_V43 = os.path.join(FI, "work", "chain", "protocol42", "referee_v42.py")
REF_V42 = os.path.join(R6, "w14_campaign_v4_2", "integrate", "chain", "protocol42", "referee_v42.py")
IDS = [f"T{i:02d}" for i in range(10)]
SECRET = "SECRET-MSG-T00-KEY-7"


def load(path, name):
    with open(path, "rb") as fh:
        raw = fh.read()
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec", dont_inherit=True), mod.__dict__)
    mod.__sha256__ = hashlib.sha256(raw).hexdigest()
    return mod


class Weird(Exception):
    pass


EXC = [ValueError, ArithmeticError, ZeroDivisionError, OverflowError, RuntimeError, TypeError, MemoryError,
       RecursionError, KeyError, IndexError, AttributeError, AssertionError, NotImplementedError, OSError,
       UnicodeError, LookupError, StopIteration, Exception, Weird]
REGISTERED = (ValueError, ArithmeticError)


def raiser(exc):
    def f(*a, **k):
        raise exc(SECRET)
    return f


def campaigns():
    sig = {t: i + 1 for i, t in enumerate(IDS)}
    c = {}
    c["success"] = dict(sig)
    c["partial_r8"] = {t: (sig[t] if i < 8 else None) for i, t in enumerate(IDS)}
    jd = dict(sig)
    jd["T09"] = sig["T08"]                                  # T08 correct, T09 false with T08's key -> both blocked
    c["J_and_DUP"] = jd
    f2 = dict(sig)
    f2["T08"], f2["T09"] = sig["T09"], sig["T08"]
    c["two_false"] = f2
    c["none"] = {t: None for t in IDS}
    return sig, c


def core(st):
    return {k: st[k] for k in ("status", "n_correct", "n_false", "n_blocked", "n_false_removed", "n_correct_removed",
                               "outcome", "outcome_base", "flags", "duplicate_flag")} | {"blocked": st["blocked"]}


# ============================================================================================ J1, J2
def j1_j2(RX3, RX2):
    sig, camps = campaigns()
    rows1, rows2 = [], []
    for depth in ("perm_pvalue", "null_counts", "hit_counts_permanent"):
        for exc in EXC:
            for ver, RX in (("v3", RX3), ("v2", RX2)):
                orig = getattr(RX, depth)
                setattr(RX, depth, raiser(exc))
                try:
                    try:
                        out = RX.perm_pvalue_or_not_computed(camps["partial_r8"], sig)
                        ok = out.get("computed") is False and out.get("p") == RX.NOT_COMPUTED
                        aborted = False
                        msg_published = SECRET in json.dumps(out)
                    except BaseException as e:            # noqa: BLE001  (the v2 control aborts)
                        out, ok, aborted, msg_published = dict(raised=type(e).__name__), False, True, None
                finally:
                    setattr(RX, depth, orig)
                rows1.append(dict(version=ver, depth=depth, exc=exc.__name__, not_computed=ok, aborted=aborted,
                                  error_type=out.get("error_type"), message_published=msg_published,
                                  registered_class=issubclass(exc, REGISTERED),
                                  summary_fields=None if aborted else dict(M_obs=out.get("M_obs"),
                                                                           r=out.get("r_certified"))))
        # J2: statuses unchanged under the failure (v3), five campaigns
        for exc in EXC:
            for name, cert in camps.items():
                clean = RX3.target_statuses_v42(cert, sig)
                orig = getattr(RX3, depth)
                setattr(RX3, depth, raiser(exc))
                try:
                    try:
                        bad = RX3.target_statuses_v42(cert, sig)
                        same = core(bad) == core(clean)
                        nc = bad["randomisation"]["p"] == RX3.NOT_COMPUTED
                        et = bad["randomisation"].get("error_type")
                        aborted = False
                    except BaseException as e:            # noqa: BLE001
                        same, nc, et, aborted = False, False, type(e).__name__, True
                finally:
                    setattr(RX3, depth, orig)
                rows2.append(dict(depth=depth, exc=exc.__name__, campaign=name, outcome=clean["outcome"],
                                  p_clean=clean["randomisation"]["p"], same_statuses_and_outcome=same,
                                  not_computed=nc, error_type=et, aborted=aborted))
    # BaseException still propagates (operator abort is not a p failure)
    base = {}
    for exc in (KeyboardInterrupt, SystemExit):
        orig = RX3.perm_pvalue
        RX3.perm_pvalue = raiser(exc)
        try:
            RX3.perm_pvalue_or_not_computed(camps["success"], sig)
            base[exc.__name__] = "swallowed"
        except BaseException as e:                        # noqa: BLE001
            base[exc.__name__] = "propagates" if isinstance(e, exc) else type(e).__name__
        finally:
            RX3.perm_pvalue = orig
    v3 = [r for r in rows1 if r["version"] == "v3"]
    v2 = [r for r in rows1 if r["version"] == "v2"]
    j1 = dict(n_v3=len(v3), n_v3_not_computed=sum(r["not_computed"] for r in v3),
              n_v3_aborted=sum(r["aborted"] for r in v3),
              n_v3_error_type_right=sum(r["error_type"] == r["exc"] for r in v3),
              n_v3_message_of_unregistered_published=sum(1 for r in v3 if r["message_published"] and
                                                         not r["registered_class"]),
              n_v3_summary_fields_filled=sum(1 for r in v3 if r["summary_fields"] and
                                             r["summary_fields"]["M_obs"] == 8 and r["summary_fields"]["r"] == 8),
              control_v2=dict(n=len(v2), n_aborted=sum(r["aborted"] for r in v2),
                              n_aborted_unregistered=sum(1 for r in v2 if r["aborted"] and not r["registered_class"]),
                              n_unregistered=sum(1 for r in v2 if not r["registered_class"])),
              base_exceptions=base, rows=rows1)
    j2 = dict(n=len(rows2), n_same=sum(r["same_statuses_and_outcome"] for r in rows2),
              n_not_computed=sum(r["not_computed"] for r in rows2), n_aborted=sum(r["aborted"] for r in rows2),
              clean_outcomes={r["campaign"]: [r["outcome"], r["p_clean"]] for r in rows2}, rows=rows2)
    return j1, j2


# ============================================================================================ J3 unseal with a stub v4.1 layer
def stub_ctx(RV, RX, cert, sig):
    jobs = [dict(name="A", pubs=[dict(id="K1", role="kat"), dict(id="K2", role="kat"), dict(id="F1", role="kf")]),
            dict(name="B", kind="targets", after=dict(job="A", decision="RUN_B"),
                 pubs=[dict(id=t, role="target") for t in IDS])]
    RF = types.SimpleNamespace(first_job=lambda c: "A", next_job=lambda c, n, d: "B" if n == "A" else None)

    def v41(ctx41, dec_ok, kfgs, merged, shot_paths, sub, order, published):
        tg = {t: dict(d=merged["circuits"][t]["key"], cert_key=cert[t], outcome="v41") for t in IDS}
        return dict(outcome="v41-outcome", trail=[dict(job="A", action="RUN_B"),
                                                  dict(job="B", kind="targets", validity="VALID")],
                    targets=tg, n_targets=10, n_false_raw=sum(1 for t in IDS if cert[t] and cert[t] != sig[t]))
    RV41 = types.SimpleNamespace(gate_decision_v41=lambda *a: dict(action="RUN_B", reasons=[]),
                                 job_b_validity_v41=lambda *a: (dict(validity="VALID", reasons=[]), None),
                                 campaign_referee_v41=v41)
    ctx = types.SimpleNamespace(c=dict(jobs=jobs), ctx41=types.SimpleNamespace(RF=RF), RV41=RV41, RX=RX,
                                dup_enabled=True, rand_enabled=True, sha="0" * 64)
    dec_B = dict(tables={t: (dict(status="ANALYZED", certified=True, cert_key=cert[t]) if cert[t] else
                             dict(status="ANALYZED", certified=False)) for t in IDS})
    decodes = dict(A=dict(job="A", tables={}), B=dict(job="B", tables=dec_B["tables"]))
    pre = dict(c1=dict(A=dict(ok=True, reasons=[]), B=dict(ok=True, reasons=[])), export={})
    psi = {"circuits": {"K1": {"key": 2}, "K2": {"key": 3}, "F1": {"key": None}}}
    return ctx, pre, decodes, psi, (lambda: {"circuits": {t: {"key": sig[t]} for t in IDS}})


def run_unseal(RV, RX, cert, sig):
    ctx, pre, decodes, psi, opener = stub_ctx(RV, RX, cert, sig)
    res = RV.unseal(ctx, pre, decodes, {}, {"A": "", "B": ""}, psi, opener, {}, None, {})
    summ = RV.public_summary(ctx, res)
    return res, summ


def j3(RV3, RX3, RV2, RX2):
    sig, camps = campaigns()
    rows = []
    cases = [("a_inside_p_RuntimeError", "perm_pvalue", RuntimeError), ("a_inside_p_TypeError", "perm_pvalue", TypeError),
             ("a_inside_p_MemoryError", "null_counts", MemoryError),
             ("a_inside_p_RecursionError", "hit_counts_permanent", RecursionError),
             ("a_inside_p_ValueError", "null_counts", ValueError),
             ("b_escapes_target_statuses_RuntimeError", "perm_pvalue_or_not_computed", RuntimeError),
             ("b_escapes_target_statuses_KeyError", "perm_pvalue_or_not_computed", KeyError),
             ("c_statuses_fail_dup_key_block", "dup_key_block", RuntimeError)]
    for ver, RV, RX in (("v4.3", RV3, RX3), ("v4.2", RV2, RX2)):
        for name, cert in camps.items():
            clean, csumm = run_unseal(RV, RX, cert, sig)
            for cname, depth, exc in cases:
                orig = getattr(RX, depth)
                setattr(RX, depth, raiser(exc))
                try:
                    try:
                        bad, summ = run_unseal(RV, RX, cert, sig)
                        aborted = False
                    except BaseException as e:            # noqa: BLE001
                        bad, summ, aborted = dict(raised=type(e).__name__), {}, True
                finally:
                    setattr(RX, depth, orig)
                if aborted:
                    same, rnd = False, None
                else:
                    keys = ("outcome", "outcome_base", "flags", "n_certified_correct", "n_false_reported", "duplicate")
                    same = all(bad.get(k) == clean.get(k) for k in keys) and \
                        {t: r["outcome"] for t, r in bad["targets"].items()} == \
                        {t: r["outcome"] for t, r in clean["targets"].items()}
                    rnd = summ.get("randomisation") or {}
                rows.append(dict(version=ver, campaign=name, case=cname, exc=exc.__name__, aborted=aborted,
                                 raised=bad.get("raised") if aborted else None, same_verdict=same,
                                 p=None if aborted else rnd.get("p"),
                                 error_type=None if aborted else rnd.get("error_type"),
                                 public_has_message=None if aborted else SECRET in json.dumps(summ),
                                 clean_outcome=clean["outcome"], clean_p=(csumm.get("randomisation") or {}).get("p")))
    v43 = [r for r in rows if r["version"] == "v4.3"]
    pc = [r for r in v43 if not r["case"].startswith("c_")]
    sc = [r for r in v43 if r["case"].startswith("c_")]
    v42 = [r for r in rows if r["version"] == "v4.2"]
    return dict(
        n_p_failure_cases=len(pc), n_same_verdict=sum(r["same_verdict"] for r in pc),
        n_not_computed=sum(r["p"] == "NOT COMPUTED" for r in pc), n_aborted=sum(r["aborted"] for r in pc),
        n_error_type_right=sum(r["error_type"] == r["exc"] for r in pc),
        n_public_message_unregistered=sum(1 for r in pc if r["public_has_message"] and r["exc"] not in
                                          ("ValueError",)),
        statuses_failure_still_stops=dict(n=len(sc), n_aborted=sum(r["aborted"] for r in sc)),
        control_v42=dict(n_p_failure_cases=sum(1 for r in v42 if not r["case"].startswith("c_")),
                         n_aborted=sum(1 for r in v42 if r["aborted"] and not r["case"].startswith("c_")),
                         aborted_cases=sorted({r["case"] for r in v42 if r["aborted"] and not r["case"].startswith("c_")})),
        clean=dict((r["campaign"], [r["clean_outcome"], r["clean_p"]]) for r in v43), rows=rows)


# ============================================================================================ J4 v2 = v3 when nothing fails
def j4(RX3, RX2, n=10000, seed=20261208):
    rng = random.Random(seed)
    diff = 0
    kinds = dict(dup=0, nodup=0)
    for _ in range(n):
        keys = list(range(1, 11))
        rng.shuffle(keys)
        sig = dict(zip(IDS, keys))
        cert = {}
        for t in IDS:
            u = rng.random()
            cert[t] = None if u < 0.25 else (sig[t] if u < 0.7 else rng.randint(1, 10))
        a, b = RX2.target_statuses_v42(cert, sig), RX3.target_statuses_v42(cert, sig)
        kinds["dup" if a["n_blocked"] else "nodup"] += 1
        if json.dumps(a, sort_keys=True, default=str) != json.dumps(b, sort_keys=True, default=str):
            diff += 1
    return dict(n=n, n_different=diff, kinds=kinds, seed=seed)


def main():
    t0 = time.time()
    RX3, RX2 = load(RULE_V3, "rule_v42_extras_v3"), load(RULE_V2, "rule_v42_extras_v2")
    RV3, RV2 = load(REF_V43, "referee_v42_v43"), load(REF_V42, "referee_v42_v42")
    res = dict(format="fix-integrity-t3/1", modules=dict(rule_v3=RX3.__sha256__, rule_v2=RX2.__sha256__,
                                                         referee_v43=RV3.__sha256__, referee_v42=RV2.__sha256__),
               rule_v3_version=RX3.MODULE_VERSION)
    res["J1"], res["J2"] = j1_j2(RX3, RX2)
    res["J3"] = j3(RV3, RX3, RV2, RX2)
    res["J4"] = j4(RX3, RX2)
    J1, J2, J3, J4 = res["J1"], res["J2"], res["J3"], res["J4"]
    res["all_ok"] = bool(
        J1["n_v3_not_computed"] == J1["n_v3"] and J1["n_v3_aborted"] == 0 and J1["n_v3_error_type_right"] == J1["n_v3"]
        and J1["n_v3_message_of_unregistered_published"] == 0 and J1["n_v3_summary_fields_filled"] == J1["n_v3"]
        and J1["base_exceptions"] == dict(KeyboardInterrupt="propagates", SystemExit="propagates")
        and J1["control_v2"]["n_aborted_unregistered"] == J1["control_v2"]["n_unregistered"] > 0
        and J2["n_same"] == J2["n"] and J2["n_not_computed"] == J2["n"] and J2["n_aborted"] == 0
        and J3["n_same_verdict"] == J3["n_p_failure_cases"] and J3["n_not_computed"] == J3["n_p_failure_cases"]
        and J3["n_aborted"] == 0 and J3["n_error_type_right"] == J3["n_p_failure_cases"]
        and J3["n_public_message_unregistered"] == 0
        and J3["statuses_failure_still_stops"]["n_aborted"] == J3["statuses_failure_still_stops"]["n"]
        and J3["control_v42"]["n_aborted"] > 0 and J4["n_different"] == 0)
    res["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(FI, "out", "t3_pvalue.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    short = dict(J1={k: v for k, v in J1.items() if k != "rows"}, J2={k: v for k, v in J2.items() if k != "rows"},
                 J3={k: v for k, v in J3.items() if k != "rows"}, J4=J4, all_ok=res["all_ok"], seconds=res["seconds"])
    print(json.dumps(short, indent=1))
    return 0 if res["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
