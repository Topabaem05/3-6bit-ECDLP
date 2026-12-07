"""c4b_guide_tampers.py -- check PART: extra tamper cases on the guide's reference scripts (chain R), each on a fresh
copy of the finished dry-run workspace of c4_guide_dryrun.py (never on the original).

Run: python -I -B c4b_guide_tampers.py <r6_dir_of_mirror> <scratch_dir_of_c4> <out_json>
Every case must end in a refusal (non-zero exit) before any IBM call.  Output: return codes and the last line only,
with ID-like tokens masked.  Nothing is submitted to IBM; no credentials.
"""
import json
import os
import re
import shutil
import subprocess
import sys

R6, SCR, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
G = os.path.join(R6, "w12_hw_package", "guide", "ref")
WS0 = os.path.join(SCR, "ws")
ENV = dict(os.environ, OMP_NUM_THREADS="1", TMPDIR=os.path.join(SCR, "tmp"))
res = {}


def fresh(name):
    """Copy of the finished workspace with every absolute WS0 path rewritten to the copy."""
    d = os.path.join(SCR, "tamper_" + name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(WS0, d, symlinks=True)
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
    return dict(rc=r.returncode, last=re.sub(r"[A-Z0-9]{6,8}", "<TOKEN>", last[0])[:160],
                traceback="Traceback" in r.stderr)


def reset_job_b(ws):
    """Remove every Job-B artefact so that the Job-B steps can be tried again on the copy."""
    for sub in ("operator", "handoff", "publish", "referee_sealed"):
        p = os.path.join(ws, sub)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f.startswith("audit_receipt_") or (sub == "referee_sealed" and f.startswith("audit_")):
                continue                                    # the Job-B audit (done before Job A) stays valid
            if re.search(r"(^|_)B(\.|_|$)", f) or f in ("job_B.json", "next_cap_B.json"):
                fp = os.path.join(p, f)
                (shutil.rmtree if os.path.isdir(fp) else os.remove)(fp)
    ab = os.path.join(ws, "analyst_B")
    if os.path.isdir(ab):
        shutil.rmtree(ab)


# G1 planted json.py in the analyst directory after prepare -> run must refuse
ws = fresh("g1")
shutil.rmtree(os.path.join(ws, "analyst_A"))
os.remove(os.path.join(ws, "handoff", "decode_A.json")) if os.path.exists(os.path.join(ws, "handoff", "decode_A.json")) else None
call(ws, "s4f_analyst.py", "prepare", "--job", "A")
open(os.path.join(ws, "analyst_A", "json.py"), "w").write("open('/dev/null','w')\n")
res["G1_planted_json_py_in_analyst_dir"] = call(ws, "s4f_analyst.py", "run", "--job", "A")
# G2 shot file replaced after its sha256 was published -> analyst prepare must refuse
ws = fresh("g2")
shutil.rmtree(os.path.join(ws, "analyst_A"))
sp = os.path.join(ws, "handoff", "shots_A.json")
sf = json.load(open(sp))
sf["pubs"][0]["cells_b64"] = sf["pubs"][1]["cells_b64"]
json.dump(sf, open(sp, "w"))
res["G2_shot_file_changed_after_publication"] = call(ws, "s4f_analyst.py", "prepare", "--job", "A")
# G3 decode A changed after its commitment was recorded (commitment recomputed inside the decode) -> gate refuses
ws = fresh("g3")
reset_job_b(ws)
dp = os.path.join(ws, "handoff", "decode_A.json")
d = json.load(open(dp))
kat = [c for c, t in d["tables"].items() if t.get("role") == "kat"][0]
d["tables"][kat]["certified"] = not d["tables"][kat]["certified"]
json.dump(d, open(dp, "w"))
for f in os.listdir(os.path.join(ws, "operator")):
    if f.startswith("next_cap_B"):
        os.remove(os.path.join(ws, "operator", f))
res["G3_decode_changed_after_commitment"] = call(ws, "s4g_referee.py", "gate", "--i-published-the-commitments")
# G4 measured U_A = 140 s (> 133 + 5): the gate must write STOP and Job B must not be submittable
ws = fresh("g4")
reset_job_b(ws)
jr = os.path.join(ws, "operator", "job_A.json")
j = json.load(open(jr))
j.setdefault("metrics", {})["quantum_seconds"] = 140.0
j["usage_s"] = 140.0
json.dump(j, open(jr, "w"))
g = call(ws, "s4g_referee.py", "gate", "--i-published-the-commitments")
nb = os.path.join(ws, "operator", "next_cap_B.json")
action = json.load(open(nb)).get("action") if os.path.exists(nb) else None
s = call(ws, "s4d_submit.py", "--job", "B", "--offline", "--accept-outside-sim-region")
res["G4_UA_140"] = dict(gate=g, next_cap_B_action=action, submit_B=s)
# G5 ISA file of one circuit changed after the audit of job A -> submit A refuses
ws = fresh("g5")
reset_job_b(ws)
os.remove(os.path.join(ws, "operator", "job_A.json"))
isa = os.path.join(ws, "operator", "isa")
q = sorted(f for f in os.listdir(isa) if f.endswith(".qasm"))[0]
with open(os.path.join(isa, q), "a") as fh:
    fh.write("\n")
res["G5_isa_qasm_copy_changed_after_audit"] = call(ws, "s4d_submit.py", "--job", "A", "--offline",
                                                    "--accept-outside-sim-region")
res["G5_note"] = ("the .qasm files are derived copies; s4d_submit submits the QPY circuits and binds them to the "
                  "audited text through isa_qasm_sha256 and the receipt; a changed .qasm copy alone does not change "
                  "what is submitted (expected: accepted).  G5b/G5c tamper with what IS submitted.")
# G5b QPY of one Job-A circuit replaced by another circuit's QPY (manifest untouched) -> refuse
ws = fresh("g5b")
reset_job_b(ws)
os.remove(os.path.join(ws, "operator", "job_A.json"))
isa = os.path.join(ws, "operator", "isa")
man = json.load(open(os.path.join(isa, "isa_manifest.json")))
ja = [str(p["id"]) for p in json.load(open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")))["jobs"][0]["pubs"]]
a_ids = [c for c in ja if os.path.exists(os.path.join(isa, f"{c}.qpy"))]
shutil.copy2(os.path.join(isa, f"{a_ids[1]}.qpy"), os.path.join(isa, f"{a_ids[0]}.qpy"))
res["G5b_qpy_swapped"] = call(ws, "s4d_submit.py", "--job", "A", "--offline", "--accept-outside-sim-region")
# G5c same swap, manifest qpy_sha256 AND isa_qasm_sha256 updated consistently (receipt untouched) -> refuse
ws = fresh("g5c")
reset_job_b(ws)
os.remove(os.path.join(ws, "operator", "job_A.json"))
isa = os.path.join(ws, "operator", "isa")
mp = os.path.join(isa, "isa_manifest.json")
man = json.load(open(mp))
shutil.copy2(os.path.join(isa, f"{a_ids[1]}.qpy"), os.path.join(isa, f"{a_ids[0]}.qpy"))
man["circuits"][a_ids[0]]["qpy_sha256"] = man["circuits"][a_ids[1]]["qpy_sha256"]
man["circuits"][a_ids[0]]["isa_qasm_sha256"] = man["circuits"][a_ids[1]]["isa_qasm_sha256"]
json.dump(man, open(mp, "w"), indent=1)
res["G5c_qpy_swapped_manifest_rewritten"] = call(ws, "s4d_submit.py", "--job", "A", "--offline",
                                                 "--accept-outside-sim-region")
# G6 run_config points to a tampered campaign copy (same declared sha256) -> refuse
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
# G7 Job B submitted twice
ws = fresh("g7")
res["G7_second_submission_of_B"] = call(ws, "s4d_submit.py", "--job", "B", "--offline", "--accept-outside-sim-region")
res["all_refused"] = all((v.get("rc", 1) != 0) if "rc" in v else (v["submit_B"]["rc"] != 0 and v["next_cap_B_action"] == "STOP"
                                                                   and "STOP" in v["submit_B"]["last"])
                         for k, v in res.items() if k.startswith("G") and not k.startswith("G5_") and isinstance(v, dict))
res["G5_copy_change_accepted_as_expected"] = res["G5_isa_qasm_copy_changed_after_audit"]["rc"] == 0
res["no_traceback"] = all(not v.get("traceback", False) for k, v in res.items()
                          if k.startswith("G") and isinstance(v, dict) and "rc" in v)
for k in [k for k in os.listdir(SCR) if k.startswith("tamper_")]:
    shutil.rmtree(os.path.join(SCR, k), ignore_errors=True)
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
