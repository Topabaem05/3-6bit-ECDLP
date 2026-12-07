"""c3b_hardened_audit_reblinded.py -- w13 package check (copy of w12 check c3b + w13 fix 4): can the HARDENED ISA audit
CLI audit a re-blinded run?

Run: python -I -B c3b_hardened_audit_reblinded.py <audit_tests_dir> <c3_scratch_dir> <out_json>
(1) the w12-style CLI call (no registration arguments) with the re-blinded sealed map: must still refuse (it reads
    rev 1 + the w8 manifest by default and cannot find files named by fresh IDs);
(2) w13 fix 4: the CLI with --campaign <derived registration> --campaign-sha256-file, --manifest <operator manifest of
    the run> and --sealed <its sealed map>, Job A and Job B on the ISA files of the guide rehearsal that c3 ran with
    the re-blinded registration: must say SUBMIT_ALLOWED (exit 0);
(3) negative CLI cases: wrong sha256, --campaign without sha256, manifest of another registration, one ISA file with
    a CZ removed (KF), sealed map of the rev-1 IDs with the derived registration -> refused or DO_NOT_SUBMIT;
(4) the library isa_audit.audit_job with the same inputs (as in w12).
Inputs (sealed map, renamed circuits, ISA files) live only in the scratch directory.  Output: verdicts and counts.
"""
import glob
import json
import os
import shutil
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
der_path = os.path.join(pub, "campaign_v4_reblinded.json")
der = json.load(open(der_path))
sm_path = os.path.join(run, "referee", "sealed_map.json")
sm = json.load(open(sm_path))["circuits"]
pl = json.load(open(os.path.join(isa_dir, "isa_manifest.json")))["placement"]
opman = os.path.join(run, "operator", "operator_manifest.json")
pm = json.load(open(os.path.join(pub, "public_manifest.json")))
der_sha = pm["derived_registration"]["sha256"]
shaf = os.path.join(C3, "c3b", "derived.sha256")
os.makedirs(os.path.dirname(shaf), exist_ok=True)
open(shaf, "w").write(f"{der_sha}  campaign_v4_reblinded.json\n")
res = {}
# (1) CLI as shipped
outdir = os.path.join(C3, "c3b", "referee_sealed")
os.makedirs(outdir, exist_ok=True)
r = subprocess.run([PY, "-I", "-B", os.path.join(AT, "referee_isa_audit.py"), "--job", "A", "--isa-dir", isa_dir,
                    "--placement", ",".join(map(str, pl)), "--sealed", sm_path, "--out-sealed",
                    os.path.join(outdir, "a.json"), "--out-public", os.path.join(C3, "c3b", "pub_a.json")],
                   capture_output=True, text=True)
res["cli"] = dict(rc=r.returncode, message=(r.stdout + r.stderr).strip().splitlines()[-1][:120],
                  reason="without registration arguments the CLI reads rev 1 and the w8 delivery manifest (registered "
                         "IDs), so it cannot find ISA files named by fresh IDs (expected refusal)")


def cli(job, extra, isa=isa_dir, label=None):
    label = label or job
    outs = os.path.join(outdir, f"{label}.json")
    outp = os.path.join(C3, "c3b", f"pub_{label}.json")
    p = subprocess.run([PY, "-I", "-B", os.path.join(AT, "referee_isa_audit.py"), "--job", job, "--isa-dir", isa,
                        "--placement", ",".join(map(str, pl)), "--out-sealed", outs, "--out-public", outp, *extra],
                       capture_output=True, text=True)
    pubj = json.load(open(outp)) if (p.returncode in (0, 2) and os.path.exists(outp)) else None
    return dict(rc=p.returncode, verdict=pubj and pubj["verdict"], n=pubj and pubj["n_circuits"],
                n_alarm=pubj and pubj["n_alarm"], by_role=pubj and pubj.get("by_role"),
                failed=pubj and pubj["failed_checks"],
                tail=(p.stdout + p.stderr).strip().splitlines()[-1][:140] if (p.stdout + p.stderr).strip() else "")


fixed_args = ["--campaign", der_path, "--campaign-sha256-file", shaf, "--manifest", opman, "--sealed", sm_path]
res["cli_fixed"] = {j: cli(j, fixed_args, label=f"fixed_{j}") for j in ("A", "B")}
neg = {}
neg["wrong_sha256"] = cli("A", ["--campaign", der_path, "--campaign-sha256", "0" * 64, "--manifest", opman,
                                "--sealed", sm_path], label="neg_sha")
neg["campaign_without_sha256"] = cli("A", ["--campaign", der_path, "--manifest", opman, "--sealed", sm_path],
                                     label="neg_nosha")
w8man = os.path.join(C3, "r1", "repo", "research", "r6_m4_redesign", "w8_hdirect", "qasm", "manifest.json")
neg["rev1_manifest_with_derived_registration"] = cli("A", ["--campaign", der_path, "--campaign-sha256-file", shaf,
                                                           "--manifest", w8man, "--manifest-base",
                                                           os.path.dirname(os.path.dirname(w8man)), "--sealed", sm_path],
                                                     label="neg_w8man")
old_sealed = os.path.join(C3, "r1", "repo", "research", "r6_m4_redesign", "w8_hdirect", "referee_sealed",
                          "sealed_manifest.json")
neg["rev1_sealed_map_with_derived_registration"] = cli("A", ["--campaign", der_path, "--campaign-sha256-file", shaf,
                                                             "--manifest", opman, "--sealed", old_sealed],
                                                       label="neg_oldsealed")
# one CZ removed from the KF ISA circuit of Job A (registered audit: product law kept; hardened: alarm)
bad_isa = os.path.join(C3, "c3b", "isa_bad")
if os.path.exists(bad_isa):
    shutil.rmtree(bad_isa)
shutil.copytree(isa_dir, bad_isa)
kf_id = [p["id"] for p in der["jobs"][0]["pubs"] if p["role"] == "kf"][0]
lines = open(os.path.join(bad_isa, f"{kf_id}.qasm")).read().split("\n")
i = next(k for k, ln in enumerate(lines) if ln.strip().startswith("cz "))
open(os.path.join(bad_isa, f"{kf_id}.qasm"), "w").write("\n".join(lines[:i] + lines[i + 1:]))
neg["kf_one_cz_removed"] = cli("A", fixed_args, isa=bad_isa, label="neg_kfcz")
res["cli_negative"] = neg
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
res["cli_default_args_refuse_fresh_ids"] = r.returncode != 0
res["cli_usable_with_reblinded_ids"] = all(v["rc"] == 0 and v["verdict"] == "SUBMIT_ALLOWED"
                                           for v in res["cli_fixed"].values())
res["cli_negative_all_refused"] = all(v["rc"] != 0 for v in neg.values()) and \
    neg["kf_one_cz_removed"]["verdict"] == "DO_NOT_SUBMIT"
res["library_usable_with_reblinded_ids"] = all(x["verdict"] == "SUBMIT_ALLOWED" for x in lib.values())
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
