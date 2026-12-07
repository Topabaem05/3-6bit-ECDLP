"""p0_setup.py -- FIXER probe (w15 v4.3): own copy of the pinned v4.2 chain + rule and the frozen registration.

Copies (read-only sources, never modified):
  w14_campaign_v4_2/integrate/chain  -> base/chain   (guide, protocol42, draft, secrets = tools only, no seal)
  w14_campaign_v4_2/integrate/rule   -> base/rule
  w14_campaign_v4_2/campaign_v4_2.json -> base/campaign_v4_2.json (must be 6a727dda...6df3)
  verification/v_eval5_parts/H3H5/{h3h5lib.py, engine.py, laws/laws_own.npz} -> sim/vendor_h3h5/ (V-eval5 engine,
      cross-checked there against the pinned modules; laws indexed by key / role only, no file ID)
Every copied file: source path, sha256 at the source, sha256 of the copy (must be equal), and, for chain / rule
files, whether the registration pins it and whether the pin matches.  __pycache__ / *.pyc are never copied.
Output: PROVENANCE_COPY.json
Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B p0_setup.py
"""
import datetime
import hashlib
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))
W14 = os.path.join(R6, "w14_campaign_v4_2")
REG = os.path.join(W14, "campaign_v4_2.json")
REG_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
H3H5 = os.path.join(R6, "verification", "v_eval5_parts", "H3H5")


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def copy_tree(src, dst, rows, pins, rel_prefix):
    for root, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            if f.endswith((".pyc", ".pyo")):
                continue
            s = os.path.join(root, f)
            rel = os.path.relpath(s, src)
            d = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            reg_rel = f"{rel_prefix}/{rel}"
            rows.append(dict(source=os.path.relpath(s, R6), copy=os.path.relpath(d, HERE), sha256_source=sha(s),
                             sha256_copy=sha(d), pinned=reg_rel in pins,
                             pin_matches=(pins.get(reg_rel) == sha(s)) if reg_rel in pins else None))


def main():
    t0 = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reg_sha = sha(REG)
    if reg_sha != REG_SHA:
        raise SystemExit(f"registration sha256 {reg_sha} != {REG_SHA}")
    reg = json.load(open(REG))
    pins = reg["pins"]
    rows = []
    for part in ("chain", "rule"):
        dst = os.path.join(HERE, "base", part)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        copy_tree(os.path.join(W14, "integrate", part), dst, rows, pins, f"w14_campaign_v4_2/integrate/{part}")
    shutil.copy2(REG, os.path.join(HERE, "base", "campaign_v4_2.json"))
    rows.append(dict(source=os.path.relpath(REG, R6), copy="base/campaign_v4_2.json", sha256_source=reg_sha,
                     sha256_copy=sha(os.path.join(HERE, "base", "campaign_v4_2.json")), pinned=None, pin_matches=None))
    vd = os.path.join(HERE, "sim", "vendor_h3h5")
    os.makedirs(os.path.join(vd, "laws"), exist_ok=True)
    for rel in ("h3h5lib.py", "engine.py", "laws/laws_own.npz", "s1_laws.py", "out/s1_laws.json"):
        s = os.path.join(H3H5, rel)
        d = os.path.join(vd, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
        rows.append(dict(source=os.path.relpath(s, R6), copy=os.path.relpath(d, HERE), sha256_source=sha(s),
                         sha256_copy=sha(d), pinned=None, pin_matches=None))
    bad = [r for r in rows if r["sha256_source"] != r["sha256_copy"] or r["pin_matches"] is False]
    out = dict(step="p0_setup", time_utc=t0, registration=dict(file=os.path.relpath(REG, R6), sha256=reg_sha),
               theory_supplement_sha256=sha(os.path.join(W14, "theory", "THEOREM_v4_2.md")),
               n_files=len(rows), n_problems=len(bad), problems=bad,
               chain_rule_files_pinned=sum(1 for r in rows if r["pinned"]),
               chain_rule_files_not_pinned=[r["source"] for r in rows if r["pinned"] is False],
               files=rows,
               note="read-only copies; sources in w14 and verification/ were not modified; no __pycache__ / .pyc "
                    "copied; chain/secrets holds the re-blind TOOLS only (no sealed map)")
    with open(os.path.join(HERE, "PROVENANCE_COPY.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(json.dumps({k: out[k] for k in ("registration", "theory_supplement_sha256", "n_files", "n_problems",
                                          "chain_rule_files_pinned", "chain_rule_files_not_pinned")}, indent=1))


if __name__ == "__main__":
    main()
