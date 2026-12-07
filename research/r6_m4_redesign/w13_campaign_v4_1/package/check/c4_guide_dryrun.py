"""c4_guide_dryrun.py -- w13 package check (rewrite of w12 check c4 for the v4.1 guide): walk through
OPERATOR_GUIDE_KO.md appendix A (v4.1) command by command, with qiskit-aer and the guide's fake heavy-hex backend in
place of IBM.  Every IBM call is executed as printed and must stop locally (qiskit-ibm-runtime is not installed in the
research venv) AFTER all its pre-submission checks passed; the Aer stand-in (--offline / --fake) replaces it.  So the
dry run goes up to, but never includes, a submission.

Run: python -I -B c4_guide_dryrun.py <r6_dir_of_a_byte_identical_mirror> <scratch_dir> <out_json>
  The guide scripts are executed from the MIRROR; $WS lies in <scratch_dir> (outside the repository).  Configuration:
  guide/v41_rehearsal_config.json (rev-1 registration + v4.1 operating features; the frozen v4.1 registration does
  not exist yet).  Values that the guide says to read back from the PUBLIC record (RUN_FILES sha256, PUB-order
  commitment, analyst commitments) are read from $WS/publish/ (the dry run has no public record).
Leak checks afterwards: files outside $WS (mirror tree diff), every $WS publish/ file scanned with the pinned
leakscan.py against the sealed map, own ID-key pairing scan of publish/ and handoff/, analyst directories' contents.
Output: return codes, counts and booleans only.  Nothing is submitted to IBM; no credentials.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

R6 = os.path.abspath(sys.argv[1])
SCR = os.path.abspath(sys.argv[2])
OUT = os.path.abspath(sys.argv[3])
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
REAL_R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PKG = "w13_campaign_v4_1/package"
G = os.path.join(R6, PKG, "guide", "ref")
CFG = os.path.join(R6, PKG, "guide", "v41_rehearsal_config.json")
WS = os.path.join(SCR, "ws")
ENV = dict(os.environ, OMP_NUM_THREADS="1", TMPDIR=os.path.join(SCR, "tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True)
t0 = time.time()
steps = []


def tree(root, skip=("__pycache__",)):
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in skip]
        for f in fn:
            p = os.path.join(dp, f)
            try:
                out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
            except OSError:
                pass
    return out


def step(label, args, expect, note="", msg=None, ws_arg=None):
    """expect: 'ok' (rc 0), 'refuse' (rc != 0, by design), 'needs_ibm' (rc != 0 because IBM is unavailable; the
    script must have passed every local check first, i.e. its message names qiskit-ibm-runtime).  msg: a substring
    the output must contain (the expected refusal reason)."""
    t = time.time()
    r = subprocess.run([PY, "-I", *args], cwd=G, env=ENV, capture_output=True, text=True, timeout=1500)
    out = r.stdout + r.stderr
    tail = out.strip().splitlines()[-3:]
    imp = "qiskit-ibm-runtime is not installed" in out
    good = (r.returncode == 0) if expect == "ok" else (r.returncode != 0 and (expect != "needs_ibm" or imp))
    if msg is not None:
        good = good and msg in out
    steps.append(dict(step=label, rc=r.returncode, expect=expect, as_expected=bool(good), traceback="Traceback" in r.stderr,
                      stopped_at_ibm_import=imp, sec=round(time.time() - t, 1), note=note,
                      tail=[re.sub(r"[A-Z0-9]{6,8}", "<TOKEN>", x)[:180] for x in tail]))
    print(f"{'OK ' if good else 'BAD'} rc={r.returncode} {label}  {tail[-1][:150] if tail else ''}", flush=True)
    return r


def pub(name):
    P = os.path.join(WS, "publish")
    try:
        if name == "RUN_FILES":
            return hashlib.sha256(open(os.path.join(P, "RUN_FILES.sha256"), "rb").read()).hexdigest()
        if name == "ORDER_B":
            return open(os.path.join(P, "PUB_ORDER_B.commitment")).read().split()[0]
        return open(os.path.join(P, f"commitment_{name}.txt")).read().split()[3]
    except FileNotFoundError:
        return "f" * 64


before_mirror = tree(R6, skip=("__pycache__", "hw_run"))
os.makedirs(SCR, exist_ok=True)
if os.path.exists(WS):
    shutil.rmtree(WS)
cfg_t = json.load(open(CFG))
sha_reg = hashlib.sha256(open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json"), "rb").read()).hexdigest()
steps.append(dict(step="A01 shasum registration (rehearsal: rev 1)", rc=0, expect="ok",
                  as_expected=sha_reg == "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"))
inside = os.path.join(REAL_R6, PKG, "check", "_ws_must_not_exist")
r = subprocess.run([PY, "-I", "-B", os.path.join(REAL_R6, PKG, "guide", "ref", "s0_preflight.py"), "--ws", inside,
                    "--config-template", CFG], env=ENV, capture_output=True, text=True)
steps.append(dict(step="A02 s0_preflight with $WS inside the real repository (real package script, -B)", rc=r.returncode,
                  expect="refuse", as_expected=r.returncode != 0 and not os.path.exists(inside)))
step("A03 s0_preflight --ws $WS --config-template v41", ["s0_preflight.py", "--ws", WS, "--config-template", CFG], "ok")
RF = pub("RUN_FILES")
step("A04 s2_backend --list (IBM)", ["s2_backend.py", "--ws", WS, "--list"], "needs_ibm")
step("A05 s2_backend --backend ibm_kingston (IBM)", ["s2_backend.py", "--ws", WS, "--backend", "ibm_kingston"], "needs_ibm")
step("A05' s2_backend --fake (offline stand-in)", ["s2_backend.py", "--ws", WS, "--fake"], "ok")
op = os.path.join(WS, "operator")
calib = sorted(f for f in os.listdir(op) if f.startswith("calib_") and f.endswith(".json"))
snap = os.path.join(op, calib[-1]) if calib else "missing"
step("A06 s4a_layout --snapshot calib_*", ["s4a_layout.py", "--ws", WS, "--snapshot", snap], "ok")
step("A07 s3_probe build --job P1 (IBM)", ["s3_probe.py", "--ws", WS, "build", "--job", "P1", "--backend", "ibm_kingston"],
     "needs_ibm")
step("A08 s3_probe submit --job P1 WITHOUT --confirm (refuse before any IBM call)",
     ["s3_probe.py", "--ws", WS, "submit", "--job", "P1", "--backend", "ibm_kingston"], "refuse")
step("A08' s3_probe offline --job P1 (Aer stand-in)", ["s3_probe.py", "--ws", WS, "offline", "--job", "P1"], "ok")
step("A09 s3c_calib build --backend ibm_kingston (IBM)", ["s3c_calib.py", "--ws", WS, "build", "--backend", "ibm_kingston"],
     "needs_ibm")
step("A10 s3c_calib submit WITHOUT --confirm PRE (refuse)",
     ["s3c_calib.py", "--ws", WS, "submit", "--backend", "ibm_kingston", "--public-run-files", RF], "refuse")
step("A10a s3c_calib submit --confirm PRE WITHOUT --public-run-files (refuse before IBM)",
     ["s3c_calib.py", "--ws", WS, "submit", "--backend", "ibm_kingston", "--confirm", "PRE"], "refuse")
step("A10' s3c_calib offline --public-run-files (Aer stand-in for build+submit+fetch) -> START",
     ["s3c_calib.py", "--ws", WS, "offline", "--public-run-files", RF], "ok")
step("A11 s4b_prepare --backend ibm_kingston (IBM)", ["s4b_prepare.py", "--ws", WS, "--backend", "ibm_kingston"], "needs_ibm")
step("A11' s4b_prepare --fake", ["s4b_prepare.py", "--ws", WS, "--fake"], "ok")
step("A11'' s4b_prepare --fake again (second ISA set refused)", ["s4b_prepare.py", "--ws", WS, "--fake"], "refuse")
step("A12 s4p_order draw --job B", ["s4p_order.py", "--ws", WS, "draw", "--job", "B"], "ok")
step("A12' s4p_order draw --job B again (refused)", ["s4p_order.py", "--ws", WS, "draw", "--job", "B"], "refuse")
OC = pub("ORDER_B")
step("A13 s4c_audit --job A (registered + hardened)", ["s4c_audit.py", "--ws", WS, "--job", "A"], "ok")
step("A14 s4c_audit --job B (registered + hardened)", ["s4c_audit.py", "--ws", WS, "--job", "B"], "ok")
step("A15 s4d_submit --job A (plan only)", ["s4d_submit.py", "--ws", WS, "--job", "A"], "ok")
step("A16 s4d_submit --job B before the gate (refuse)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline", "--accept-outside-sim-region", "--public-run-files", RF,
      "--public-order-commitment", OC], "refuse")
step("A17 s4d_submit --job A --submit with only an OFFLINE pre-job report (refuse before IBM)",
     ["s4d_submit.py", "--ws", WS, "--job", "A", "--submit", "--confirm", "A", "--public-run-files", RF,
      "--accept-outside-sim-region"], "refuse", msg="OFFLINE rehearsal report")
# A17b: on a copy whose pre-job report is marked as a real (non-offline) report, the real submission path passes every
# local check and stops at the IBM import (qiskit-ibm-runtime absent): the dry run stops just before submission.
WS2 = WS + "_ibmpath"
if os.path.exists(WS2):
    shutil.rmtree(WS2)
shutil.copytree(WS, WS2)
for dp, dn, fn in os.walk(WS2):
    for f in fn:
        if f.endswith(".json"):
            p = os.path.join(dp, f)
            t = open(p, encoding="utf-8", errors="replace").read()
            if WS in t:
                open(p, "w").write(t.replace(WS, WS2))
crp = os.path.join(WS2, "operator", "calib", "calib_report.json")
cr2 = json.load(open(crp))
cr2["offline"] = False
json.dump(cr2, open(crp, "w"), indent=1)
step("A17b s4d_submit --job A --submit --confirm A (copy with a non-offline pre-job report; IBM)",
     ["s4d_submit.py", "--ws", WS2, "--job", "A", "--submit", "--confirm", "A", "--public-run-files", RF,
      "--accept-outside-sim-region"], "needs_ibm")
shutil.rmtree(WS2)
step("A17a s4d_submit --job A --offline WITHOUT --accept-outside-sim-region (fake device is outside the region)",
     ["s4d_submit.py", "--ws", WS, "--job", "A", "--offline", "--public-run-files", RF], "refuse")
step("A17' s4d_submit --job A --offline --accept-outside-sim-region --public-run-files (Aer stand-in)",
     ["s4d_submit.py", "--ws", WS, "--job", "A", "--offline", "--accept-outside-sim-region", "--public-run-files", RF], "ok")
step("A18 s4e_fetch --job A", ["s4e_fetch.py", "--ws", WS, "--job", "A"], "ok")
step("A19 s4f_analyst prepare --job A", ["s4f_analyst.py", "--ws", WS, "prepare", "--job", "A"], "ok")
step("A19' s4f_analyst run --job A", ["s4f_analyst.py", "--ws", WS, "run", "--job", "A"], "ok")
step("A20 s4g_referee gate WITHOUT --public-commitment (refuse)", ["s4g_referee.py", "--ws", WS, "gate",
                                                                  "--i-published-the-commitments"], "refuse")
step("A20' s4g_referee gate --public-commitment A=<public>", ["s4g_referee.py", "--ws", WS, "gate", "--public-commitment",
                                                              f"A={pub('A')}"], "ok")
step("A21 s4d_submit --job B before the order release (refuse)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline", "--accept-outside-sim-region", "--public-run-files", RF,
      "--public-order-commitment", OC], "refuse")
step("A21a s4p_order release --job B", ["s4p_order.py", "--ws", WS, "release", "--job", "B"], "ok")
step("A21b s4d_submit --job B --submit --confirm B (IBM; all local checks first)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--submit", "--confirm", "B", "--public-run-files", RF,
      "--public-order-commitment", OC, "--accept-outside-sim-region"], "needs_ibm")
step("A21c s4d_submit --job B --offline WITHOUT --public-order-commitment (refuse)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline", "--accept-outside-sim-region", "--public-run-files", RF],
     "refuse")
step("A21' s4d_submit --job B --offline ... --public-order-commitment (Aer stand-in, shuffled PUB order)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline", "--accept-outside-sim-region", "--public-run-files", RF,
      "--public-order-commitment", OC], "ok")
step("A22 s4e_fetch --job B (registered order restored by metadata id)", ["s4e_fetch.py", "--ws", WS, "--job", "B"], "ok")
step("A23 s4f_analyst prepare --job B", ["s4f_analyst.py", "--ws", WS, "prepare", "--job", "B"], "ok")
step("A23' s4f_analyst run --job B", ["s4f_analyst.py", "--ws", WS, "run", "--job", "B"], "ok")
step("A24 s4g_referee final --public-commitment A,B", ["s4g_referee.py", "--ws", WS, "final", "--public-commitment",
                                                       f"A={pub('A')}", "--public-commitment", f"B={pub('B')}"], "ok")
step("A25 s4p_order open --job B", ["s4p_order.py", "--ws", WS, "open", "--job", "B"], "ok")
step("A26 s6_package", ["s6_package.py", "--ws", WS], "ok")
step("A26' s6_package again (refused)", ["s6_package.py", "--ws", WS], "refuse")

# ---------------------------------------------------------------- results and leak checks
res = dict(steps=steps, config=os.path.relpath(CFG, R6), protocol=cfg_t.get("protocol"))
P = os.path.join(WS, "publish")
o = json.load(open(os.path.join(P, "outcome.json"))) if os.path.exists(os.path.join(P, "outcome.json")) else {}
res["outcome"] = {k: o.get(k) for k in ("outcome", "n_certified_correct", "n_false_reported", "n_targets", "v41")}
cr = json.load(open(os.path.join(P, "calib_report.json"))) if os.path.exists(os.path.join(P, "calib_report.json")) else {}
res["calib_prejob"] = dict(verdict=cr.get("verdict"), reasons=cr.get("reasons"),
                           counts={k: v.get("count") for k, v in (cr.get("statistics") or {}).items() if "count" in v})
jb = json.load(open(os.path.join(WS, "operator", "job_B.json"))) if os.path.exists(os.path.join(WS, "operator", "job_B.json")) else {}
res["pub_order"] = dict(submitted_shuffled=jb.get("ids_submission_order") != jb.get("ids_registered_order"),
                        reordered_for_export=bool(jb.get("reordered_to_registered_order")),
                        opening_published=os.path.exists(os.path.join(P, "PUB_ORDER_B.opening.json")),
                        submission_record_published=os.path.exists(os.path.join(P, "submission_B.json")))
rcpt = {j: json.load(open(os.path.join(WS, "operator", f"audit_receipt_{j}.json"))) for j in ("A", "B")}
res["audits"] = {j: dict(verdict=r["verdict"], registered_ok=r["registered"]["ok"],
                         hardened=r["hardened"]["verdict"], hardened_n=r["hardened"]["n"],
                         hardened_by_role=r["hardened"]["by_role"]) for j, r in rcpt.items()}
pre = json.load(open(os.path.join(WS, "operator", "preflight.json")))
res["run_files"] = dict(n=len(pre["run_files"]["sha256"]), digest=pre["run_files"]["digest"],
                        published=os.path.exists(os.path.join(P, "RUN_FILES.sha256")))
after_mirror = tree(R6, skip=("__pycache__", "hw_run"))
changed = [k for k in after_mirror if before_mirror.get(k) != after_mirror[k]]
added = [k for k in after_mirror if k not in before_mirror]
res["writes_outside_ws"] = dict(changed=len(changed), added=len(added),
                                where=sorted({os.path.dirname(k).split(os.sep)[0] for k in changed + added}))
sealed = json.load(open(os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))
sc = sealed.get("circuits", sealed)
ids = {i: v.get("key") for i, v in sc.items()}
ws_files = []
for dp, dn, fn in os.walk(WS):
    if "referee_sealed" in dp.split(os.sep):
        continue
    for f in fn:
        ws_files.append(os.path.join(dp, f))
cls = {}
for p in ws_files:
    cls.setdefault(os.path.relpath(p, WS).split(os.sep)[0], []).append(p)
res["ws_layout"] = {k: len(v) for k, v in cls.items()}
LS = os.path.join(R6, "w10_tools", "leakscan.py")
pub_targets = [p for p in ws_files if os.sep + "publish" + os.sep in p and not os.path.basename(p).startswith("decode_")]
lj = os.path.join(SCR, "leakscan_ws.json")
r = subprocess.run([PY, "-I", "-B", LS, "--sealed", os.path.join(R6, "w8_hdirect", "referee_sealed",
                                                              "sealed_manifest.json"), *pub_targets, "--json", lj],
                   env=ENV, capture_output=True, text=True)
try:
    lr = json.load(open(lj))
    n_find = lr.get("n_findings", len(lr.get("findings", [])))
except Exception:
    n_find = None
res["leakscan_publish"] = dict(rc=r.returncode, n_files=len(pub_targets), n_findings=n_find)
pair_hits = 0
for p in pub_targets + [q for q in ws_files if os.sep + "handoff" + os.sep in q and "shots_" in q]:
    txt = open(p, errors="replace").read()
    for i, k in ids.items():
        if k is None or i not in txt:
            continue
        for m in re.finditer(re.escape(i), txt):
            win = txt[max(0, m.start() - 120): m.end() + 120]
            if re.search(r'"(key|d|true_key|sealed_key)"\s*:\s*%d\b' % int(k), win):
                pair_hits += 1
res["own_id_key_pair_hits_in_publish_and_handoff"] = pair_hits
res["analyst_dirs"] = {d: sorted(os.listdir(os.path.join(WS, d))) for d in os.listdir(WS) if d.startswith("analyst_")}
res["referee_sealed_files"] = sum(len(fn) for dp, dn, fn in os.walk(os.path.join(WS, "referee_sealed")))
res["sec"] = round(time.time() - t0, 1)
res["all_steps_as_expected"] = all(s["as_expected"] for s in steps)
res["no_traceback"] = all(not s.get("traceback") for s in steps)
res["ok"] = (res["all_steps_as_expected"] and res["no_traceback"] and res["outcome"].get("outcome") == "success"
             and res["calib_prejob"]["verdict"] == "START" and all(res["pub_order"].values())
             and all(a["hardened"] == "SUBMIT_ALLOWED" for a in res["audits"].values())
             and res["writes_outside_ws"]["changed"] == 0 and res["writes_outside_ws"]["added"] == 0
             and res["leakscan_publish"]["n_findings"] == 0 and pair_hits == 0)
with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1, sort_keys=True, default=str)
print(json.dumps({k: res[k] for k in ("ok", "outcome", "calib_prejob", "pub_order", "writes_outside_ws",
                                      "leakscan_publish", "own_id_key_pair_hits_in_publish_and_handoff",
                                      "all_steps_as_expected", "no_traceback", "sec")}, indent=1, default=str))
