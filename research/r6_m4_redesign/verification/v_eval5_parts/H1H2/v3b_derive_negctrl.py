"""v3b_derive_negctrl.py -- negative controls for the REGISTERED derive_check.py (and my own I1 reconstruction) on
tampered COPIES of the throw-away instance (scratch, outside the repository).  Prints verdicts only.

N0  untouched copy                                   -> public PASS, psi+operator PASS
N1  one PUB's shots changed in D (INSTANCE sha fixed) -> public FAIL (disallowed difference)
N2  unsalted operator-manifest sha256 added to the reblinding block (the v1 leak) -> public FAIL
N3  one gate line of one operator circuit altered   -> operator FAIL
N4  bodies of two target circuits swapped (manifest rows and the salted manifest commitment re-made with the operator
    salt; D / INSTANCE / COMMITMENTS updated): still a valid label-invariant bijection -> public+psi+operator PASS, but
    sigma+operator FAIL (sigma no longer equals the circuit-derived keys): the final-verdict binding catches it.
N5  a new target ID replaced by an exposed v4.1 ID inside D (consistent sha) -> public FAIL (not fresh)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

PY = sys.executable
FID = re.compile(r"(?m)^// file id: ([A-Za-z0-9]+)$")


def dump_b(o):
    return (json.dumps(o, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def dc(inst, *modes):
    c = V.load_json(V.REG)
    tool = os.path.join(V.R6, c["reblind_derivation"]["check_file"])
    assert V.sha_f(tool) == c["reblind_derivation"]["check_sha256"]
    args = [PY, "-I", "-B", tool, "--instance", inst]
    for m in modes:
        args += ["--mode", m]
    r = subprocess.run(args, capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    falses = [ln.split(":")[0].strip() for ln in r.stdout.splitlines() if ln.strip().endswith(": False")]
    return dict(exit=r.returncode, verdict="PASS" if last.endswith("PASS") else ("FAIL" if last.endswith("FAIL") else
                                                                                   "ERROR"), false_checks=falses[:8],
                stderr_tail=r.stderr.strip().splitlines()[-1][:200] if r.stderr.strip() else "")


def fresh_copy(src, name):
    d = os.path.join(V.SCR, "negctrl", name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(src, d)
    return d


def rewrite_D(inst, D):
    b = dump_b(D)
    with open(os.path.join(inst, "public", "campaign_reblinded.json"), "wb") as fh:
        fh.write(b)
    ij = V.load_json(os.path.join(inst, "INSTANCE.json"))
    old = ij["derived_sha256"]
    ij["derived_sha256"] = V.sha_b(b)
    with open(os.path.join(inst, "INSTANCE.json"), "wb") as fh:
        fh.write(dump_b(ij))
    cp = os.path.join(inst, "public", "COMMITMENTS.txt")
    t = open(cp).read().replace(old, V.sha_b(b))
    with open(cp, "w") as fh:
        fh.write(t)


def main(src):
    reg0 = V.sha_f(V.REG)
    out = {}
    d = fresh_copy(src, "N0")
    out["N0_untouched"] = dict(public=dc(d), psi_operator=dc(d, "psi", "operator"))
    # N1
    d = fresh_copy(src, "N1")
    D = V.load_json(os.path.join(d, "public", "campaign_reblinded.json"))
    D["jobs"][1]["pubs"][0]["shots"] = 8191
    rewrite_D(d, D)
    out["N1_shots_changed"] = dict(public=dc(d))
    # N2
    d = fresh_copy(src, "N2")
    D = V.load_json(os.path.join(d, "public", "campaign_reblinded.json"))
    D["reblinding"]["operator_manifest_sha256"] = V.sha_f(os.path.join(d, "operator", "manifest.json"))
    rewrite_D(d, D)
    out["N2_unsalted_manifest_hash_added"] = dict(public=dc(d))
    # N3
    d = fresh_copy(src, "N3")
    man = V.load_json(os.path.join(d, "operator", "manifest.json"))
    row = next(r for r in man["circuits"] if r["role"] == "target")
    p = os.path.join(d, "operator", row["file"])
    os.chmod(p, 0o600)
    t = open(p).read()
    lines = t.splitlines(True)
    k = next(i for i, ln in enumerate(lines) if ln.startswith("cz ") or ln.startswith("rz(") or ln.startswith("sx "))
    lines[k] = lines[k].replace("cz ", "cx ", 1) if lines[k].startswith("cz ") else "x " + lines[k].split(" ", 1)[1]
    with open(p, "w") as fh:
        fh.write("".join(lines))
    out["N3_circuit_line_altered"] = dict(public=dc(d), operator=dc(d, "operator"))
    # N4
    d = fresh_copy(src, "N4")
    mp_ = os.path.join(d, "operator", "manifest.json")
    man_raw = V.read_bytes(mp_)
    man = json.loads(man_raw)
    tg = [r for r in man["circuits"] if r["role"] == "target"][:2]
    texts = {r["id"]: open(os.path.join(d, "operator", r["file"])).read() for r in tg}
    a, b = tg[0]["id"], tg[1]["id"]
    new_a = FID.sub(f"// file id: {a}", texts[b])
    new_b = FID.sub(f"// file id: {b}", texts[a])
    for rid, nt in ((a, new_a), (b, new_b)):
        with open(os.path.join(d, "operator", "circuits", f"{rid}.qasm"), "w") as fh:
            fh.write(nt)
    for r in man["circuits"]:
        if r["id"] == a:
            r["sha256"] = V.sha_b(new_a.encode())
        if r["id"] == b:
            r["sha256"] = V.sha_b(new_b.encode())
    mb = dump_b(man)
    with open(mp_, "wb") as fh:
        fh.write(mb)
    sec = V.load_json(os.path.join(d, "operator", "manifest_secret.json"))
    com = hashlib.sha256(sec["tag"].encode() + bytes.fromhex(sec["salt_hex"]) + mb).hexdigest()
    D = V.load_json(os.path.join(d, "public", "campaign_reblinded.json"))
    oldcom = D["reblinding"]["operator_manifest_commitment_sha256"]
    D["reblinding"]["operator_manifest_commitment_sha256"] = com
    cp = os.path.join(d, "public", "COMMITMENTS.txt")
    t = open(cp).read().replace(oldcom, com)
    with open(cp, "w") as fh:
        fh.write(t)
    rewrite_D(d, D)
    out["N4_two_target_bodies_swapped"] = dict(public=dc(d), psi_operator=dc(d, "psi", "operator"),
                                               sigma_operator_THROWAWAY=dc(d, "sigma", "operator"))
    # N5
    d = fresh_copy(src, "N5")
    F = V.load_json(V.REG)
    old_t = sorted({p["id"] for j in F["jobs"] for p in j["pubs"] if p["role"] == "target"})
    D = V.load_json(os.path.join(d, "public", "campaign_reblinded.json"))
    new_t = sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == "target"})
    for j in D["jobs"]:
        for p in j["pubs"]:
            if p["id"] == new_t[0]:
                p["id"] = old_t[0]
    rewrite_D(d, D)
    out["N5_exposed_id_reused"] = dict(public=dc(d))
    exp = {"N0_untouched": {"public": "PASS", "psi_operator": "PASS"},
           "N1_shots_changed": {"public": "FAIL"},
           "N2_unsalted_manifest_hash_added": {"public": "FAIL"},
           "N3_circuit_line_altered": {"operator": "FAIL"},
           "N4_two_target_bodies_swapped": {"public": "PASS", "psi_operator": "PASS", "sigma_operator_THROWAWAY": "FAIL"},
           "N5_exposed_id_reused": {"public": "FAIL"}}
    ok = all(out[k][m]["verdict"] == v for k, e in exp.items() for m, v in e.items())
    res = dict(registration_sha256_start=reg0, results=out, expected=exp, all_as_expected=ok,
               registration_sha256_end=V.sha_f(V.REG))
    pth, s = V.dump(res, "v3b_derive_negctrl.json")
    print(json.dumps(res, indent=1))
    print("->", pth, s)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
