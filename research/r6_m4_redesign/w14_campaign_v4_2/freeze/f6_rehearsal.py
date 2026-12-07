"""f6_rehearsal.py -- w14 / PART freeze: summary of the guide's MANDATORY rehearsal (OPERATOR_GUIDE_KO.md section 1.2
(a)) run literally on the FROZEN registration: pinned reblind_v4x.py prepare on campaign_v4_2.json, then the pinned
chain script rehearsal_v42.py --phase all (here in chunks with --only, each chunk repeating the happy path).

  $PY -I -B f6_rehearsal.py --scratch <dir> --json <chunk1.json>,<chunk2.json> [--instance-check <dir>/inst_dc.json]

The rehearsal records the DERIVED (re-blinded) registration's sha256; the instance's INSTANCE.json ties it to the frozen
registration (base_registration.sha256).
Writes out/f6_guide_rehearsal.json: per chunk ok / happy outcome / per-branch ok and the failing steps (script, exit,
expected exit, tag), with scratch paths masked.  No ID, no key.  Combined verdict = every chunk's happy path 'success',
every step ok and every branch ok (what the guide's single '--phase all' call reports as "ok": true).
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("--instance", required=True, help="the re-blinded instance the rehearsal used")
    a = ap.parse_args()
    sc = os.path.abspath(a.scratch)
    chunks, branches, failed_steps = [], {}, []
    for p in a.json.split(","):
        if not os.path.exists(p):
            chunks.append(dict(file=os.path.basename(p), missing=True))
            continue
        d = json.loads(open(p).read().replace(sc, "<scratch>").replace(os.path.realpath(sc), "<scratch>"))
        hb = d.get("happy", {})
        chunks.append(dict(file=os.path.basename(p), ok=d.get("ok"), registration_sha256=d.get("registration_sha256"),
                           instance=d.get("instance"), happy_outcome=(hb.get("result") or {}).get("outcome"),
                           happy_steps_ok=hb.get("steps_ok"), n_steps=len(d.get("steps", [])), seconds=d.get("seconds")))
        for k, v in (d.get("branches") or {}).items():
            branches[k] = {kk: vv for kk, vv in v.items() if kk in ("ok", "reason", "stop", "outcome", "reasons",
                                                                     "failed", "usage_reads", "error")}
        for s in d.get("steps", []):
            if not s.get("ok"):
                failed_steps.append({k: s.get(k) for k in ("tag", "script", "exit", "expected", "last")})
    reg_sha = F.sha256_file(F.REG_PATH)
    inst = F.loadj(os.path.join(os.path.abspath(a.instance), "INSTANCE.json"))
    derived = inst["derived_sha256"]
    out = dict(format="w14-freeze-guide-rehearsal/1", command="OPERATOR_GUIDE_KO.md section 1.2 (a): reblind_v4x.py "
               "prepare + rehearsal_v42.py --phase all (chunked with --only)", registration_sha256=reg_sha,
               chunks=chunks, n_branches=len(branches), n_branches_ok=sum(1 for b in branches.values() if b.get("ok")),
               failed_branches=sorted(k for k, b in branches.items() if not b.get("ok")), branches=branches,
               failed_steps=failed_steps[:40], n_failed_steps=len(failed_steps),
               instance_base_sha256=inst["base_registration"]["sha256"], instance_derived_sha256=derived,
               all_chunks_on_frozen=inst["base_registration"]["sha256"] == reg_sha and
               all(c.get("registration_sha256") == derived for c in chunks if not c.get("missing")),
               combined_ok=all(c.get("ok") for c in chunks) and bool(chunks), note=a.note)
    F.dumpj(out, os.path.join(F.OUT, "f6_guide_rehearsal.json"))
    print(json.dumps({k: out[k] for k in ("combined_ok", "n_branches", "n_branches_ok", "failed_branches",
                                           "n_failed_steps", "all_chunks_on_frozen")}, indent=1))
    for s in out["failed_steps"][:12]:
        print("FAILED STEP", json.dumps(s))


if __name__ == "__main__":
    main()
