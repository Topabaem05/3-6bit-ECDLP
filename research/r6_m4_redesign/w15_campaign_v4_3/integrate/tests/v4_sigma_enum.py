#!/usr/bin/env python3
"""v4_sigma_enum.py -- Full 10! x 2! = 7,257,600 sigma-enumeration over EVERY return package
of the integrated Campaign v4.3 rehearsal suite (happy path + all failure branches).

Uses unpinned w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py with --workers <= 3.
Counts only (no ID, no key).
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
INT = os.path.dirname(HERE)
W15 = os.path.dirname(INT)
ENUM = os.path.join(INT, "tools", "t_sigma_leak_enum.py")
SECRETS_DIR = os.path.join(W15, "USER_PACKAGE", "secrets")
PY = sys.executable


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="rehearsal --base directory holding ws/")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    n_workers = max(1, min(3, int(a.workers)))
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
        paths = [
            os.path.join(R, "public"),
            os.path.join(R, "SHA256SUMS"),
            os.path.join(R, "leakscan_public.json"),
            os.path.join(R, "sigma_hygiene.json"),
            os.path.join(ws, "publish"),
        ]
        groups.setdefault(os.path.realpath(inst), []).append((name, ws, [p for p in paths if os.path.exists(p)]))

    out = dict(
        format="v43-integrate-sigma-enum/1",
        n_instances=len(groups),
        n_workspaces_packaged=sum(len(v) for v in groups.values()),
        workspaces_without_return_package=without,
        instances={},
    )
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    for i, (inst, members) in enumerate(sorted(groups.items())):
        jp = os.path.join(os.path.dirname(os.path.abspath(a.out)), f"_v4_inst_{i}.json")
        args = [ENUM, "--instance", inst, "--workers", str(n_workers), "--json", jp, "--check-sealed"]
        for name, ws, paths in members:
            args += ["--set", f"{name}=" + ",".join(paths), "--ws", ws]
        r = subprocess.run(
            [PY, "-I", "-B", *args],
            capture_output=True, text=True,
            env={
                "PATH": "/usr/bin:/bin",
                "HOME": os.environ.get("HOME", "/tmp"),
                "PYTHONDONTWRITEBYTECODE": "1",
                "OMP_NUM_THREADS": "1",
                "VECLIB_MAXIMUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "R6_SIGMA_ENUM_SECRETS": SECRETS_DIR,
            },
        )
        d = json.load(open(jp)) if os.path.exists(jp) else dict(error=(r.stdout + r.stderr)[-1000:])
        if os.path.exists(jp):
            os.remove(jp)
        out["instances"][f"instance_{i}"] = dict(
            exit=r.returncode, workspaces=[m[0] for m in members], result=d
        )

    allres = [v["result"] for v in out["instances"].values()]
    out["all_every_assignment_enumerated"] = bool(allres) and all(x.get("every_assignment_enumerated") for x in allres)
    out["all_validation_ok"] = bool(allres) and all(x.get("validation_ok") for x in allres)
    out["total_enumerated_matches"] = sum(x.get("n_recovered", 0) for x in allres)
    out["total_per_id_hits"] = sum(
        s["per_id"]["per_id_circuit_hash"] + s["per_id"]["isa_hash_next_to_id"]
        for x in allres for s in x.get("sets", {}).values()
    )
    out["sigma_recoverable_anywhere"] = any(x.get("sigma_recoverable") for x in allres)
    out["ok"] = bool(
        allres
        and all(v["exit"] == 0 for v in out["instances"].values())
        and out["all_every_assignment_enumerated"]
        and out["all_validation_ok"]
        and out["total_enumerated_matches"] == 0
        and out["total_per_id_hits"] == 0
        and not out["sigma_recoverable_anywhere"]
    )
    out["sec"] = round(time.time() - t0, 1)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "instances"}, indent=1))
    for k, v in out["instances"].items():
        res = v["result"]
        print(
            k, "exit", v["exit"], "ws", len(v["workspaces"]),
            "recovered", res.get("n_recovered"),
            "validation_ok", res.get("validation_ok"),
            "every", res.get("every_assignment_enumerated"),
            "sec", res.get("sec"),
        )
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
