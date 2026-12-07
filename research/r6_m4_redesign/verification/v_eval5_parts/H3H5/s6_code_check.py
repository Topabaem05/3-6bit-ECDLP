"""s6_code_check.py -- does the PINNED v4.2 decision code match THEOREM_v4_2.md, and does a failure of the p
computation give p = NOT COMPUTED without aborting the verdict?

Producer modules are loaded read-only from the registered paths after a sha256 check (rule_v42_extras.py,
protocol42/referee_v42.py).  Fault injection is done on IN-MEMORY copies of the modules; no file is modified.
Checks
  A. differential: target_statuses_v42 / dup_key_block / perm_pvalue vs own h3h5lib (4,601 near-correct vectors +
     50,000 random (C, sigma) with duplicates)
  B. Lemmas B1.1-B1.5 on the producer outputs: exhaustive n = 5 (all C in {0..5}^5 x all 120 sigma) and the n = 10 set
  C. Corollary B2.1 on the producer outputs: (p <= 1e-6 as a fraction) <=> (no false after rule (a) and r >= 8)
  D. AST: in target_statuses_v42 the p computation is the last statement before return; referee_v42 writes only
     STOP / INVALID / no-conclusion as new decision constants and sets cert_key only from the duplicate block
  E. NOT COMPUTED fault injection (methods disagree, wrong sum, ArithmeticError; and other exception types)
  F. referee_v42.unseal with a stub v4.1 layer: fault-injected p -> verdict completes, outcome unchanged
Output: out/s6_code_check.json (no ID -> key pairing is written; stub assignments stay in memory)
"""
import ast
import hashlib
import importlib.util
import itertools
import json
import math
import os
import sys
import time
import types
from fractions import Fraction

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REG = json.load(open(L.REG))


def load(rel, sha, name):
    path = os.path.join(L.R6, rel)
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise RuntimeError(f"{rel}: not the pinned bytes")
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), m.__dict__)
    return m, raw.decode()


def rx_copy():
    blk = REG["randomisation_statistic"]
    return load(blk["code"].split(":")[0].strip(), blk["module_sha256"], f"rx_{time.time_ns()}")


def statuses_equal(a, b):
    keys = ("status", "outcome", "outcome_base", "n_correct", "n_false", "n_blocked", "n_false_removed",
            "n_correct_removed", "flags", "duplicate_flag")
    return all(a[k] == b[k] for k in keys) and a["blocked"] == b["blocked"]


