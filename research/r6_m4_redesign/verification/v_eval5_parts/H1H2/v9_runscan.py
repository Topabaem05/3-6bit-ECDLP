"""v9_runscan.py -- leak search over the files a RUN publishes / hands to the analyst (rehearsal workspace of
v8_sealsplit.py, re-blinded throw-away instance, stub runtime), plus an ID-ORDER (insertion order) audit.

1  staging: pre-verdict public files (publish/ minus outcome.json and PUB_ORDER_B.opening.json) + analyst inputs and
   outputs (handoff/: shots_*.json, decode_*.json, kfg_*.json) -> v4_sigma_enum (all 10! x 2! assignments, all digest
   families) on [instance public files + analyst fixed members + these files].  Expected 0 matches.
   The full return/public package (post-verdict) is scanned separately (reported only).
2  ID-order audit (own code): in every public / analyst file of the instance and of the run, every container (JSON list,
   JSON object keys, text lines) holding >= 2 re-blinded IDs is classified: REGISTERED (= the registered PUB order of a
   job restricted to those IDs; inside each role block the IDs are sorted), SORTED (lexicographic ID order), SEED (= pub_order_v41.derive_order with the
   seed published AFTER the verdict, restricted; seed = PSI material, independent of sigma), or OTHER (flag).
   decode / dupblock files pair IDs with CERTIFIED keys by design (data, not sigma); they are order-audited too.
Prints counts only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

PY = sys.executable
WS = os.path.join(V.SCR, "reh_seal", "ws", "happy")
INST = os.path.join(V.SCR, "inst_seal")
STAGE = os.path.join(V.SCR, "pubscan")


def stage():
    if os.path.exists(STAGE):
        shutil.rmtree(STAGE)
    pre = os.path.join(STAGE, "pre_verdict")
    os.makedirs(os.path.join(pre, "publish"))
    os.makedirs(os.path.join(pre, "analyst"))
    post = []
    for f in sorted(os.listdir(os.path.join(WS, "publish"))):
        if f in ("outcome.json", "PUB_ORDER_B.opening.json"):
            post.append(f)
            continue
        shutil.copyfile(os.path.join(WS, "publish", f), os.path.join(pre, "publish", f))
    for f in sorted(os.listdir(os.path.join(WS, "handoff"))):
        shutil.copyfile(os.path.join(WS, "handoff", f), os.path.join(pre, "analyst", f))
    return pre, post


def enum(label, extra):
    r = subprocess.run([PY, "-I", "-B", os.path.join(V.HERE, "v4_sigma_enum.py"), "--instance", INST, "--label", label,
                        *sum((["--extra-public", e] for e in extra), [])], capture_output=True, text=True)
    with open(os.path.join(V.HERE, "logs", f"v9_enum_{label}.log"), "w") as fh:
        fh.write(r.stdout + "\n" + r.stderr)
    return V.load_json(os.path.join(V.OUT, f"v4_sigma_enum_{label}.json"))


def id_order_audit(files, ids_all, reg_orders, seed_order):
    idset = set(ids_all)
    rows = {"REGISTERED": 0, "SORTED": 0, "SEED": 0, "SINGLE": 0, "OTHER": 0}
    other = []

    def classify(seq, where):
        if len(seq) < 2:
            rows["SINGLE"] += 1
            return
        for ro in reg_orders:
            r = [x for x in ro if x in set(seq)]
            if r == seq:
                rows["REGISTERED"] += 1
                return
        if seq == sorted(seq):                       # lexicographic ID order (IDs are random, independent of sigma)
            rows["SORTED"] += 1
            return
        if seed_order is not None and [x for x in seed_order if x in set(seq)] == seq:
            rows["SEED"] += 1
            return
        rows["OTHER"] += 1
        other.append(where)

    def walk(o, path, fname):
        if isinstance(o, dict):
            seq = [k for k in o if k in idset]
            if seq:
                classify(seq, f"{fname}:{'/'.join(map(str, path))}(keys)")
            for k, v in o.items():
                walk(v, path + (k if k not in idset else "<ID>",), fname)
        elif isinstance(o, list):
            seq = []
            for x in o:
                if isinstance(x, str) and x in idset:
                    seq.append(x)
                elif isinstance(x, dict) and isinstance(x.get("id"), str) and x["id"] in idset:
                    seq.append(x["id"])
            if seq:
                classify(seq, f"{fname}:{'/'.join(map(str, path))}(list)")
            for i, v in enumerate(o):
                walk(v, path + (i,), fname)
    pat = re.compile("|".join(sorted(idset)))
    for p in files:
        b = V.read_bytes(p).decode("utf-8", errors="ignore")
        name = os.path.basename(p)
        try:
            walk(json.loads(b), (), name)
        except ValueError:
            seq = pat.findall(b)
            if seq:
                classify(seq, f"{name}(text)")
    return rows, other


def main():
    reg0 = V.sha_f(V.REG)
    pre, post = stage()
    res = dict(registration_sha256_start=reg0, staged_pre_verdict=sorted(os.listdir(os.path.join(pre, "publish"))) +
               sorted("analyst/" + f for f in os.listdir(os.path.join(pre, "analyst"))), post_verdict_publish=post)
    e1 = enum("run_pre_verdict", [pre])
    res["enum_pre_verdict"] = dict(n_public_files=e1["n_public_files"], n_hex_tokens=e1["n_public_hex_tokens"],
                                   n_pi=e1["n_pi_assignments"], n_kappa_joint=e1["n_kappa_joint"],
                                   matches=e1["public_matches_by_family"], total=e1["public_matches_total"],
                                   validation=e1["validation_unique_hits"])
    e2 = enum("run_return_public_post_verdict", [os.path.join(WS, "return", "public")])
    res["enum_post_verdict_return_public"] = dict(n_public_files=e2["n_public_files"], total=e2["public_matches_total"],
                                                  matches=e2["public_matches_by_family"])
    # ID-order audit
    D = V.load_json(os.path.join(INST, "public", "campaign_reblinded.json"))
    ids_all = sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")})
    reg_orders = [[p["id"] for p in j["pubs"]] for j in D["jobs"]]
    op = V.load_json(os.path.join(WS, "publish", "PUB_ORDER_B.opening.json"))
    po = D["job_b_pub_order"]
    mp = os.path.join(V.R6, po["module_file"])
    assert V.sha_f(mp) == po["module_sha256"]
    spec = importlib.util.spec_from_file_location("v9_pub_order", mp)
    PO = importlib.util.module_from_spec(spec)
    exec(compile(V.read_bytes(mp), mp, "exec"), PO.__dict__)
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    seed_ok = PO.commitment(op["seed"], b_ids) == po["commitment_sha256"]
    seed_order = list(PO.derive_order(op["seed"], b_ids)) if seed_ok else None
    sub = V.load_json(os.path.join(WS, "publish", "submission_B.json"))
    res["submission_order_equals_seed_order"] = seed_order is not None and list(sub["submitted_ids"]) == seed_order
    files = [os.path.join(INST, "INSTANCE.json")] + [os.path.join(INST, "public", f) for f in
                                                     sorted(os.listdir(os.path.join(INST, "public")))]
    for d in ("publish", "analyst"):
        files += [os.path.join(pre, d, f) for f in sorted(os.listdir(os.path.join(pre, d)))]
    rows, other = id_order_audit(files, ids_all, reg_orders, seed_order)
    res["id_order_audit"] = dict(n_files=len(files), counts=rows, other=other)
    res["ok"] = (e1["public_matches_total"] == 0 and e1["validation_unique_hits"] == {"M": 1, "S": 1, "P": 1} and
                 rows["OTHER"] == 0 and res["submission_order_equals_seed_order"])
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v9_runscan.json")
    print(json.dumps(res, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
