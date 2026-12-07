"""H4 rule simulation (V-eval5 part H4): my own implementation of budget rules U1, U2, H, W written from the TEXT of
campaign_v4_2.json budget.rules (not from producer code), plus an adversarial search for the worst true QPU usage
in one attempt and in a rolling window with several attempts.

Part 2 (comparison only): the pinned producer tool protocol42/budget_v42.py (hash checked against the registration
pin before import) is driven on the same plans; decisions are compared.  Part 3: U1 / C5 probes of that tool
(missing / None / NaN / inf / negative / bool / text usage; v4.1 shape accepted; NaN registration value rejected).

Assumption names used in the output
  HONOUR   : every job's true usage <= submitted cap + 5 s (IBM max_execution_time honoured within the tolerance)
  P2_OVER  : P2 (cap 3 s, the cap-honour probe) is NOT cut and uses up to its pessimistic per-PUB R5 cost / reserve
Exact arithmetic with Fractions.  Output: out/h4_rules_sim.json
"""
import hashlib
import importlib.util
import itertools
import json
import math
import os
import random
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG = os.path.join(ROOT, "w14_campaign_v4_2", "campaign_v4_2.json")
REG41 = os.path.join(ROOT, "w13_campaign_v4_1", "campaign_v4_1.json")


def sha256(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def F(x):
    return Fr(str(x))


reg = json.load(open(REG))
b = reg["budget"]
LIMIT, TOL, P2TOL = F(b["limit_s"]), F(b["tolerance_s"]), F(b["p2_tolerance_s"])
NAMES = ["P1", "P1b", "P2", "PRE", "A", "B"]
CAP = {n: int(b["caps"][n]) for n in NAMES}
RES = {n: F(b["reserves"][n]) for n in NAMES}
CONT = {n: CAP[n] + (P2TOL if n == "P2" else TOL) for n in NAMES}
CAPB_MIN = int(b["capB_min_s"])
OPTIONAL = [n for n in NAMES if b["jobs"][n]["optional"]]


def valid(x):
    return isinstance(x, (int, float, Fr)) and not isinstance(x, bool) and math.isfinite(float(x)) and x >= 0


# ---------------------------------------------------------------------------------------------- my rules (from text)
def u1_counted(name, cap_sub, usage, variant):
    """U1 text: invalid usage counts as the job's cap + 5 s.  variant 'tool' = max(cap, reserve) + 5 (budget_C5 text)."""
    if valid(usage):
        return F(usage), True
    if variant == "text":
        return Fr(cap_sub) + TOL, False
    return max(Fr(cap_sub), RES[name]) + TOL, False


def u_after(name, cap_sub, usage, cut):
    """U1 stop exceptions + U2.  Returns 'continue' or a stop reason."""
    if not valid(usage):
        if name == "PRE":
            return "STOP_PRE_UNREPORTED"
        if name == "P2":
            return "STOP_P2_UNREPORTED"
        return "continue"                      # counted at cap + 5, honour 'unverified'
    if name == "P2":
        if F(usage) > CAP["P2"] + P2TOL or not cut:
            return "STOP_P2_F12"
        return "continue"
    if F(usage) > Fr(cap_sub) + TOL:
        return "STOP_CAP_NOT_HONOURED"
    return "continue"


def h_before(name, seq, idx, S_L):
    """Rule H.  Returns (submit, cap)."""
    if name == "B":
        capb = min(CAP["B"], math.floor(LIMIT - S_L - TOL))
        return capb >= CAPB_MIN, capb
    need = CONT[name] + sum(CONT[k] for k in seq[idx + 1:] if k != "B") + CAPB_MIN + TOL
    return S_L + need <= LIMIT, CAP[name]


def w_before(name, seq, idx, R_now, capb=None):
    own = Fr(capb) if name == "B" else RES[name]
    need = own + TOL + sum(RES[k] + TOL for k in seq[idx + 1:])
    return R_now >= need


def run_attempt(seq, S_L0, R0, behaviour, variant):
    """behaviour[name] = (true_usage, reported(bool), cut(bool), other_stop(bool)).  Returns dict."""
    S_L, R = Fr(S_L0), Fr(R0)
    true_tot, counted_tot, caps_sub, ran = Fr(0), Fr(0), [], []
    reason = "COMPLETE"
    for i, n in enumerate(seq):
        ok, cap = h_before(n, seq, i, S_L)
        if not ok:
            reason = f"H_REFUSE_{n}"
            break
        if not w_before(n, seq, i, R, cap if n == "B" else None):
            reason = f"W_REFUSE_{n}"
            break
        u_true, rep, cut, other = behaviour[n]
        if n == "B":
            # B's true usage under HONOUR is <= its rolled cap + 5
            u_true = min(F(u_true), Fr(cap) + TOL) if behaviour.get("_B_honour", True) else F(u_true)
        u_rep = u_true if rep else None
        c, _ = u1_counted(n, cap, u_rep, variant)
        true_tot += F(u_true)
        counted_tot += c
        S_L += c
        R -= F(u_true)          # the service's remaining allowance drops by the TRUE usage
        caps_sub.append((n, cap))
        ran.append(n)
        a = u_after(n, cap, u_rep, cut)
        if a != "continue":
            reason = a
            break
        if other:
            reason = f"OTHER_STOP_{n}"
            break
    return dict(true=true_tot, counted=counted_tot, S_L=S_L, R=R, caps=caps_sub, ran=ran, reason=reason)


def declared_seqs():
    out = []
    for k in range(len(OPTIONAL) + 1):
        for comb in itertools.combinations(OPTIONAL, k):
            d = ["P1"] + list(comb)
            out.append(("+".join(d), [n for n in NAMES if n in d or n in ("PRE", "A", "B")]))
    return out


def usage_grid(n, honour_only):
    cap = CAP[n]
    vals = {Fr(0), Fr(1), Fr(cap), CONT[n], Fr(cap) + TOL}
    if n == "P2" and not honour_only:
        vals |= {RES["P2"]}                       # P2 not cut: up to its reserve (ceil pess per-PUB cost)
    return sorted(vals)


def job_options(n, honour_only):
    opts = []
    for u in usage_grid(n, honour_only):
        for rep in (True, False):
            for cut in ((True, False) if n == "P2" else (u >= CAP[n],)):
                if n == "P2" and honour_only and not cut and u > CAP[n] + TOL:
                    continue
                for other in ((False, True) if n != "B" else (False,)):
                    opts.append((u, rep, cut, other))
    return opts


def exhaustive_single(variant, honour_only, S_L0=0):
    """DFS over every job behaviour of one attempt (branches end where the attempt stops)."""
    state = dict(worst=dict(true=Fr(-1)), worst_counted=Fr(-1), n_leaves=0, viol=[])

    def dfs(dname, seq, i, S_L, R, true_tot, counted_tot, caps_sub, beh):
        def leaf(reason):
            state["n_leaves"] += 1
            if true_tot > state["worst"]["true"]:
                state["worst"] = dict(true=true_tot, declared=dname, ran=[c[0] for c in caps_sub], caps=list(caps_sub),
                                      reason=reason, behaviour={k: [float(v[0]), v[1], v[2], v[3]] for k, v in beh.items()})
            state["worst_counted"] = max(state["worst_counted"], counted_tot)
            if true_tot > LIMIT:
                state["viol"].append(dict(declared=dname, true=float(true_tot), ran=[c[0] for c in caps_sub], reason=reason))
        if i == len(seq):
            leaf("COMPLETE")
            return
        n = seq[i]
        ok, cap = h_before(n, seq, i, S_L)
        if not ok:
            leaf(f"H_REFUSE_{n}")
            return
        if not w_before(n, seq, i, R, cap if n == "B" else None):
            leaf(f"W_REFUSE_{n}")
            return
        for (u, rep, cut, other) in job_options(n, honour_only):
            if n == "B":
                u = min(F(u), Fr(cap) + TOL)        # HONOUR for B: <= rolled cap + 5
            u_rep = u if rep else None
            c, _ = u1_counted(n, cap, u_rep, variant)
            a = u_after(n, cap, u_rep, cut)
            nb = dict(beh)
            nb[n] = (u, rep, cut, other)
            args = (dname, seq, i + 1, S_L + c, R - F(u), true_tot + F(u), counted_tot + c, caps_sub + [(n, cap)], nb)
            if a != "continue" or other:
                # attempt ends after this job
                state["n_leaves"] += 1
                tt, ct = true_tot + F(u), counted_tot + c
                if tt > state["worst"]["true"]:
                    state["worst"] = dict(true=tt, declared=dname, ran=[x[0] for x in caps_sub] + [n],
                                          caps=caps_sub + [(n, cap)], reason=a if a != "continue" else f"OTHER_STOP_{n}",
                                          behaviour={k: [float(v[0]), v[1], v[2], v[3]] for k, v in nb.items()})
                state["worst_counted"] = max(state["worst_counted"], ct)
                if tt > LIMIT:
                    state["viol"].append(dict(declared=dname, true=float(tt), ran=[x[0] for x in caps_sub] + [n], reason=a))
                continue
            dfs(*args)

    for dname, seq in declared_seqs():
        dfs(dname, seq, 0, Fr(S_L0), Fr(600), Fr(0), Fr(0), [], {})
    w = state["worst"]
    return dict(variant=variant, honour_only=honour_only, n_runs=state["n_leaves"], worst_true=float(w["true"]),
                worst_counted=float(state["worst_counted"]), worst_case=dict(declared=w["declared"], ran=w["ran"],
                caps=[(n, int(c)) for n, c in w["caps"]], reason=w["reason"], behaviour=w["behaviour"]),
                n_true_over_480=len(state["viol"]), examples=state["viol"][:5])


def random_window(variant, p2_over, rng, n_windows, max_attempts=6):
    """Several attempts in one rolling window; S_L carried as COUNTED usage; true usage tracked."""
    worst = None
    over = []
    max_caps_sum = 0
    for w in range(n_windows):
        S_L, true_w, caps_w = Fr(0), Fr(0), 0
        R = Fr(600)
        hist = []
        for a in range(rng.randint(1, max_attempts)):
            dname, seq = rng.choice(declared_seqs())
            beh = {}
            for n in seq:
                cap = CAP[n]
                if n == "P2" and p2_over and rng.random() < 0.3:
                    u, cut = rng.choice([RES["P2"], Fr(cap) + TOL + 1, Fr(13)]), False
                else:
                    u = rng.choice([Fr(0), Fr(rng.randint(0, 3)), Fr(rng.randint(0, cap)), Fr(cap), CONT[n],
                                    Fr(cap) + TOL])
                    cut = (u >= cap) if n != "P2" else rng.random() < 0.8
                rep = rng.random() < 0.8
                other = rng.random() < 0.25
                beh[n] = (u, rep, cut, other)
            r = run_attempt(seq, S_L, R, beh, variant)
            S_L, R = r["S_L"], r["R"]
            true_w += r["true"]
            caps_w += sum(int(c) for _, c in r["caps"])
            hist.append(dict(declared=dname, ran=r["ran"], reason=r["reason"], true=float(r["true"]),
                             counted=float(r["counted"])))
        max_caps_sum = max(max_caps_sum, caps_w)
        if worst is None or true_w > worst["true"]:
            worst = dict(true=true_w, hist=hist, caps_sum=caps_w)
        if true_w > LIMIT:
            over.append(dict(true=float(true_w), hist=hist))
    return dict(variant=variant, p2_over=p2_over, n_windows=n_windows, worst_true=float(worst["true"]),
                worst_hist=worst["hist"], n_true_over_480=len(over), examples=over[:3],
                max_cap_sum_over_attempts_in_window=max_caps_sum)


def constructed_p2_case(variant):
    """Attempt 1: P1 (3 s, reported) -> P2 unreported, true = P2 reserve (14 s; P2 not cut) -> stop.
    Attempt 2 (same window): P1 only declared; every job at its honour bound."""
    seq1 = ["P1", "P2", "PRE", "A", "B"]
    beh1 = {"P1": (Fr(3), True, False, False), "P2": (RES["P2"], False, False, False),
            "PRE": (0, True, False, False), "A": (0, True, False, False), "B": (0, True, False, False)}
    r1 = run_attempt(seq1, 0, 600, beh1, variant)
    seq2 = ["P1", "PRE", "A", "B"]
    beh2 = {n: (Fr(CAP[n]) + TOL, True, True, False) for n in seq2}
    r2 = run_attempt(seq2, r1["S_L"], r1["R"], beh2, variant)
    return dict(variant=variant, attempt1=dict(ran=r1["ran"], reason=r1["reason"], true=float(r1["true"]),
                                              counted=float(r1["counted"])),
                attempt2=dict(ran=r2["ran"], reason=r2["reason"], true=float(r2["true"]), caps=[(n, int(c)) for n, c in r2["caps"]]),
                window_true=float(r1["true"] + r2["true"]), window_counted=float(r1["counted"] + r2["counted"]),
                over_480=bool(r1["true"] + r2["true"] > LIMIT))


# ---------------------------------------------------------------------------------------------- producer comparison
def load_producer():
    pin = reg["pins"]["w14_campaign_v4_2/integrate/chain/protocol42/budget_v42.py"]
    p = os.path.join(ROOT, "w14_campaign_v4_2", "integrate", "chain", "protocol42", "budget_v42.py")
    h = sha256(p)
    spec = importlib.util.spec_from_file_location("budget_v42_producer", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, dict(path=p, sha256=h, pinned=pin, match=(h == pin))


def compare_producer(BV, rng, n_plans):
    R = BV.rules(reg)
    mism = []
    n_dec = 0
    for t in range(n_plans):
        dname, seq = rng.choice(declared_seqs())
        opt = [n for n in seq if n in OPTIONAL]
        plan = BV.plan(R, opt)
        if [j["name"] for j in plan] != seq:
            mism.append(dict(kind="plan", mine=seq, tool=[j["name"] for j in plan]))
            continue
        prior = rng.choice([0, 0, 0, 2, 4.5, 15, 19, 19.5, 45, 60])
        R_start = rng.choice([600, 520, 499, 498.5, 480, 460, 440])
        executed = []
        S_L, Rm = Fr(str(prior)), Fr(str(R_start))
        for i, n in enumerate(seq):
            ok_h, cap = h_before(n, seq, i, S_L)
            ok_w = ok_h and w_before(n, seq, i, Rm, cap if n == "B" else None)
            dec = BV.before(R, plan, n, executed, prior, R_start, R_start)
            n_dec += 1
            mine_submit = bool(ok_h and ok_w)
            if dec["submit"] != mine_submit or (mine_submit and int(dec["cap_s"]) != int(cap)):
                mism.append(dict(kind="before", seq=seq, job=n, prior=prior, R_start=R_start, S_L=float(S_L),
                                 mine=(mine_submit, int(cap)), tool=(dec["submit"], dec.get("cap_s"), dec.get("reason"))))
                break
            if not mine_submit:
                break
            u = rng.choice([0.0, 1.0, float(CAP[n]), float(CONT[n]), CAP[n] + 5.0, CAP[n] + 5.5, None, float("nan")])
            cut = (u is not None and u == u and u >= CAP[n]) if n != "P2" else rng.random() < 0.8
            mine_after = u_after(n, cap, u if (u is not None and u == u) else None, cut)
            tool_after = BV.after(R, n, cap, u, cut=cut)
            mine_cnt, _ = u1_counted(n, cap, u if (u is not None and u == u) else None, "tool")
            tool_cnt, _ = BV.counted_usage(R["jobs"][n], cap, u)
            if (mine_after == "continue") != (tool_after == "continue") or abs(float(mine_cnt) - tool_cnt) > 1e-9:
                mism.append(dict(kind="after", job=n, usage=str(u), cut=cut, mine=(mine_after, float(mine_cnt)),
                                 tool=(tool_after, tool_cnt)))
                break
            executed.append((n, cap, u))
            S_L += mine_cnt
            Rm -= mine_cnt
            if mine_after != "continue":
                break
    return dict(n_plans=n_plans, n_before_decisions=n_dec, n_mismatch=len(mism), examples=mism[:5])


def u1_probes(BV):
    R = BV.rules(reg)
    out = {}
    bad_vals = {"None": None, "NaN": float("nan"), "+inf": float("inf"), "-inf": float("-inf"), "-1": -1.0,
                "True": True, "False": False, "text_12": "12", "list": [12], "dict": {"s": 12}}
    for n in NAMES:
        row = {}
        for k, v in bad_vals.items():
            c, rep = BV.counted_usage(R["jobs"][n], CAP[n], v)
            row[k] = dict(counted=c, reported=rep, after=BV.after(R, n, CAP[n], v, cut=True))
        exp_text = float(CAP[n] + TOL)
        exp_tool = float(max(Fr(CAP[n]), RES[n]) + TOL)
        exp_after = "P5_USAGE_NOT_REPORTED" if n == "PRE" else ("P2_USAGE_NOT_REPORTED" if n == "P2" else "continue")
        out[n] = dict(per_value=row, expected_counted_text=exp_text, expected_counted_budgetC5=exp_tool,
                      all_unreported=all(not r["reported"] for r in row.values()),
                      all_counted_eq_budgetC5=all(abs(r["counted"] - exp_tool) < 1e-12 for r in row.values()),
                      all_counted_ge_text=all(r["counted"] >= exp_text - 1e-12 for r in row.values()),
                      all_after_expected=all(r["after"] == exp_after for r in row.values()))
    # B with a rolled cap: unreported counts max(cap_B', reserve 278) + 5
    c, _ = BV.counted_usage(R["jobs"]["B"], 274, None)
    out["B_rolled_274_unreported_counted"] = c
    # valid edge values
    out["valid_edges"] = {k: BV.counted_usage(R["jobs"]["A"], 111, v) for k, v in
                          {"0": 0, "0.0": 0.0, "int116": 116, "116.0001": 116.0001}.items()}
    out["valid_edges_after_A"] = {k: BV.after(R, "A", 111, v) for k, v in {"116": 116.0, "116.0001": 116.0001}.items()}
    # before(): invalid remaining / prior
    plan = BV.plan(R, [])
    out["before_invalid_inputs"] = {
        "R_reported_NaN": BV.before(R, plan, "P1", [], 0, 600, float("nan"))["reason"],
        "R_reported_None": BV.before(R, plan, "P1", [], 0, 600, None)["reason"],
        "prior_NaN": BV.before(R, plan, "P1", [], float("nan"), 600, 600)["reason"],
        "R_start_neg": BV.before(R, plan, "P1", [], 0, -1, 600)["reason"],
    }
    # registration value NaN / missing -> BudgetError
    import copy
    errs = {}
    for label, mut in (("limit_NaN", lambda c: c["budget"].__setitem__("limit_s", float("nan"))),
                       ("tolerance_missing", lambda c: c["budget"].pop("tolerance_s")),
                       ("capB_min_inf", lambda c: c["budget"].__setitem__("capB_min_s", float("inf"))),
                       ("cap_A_mismatch", lambda c: c["jobs"][0].__setitem__("max_execution_time_s", 112)),
                       ("PRE_cap_mismatch", lambda c: c["calibration_prejob"]["budget"].__setitem__("cap_s", 30))):
        c = copy.deepcopy(reg)
        mut(c)
        try:
            BV.rules(c)
            errs[label] = "ACCEPTED"
        except Exception as e:  # noqa: BLE001
            errs[label] = f"REJECTED {type(e).__name__}"
    out["registration_mutations"] = errs
    # v4.1 shape accepted (read only)
    try:
        r41 = BV.rules(json.load(open(REG41)))
        out["v4_1_shape"] = dict(accepted=True, mode=r41["mode"], jobs={k: v["cap_s"] for k, v in r41["jobs"].items()},
                                 sha256=sha256(REG41))
    except Exception as e:  # noqa: BLE001
        out["v4_1_shape"] = dict(accepted=False, error=f"{type(e).__name__}: {e}")
    # derived operator limits
    rd = BV.rep_delay_max_s(reg, R)
    f9 = BV.f9_ratio_max(reg, R)
    out["rep_delay_max_s"] = rd
    out["f9_ratio_max"] = f9
    return out


def my_rep_delay_and_f9():
    """Independent: rep_delay_max = min_j (cap_j - 5 n_pub_j)/shots_j - mean pess duration_j; f9 = min cap/pess cost."""
    pubs = {j["name"]: [(p["id"], p["role"], p["shots"]) for p in j["pubs"]] for j in reg["jobs"]}
    pubs["PRE"] = [(p["id"], "prejob", p["shots"]) for p in reg["calibration_prejob"]["pubs"]]

    def d(cid, role):
        return F(b["durations_us_by_id"][cid]["pess"]) if cid in b["durations_us_by_id"] else F(b["durations_us"][role]["pess"])
    ov, rd = F(b["models"]["pess"]["overhead_s"]), F(b["models"]["pess"]["rep_delay_s"])
    rows, f9 = {}, {}
    for n in ("PRE", "A", "B"):
        sh = sum(s for _, _, s in pubs[n])
        mean_d = sum(s * d(c, r) for c, r, s in pubs[n]) / sh / 10**6
        rows[n] = float((CAP[n] - ov * len(pubs[n])) / sh - mean_d)
        cost = ov * len(pubs[n]) + sum(s * (rd + d(c, r) / 10**6) for c, r, s in pubs[n])
        f9[n] = float(CAP[n] / cost)
    return dict(rep_delay_max_s=rows, rep_delay_binding=min(rows, key=rows.get), f9=f9, f9_binding=min(f9, key=f9.get),
                pess_rep_delay_model_s=float(rd))


def main():
    rng = random.Random(20261208)
    out = dict(registration=REG, sha256_start=sha256(REG))
    out["exhaustive_single_attempt"] = {
        "text_U1_honour": exhaustive_single("text", True),
        "tool_U1_honour": exhaustive_single("tool", True),
        "text_U1_P2_over": exhaustive_single("text", False),
        "tool_U1_P2_over": exhaustive_single("tool", False),
    }
    out["random_windows"] = {
        "text_honour": random_window("text", False, rng, 40000),
        "tool_honour": random_window("tool", False, rng, 40000),
        "text_P2_over": random_window("text", True, rng, 40000),
        "tool_P2_over": random_window("tool", True, rng, 40000),
    }
    out["constructed_P2_unreported_then_new_attempt"] = {v: constructed_p2_case(v) for v in ("text", "tool")}
    BV, prov = load_producer()
    out["producer_tool"] = prov
    out["producer_compare"] = compare_producer(BV, rng, 20000) if prov["match"] else "SKIPPED (hash mismatch)"
    out["producer_u1_probes"] = u1_probes(BV) if prov["match"] else "SKIPPED"
    out["mine_rep_delay_f9"] = my_rep_delay_and_f9()
    out["sha256_end"] = sha256(REG)
    out["registration_unchanged"] = out["sha256_start"] == out["sha256_end"]
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "h4_rules_sim.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False, default=str)
    for k, v in out["exhaustive_single_attempt"].items():
        print("EXH", k, "runs", v["n_runs"], "worst_true", v["worst_true"], "worst_counted", v["worst_counted"],
              "n>480", v["n_true_over_480"], v["worst_case"]["ran"], v["worst_case"]["caps"])
        if v["examples"]:
            print("    ex", v["examples"][:2])
    for k, v in out["random_windows"].items():
        print("WIN", k, "worst_true", v["worst_true"], "n>480", v["n_true_over_480"], "max caps sum", v["max_cap_sum_over_attempts_in_window"])
        if v["examples"]:
            print("    ex", json.dumps(v["examples"][0])[:600])
    print("P2 constructed", json.dumps(out["constructed_P2_unreported_then_new_attempt"]))
    print("producer", prov)
    pc = out["producer_compare"]
    print("compare", pc if isinstance(pc, str) else {k: pc[k] for k in ("n_plans", "n_before_decisions", "n_mismatch")},
          (pc["examples"][:3] if not isinstance(pc, str) else ""))
    u = out["producer_u1_probes"]
    if not isinstance(u, str):
        for n in NAMES:
            print("U1", n, {k: u[n][k] for k in ("expected_counted_text", "expected_counted_budgetC5", "all_unreported",
                                                 "all_counted_eq_budgetC5", "all_counted_ge_text", "all_after_expected")})
        for k in ("B_rolled_274_unreported_counted", "valid_edges", "valid_edges_after_A", "before_invalid_inputs",
                  "registration_mutations", "v4_1_shape"):
            print(k, u[k])
        print("tool rep_delay_max", u["rep_delay_max_s"])
        print("tool f9", u["f9_ratio_max"])
    print("mine rep_delay/f9", out["mine_rep_delay_f9"])
    print("unchanged", out["registration_unchanged"])


if __name__ == "__main__":
    main()
