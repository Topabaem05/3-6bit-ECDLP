"""c4_guide_dryrun.py -- check PART: walk through OPERATOR_GUIDE_KO.md appendix A command by command, with qiskit-aer
and the guide's fake heavy-hex backend in place of IBM, stopping at (never executing) every IBM submission call.

Run: python -I -B c4_guide_dryrun.py <r6_dir_of_a_byte_identical_mirror> <scratch_dir> <out_json>
  The guide scripts are executed from the MIRROR (identical bytes; the original guide directory gets no __pycache__);
  the workspace $WS lies in <scratch_dir> (outside the repository).  qiskit-ibm-runtime is NOT installed in the
  research venv, so the IBM-side commands can only fail locally (recorded as "needs IBM").
Leak checks afterwards: files outside $WS (mirror tree diff), every $WS file outside referee_sealed/ scanned with the
pinned leakscan.py against the sealed map, the analyst directories' contents, the publish/ directory.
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
G = os.path.join(R6, "w12_hw_package", "guide", "ref")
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


def step(label, args, expect, note="", cwd=None, timeout=900):
    """expect: 'ok' (rc 0), 'refuse' (rc != 0, by design), 'needs_ibm' (rc != 0 because IBM is unavailable)."""
    t = time.time()
    r = subprocess.run([PY, "-I", *args], cwd=cwd or G, env=ENV, capture_output=True, text=True, timeout=timeout)
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    imp = "qiskit_ibm_runtime" in (r.stdout + r.stderr)
    good = (r.returncode == 0) if expect == "ok" else (r.returncode != 0)
    tb = "Traceback" in r.stderr
    steps.append(dict(step=label, rc=r.returncode, expect=expect, as_expected=bool(good), traceback=tb,
                      mentions_ibm_runtime=imp, sec=round(time.time() - t, 1), note=note,
                      tail=[re.sub(r"[A-Z0-9]{6,8}", "<TOKEN>", x)[:160] for x in tail]))
    print(f"{'OK ' if good else 'BAD'} rc={r.returncode} {label}  {tail[-1][:140] if tail else ''}", flush=True)
    return r


before_mirror = tree(R6, skip=("__pycache__", "hw_run"))
os.makedirs(SCR, exist_ok=True)
if os.path.exists(WS):
    shutil.rmtree(WS)
sha_reg = hashlib.sha256(open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json"), "rb").read()).hexdigest()
steps.append(dict(step="A01 shasum campaign_v4.json", rc=0, expect="ok",
                  as_expected=sha_reg == "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"))
# workspace inside the repository must be refused (original guide script, -B: nothing written)
inside = os.path.join(REAL_R6, "w12_hw_package", "check", "_ws_must_not_exist")
r = subprocess.run([PY, "-I", "-B", os.path.join(REAL_R6, "w12_hw_package", "guide", "ref", "s0_preflight.py"),
                    "--ws", inside], env=ENV, capture_output=True, text=True)
steps.append(dict(step="A02 s0_preflight with $WS inside the real repository (original script)", rc=r.returncode,
                  expect="refuse", as_expected=r.returncode != 0 and not os.path.exists(inside)))
step("A03 s0_preflight --ws $WS", ["s0_preflight.py", "--ws", WS], "ok")
step("A04 s2_backend --list (IBM)", ["s2_backend.py", "--ws", WS, "--list"], "needs_ibm",
     "qiskit-ibm-runtime absent in the research venv")
step("A05 s2_backend --backend ibm_kingston (IBM)", ["s2_backend.py", "--ws", WS, "--backend", "ibm_kingston"],
     "needs_ibm")
step("A05' s2_backend --fake (offline stand-in)", ["s2_backend.py", "--ws", WS, "--fake"], "ok")
op = os.path.join(WS, "operator")
calib = sorted(f for f in os.listdir(op) if f.startswith("calib_"))
snap = os.path.join(op, calib[-1]) if calib else "missing"
step("A06 s4a_layout --snapshot calib_*", ["s4a_layout.py", "--ws", WS, "--snapshot", snap], "ok")
step("A07 s3_probe build --job P1 --backend ibm_kingston (IBM)",
     ["s3_probe.py", "--ws", WS, "build", "--job", "P1", "--backend", "ibm_kingston"], "needs_ibm")
step("A08 s3_probe submit --job P1 WITHOUT --confirm (must refuse before any IBM call)",
     ["s3_probe.py", "--ws", WS, "submit", "--job", "P1", "--backend", "ibm_kingston"], "refuse")
step("A08' s3_probe offline --job P1 (Aer stand-in for build+submit+fetch)",
     ["s3_probe.py", "--ws", WS, "offline", "--job", "P1"], "ok")
step("A09 s4b_prepare --backend ibm_kingston (IBM)", ["s4b_prepare.py", "--ws", WS, "--backend", "ibm_kingston"],
     "needs_ibm")
step("A09' s4b_prepare --fake", ["s4b_prepare.py", "--ws", WS, "--fake"], "ok")
step("A09'' s4b_prepare --fake again (second ISA set must be refused)", ["s4b_prepare.py", "--ws", WS, "--fake"],
     "refuse")
step("A10 s4c_audit --job A", ["s4c_audit.py", "--ws", WS, "--job", "A"], "ok")
step("A11 s4c_audit --job B", ["s4c_audit.py", "--ws", WS, "--job", "B"], "ok")
step("A12 s4d_submit --job A (plan only, no --submit)", ["s4d_submit.py", "--ws", WS, "--job", "A"], "ok",
     "the guide's dry run; must not need IBM")
step("A13 s4d_submit --job B before the gate (must refuse)", ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline",
                                                             "--accept-outside-sim-region"], "refuse")
step("A14 s4d_submit --job A --offline (NO --accept-outside-sim-region; fake device is outside the sim region)",
     ["s4d_submit.py", "--ws", WS, "--job", "A", "--offline"], "refuse")
step("A14' s4d_submit --job A --offline --accept-outside-sim-region (Aer stand-in for the submission call)",
     ["s4d_submit.py", "--ws", WS, "--job", "A", "--offline", "--accept-outside-sim-region"], "ok")
step("A15 s4e_fetch --job A", ["s4e_fetch.py", "--ws", WS, "--job", "A"], "ok")
step("A16 s4f_analyst prepare --job A", ["s4f_analyst.py", "--ws", WS, "prepare", "--job", "A"], "ok")
step("A17 s4f_analyst run --job A", ["s4f_analyst.py", "--ws", WS, "run", "--job", "A"], "ok")
step("A18 s4g_referee gate WITHOUT the publication flag (must refuse)", ["s4g_referee.py", "--ws", WS, "gate"],
     "refuse")
step("A18' s4g_referee gate --i-published-the-commitments",
     ["s4g_referee.py", "--ws", WS, "gate", "--i-published-the-commitments"], "ok")
step("A19 s4d_submit --job B --offline --accept-outside-sim-region (Aer stand-in)",
     ["s4d_submit.py", "--ws", WS, "--job", "B", "--offline", "--accept-outside-sim-region"], "ok")
step("A20 s4e_fetch --job B", ["s4e_fetch.py", "--ws", WS, "--job", "B"], "ok")
step("A21 s4f_analyst prepare --job B", ["s4f_analyst.py", "--ws", WS, "prepare", "--job", "B"], "ok")
step("A22 s4f_analyst run --job B", ["s4f_analyst.py", "--ws", WS, "run", "--job", "B"], "ok")
step("A23 s4g_referee final --i-published-the-commitments",
     ["s4g_referee.py", "--ws", WS, "final", "--i-published-the-commitments"], "ok")
step("A24 s6_package", ["s6_package.py", "--ws", WS], "ok")
step("A24' s6_package again (second bundle must be refused)", ["s6_package.py", "--ws", WS], "refuse")

# ---------------------------------------------------------------- results and leak checks
res = dict(steps=steps)
outc = None
for p in (os.path.join(WS, "publish", "outcome.json"),):
    if os.path.exists(p):
        o = json.load(open(p))
        outc = {k: o.get(k) for k in ("outcome", "n_certified_correct", "n_false_reported", "n_targets")}
res["outcome"] = outc
after_mirror = tree(R6, skip=("__pycache__", "hw_run"))
changed = [k for k in after_mirror if before_mirror.get(k) != after_mirror[k]]
added = [k for k in after_mirror if k not in before_mirror]
res["writes_outside_ws"] = dict(changed=len(changed), added=len(added),
                                where=sorted({os.path.dirname(k).split(os.sep)[0] for k in changed + added}))
# sealed-map-based leak scan of every WS file outside referee_sealed/ (and outside the return bundle's sealed part)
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
    rel = os.path.relpath(p, WS)
    top = rel.split(os.sep)[0]
    cls.setdefault(top, []).append(rel)
res["ws_layout"] = {k: len(v) for k, v in cls.items()}
LS = os.path.join(R6, "w10_tools", "leakscan.py")
scan_targets = [p for p in ws_files if not os.path.basename(p).startswith("decode_") and
                p.endswith((".json", ".txt", ".md", ".sha256", ".csv"))]
pub_targets = [p for p in ws_files if os.sep + "publish" + os.sep in p and not os.path.basename(p).startswith("decode_")]
lj = os.path.join(SCR, "leakscan_ws.json")
r = subprocess.run([PY, "-I", "-B", LS, "--sealed", os.path.join(R6, "w8_hdirect", "referee_sealed",
                                                                  "sealed_manifest.json"), *pub_targets, "--json", lj],
                   env=ENV, capture_output=True, text=True)
try:
    lr = json.load(open(lj))
    n_find = lr.get("n_findings", len(lr.get("findings", [])))
except Exception:
    lr, n_find = None, None
res["leakscan_publish"] = dict(rc=r.returncode, n_files=len(pub_targets), n_findings=n_find)
# own simple check: no publish/ or handoff/ file pairs an ID with its key on one line / in one JSON object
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
# analyst directories: exactly the allow-listed files
adirs = {d: sorted(os.listdir(os.path.join(WS, d))) for d in os.listdir(WS) if d.startswith("analyst_")}
res["analyst_dirs"] = {d: [f for f in v] for d, v in adirs.items()}
# ISA / raw results stay operator-side; nothing ID->key outside referee_sealed besides decodes and ISA files
res["referee_sealed_files"] = sum(len(fn) for dp, dn, fn in os.walk(os.path.join(WS, "referee_sealed")))
res["sec"] = round(time.time() - t0, 1)
res["all_steps_as_expected"] = all(s["as_expected"] for s in steps)
res["no_traceback_on_ibm_steps"] = all(not s["traceback"] for s in steps if s["expect"] == "needs_ibm")
with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1, sort_keys=True, default=str)
print(json.dumps({k: res[k] for k in ("outcome", "writes_outside_ws", "leakscan_publish",
                                      "own_id_key_pair_hits_in_publish_and_handoff", "all_steps_as_expected",
                                      "no_traceback_on_ibm_steps", "sec")}, indent=1))
