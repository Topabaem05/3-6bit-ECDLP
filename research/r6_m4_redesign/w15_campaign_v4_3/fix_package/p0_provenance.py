"""p0_provenance.py -- FIXER package (M4H v4.3, decision H-D8 item 4): provenance of the working copy.

Records sha256 of every source file in w14_campaign_v4_2/integrate/{chain,rule} and the frozen registration, the copy
under fix_package/copy_v42/, and checks each pinned file against campaign_v4_2.json pins.  Read-only on w14.
Usage: python -I -B p0_provenance.py --out PROVENANCE_COPY_V42.json
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))
W14 = os.path.join(R6, "w14_campaign_v4_2")
REG = os.path.join(W14, "campaign_v4_2.json")
WANT_REG = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    reg_sha = sha(REG)
    camp = json.load(open(REG))
    pins = camp["pins"]
    rows = []
    pairs = []
    for sub, dst in (("integrate/chain", "copy_v42/chain"), ("integrate/rule", "copy_v42/rule")):
        src_root = os.path.join(W14, sub)
        for dp, dn, fs in os.walk(src_root):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if f.endswith(".pyc"):
                    continue
                s = os.path.join(dp, f)
                rel = os.path.relpath(s, src_root)
                d = os.path.join(HERE, dst, rel)
                if sub == "integrate/rule" and f not in ("RULE_V42_NOTE.md", "rule_v42_extras.py"):
                    continue
                pairs.append((s, d))
    for s, d in pairs:
        key = os.path.relpath(s, R6)
        row = dict(source=key, source_sha256=sha(s), copy=os.path.relpath(d, HERE),
                   copy_sha256=sha(d) if os.path.exists(d) else None, pin=pins.get(key))
        row["copy_equal"] = row["copy_sha256"] == row["source_sha256"]
        row["pinned_and_equal"] = None if row["pin"] is None else row["pin"] == row["source_sha256"]
        rows.append(row)
    for f in ("campaign_v4_2.json", "campaign_v4_2.sha256"):
        s, d = os.path.join(W14, f), os.path.join(HERE, "copy_v42", f)
        rows.append(dict(source=os.path.relpath(s, R6), source_sha256=sha(s), copy=os.path.relpath(d, HERE),
                         copy_sha256=sha(d), copy_equal=sha(s) == sha(d), pin=None, pinned_and_equal=None))
    chain_pins = sorted(k for k in pins if k.startswith("w14_campaign_v4_2/integrate/"))
    copied = {r["source"] for r in rows}
    out = dict(format="fix-package-provenance/1", registration=os.path.relpath(REG, R6), registration_sha256=reg_sha,
               registration_sha256_expected=WANT_REG, registration_ok=reg_sha == WANT_REG,
               n_files=len(rows), all_copies_equal=all(r["copy_equal"] for r in rows),
               n_pinned=sum(1 for r in rows if r["pin"] is not None),
               all_pinned_equal=all(r["pinned_and_equal"] in (None, True) for r in rows),
               chain_and_rule_pins=len(chain_pins), pins_not_copied=sorted(set(chain_pins) - copied),
               unpinned_copied=sorted(r["source"] for r in rows if r["pin"] is None and r["source"].startswith(
                   "w14_campaign_v4_2/integrate/")),
               files=rows)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "files"}, indent=1))
    return 0 if out["registration_ok"] and out["all_copies_equal"] and out["all_pinned_equal"] and \
        not out["pins_not_copied"] else 1


if __name__ == "__main__":
    sys.exit(main())
