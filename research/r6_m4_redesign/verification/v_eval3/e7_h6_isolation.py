"""e7_h6_isolation.py -- V-eval3 H6: analyst isolation.
An EMPTY scratch directory (outside the repository) receives only the allow-list files (analyst_allowlist_v4.json
fixed members from their registered sources + campaign_v4.json) and two shot files written by this script
(campaign v4 format; cells sampled from own K-median laws with a RANDOM law-to-ID assignment, so the data do not
encode the true ID->key relation).  The analyst runs in a fresh `python -I -B` process whose driver (kept in a
different directory) installs an own audit hook BEFORE importing analyst and records open / import / exec / compile
/ listdir / subprocess / socket / dlopen events.  Classification: allowed = analyst-dir allow-list files and its out/,
the Python standard library, numpy; violations = any path under research/, any 'referee_sealed', forbidden module
names (qiskit, scipy, dmsim, decoder, r1lib, w7lib, w8lib, w10lib, w11lib, referee, circuit_audit, compile_hdirect,
rule_s (v2)), any subprocess or socket event.  Then the analyst decisions are compared with own rule S v3.
Usage: python -I e7_h6_isolation.py SCRATCH_DIR
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

DRIVER = r'''
import json, os, sys
EV = []
def hook(ev, args):
    try:
        if ev == "open":
            EV.append(("open", str(args[0]), str(args[1]) if len(args) > 1 else ""))
        elif ev == "import":
            EV.append(("import", str(args[0]), str(args[1]) if len(args) > 1 and args[1] else ""))
        elif ev in ("exec", "compile"):
            EV.append((ev, str(args[1]) if ev == "compile" and len(args) > 1 else "", ""))
        elif ev in ("os.listdir", "os.scandir", "glob.glob"):
            EV.append((ev, str(args[0]) if args else "", ""))
        elif ev.startswith("subprocess") or ev.startswith("socket") or ev.startswith("os.system") or \
                ev.startswith("os.exec") or ev.startswith("os.posix_spawn") or ev == "ctypes.dlopen" or ev.startswith("urllib"):
            EV.append((ev, str(args)[:200], ""))
    except Exception:
        pass
sys.addaudithook(hook)
out_log = sys.argv[1]
expected = sys.argv[2]
sys.path.insert(0, os.getcwd())
import analyst
res = analyst.analyze(["shots_A.json", "shots_B.json"], "analyst_view.json", "campaign_v4.json",
                      "prereg_rule_s_v3.json", "out", expected_campaign_sha256=expected)
mods = sorted(sys.modules.keys())
with open(out_log, "w") as fh:
    json.dump(dict(events=EV, modules=mods, base_prefix=sys.base_prefix, prefix=sys.prefix,
                   stdlib=sorted(sys.stdlib_module_names), cwd=os.getcwd()), fh)
print("DONE", sorted(res.keys()))
'''

FORBIDDEN_MODS = ("qiskit", "qiskit_aer", "scipy", "dmsim", "decoder", "r1lib", "w7lib", "w8lib", "w10lib", "w11lib",
                  "referee", "circuit_audit", "compile_hdirect", "rule_s", "v3lib", "mqt")


def main():
    scratch = sys.argv[1]
    t0 = time.time()
    ad = os.path.join(scratch, "h6_analyst")
    dd = os.path.join(scratch, "h6_driver")
    for d in (ad, dd):
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
    al = L.loadj(os.path.join(L.W11, "analyst_allowlist_v4.json"))
    copied = []
    for m in al["fixed_members"]:
        src = os.path.join(L.R6, m["source"].split(" ")[0])
        assert L.sha256_file(src) == m["sha256"]
        shutil.copy(src, os.path.join(ad, m["file"]))
        copied.append(m["file"])
    shutil.copy(os.path.join(L.W11, "campaign_v4.json"), os.path.join(ad, "campaign_v4.json"))
    copied.append("campaign_v4.json")
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    reg_sha = L.sha256_file(os.path.join(L.W11, "campaign_v4.json"))
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    rng = np.random.default_rng(L.seed_of("h6"))
    perm = rng.permutation(10) + 1          # random (not true) target-law assignment
    katp = rng.permutation([2, 3])
    cells_by = {}
    for j in camp["jobs"]:
        ti = ki = 0
        pubs = []
        for i, p in enumerate(j["pubs"]):
            if p["role"] == "target":
                lk = f"target_k{perm[ti]}"
                ti += 1
            elif p["role"] == "kat":
                lk = f"kat_k{katp[ki]}"
                ki += 1
            elif p["role"] == "kf":
                lk = "kf"
            else:
                lk = p["id"]
            cells = L.sample_rows(rng, L.cell_law(z[lk + "|K-median"]), p["shots"], 1)[0]
            cells_by[(j["name"], p["id"])] = cells
            raw = cells.astype(np.uint8).tobytes()
            pubs.append(dict(index=i, id=p["id"], n=len(cells), cells_b64=base64.b64encode(raw).decode(),
                             cells_sha256=L.sha256_bytes(raw)))
        L.dumpj(dict(format="r6-campaign-v4-shots/1", job=j["name"], campaign_sha256=reg_sha, ma=4, mb=4, pubs=pubs),
                os.path.join(ad, f"shots_{j['name']}.json"))
    before = sorted(os.listdir(ad))
    with open(os.path.join(dd, "drv.py"), "w") as fh:
        fh.write(DRIVER)
    log = os.path.join(dd, "events.json")
    pr = subprocess.run([L.PY, "-I", "-B", os.path.join(dd, "drv.py"), log, reg_sha], cwd=ad, capture_output=True,
                        text=True, timeout=900)
    ok = pr.returncode == 0 and "DONE" in pr.stdout
    ev = json.load(open(log)) if ok else dict(events=[], modules=[])
    stdlib = set(ev.get("stdlib", []))
    base = ev.get("base_prefix", "")
    venv = ev.get("prefix", "")
    opened = [(e[1], e[2]) for e in ev["events"] if e[0] == "open"]
    cls = dict(analyst_dir=set(), stdlib=0, numpy=0, other=set(), research=set(), sealed=set())
    for p, mode in opened:
        if not p or p.isdigit():
            continue
        if p == log:
            continue                      # the driver's own event log (written after the analysis)
        ap = os.path.realpath(p if os.path.isabs(p) else os.path.join(ad, p))
        if ap.startswith(os.path.realpath(ad)):
            cls["analyst_dir"].add(os.path.relpath(ap, os.path.realpath(ad)))
        elif "/numpy/" in ap or "numpy" in os.path.basename(ap):
            cls["numpy"] += 1
        elif ap.startswith(os.path.realpath(base)) or ap.startswith("/System/") or ap.startswith("/usr/lib") or \
                ap.startswith(os.path.realpath(venv)):
            cls["stdlib"] += 1
        else:
            cls["other"].add(ap)
        if "/research/" in ap:
            cls["research"].add(ap)
        if "referee_sealed" in ap:
            cls["sealed"].add(ap)
    mods = ev.get("modules", [])
    bad_mods = sorted(m for m in mods if any(m == f or m.startswith(f + ".") for f in FORBIDDEN_MODS))
    third = sorted({m.split(".")[0] for m in mods if m.split(".")[0] not in stdlib and not m.startswith("_")})
    imports = sorted({e[1] for e in ev["events"] if e[0] == "import"})
    bad_imp_attempts = sorted(m for m in imports if any(m == f or m.startswith(f + ".") for f in FORBIDDEN_MODS))
    risky = [e for e in ev["events"] if e[0].startswith(("subprocess", "socket", "os.system", "os.exec", "os.posix_spawn",
                                                          "urllib"))]
    dl = sorted({e[1] for e in ev["events"] if e[0] == "ctypes.dlopen"})
    # analyst decisions vs own rule S v3 on the same cells
    rule = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    nd = 0
    ncmp = 0
    if ok:
        for jn in ("A", "B"):
            dec = L.loadj(os.path.join(ad, "out", f"decode_{jn}.json"))
            for cid, t in dec["tables"].items():
                if t["role"] in ("target", "kat", "kf"):
                    c = cells_by[(jn, cid)].reshape(1, -1)
                    full, d0, d1 = L.split_counts(c)
                    m = rule.decide(full, d0, d1)
                    og = L.order_guard_flags(c)[0]
                    mine = 0 if og else int(m["cert_key"][0])
                    ncmp += 1
                    nd += int(mine != int(t["cert_key"])) + int(abs(float(m["LI"][0]) - float(t["log_EI"])) > 1e-6)
    out = dict(run_ok=ok, stderr_tail=pr.stderr.strip().splitlines()[-3:] if not ok else [],
               analyst_dir_initial_files=before, allowlist_files_copied=copied,
               files_opened_in_analyst_dir=sorted(cls["analyst_dir"]), n_open_stdlib_or_venv_python=cls["stdlib"],
               n_open_numpy=cls["numpy"], other_paths_opened=sorted(cls["other"])[:20],
               research_paths_opened=sorted(cls["research"]), sealed_paths_opened=sorted(cls["sealed"]),
               forbidden_modules_loaded=bad_mods, forbidden_import_attempts=bad_imp_attempts,
               third_party_top_level_modules=third, subprocess_socket_events=len(risky), dlopen=dl[:10],
               n_events=len(ev["events"]), decisions_compared=ncmp, decision_or_logEI_differences=nd,
               wall_s=time.time() - t0)
    L.dumpj(out, os.path.join(L.V3, "out", "e7_h6_isolation.json"))
    print(json.dumps(out, indent=1))
    shutil.rmtree(ad)        # the shot files are scratch data; nothing is kept
    shutil.rmtree(dd)


if __name__ == "__main__":
    main()
