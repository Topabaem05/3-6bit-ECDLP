"""c3b_hardened_audit_reblinded.py -- check PART: can the audit part's HARDENED ISA audit be used in a re-blinded run?

Run: python -I -B c3b_hardened_audit_reblinded.py <audit_tests_dir> <c3_scratch_dir> <out_json>
(1) the CLI referee_isa_audit.py with the re-blinded sealed map and the ISA files of the guide rehearsal that c3 ran
    with the re-blinded registration;  (2) the library isa_audit.audit_job with the same inputs keyed by fresh IDs.
Inputs (sealed map, renamed circuits, ISA files) live only in the scratch directory.  Output: verdicts and counts.
"""
import glob
import json
import os
import subprocess
import sys

AT, C3, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
sys.path.insert(0, AT)
import isa_audit as A  # noqa: E402
import common as C  # noqa: E402

run = glob.glob(os.path.join(C3, "r1", "repo", "research", "r6_m4_redesign", "hw_sealed", "hw-*"))[0]
pub = glob.glob(os.path.join(C3, "r1", "repo", "research", "r6_m4_redesign", "hw_public", "hw-*"))[0]
isa_dir = os.path.join(C3, "r1", "ws_selftest", "operator", "isa")
der = json.load(open(os.path.join(pub, "campaign_v4_reblinded.json")))
sm_path = os.path.join(run, "referee", "sealed_map.json")
sm = json.load(open(sm_path))["circuits"]
pl = json.load(open(os.path.join(isa_dir, "isa_manifest.json")))["placement"]
res = {}
# (1) CLI as shipped
outdir = os.path.join(C3, "c3b", "referee_sealed")
os.makedirs(outdir, exist_ok=True)
r = subprocess.run([PY, "-I", "-B", os.path.join(AT, "referee_isa_audit.py"), "--job", "A", "--isa-dir", isa_dir,
                    "--placement", ",".join(map(str, pl)), "--sealed", sm_path, "--out-sealed",
                    os.path.join(outdir, "a.json"), "--out-public", os.path.join(C3, "c3b", "pub_a.json")],
                   capture_output=True, text=True)
res["cli"] = dict(rc=r.returncode, message=(r.stdout + r.stderr).strip().splitlines()[-1][:120],
                  reason="the CLI reads the rev-1 campaign and the w8 delivery manifest (registered IDs) at fixed "
                         "paths, so it looks for ISA files named by the registered IDs")
# (2) library with fresh IDs
cfg = A.load_config()
specs = {c: dict(role=v["role"], key=v.get("key")) for c, v in sm.items()}
for nm, bits in der["calibration"]["patterns"].items():
    specs[nm] = dict(role="cal", pattern_cell=C.pattern_cell(bits))
reg = C.registered_audit()
lib = {}
for job in der["jobs"]:
    ids = [p["id"] for p in job["pubs"]]
    pins = {c: A.PinnedRef(open(os.path.join(run, "operator", "circuits", f"{c}.qasm")).read(), cfg, specs[c])
            for c in ids}
    isa = {c: open(os.path.join(isa_dir, f"{c}.qasm")).read() for c in ids}
    v = A.audit_job(isa, pins, {c: specs[c] for c in ids}, pl, cfg, reg)
    lib[job["name"]] = dict(verdict=v["verdict"], n=v["n"], n_alarm=v["n_alarm"])
res["library"] = lib
res["cli_usable_with_reblinded_ids"] = r.returncode == 0
res["library_usable_with_reblinded_ids"] = all(x["verdict"] == "SUBMIT_ALLOWED" for x in lib.values())
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
