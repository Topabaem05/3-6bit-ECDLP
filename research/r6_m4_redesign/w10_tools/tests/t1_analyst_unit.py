"""t1_analyst_unit.py -- unit tests of analyst/analyst.py (track X3).

Checks:
  (a) decisions equal X2's original rule_s_v3.py (w9_rules3) on the same per-shot cells (bitwise for continuous outputs);
  (b) hash pinning: tampered analyst view / prereg / rule module / analyst module pin / expected campaign sha -> refused;
  (c) malformed jobs: unregistered job, wrong geometry, unknown ID, duplicate ID, short PUB, missing PUB, cell sha
      mismatch -> refused or marked incomplete with no claim;
  (d) commitment determinism (same input -> same commitment; any decision change -> different commitment);
  (e) order guard: false alarms on i.i.d. stand-in data, detection of grouped rows; canary on CAL data with every
      structured record error.
All synthetic IDs live in a temporary directory that is deleted; only aggregate results are written.
Output: out/t1_analyst_unit.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t1_analyst_unit.py
"""
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import w10lib as W  # noqa: E402

t0 = time.time()
res = {}
tmp = tempfile.mkdtemp(prefix="x3_t1_")
try:
    fx = W.build_fixture(os.path.join(tmp, "fx"), W.seed_of("t1"))
    c = fx["campaign_obj"]
    rng = np.random.default_rng(W.seed_of("t1-rng"))
    work = os.path.join(tmp, "work")
    os.makedirs(work)
    A, EX = W.A, W.EX

    # ---------------------------------------------------------------- (a) equality with X2's module
    X2 = W.load_module(os.path.join(W.R6, "w9_rules3", "rule_s_v3.py"), "x2_rule_s_v3")
    rs_x2 = X2.RuleS(os.path.join(W.R6, "w9_rules3", "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
    rs_an, _ = A.load_rule(fx["prereg"], "H-direct/T5/(4,4)")
    n_tab, same_dec, maxdiff = 0, True, 0.0
    for st in ("K-median", "K-layered", "K-mcm5"):
        for d in range(1, 11):
            for N in (2048, 8192):
                cells = rng.choice(256, size=N, p=W.laws(st)[d])
                a = A.analyze_table(rs_an, cells, c["order_guard"])
                b = rs_x2.decide_cells(cells)
                same_dec &= (a["rule_s_certified_before_guard"] == b["certified"] and a["d_hat"] == b["d_hat"] and
                             a["n_pass"] == b["n_pass"] and a["indep_reject"] == b["indep_reject"])
                maxdiff = max(maxdiff, abs(a["log_EI"] - b["log_EI"]), abs(a["pair_margin"] - b["pair_margin"]))
                n_tab += 1
    res["a_equal_to_x2_module"] = dict(tables=n_tab, same_decisions=bool(same_dec), max_abs_diff=maxdiff)
    print("(a)", res["a_equal_to_x2_module"], flush=True)

    # ---------------------------------------------------------------- a valid job A export
    prs, ids = W.simulate_job(fx, c["jobs"][0], "K-median", "none", rng)
    spA = os.path.join(work, "shots_A.json")
    EX.export_shots(prs, ids, spA, "A", campaign_path=fx["campaign"])
    dec = A.analyze([spA], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "dec"))["A"]
    dec2 = A.analyze([spA], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "dec2"))["A"]
    res["valid_job"] = dict(complete=dec["job_flags"]["complete"], canary_ok=dec["job_flags"]["canary_ok"],
                            kf_alarm=dec["job_flags"]["kf_alarm"],
                            n_kat_certified=sum(t["certified"] for t in dec["tables"].values() if t["role"] == "kat"),
                            commitment_repeatable=dec["commitment_sha256"] == dec2["commitment_sha256"])

    # ---------------------------------------------------------------- (b) pinning
    def refused(fn):
        try:
            fn()
            return False
        except (RuntimeError, ValueError):
            return True

    def tamper_copy(src, dst, edit):
        shutil.copy(src, dst)
        with open(dst, "rb") as fh:
            b = fh.read()
        with open(dst, "wb") as fh:
            fh.write(edit(b))
        return dst
    pin = {}
    tv = tamper_copy(fx["view"], os.path.join(work, "view_t.json"), lambda b: b.replace(b'"note"', b'"nota"'))
    pin["tampered_view"] = refused(lambda: A.analyze([spA], tv, fx["campaign"], fx["prereg"], work))
    tp = tamper_copy(fx["prereg"], os.path.join(work, "prereg_rule_s_v3.json"), lambda b: b.replace(b"1e-07", b"1e-06", 1))
    pin["tampered_prereg"] = refused(lambda: A.analyze([spA], fx["view"], fx["campaign"], tp, work))
    tm = tamper_copy(os.path.join(W.ANALYST_DIR, "rule_s_v3.py"), os.path.join(work, "rule_s_v3.py"),
                     lambda b: b.replace(b"tie_rel_tol", b"tie_rel_tol ", 1))
    pin["tampered_rule_module"] = refused(lambda: A.analyze([spA], fx["view"], fx["campaign"], fx["prereg"], work,
                                                            rule_module_path=tm))
    cbad = json.loads(json.dumps(c))
    cbad["analyst"]["module_sha256"] = "0" * 64
    cpb = os.path.join(work, "campaign_badpin.json")
    W.dumpj(cbad, cpb)
    pin["analyst_module_not_pinned"] = refused(lambda: A.analyze([spA], fx["view"], cpb, fx["prereg"], work))
    pin["wrong_expected_campaign_sha"] = refused(lambda: A.analyze([spA], fx["view"], fx["campaign"], fx["prereg"], work,
                                                                   expected_campaign_sha256="f" * 64))
    cv2 = json.loads(json.dumps(c))
    cv2["rule"]["module_sha256"] = "1" * 64
    cp2 = os.path.join(work, "campaign_badrule.json")
    W.dumpj(cv2, cp2)
    pin["campaign_pins_other_rule"] = refused(lambda: A.analyze([spA], fx["view"], cp2, fx["prereg"], work))
    res["b_pinning_refusals"] = pin
    print("(b)", pin, flush=True)

    # ---------------------------------------------------------------- (c) malformed jobs
    mal = {}
    sh = json.load(open(spA))

    def write(obj, name):
        p = os.path.join(work, name)
        with open(p, "w") as fh:
            json.dump(obj, fh)
        return p
    o = json.loads(json.dumps(sh))
    o["job"] = "Z"
    mal["unregistered_job_refused"] = refused(lambda: A.analyze([write(o, "s_z.json")], fx["view"], fx["campaign"],
                                                                fx["prereg"], work))
    o = json.loads(json.dumps(sh))
    o["ma"] = 3
    mal["wrong_geometry_refused"] = refused(lambda: A.analyze([write(o, "s_g.json")], fx["view"], fx["campaign"],
                                                              fx["prereg"], work))
    o = json.loads(json.dumps(sh))
    o["pubs"][0]["cells_sha256"] = "0" * 64
    mal["cell_sha_mismatch_refused"] = refused(lambda: A.analyze([write(o, "s_h.json")], fx["view"], fx["campaign"],
                                                                 fx["prereg"], work))

    def flags_of(obj, name):
        d = A.analyze([write(obj, name)], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "dm"))["A"]
        return d["job_flags"], sum(t["certified"] for t in d["tables"].values())
    o = json.loads(json.dumps(sh))
    o["pubs"].append(dict(o["pubs"][0], id="ZUNKNWN"))
    f, ncert = flags_of(o, "s_u.json")
    mal["unknown_id"] = dict(complete=f["complete"], unknown=len(f["unknown_ids"]), certified=ncert)
    o = json.loads(json.dumps(sh))
    o["pubs"].append(dict(o["pubs"][0]))
    f, ncert = flags_of(o, "s_d.json")
    mal["duplicate_id"] = dict(complete=f["complete"], duplicates=len(f["duplicate_ids"]), certified=ncert)
    o = json.loads(json.dumps(sh))
    del o["pubs"][1]
    f, ncert = flags_of(o, "s_m.json")
    mal["missing_pub"] = dict(complete=f["complete"], missing=len(f["missing_ids"]), certified=ncert)
    # short PUB: re-export with one PUB truncated
    prs2 = list(prs)
    p0 = prs2[0]
    import base64  # noqa: F401
    u = W.EX.bitarray_row_ints(p0.data.ca)[:-100]
    v = W.EX.bitarray_row_ints(p0.data.cb)[:-100]
    prs2[0] = W.pub_result(u, v, ids[0])
    sps = os.path.join(work, "shots_short.json")
    EX.export_shots(prs2, ids, sps, "A", campaign_path=fx["campaign"])
    d = A.analyze([sps], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "ds"))["A"]
    mal["short_pub"] = dict(complete=d["job_flags"]["complete"], short=len(d["job_flags"]["short_ids"]),
                            certified=sum(t["certified"] for t in d["tables"].values()))
    res["c_malformed"] = mal
    print("(c)", mal, flush=True)

    # ---------------------------------------------------------------- (d) commitment sensitivity
    o = json.loads(json.dumps(sh))
    kat_idx = [i for i, p in enumerate(o["pubs"]) if fx["truth"].get(p["id"]) in (2, 3)][0]
    x = A.cells_from_b64(o["pubs"][kat_idx]["cells_b64"])
    x = rng.permutation(256)[x] if False else rng.integers(0, 256, size=len(x))      # destroy the KAT signal
    raw = x.astype(np.uint8).tobytes()
    o["pubs"][kat_idx]["cells_b64"] = __import__("base64").b64encode(raw).decode()
    o["pubs"][kat_idx]["cells_sha256"] = A.sha256_bytes(raw)
    d3 = A.analyze([write(o, "shots_A.json")], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "d3"))["A"]
    res["d_commitment"] = dict(repeatable=res["valid_job"]["commitment_repeatable"],
                               changes_when_a_decision_changes=d3["commitment_sha256"] != dec["commitment_sha256"])

    # ---------------------------------------------------------------- (e) order guard and canary
    g = c["order_guard"]
    fa, n = 0, 0
    for st in ("K-median", "K-layered", "K-good"):
        for d in range(1, 11):
            for _ in range(20):
                cells = rng.choice(256, size=8192, p=W.laws(st)[d])
                fa += A.order_guard(cells, g["z"], g["frac"])["flag"]
                n += 1
    kf_fa = sum(A.order_guard(rng.choice(256, size=8192, p=W.kf_standin(st)), g["z"], g["frac"])["flag"]
                for st in W.SETTINGS for _ in range(30))
    cal_fa = sum(A.order_guard(rng.choice(256, size=8192, p=W.cal_law(W.CAL_PATTERNS[nm], e, e)), g["z"], g["frac"])["flag"]
                 for nm in ("CALA", "CALB") for e in (0.01, 0.015, 0.05) for _ in range(30))
    det = {}
    base = rng.choice(256, size=8192, p=W.laws("K-median")[7])
    for err in ("rows_sorted", "rows_sorted_by_u", "rows_block_sorted_4", "rows_block_sorted_16", "rows_block_sorted_64",
                "rows_block_sorted_512"):
        det[err] = bool(A.order_guard(W.order_error(base, err, rng), g["z"], g["frac"])["flag"])
    can = {}
    for nm in ("CALA", "CALB"):
        P = W.cal_law(W.CAL_PATTERNS[nm], 0.015, 0.015)
        cells = rng.choice(256, size=8192, p=P)
        bits = [int(ch) for ch in W.CAL_PATTERNS[nm]]
        can[f"{nm}_correct"] = A.cal_check(cells, bits)["canary_ok"]
        for err in ("transpose", "msb_first_each", "joined_reversed", "one_register_reversed"):
            u, v = W.record_error(cells >> 4, cells & 15, err, rng)
            can[f"{nm}_{err}_detected"] = not A.cal_check((u << 4) | v, bits)["canary_ok"]
        for e in (0.05, 0.10, 0.20):
            P = W.cal_law(W.CAL_PATTERNS[nm], e, e)
            can[f"{nm}_correct_e{e}"] = A.cal_check(rng.choice(256, size=8192, p=P), bits)["canary_ok"]
    res["e_order_guard"] = dict(iid_target_tables=n, false_alarms=int(fa), kf_tables=180, kf_false_alarms=int(kf_fa),
                                cal_tables=180, cal_false_alarms=int(cal_fa), detection=det)
    res["e_canary"] = can
    print("(e)", res["e_order_guard"], can, flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

ok = (res["a_equal_to_x2_module"]["same_decisions"] and res["a_equal_to_x2_module"]["max_abs_diff"] == 0.0 and
      all(res["b_pinning_refusals"].values()) and res["valid_job"]["complete"] and res["valid_job"]["canary_ok"] and
      not res["valid_job"]["kf_alarm"] and res["c_malformed"]["unregistered_job_refused"] and
      res["c_malformed"]["wrong_geometry_refused"] and res["c_malformed"]["cell_sha_mismatch_refused"] and
      all(not res["c_malformed"][k]["complete"] and res["c_malformed"][k]["certified"] == 0
          for k in ("unknown_id", "duplicate_id", "missing_pub", "short_pub")) and
      all(res["d_commitment"].values()) and res["e_order_guard"]["false_alarms"] == 0 and
      res["e_order_guard"]["kf_false_alarms"] == 0 and res["e_order_guard"]["cal_false_alarms"] == 0 and
      all(v for k, v in res["e_canary"].items()))
res["all_ok"] = bool(ok)
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t1_analyst_unit.json"))
print("ALL_OK", ok, "sec", res["sec"])
