"""t3_enum_all.py -- fix_sigma: the sigma-enumeration leak test (ALL 10! x 2! = 7,257,600 assignments, every family of
tools/t_sigma_leak_enum.py v2) over the return package of EVERY rehearsal workspace (happy path and every failure
branch) that has one, grouped by re-blinded instance (one enumeration per instance; every workspace is its own
publishable set, attribution per set).

Publishable set of a workspace = return/public/ + return/SHA256SUMS + return/leakscan_public.json +
return/sigma_hygiene.json (if present) + publish/ (+ the instance's four public files, always).
Workspaces without a return package are listed with the reason.  Counts only (no ID, no key).

  $PY -I -B tests/t3_enum_all.py --run <rehearsal --base dir> --label fixed --out out/t3_enum_fixed.json
  $PY -I -B tests/t3_enum_all.py --run <t2 base>/run --label v42_control --out out/t3_enum_v42.json
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.dirname(HERE)
ENUM = os.path.join(FS, "tree", "tools", "t_sigma_leak_enum.py")
PY = sys.executable


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="directory holding ws/ (rehearsal --base)")
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    t0 = time.time()
    wsd = os.path.join(os.path.abspath(a.run), "ws")
    groups, without = {}, {}
    for name in sorted(os.listdir(wsd)):
        ws = os.path.join(wsd, name)
        cp = os.path.join(ws, "run_config.json")
        if not os.path.exists(cp):
            without[name] = "no run_config.json (no attempt workspace)"
            continue
        cfg = json.load(open(cp))
        inst = cfg.get("instance")
        if not inst:
            without[name] = "no instance"
            continue
        R = os.path.join(ws, "return")
        if not os.path.isdir(R):
            without[name] = "no return package"
            continue
        paths = [os.path.join(R, "public"), os.path.join(R, "SHA256SUMS"), os.path.join(R, "leakscan_public.json"),
                 os.path.join(R, "sigma_hygiene.json"), os.path.join(ws, "publish")]
        groups.setdefault(os.path.realpath(inst), []).append((name, ws, [p for p in paths if os.path.exists(p)]))
    out = dict(format="w15-fix-sigma-enum-all/1", label=a.label, n_workspaces_packaged=sum(len(v) for v in
                                                                                            groups.values()),
               workspaces_without_return_package=without, instances={})
    for i, (inst, members) in enumerate(sorted(groups.items())):
        jp = os.path.join(os.path.dirname(os.path.abspath(a.out)), f"_t3_{a.label}_{i}.json")
        args = [ENUM, "--instance", inst, "--workers", str(a.workers), "--json", jp, "--check-sealed"]
        for name, ws, paths in members:
            args += ["--set", f"{name}=" + ",".join(paths), "--ws", ws]
        r = subprocess.run([PY, "-I", "-B", *args], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"),
                                "PYTHONDONTWRITEBYTECODE": "1",
                                "R6_SIGMA_ENUM_SECRETS": os.path.join(FS, "testchain", "chain", "secrets")})
        d = json.load(open(jp)) if os.path.exists(jp) else dict(error=(r.stdout + r.stderr)[-800:])
        if os.path.exists(jp):
            os.remove(jp)
        out["instances"][f"instance_{i}"] = dict(exit=r.returncode, workspaces=[m[0] for m in members], result=d)
    allres = [v["result"] for v in out["instances"].values()]
    out["all_every_assignment_enumerated"] = all(x.get("every_assignment_enumerated") for x in allres)
    out["all_validation_ok"] = all(x.get("validation_ok") for x in allres)
    out["total_enumerated_matches"] = sum(x.get("n_recovered", 0) for x in allres)
    out["total_per_id_hits"] = sum(s["per_id"]["per_id_circuit_hash"] + s["per_id"]["isa_hash_next_to_id"]
                                   for x in allres for s in x.get("sets", {}).values())
    out["sigma_recoverable_anywhere"] = any(x.get("sigma_recoverable") for x in allres)
    out["sec"] = round(time.time() - t0, 1)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "instances"}, indent=1))
    for k, v in out["instances"].items():
        res = v["result"]
        print(k, "exit", v["exit"], "ws", len(v["workspaces"]), "recovered", res.get("n_recovered"),
              "validation_ok", res.get("validation_ok"), "every", res.get("every_assignment_enumerated"),
              "sec", res.get("sec"))
    return 0 if (all(v["exit"] == 0 for v in out["instances"].values()) and
                 out["all_every_assignment_enumerated"] and out["all_validation_ok"]) else 1


if __name__ == "__main__":
    sys.exit(main())
