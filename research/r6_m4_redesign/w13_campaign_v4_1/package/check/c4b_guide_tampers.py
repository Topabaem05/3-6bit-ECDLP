"""c4b_guide_tampers.py -- w13 package check (w12 check c4b adapted + new w13 / v4.1 cases): tamper cases on the guide's
reference scripts (chain R), each on a fresh copy of the finished dry-run workspace of c4_guide_dryrun.py.

Run: python -I -B c4b_guide_tampers.py <r6_dir_of_mirror> <scratch_dir_of_c4> <out_json>
Every case must end in a refusal (non-zero exit, or the registered "no conclusion" verdict where stated) before any
IBM call.  Case H1 edits one reference script IN THE MIRROR (never the real package) and restores it afterwards.
Output: return codes and the last line only, with ID-like tokens masked.  Nothing is submitted to IBM; no credentials.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

R6, SCR, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
PKG = "w13_campaign_v4_1/package"
G = os.path.join(R6, PKG, "guide", "ref")
WS0 = os.path.join(SCR, "ws")
ENV = dict(os.environ, OMP_NUM_THREADS="1", TMPDIR=os.path.join(SCR, "tmp"))
res = {}


def pubv(ws, name):
    P = os.path.join(ws, "publish")
    if name == "RUN_FILES":
        return hashlib.sha256(open(os.path.join(P, "RUN_FILES.sha256"), "rb").read()).hexdigest()
    if name == "ORDER_B":
        return open(os.path.join(P, "PUB_ORDER_B.commitment")).read().split()[0]
    return open(os.path.join(P, f"commitment_{name}.txt")).read().split()[3]


RF = pubv(WS0, "RUN_FILES")
OC = pubv(WS0, "ORDER_B")
CA, CB = pubv(WS0, "A"), pubv(WS0, "B")


def fresh(name):
    """Copy of the finished workspace with every absolute WS0 path rewritten to the copy."""
    d = os.path.join(SCR, "tamper_" + name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(WS0, d, symlinks=True, ignore=shutil.ignore_patterns("return"))
    for dp, dn, fn in os.walk(d):
        for f in fn:
            if f.endswith(".json"):
                p = os.path.join(dp, f)
                t = open(p, encoding="utf-8", errors="replace").read()
                if WS0 in t:
                    open(p, "w").write(t.replace(WS0, d))
    return d


def call(ws, *args):
    r = subprocess.run([PY, "-I", os.path.join(G, args[0]), "--ws", ws, *args[1:]], env=ENV, capture_output=True,
                       text=True, timeout=900)
    last = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    return dict(rc=r.returncode, last=re.sub(r"[A-Z0-9]{6,8}", "<TOKEN>", last[0])[:200],
                traceback="Traceback" in r.stderr)


def reset_job_b(ws):
    """Remove every Job-B artefact produced AFTER the gate (submission, results, analysis, verdict, order release) so
    that the Job-B steps can be tried again; the order draw and its public commitment (before Job A) stay."""
    keep_pat = ("PUB_ORDER_B.commitment",)
    for sub in ("operator", "handoff", "publish", "referee_sealed"):
        p = os.path.join(ws, sub)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f.startswith("audit_receipt_") or (sub == "referee_sealed" and f.startswith(("audit_", "pub_order_"))):
                continue
            if f in keep_pat:
                continue
            if re.search(r"(^|_)B(\.|_|$)", f) or f in ("job_B.json", "next_cap_B.json", "outcome.json",
                                                         "referee_final.json"):
                fp = os.path.join(p, f)
                (shutil.rmtree if os.path.isdir(fp) else os.remove)(fp)
    ab = os.path.join(ws, "analyst_B")
    if os.path.isdir(ab):
        shutil.rmtree(ab)


def reset_job_a_submission(ws):
    reset_job_b(ws)
    for f in ("job_A.json", "next_cap_B.json"):
        p = os.path.join(ws, "operator", f)
        if os.path.exists(p):
            os.remove(p)


SUBA = ["s4d_submit.py", "--job", "A", "--offline", "--accept-outside-sim-region", "--public-run-files", RF]
SUBB = ["s4d_submit.py", "--job", "B", "--offline", "--accept-outside-sim-region", "--public-run-files", RF,
        "--public-order-commitment", OC]

# ------------------------------------------------------------------ w12 cases (adapted to the w13 arguments)
ws = fresh("g1")
shutil.rmtree(os.path.join(ws, "analyst_A"))
if os.path.exists(os.path.join(ws, "handoff", "decode_A.json")):
    os.remove(os.path.join(ws, "handoff", "decode_A.json"))
call(ws, "s4f_analyst.py", "prepare", "--job", "A")
open(os.path.join(ws, "analyst_A", "json.py"), "w").write("open('/dev/null','w')\n")
res["G1_planted_json_py_in_analyst_dir"] = call(ws, "s4f_analyst.py", "run", "--job", "A")
ws = fresh("g2")
shutil.rmtree(os.path.join(ws, "analyst_A"))
sp = os.path.join(ws, "handoff", "shots_A.json")
sf = json.load(open(sp))
sf["pubs"][0]["cells_b64"] = sf["pubs"][1]["cells_b64"]
json.dump(sf, open(sp, "w"))
res["G2_shot_file_changed_after_publication"] = call(ws, "s4f_analyst.py", "prepare", "--job", "A")
ws = fresh("g3")
reset_job_b(ws)
dp = os.path.join(ws, "handoff", "decode_A.json")
d = json.load(open(dp))
kat = [c for c, t in d["tables"].items() if t.get("role") == "kat"][0]
d["tables"][kat]["certified"] = not d["tables"][kat]["certified"]
json.dump(d, open(dp, "w"))
res["G3_decode_changed_after_commitment"] = call(ws, "s4g_referee.py", "gate", "--public-commitment", f"A={CA}")
ws = fresh("g4")
reset_job_b(ws)
jr = os.path.join(ws, "operator", "job_A.json")
j = json.load(open(jr))
j.setdefault("metrics", {})["quantum_seconds"] = 140.0
j["usage_s"] = 140.0
json.dump(j, open(jr, "w"))
g = call(ws, "s4g_referee.py", "gate", "--public-commitment", f"A={CA}")
nb = os.path.join(ws, "operator", "next_cap_B.json")
action = json.load(open(nb)).get("action") if os.path.exists(nb) else None
rel = call(ws, "s4p_order.py", "release", "--job", "B")
s = call(ws, *SUBB)
res["G4_UA_140"] = dict(gate=g, next_cap_B_action=action, release_order=rel, submit_B=s)
ws = fresh("g5")
reset_job_a_submission(ws)
isa = os.path.join(ws, "operator", "isa")
q = sorted(f for f in os.listdir(isa) if f.endswith(".qasm"))[0]
with open(os.path.join(isa, q), "a") as fh:
    fh.write("\n")
res["G5_isa_qasm_copy_changed_after_audit"] = call(ws, *SUBA)
res["G5_note"] = ("the .qasm files are derived copies; s4d_submit submits the QPY circuits bound to the audited text "
                  "through isa_qasm_sha256 and the receipt (expected: accepted).  G5b/G5c tamper with what IS submitted.")
ws = fresh("g5b")
reset_job_a_submission(ws)
isa = os.path.join(ws, "operator", "isa")
ja = [str(p["id"]) for p in json.load(open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")))["jobs"][0]["pubs"]]
a_ids = [c for c in ja if os.path.exists(os.path.join(isa, f"{c}.qpy"))]
shutil.copy2(os.path.join(isa, f"{a_ids[1]}.qpy"), os.path.join(isa, f"{a_ids[0]}.qpy"))
res["G5b_qpy_swapped"] = call(ws, *SUBA)
ws = fresh("g5c")
reset_job_a_submission(ws)
isa = os.path.join(ws, "operator", "isa")
mp = os.path.join(isa, "isa_manifest.json")
man = json.load(open(mp))
shutil.copy2(os.path.join(isa, f"{a_ids[1]}.qpy"), os.path.join(isa, f"{a_ids[0]}.qpy"))
man["circuits"][a_ids[0]]["qpy_sha256"] = man["circuits"][a_ids[1]]["qpy_sha256"]
man["circuits"][a_ids[0]]["isa_qasm_sha256"] = man["circuits"][a_ids[1]]["isa_qasm_sha256"]
json.dump(man, open(mp, "w"), indent=1)
res["G5c_qpy_swapped_manifest_rewritten"] = call(ws, *SUBA)
ws = fresh("g6")
cfgp = os.path.join(ws, "run_config.json")
cfg = json.load(open(cfgp))
src = os.path.join(R6, cfg["campaign"]) if not os.path.isabs(cfg["campaign"]) else cfg["campaign"]
tam = os.path.join(SCR, "tampered_campaign.json")
c = json.load(open(src))
c["order_guard"]["z"] = 80.0
json.dump(c, open(tam, "w"), indent=1)
cfg["campaign"] = tam
json.dump(cfg, open(cfgp, "w"), indent=1)
res["G6_tampered_campaign_same_declared_sha"] = call(ws, "s4c_audit.py", "--job", "A")
ws = fresh("g7")
res["G7_second_submission_of_B"] = call(ws, *SUBB)

# ------------------------------------------------------------------ w13 fix 5: run-file list
# H1 a reference script changed after the preflight (edit in the MIRROR, restore afterwards) -> every step refuses
target = os.path.join(G, "s4e_fetch.py")
orig = open(target, "rb").read()
try:
    with open(target, "ab") as fh:
        fh.write(b"\n# tamper after preflight\n")
    ws = fresh("h1")
    reset_job_a_submission(ws)
    res["H1_script_changed_after_preflight_submit"] = call(ws, *SUBA)
    res["H1_script_changed_after_preflight_audit"] = call(ws, "s4c_audit.py", "--job", "A")
finally:
    open(target, "wb").write(orig)
res["H1_script_restored"] = hashlib.sha256(open(target, "rb").read()).hexdigest() == hashlib.sha256(orig).hexdigest()
# H2 RUN_FILES.sha256 rewritten locally after publication; the published (old) value no longer matches -> refuse
ws = fresh("h2")
reset_job_a_submission(ws)
with open(os.path.join(ws, "publish", "RUN_FILES.sha256"), "a") as fh:
    fh.write("# edited after publication\n")
res["H2_run_files_edited_after_publication"] = call(ws, *SUBA)
# H3 the published value does not match (operator passes a value that was never published) -> refuse
ws = fresh("h3")
reset_job_a_submission(ws)
res["H3_wrong_public_run_files_value"] = call(ws, "s4d_submit.py", "--job", "A", "--offline",
                                              "--accept-outside-sim-region", "--public-run-files", "0" * 64)
# ------------------------------------------------------------------ mandatory hardened audit
# H4 receipt edited: hardened verdict forced to SUBMIT_ALLOWED cannot hide a real alarm, and a receipt whose hardened
#    block says DO_NOT_SUBMIT (registered audit clean) is refused
ws = fresh("h4")
reset_job_a_submission(ws)
rp_ = os.path.join(ws, "operator", "audit_receipt_A.json")
rc = json.load(open(rp_))
rc["hardened"]["verdict"] = "DO_NOT_SUBMIT"
json.dump(rc, open(rp_, "w"), indent=1)
res["H4_receipt_hardened_alarm"] = call(ws, *SUBA)
ws = fresh("h4b")
reset_job_a_submission(ws)
rp_ = os.path.join(ws, "operator", "audit_receipt_A.json")
rc = json.load(open(rp_))
rc.pop("hardened")
json.dump(rc, open(rp_, "w"), indent=1)
res["H4b_receipt_without_hardened_audit"] = call(ws, *SUBA)
# ------------------------------------------------------------------ v4.1 calibration pre-job
ws = fresh("h5")
reset_job_a_submission(ws)
crp = os.path.join(ws, "operator", "calib", "calib_report.json")
cr = json.load(open(crp))
cr["verdict"], cr["reasons"] = "DO_NOT_START", ["P2_LEAKAGE"]
json.dump(cr, open(crp, "w"), indent=1)
res["H5_prejob_do_not_start"] = call(ws, *SUBA)
ws = fresh("h6")
reset_job_a_submission(ws)
crp = os.path.join(ws, "operator", "calib", "calib_report.json")
cr = json.load(open(crp))
cr["time_utc"] = "2026-01-01T00:00:00Z"
json.dump(cr, open(crp, "w"), indent=1)
res["H6_prejob_verdict_too_old"] = call(ws, *SUBA)
ws = fresh("h7")
reset_job_a_submission(ws)
crp = os.path.join(ws, "operator", "calib", "calib_report.json")
cr = json.load(open(crp))
cr["placement"] = list(reversed(cr["placement"]))
json.dump(cr, open(crp, "w"), indent=1)
res["H7_prejob_other_placement"] = call(ws, *SUBA)
ws = fresh("h8")
reset_job_a_submission(ws)
os.remove(os.path.join(ws, "operator", "calib", "calib_report.json"))
res["H8_no_prejob_report"] = call(ws, *SUBA)
# ------------------------------------------------------------------ v4.1 PUB order
ws = fresh("h9")
reset_job_b(ws)
call(ws, "s4g_referee.py", "gate", "--public-commitment", f"A={CA}")
call(ws, "s4p_order.py", "release", "--job", "B")
opp = os.path.join(ws, "operator", "pub_order_B.json")
od = json.load(open(opp))
od["order"][0], od["order"][1] = od["order"][1], od["order"][0]
json.dump(od, open(opp, "w"), indent=1)
# the operator holds no salt, so an edited released order cannot be detected before submission; the referee's
# verification at the verdict must make Job B INVALID (no conclusion), as in the v4.1 draft (job_b_pub_order block)
h9 = dict(submit_B=call(ws, *SUBB), fetch_B=call(ws, "s4e_fetch.py", "--job", "B"),
          prepare_B=call(ws, "s4f_analyst.py", "prepare", "--job", "B"), run_B=call(ws, "s4f_analyst.py", "run", "--job", "B"))
h9["final"] = call(ws, "s4g_referee.py", "final", "--public-commitment", f"A={CA}", "--public-commitment",
                   f"B={pubv(ws, 'B')}")
oc9 = json.load(open(os.path.join(ws, "publish", "outcome.json"))) if os.path.exists(
    os.path.join(ws, "publish", "outcome.json")) else {}
h9.update(outcome=oc9.get("outcome"), reason=(oc9.get("reason") or "")[:120],
          targets_not_analyzed=all(r["outcome"] == "NOT_ANALYZED" for r in oc9.get("per_target_sorted_by_key", [{}])))
res["H9_released_order_edited_caught_at_verdict"] = h9
ws = fresh("h10")
reset_job_b(ws)
call(ws, "s4g_referee.py", "gate", "--public-commitment", f"A={CA}")
call(ws, "s4p_order.py", "release", "--job", "B")
res["H10_wrong_public_order_commitment"] = call(ws, "s4d_submit.py", "--job", "B", "--offline",
                                                "--accept-outside-sim-region", "--public-run-files", RF,
                                                "--public-order-commitment", "1" * 64)
# H11 Job B submitted in another order (job record edited after the submission) -> final: Job B INVALID, no conclusion
ws = fresh("h11")
for f in ("outcome.json",):
    if os.path.exists(os.path.join(ws, "publish", f)):
        os.remove(os.path.join(ws, "publish", f))
jbp = os.path.join(ws, "operator", "job_B.json")
jb = json.load(open(jbp))
jb["ids_submission_order"] = list(reversed(jb["ids_submission_order"]))
json.dump(jb, open(jbp, "w"), indent=1)
fin = call(ws, "s4g_referee.py", "final", "--public-commitment", f"A={CA}", "--public-commitment", f"B={CB}")
oc = json.load(open(os.path.join(ws, "publish", "outcome.json"))) if os.path.exists(
    os.path.join(ws, "publish", "outcome.json")) else {}
res["H11_job_B_not_in_committed_order"] = dict(final=fin, outcome=oc.get("outcome"),
                                               targets_not_analyzed=all(r["outcome"] == "NOT_ANALYZED" for r in
                                                                        oc.get("per_target_sorted_by_key", [{}])),
                                               reason=(oc.get("reason") or "")[:120])
# H12 final with a public commitment that differs from the local copy -> refuse
ws = fresh("h12")
if os.path.exists(os.path.join(ws, "publish", "outcome.json")):
    os.remove(os.path.join(ws, "publish", "outcome.json"))
res["H12_final_public_commitment_differs"] = call(ws, "s4g_referee.py", "final", "--public-commitment", f"A={CA}",
                                                  "--public-commitment", "B=" + "3" * 64)

# ------------------------------------------------------------------ summary
special = {"G4_UA_140", "H11_job_B_not_in_committed_order", "H9_released_order_edited_caught_at_verdict"}
ok_g4 = (res["G4_UA_140"]["next_cap_B_action"] == "STOP" and res["G4_UA_140"]["release_order"]["rc"] != 0
         and res["G4_UA_140"]["submit_B"]["rc"] != 0)
h11 = res["H11_job_B_not_in_committed_order"]
ok_h11 = h11["final"]["rc"] == 0 and h11["outcome"] == "no-conclusion" and h11["targets_not_analyzed"]
h9 = res["H9_released_order_edited_caught_at_verdict"]
ok_h9 = h9["submit_B"]["rc"] == 0 and h9["final"]["rc"] == 0 and h9["outcome"] == "no-conclusion" and \
    h9["targets_not_analyzed"] and "order" in h9["reason"]
res["all_refused"] = all(v["rc"] != 0 for k, v in res.items()
                         if k[0] in "GH" and isinstance(v, dict) and "rc" in v and not k.startswith("G5_")
                         and k not in special and k != "G5_isa_qasm_copy_changed_after_audit") and ok_g4 and ok_h11 \
    and ok_h9
res["G5_copy_change_accepted_as_expected"] = res["G5_isa_qasm_copy_changed_after_audit"]["rc"] == 0
res["no_traceback"] = all(not v.get("traceback", False) for k, v in res.items()
                          if k[0] in "GH" and isinstance(v, dict) and "rc" in v)
res["ok"] = res["all_refused"] and res["G5_copy_change_accepted_as_expected"] and res["no_traceback"] and \
    res["H1_script_restored"]
for k in [k for k in os.listdir(SCR) if k.startswith("tamper_")]:
    shutil.rmtree(os.path.join(SCR, k), ignore_errors=True)
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
