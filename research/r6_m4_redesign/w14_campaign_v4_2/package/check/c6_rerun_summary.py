"""c6_rerun_summary.py -- w13 package check (copy of w12 check c6, adapted): collect the results of re-running the four
FIXED parts' own tests in a byte-identical scratch MIRROR of research/r6_m4_redesign (the package directories were
not written to), and compare them with the ORIGINAL w12 outputs (w12_hw_package/<part>/out, read-only).

Run: python -I -B c6_rerun_summary.py <mirror_r6_dir> <out_json>
Reads only aggregate outputs (booleans, counts).
"""
import collections
import hashlib
import json
import os
import re
import sys

M, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
O = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W = "w13_campaign_v4_1/package"          # fixed copies (mirror and real)
W12 = "w12_hw_package"                   # original outputs (read-only)
res = {}


def code_digest(root):
    h = hashlib.sha256()
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in ("__pycache__", "out", "logs"))
        for f in sorted(fn):
            if f.endswith((".py", ".json", ".sh", ".md")) and f != "PROVENANCE.json":
                p = os.path.join(dp, f)
                h.update(os.path.relpath(p, root).encode() + b"\0" + hashlib.sha256(open(p, "rb").read()).digest())
    return h.hexdigest()


# (vendor/PROVENANCE.json of the audit part is rewritten with a timestamp by its own s0_provenance.py re-run)
res["mirror_code_identical"] = {p: code_digest(os.path.join(M, W, p)) == code_digest(os.path.join(O, W, p))
                                for p in ("tools", "audit_tests", "secrets", "guide")}
for d in ("w7_campaign", "w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4"):
    res["mirror_code_identical"][d] = code_digest(os.path.join(M, d)) == code_digest(os.path.join(O, d))

# tools: each test writes out/t*.json with all_ok
t = {}
for f in sorted(os.listdir(os.path.join(M, W, "tools", "out"))):
    if f.startswith("t") and f.endswith(".json"):
        r = json.load(open(os.path.join(M, W, "tools", "out", f)))
        t[f[:-5]] = dict(all_ok=r.get("all_ok"), sec=r.get("sec"))
t7 = json.load(open(os.path.join(M, W, "tools", "out", "t7_equivalence.json")))
t["t7_counts"] = {k: t7.get(k) for k in ("n_campaigns", "n_identical", "n_refused") if k in t7}
for mode in ("noiseless", "noisy"):
    r = json.load(open(os.path.join(M, W, "tools", "out", f"t8_e2e_aer_{mode}.json")))
    t[f"t8_{mode}_tamper_checks"] = dict(n=len(r.get("tamper_checks", {})),
                                         passed=sum(bool(v) for v in r.get("tamper_checks", {}).values()))
    t[f"t8_{mode}_outcome"] = (r.get("honest") or {}).get("outcome_hardened")
res["tools"] = t
res["tools_all_ok"] = all(v.get("all_ok") for k, v in t.items() if isinstance(v, dict) and "all_ok" in v)

# secrets: rerun logs end with ALL_OK True
s = {}
for f in sorted(os.listdir(os.path.join(M, W, "secrets", "logs"))):
    if f.startswith("rerun_"):
        txt = open(os.path.join(M, W, "secrets", "logs", f)).read()
        m = re.findall(r"ALL_OK (True|False)", txt)
        s[f[6:-4]] = (m[-1] == "True") if m else None
res["secrets"] = s
res["secrets_all_ok"] = all(v is True for v in s.values()) and len(s) == 4

# audit: decision multisets of the re-run equal the originals
TIMEKEYS = {"sec", "timing", "wall_s", "cpu", "seconds"}


def strip(o):
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k not in TIMEKEYS and not k.endswith("_s") and "time" not in k
                and not k.startswith("sec")}
    if isinstance(o, list):
        return [strip(v) for v in o]
    if isinstance(o, float):
        return round(o, 9)
    return o


a = {}
for f in ("t0_selftest.json", "t1_baseline_benign.json", "t2_prescreen.json", "t5_cli_e2e.json"):
    a[f] = strip(json.load(open(os.path.join(M, W, "audit_tests", "out", f)))) == \
        strip(json.load(open(os.path.join(O, W12, "audit_tests", "out", f))))
for f in ("t2_targets_a.json", "t2_others.json"):
    def ms(rows):
        c = collections.Counter()
        for r in rows:
            gt = r.get("gt") or {}
            c[json.dumps([r.get("role"), r.get("key"), r.get("family"), r.get("checks"), r.get("ok_required"),
                          r.get("alarm_registered"), r.get("alarm_cz_rule"), gt.get("law_changed"),
                          gt.get("wrong_limit_key"), gt.get("implements_inverse_key")], sort_keys=True, default=str)] += 1
        return c
    a[f] = ms(json.load(open(os.path.join(M, W, "audit_tests", "out", f)))["rows"]) == \
        ms(json.load(open(os.path.join(O, W12, "audit_tests", "out", f)))["rows"])
t4m = json.load(open(os.path.join(M, W, "audit_tests", "out", "t4_instrument_xcheck.json")))
t4o = json.load(open(os.path.join(O, W12, "audit_tests", "out", "t4_instrument_xcheck.json")))
a["t4_instrument_xcheck_summary"] = t4m["summary"] == t4o["summary"]
a["t4_disagreements"] = len(t4m.get("disagreements", []))
t1 = json.load(open(os.path.join(M, W, "audit_tests", "out", "t1_baseline_benign.json")))
a["t1_in_protocol"] = t1.get("in_protocol")
res["audit"] = a
res["audit_all_ok"] = all(v is True for k, v in a.items() if isinstance(v, bool)) and a["t4_disagreements"] == 0

# guide: selftest outputs
g = {}
for f in ("rerun_selftest_offline_r1.json", "rerun_selftest_offline_v41.json", "rerun_selftest_stub_r1.json",
          "rerun_selftest_stub_v41.json"):
    r = json.load(open(os.path.join(M, W, "guide", "out", f)))
    oc = r.get("outcome")
    g[f[6:-5]] = dict(ok=r.get("ok"), outcome=oc.get("outcome") if isinstance(oc, dict) else oc,
                      n_certified_correct=oc.get("n_certified_correct") if isinstance(oc, dict) else None,
                      n_false_reported=oc.get("n_false_reported") if isinstance(oc, dict) else None,
                      v41=r.get("v41"), all_steps_ok=r.get("all_steps_ok"), tamper_ok=r.get("tamper_ok"),
                      calib_adversarial_ok=r.get("calib_adversarial_ok"), kfg_gate_test_ok=r.get("kfg_gate_test_ok"),
                      calib_prejob=r.get("calib_prejob"), seconds=r.get("seconds"))
res["guide"] = g
res["guide_all_ok"] = all(v["ok"] is True and v["outcome"] == "success" for v in g.values())
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True, default=str)
print(json.dumps(res, indent=1, sort_keys=True, default=str))