def main():
    t0 = time.time()
    res = {}
    RX, rx_src = rx_copy()
    rel_ref = "w14_campaign_v4_2/integrate/chain/protocol42/referee_v42.py"
    RV, rv_src = load(rel_ref, REG["pins"][rel_ref], "rv42_copy")
    res["pins_ok"] = True
    rng = np.random.default_rng(6)
    ids = [f"T{i}" for i in range(10)]
    # ---------------------------------------------------------------- A + C: differential, n = 10
    vecs = []
    sig = list(range(1, 11))
    others = {t: [0] + [k for k in range(1, 11) if k != sig[t]] for t in range(10)}
    for ncorr in (8, 9, 10):
        for pos in itertools.combinations(range(10), ncorr):
            rest = [t for t in range(10) if t not in pos]
            for vals in itertools.product(*[others[t] for t in rest]):
                c = list(sig)
                for t, v in zip(rest, vals):
                    c[t] = v
                vecs.append((c, sig))
    for k in range(50000):
        sg = [int(x) for x in rng.permutation(10) + 1]
        mode = k % 3
        if mode == 0:
            c = [int(rng.integers(0, 11)) for _ in range(10)]
        elif mode == 1:
            c = [sg[t] if rng.random() < 0.7 else int(rng.integers(0, 11)) for t in range(10)]
        else:
            a = int(rng.integers(1, 11))                    # attractor (several targets -> one key)
            c = [a if rng.random() < 0.4 else (sg[t] if rng.random() < 0.7 else 0) for t in range(10)]
        vecs.append((c, sg))
    diff = dict(n=len(vecs), status=0, outcome=0, counts=0, p=0, notcomputed=0)
    cor = dict(n=0, violations=0, J=0)
    lem = dict(B1_5=0, B1_6=0, B1_8=0, B1_9=0, B1_10=0, B1_11=0)
    labels = set()
    for c, sg in vecs:
        cert = {i: (x or None) for i, x in zip(ids, c)}
        tm = dict(zip(ids, sg))
        st = RX.target_statuses_v42(cert, tm)
        o = L.outcome_v42(c, sg)
        pv = L.pvalue_exact(o["Cp"], sg)
        labels.add(st["outcome"])
        diff["status"] += int([st["status"][i] for i in ids] != o["status"])
        diff["outcome"] += int(st["outcome"] != o["outcome"])
        diff["counts"] += int((st["n_correct"], st["n_false"], st["n_blocked"], st["n_false_removed"],
                               st["n_correct_removed"]) != (o["n_correct"], o["n_false"], o["n_blocked"],
                                                            o["n_false_removed"], o["n_correct_removed"]))
        r = st["randomisation"]
        diff["notcomputed"] += int(not r.get("computed"))
        diff["p"] += int(r["p"] != pv["p"])
        # Corollary B2.1 on producer output
        p = Fraction(r["p"])
        rcert = r["r_certified"]
        J = p <= Fraction(1, 10 ** 6)
        cor["n"] += 1
        cor["J"] += int(J)
        cor["violations"] += int(J != (st["n_false"] == 0 and rcert >= 8))
        # lemmas on producer output
        Cp = [st["blocked"]["cert"][i] for i in ids]
        lem["B1_5"] += int(any(x not in (0, y) for x, y in zip(Cp, c)))
        FC = [bool(x) and x != s for x, s in zip(c, sg)]
        FCp = [bool(x) and x != s for x, s in zip(Cp, sg)]
        lem["B1_6"] += int(any(b and not a for a, b in zip(FC, FCp)))
        A = all(x == s for x, s in zip(c, sg))
        Ap = all(x == s for x, s in zip(Cp, sg))
        lem["B1_8"] += int(A != Ap)
        if not st["duplicate_flag"]:
            lem["B1_9"] += int(Cp != [x for x in c])
        groups = {}
        for x, s in zip(c, sg):
            if x:
                groups.setdefault(x, []).append(x == s)
        for k_, g in groups.items():
            if len(g) >= 2:
                lem["B1_10"] += int(not (sum(g) <= 1 <= len(g) - 1 <= len(g) - sum(g)))
        if st["duplicate_flag"]:
            lem["B1_11"] += int(not any(FC))
    res["A_differential_n10"] = diff
    res["C_corollary_B2_1_on_producer_output"] = cor
    res["B_lemmas_n10_on_producer_output"] = lem
    res["outcome_labels_seen"] = sorted(labels)
    res["outcome_labels_registered"] = sorted(REG["outcome_table"]["campaign"].keys())
    # ---------------------------------------------------------------- B: exhaustive n = 5 on producer code
    ks = (1, 2, 3, 4, 5)
    ids5 = [f"T{i}" for i in range(5)]
    sigmas = list(itertools.permutations(ks))
    lem5 = dict(pairs=0, B1_5=0, B1_6=0, B1_8=0, B1_9=0, B1_10=0, B1_11=0, p_notcomputed=0)
    t1 = time.time()
    for c in itertools.product(range(6), repeat=5):
        cert = {i: (x or None) for i, x in zip(ids5, c)}
        b = RX.dup_key_block(cert, ks)
        Cp = [b["cert"][i] for i in ids5]
        for sg in sigmas:
            lem5["pairs"] += 1
            st = RX.target_statuses_v42(cert, dict(zip(ids5, sg)), ks) if lem5["pairs"] % 7 == 0 else None
            if st is not None:
                lem5["p_notcomputed"] += int(not st["randomisation"]["computed"])
                Cp2 = [st["blocked"]["cert"][i] for i in ids5]
                lem5["B1_5"] += int(Cp2 != Cp)
            lem5["B1_5"] += int(any(x not in (0, y) for x, y in zip(Cp, c)))
            FC = [bool(x) and x != s for x, s in zip(c, sg)]
            FCp = [bool(x) and x != s for x, s in zip(Cp, sg)]
            lem5["B1_6"] += int(any(bb and not a for a, bb in zip(FC, FCp)))
            lem5["B1_8"] += int(all(x == s for x, s in zip(c, sg)) != all(x == s for x, s in zip(Cp, sg)))
            if not b["n_blocked"]:
                lem5["B1_9"] += int(Cp != list(c))
            groups = {}
            for x, s in zip(c, sg):
                if x:
                    groups.setdefault(x, []).append(x == s)
            for g in groups.values():
                if len(g) >= 2:
                    lem5["B1_10"] += int(not (sum(g) <= 1 <= len(g) - 1 <= len(g) - sum(g)))
            if b["n_blocked"]:
                lem5["B1_11"] += int(not any(FC))
    lem5["seconds"] = round(time.time() - t1, 1)
    lem5["note"] = "dup_key_block on every pair; target_statuses_v42 (with its p) on every 7th pair"
    res["B_lemmas_n5_exhaustive_producer"] = lem5
    # ---------------------------------------------------------------- D: AST
    tree = ast.parse(rx_src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "target_statuses_v42")
    body = fn.body
    ret_idx = max(i for i, s in enumerate(body) if isinstance(s, ast.Return))
    calls = [i for i, s in enumerate(body) if "perm_pvalue" in ast.unparse(s) and
             not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]      # skip the docstring
    later_uses = [ast.unparse(s) for s in body[calls[0] + 1:ret_idx]] if calls else []
    res["D_ast_target_statuses_v42"] = dict(
        p_call_statement_index=calls, return_index=ret_idx, n_statements=len(body),
        p_is_last_before_return=bool(calls) and calls == [ret_idx - 1] and not later_uses,
        p_call_source=ast.unparse(body[calls[0]]) if calls else None)
    pv_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "perm_pvalue_or_not_computed")
    handlers = [ast.unparse(h.type) for n in ast.walk(pv_fn) if isinstance(n, ast.Try) for h in n.handlers]
    res["D_ast_not_computed_handlers"] = handlers
    # referee_v42: string constants written to decision keys
    tree2 = ast.parse(rv_src)
    dec_keys = {"action", "validity", "outcome", "verdict"}
    consts = {}
    for n in ast.walk(tree2):
        if isinstance(n, ast.Call):
            for kw in n.keywords:
                if kw.arg in dec_keys and isinstance(kw.value, ast.Constant):
                    consts.setdefault(kw.arg, set()).add(kw.value.value)
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value in dec_keys and isinstance(v, ast.Constant):
                    consts.setdefault(k.value, set()).add(v.value)
    # the outcome of the H-D7 (3) branch comes from st["outcome"] (rule (a) after a VALID Job B)
    cert_assign = [ast.unparse(n) for n in ast.walk(tree2) if isinstance(n, ast.keyword) and n.arg == "cert_key"]
    res["D_ast_referee_v42"] = dict(decision_constants={k: sorted(v, key=str) for k, v in consts.items()},
                                    cert_key_assignments=cert_assign,
                                    statuses_called_only_for_valid_targets_job=(
                                        'last.get("kind") == "targets" and last.get("validity") != "INVALID"' in rv_src),
                                    p_from_statuses_only=('rand = st["randomisation"] if ctx.rand_enabled else None'
                                                          in rv_src),
                                    try_around_target_statuses=("try:" in rv_src[rv_src.index("def unseal"):
                                                                               rv_src.index("def public_summary")]))
    # ---------------------------------------------------------------- E: NOT COMPUTED fault injection
    cases = [(list(range(1, 11)), list(range(1, 11))),                       # success
             ([1, 2, 3, 4, 5, 6, 7, 8, 0, 0], list(range(1, 11))),          # partial r = 8
             ([1, 2, 3, 4, 5, 6, 7, 8, 9, 9], list(range(1, 11))),          # J and DUP
             ([2, 1, 3, 4, 5, 6, 7, 8, 9, 10], list(range(1, 11))),         # 2 false
             ([0] * 10, list(range(1, 11)))]                                 # no certification
    inj = {}

    def run_case(mod, c, sg):
        cert = {i: (x or None) for i, x in zip(ids, c)}
        return mod.target_statuses_v42(cert, dict(zip(ids, sg)))

    faults = {
        "methods_disagree": lambda m: setattr(m, "hit_counts_permanent",
                                              (lambda orig: (lambda c, k=m.KEY_SET_R11: [x + (1 if h == 0 else 0) - (
                                                  1 if h == 1 else 0) for h, x in enumerate(orig(c, k))]))(
                                                  m.hit_counts_permanent)),
        "sum_not_n_factorial": lambda m: (setattr(m, "hit_counts_rook", (lambda o: (lambda c, k=m.KEY_SET_R11: [
            x * 2 for x in o(c, k)]))(m.hit_counts_rook)), setattr(m, "hit_counts_permanent", (lambda o: (
                lambda c, k=m.KEY_SET_R11: [x * 2 for x in o(c, k)]))(m.hit_counts_permanent))),
        "ArithmeticError": lambda m: setattr(m, "null_counts", lambda *a, **k: (_ for _ in ()).throw(ArithmeticError("x"))),
        "ZeroDivisionError": lambda m: setattr(m, "null_counts", lambda *a, **k: 1 / 0),
        "OverflowError": lambda m: setattr(m, "null_counts", lambda *a, **k: (_ for _ in ()).throw(OverflowError("x"))),
        "RuntimeError(not registered failure)": lambda m: setattr(m, "null_counts", lambda *a, **k: (
            _ for _ in ()).throw(RuntimeError("x"))),
        "TypeError(not registered failure)": lambda m: setattr(m, "null_counts", lambda *a, **k: (
            _ for _ in ()).throw(TypeError("x"))),
        "MemoryError(not registered failure)": lambda m: setattr(m, "null_counts", lambda *a, **k: (
            _ for _ in ()).throw(MemoryError("x"))),
        "RecursionError(not registered failure)": lambda m: setattr(m, "null_counts", lambda *a, **k: (
            _ for _ in ()).throw(RecursionError("x"))),
    }
    base = {i: run_case(RX, c, sg) for i, (c, sg) in enumerate(cases)}
    for name, f in faults.items():
        M, _ = rx_copy()
        f(M)
        rows = []
        for i, (c, sg) in enumerate(cases):
            try:
                st = run_case(M, c, sg)
                rows.append(dict(aborted=False, p=st["randomisation"]["p"], computed=st["randomisation"]["computed"],
                                 statuses_and_outcome_unchanged=statuses_equal(st, base[i]),
                                 outcome=st["outcome"]))
            except BaseException as exc:          # noqa: BLE001
                rows.append(dict(aborted=True, exception=type(exc).__name__))
        inj[name] = dict(all_not_computed=all((not r["aborted"]) and r["p"] == "NOT COMPUTED" and not r["computed"]
                                              for r in rows),
                         all_statuses_unchanged=all((not r["aborted"]) and r["statuses_and_outcome_unchanged"]
                                                    for r in rows),
                         any_aborted=any(r["aborted"] for r in rows), rows=rows)
    res["E_fault_injection_target_statuses_v42"] = inj
    # ---------------------------------------------------------------- F: referee_v42.unseal with stub v4.1 layer
    tids = [p["id"] for j in REG["jobs"] if j["name"] == "B" for p in j["pubs"] if p["role"] == "target"]
    others_ids = [p["id"] for j in REG["jobs"] if j["name"] == "B" for p in j["pubs"] if p["role"] != "target"]

    class RF:
        @staticmethod
        def first_job(c):
            return "A"

        @staticmethod
        def next_job(c, name, dec):
            return "B" if (name, dec) == ("A", "RUN_B") else None

    def stub_rv41():
        m = types.SimpleNamespace()
        m.gate_decision_v41 = lambda ctx41, dec, smap, shot, kfg, pub: dict(action="RUN_B", reasons=[])
        m.job_b_validity_v41 = lambda ctx41, dec, smap, shot, kfg, sub, so, pub: (dict(validity="VALID", reasons=[]),
                                                                                    {})
        def camp(ctx41, decs, kfgs, merged, shots, sub, so, pub):
            rows = {}
            for t in tids:
                tt = decs["B"]["tables"][t]
                d = merged["circuits"][t]["key"]
                k = tt["cert_key"] if tt["certified"] else 0
                rows[t] = dict(d=d, cert_key=k, outcome="CERTIFIED_CORRECT" if k == d else (
                    "FALSE_CERTIFICATION" if k else "NOT_CERTIFIED"))
            return dict(outcome="v41", trail=[dict(job="A", kind="gate", action="RUN_B"),
                                              dict(job="B", kind="targets", validity="VALID")], targets=rows,
                        n_false_raw=sum(1 for r in rows.values() if r["outcome"] == "FALSE_CERTIFICATION"),
                        n_targets=len(rows))
        m.campaign_referee_v41 = camp
        return m

    unseal_rows = {}
    for label, fault in (("no_fault", None), ("methods_disagree", "methods_disagree"),
                         ("ZeroDivisionError", "ZeroDivisionError"),
                         ("RuntimeError(not registered failure)", "RuntimeError(not registered failure)")):
        rows = []
        for c, sg in cases:
            M, _ = rx_copy()
            if fault:
                faults[fault](M)
            ctx = types.SimpleNamespace(c=REG, ctx41=types.SimpleNamespace(RF=RF), RV41=stub_rv41(), RX=M,
                                        dup_enabled=True, rand_enabled=True, sha="stub")
            sig_map = dict(zip(tids, sg))                  # synthetic assignment, memory only
            decB = dict(job="B", tables={t: dict(role="target", status="ANALYZED", certified=bool(x),
                                                 cert_key=int(x)) for t, x in zip(tids, c)})
            decA = dict(job="A", tables={})
            psi = {"circuits": {i: {"key": None} for i in others_ids}}
            pre = dict(c1={"A": dict(ok=True, reasons=[]), "B": dict(ok=True, reasons=[])}, export={}, ok_jobs=["A", "B"],
                       dup=None)
            try:
                out = RV.unseal(ctx, pre, {"A": decA, "B": decB}, {}, {"A": "", "B": ""}, psi,
                                lambda: {"circuits": {t: {"key": k} for t, k in sig_map.items()}}, None, None, {})
                rnd = out.get("randomisation") or {}
                own = L.outcome_v42(c, sg)
                ck = [out["targets"][t]["cert_key"] for t in tids]
                rows.append(dict(aborted=False, outcome=out["outcome"], outcome_matches_own=out["outcome"] == own["outcome"],
                                 p=rnd.get("p"), computed=rnd.get("computed"),
                                 cert_key_in_0_or_v41=all(x in (0, y) for x, y in zip(ck, c)),
                                 n_false_reported=out["n_false_reported"]))
            except BaseException as exc:   # noqa: BLE001
                rows.append(dict(aborted=True, exception=type(exc).__name__))
        unseal_rows[label] = rows
    res["F_referee_v42_unseal_stub"] = unseal_rows
    # ---------------------------------------------------------------- arithmetic of the bounds (THEOREM B0, B1.7)
    pre = json.load(open(os.path.join(L.R6, "w9_rules3/prereg_rule_s_v3.json")))["rule"]
    b = max(pre["alpha2"], 9 * pre["alpha1"])
    res["bounds"] = dict(alpha1=pre["alpha1"], alpha2=pre["alpha2"], b=b, campaign=10 * b,
                         registration_per_key=REG["theory"]["per_key_bound"],
                         registration_campaign=REG["theory"]["campaign_bound"],
                         ok=abs(b - REG["theory"]["per_key_bound"]) < 1e-18 and
                         abs(10 * b - REG["theory"]["campaign_bound"]) < 1e-17,
                         two_over_10fact=2 / math.factorial(10), one_over_10fact=1 / math.factorial(10))
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(os.path.join(HERE, "out", "s6_code_check.json"), "w"), indent=1, default=str)
    short = {k: v for k, v in res.items() if k not in ("E_fault_injection_target_statuses_v42", "F_referee_v42_unseal_stub")}
    print(json.dumps(short, indent=1, default=str))
    for k, v in res["E_fault_injection_target_statuses_v42"].items():
        print(k, v["all_not_computed"], v["all_statuses_unchanged"], v["any_aborted"])
    for k, rows in res["F_referee_v42_unseal_stub"].items():
        print(k, json.dumps(rows))


if __name__ == "__main__":
    main()
