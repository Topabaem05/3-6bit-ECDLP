"""p0_provenance.py -- fix_sigma (w15 campaign v4.3, FIXER sigma): provenance of the base copy.

Records, for every file copied into fix_sigma/base/, its source path in w14_campaign_v4_2 and both sha256 values, and
checks every copied chain / rule file against the FROZEN v4.2 registration pins (campaign_v4_2.json, sha256
6a727dda...6df3).  Read only on w14 (nothing there is modified).  Prints counts only.

  $PY -I -B tests/p0_provenance.py --out out/p0_provenance.json
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.dirname(HERE)
R6 = os.path.abspath(os.path.join(FS, "..", ".."))
W14 = os.path.join(R6, "w14_campaign_v4_2")
FROZEN_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
THEOREM_SHA = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    reg_p = os.path.join(W14, "campaign_v4_2.json")
    assert sha(reg_p) == FROZEN_SHA, "frozen registration sha256 changed"
    F = json.load(open(reg_p))
    pins = F["pins"]
    base = os.path.join(FS, "base")
    rows = []
    for dp, _dn, fs in os.walk(base):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, base)
            if rel == "campaign_v4_2.json":
                src = os.path.join(W14, "campaign_v4_2.json")
            elif rel == "THEOREM_v4_2.md.readonly_copy":
                src = os.path.join(W14, "theory", "THEOREM_v4_2.md")
            elif rel == "t_sigma_leak_enum.py":
                src = os.path.join(W14, "integrate", "tools", "t_sigma_leak_enum.py")
            else:
                src = os.path.join(W14, "integrate", rel)
            src_rel = os.path.relpath(src, R6)
            s_copy, s_src = sha(p), sha(src)
            rows.append(dict(copy=os.path.relpath(p, R6), source=src_rel, sha256=s_copy, equal_to_source=s_copy == s_src,
                             registration_pin=pins.get(src_rel),
                             equal_to_registration_pin=(None if src_rel not in pins else pins[src_rel] == s_copy)))
    out = dict(format="w15-fix-sigma-provenance/1", frozen_registration=dict(file="w14_campaign_v4_2/campaign_v4_2.json",
                                                                            sha256=FROZEN_SHA),
               theory_supplement=dict(file="w14_campaign_v4_2/theory/THEOREM_v4_2.md", sha256=THEOREM_SHA,
                                      sha256_now=sha(os.path.join(W14, "theory", "THEOREM_v4_2.md"))),
               n_files=len(rows), n_equal_to_source=sum(r["equal_to_source"] for r in rows),
               n_pinned=sum(r["registration_pin"] is not None for r in rows),
               n_equal_to_pin=sum(bool(r["equal_to_registration_pin"]) for r in rows),
               not_pinned=[r["source"] for r in rows if r["registration_pin"] is None],
               files=rows)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "files"}, indent=1))
    return 0 if out["n_equal_to_source"] == out["n_files"] and out["n_equal_to_pin"] == out["n_pinned"] else 1


if __name__ == "__main__":
    sys.exit(main())
