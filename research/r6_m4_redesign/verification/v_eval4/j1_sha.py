"""J1 (judge V-eval4): every part used the same campaign_v4_1.json sha256 as the file on disk.

Reads only the parts' own result files (v_eval4_parts/H*/) and the registration.  Writes out/j1_sha.json.
No file ID, no key.
"""
import glob
import hashlib
import json
import os
import re
import sys
import time

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PARTS = os.path.join(ROOT, "verification/v_eval4_parts")
REG = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1.json")
PUB = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1.sha256")
REV = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1_revisions.json")
OUT = os.path.join(ROOT, "verification/v_eval4/out/j1_sha.json")
HEX = re.compile(r"\b[0-9a-f]{64}\b")
KNOWN_OTHER_REG = {  # earlier registrations (not v4.1)
    "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a": "v4 rev 1",
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def get(d, path):
    for k in path:
        if isinstance(d, list):
            d = d[int(k)]
        else:
            d = d[k]
    return d


def main():
    disk = sha(REG)
    pub = open(PUB).read().split()[0]
    rev = json.load(open(REV))
    fields = {
        "H1": [("results.json", ["reg_sha256_start"]), ("results.json", ["reg_sha256_end"]),
               ("results.json", ["campaign_sha"])],
        "H2": [("results.json", ["registration", "sha256_start"]), ("results.json", ["registration", "sha256_end"]),
               ("sha256_start.txt", None), ("sha256_end.txt", None)],
        "H3": [("results.json", ["campaign_sha256_start"]), ("results.json", ["campaign_sha256_end"])],
        "H4": [("results.json", ["registration_sha256_start"]), ("results.json", ["registration_sha256_end"])],
        "H5": [("results.json", ["registration", "sha256_start"]), ("results.json", ["registration", "sha256_end"])],
        "H6": [("results.json", ["campaign_v4_1_sha256", "start", "campaign_v4_1_sha256_start"]),
               ("results.json", ["campaign_v4_1_sha256", "run_start"]),
               ("results.json", ["campaign_v4_1_sha256", "run_end"]),
               ("results.json", ["campaign_v4_1_sha256", "report"]),
               ("results.json", ["campaign_v4_1_sha256", "published"])],
        "H8": [("results.json", ["registration", "sha256_start"]), ("results.json", ["registration", "sha256_end"]),
               ("results.json", ["registration_sha256_start_end", "0"]),
               ("results.json", ["registration_sha256_start_end", "1"])],
    }
    parts = {}
    all_ok = True
    for part, fl in fields.items():
        rec = []
        for fn, path in fl:
            p = os.path.join(PARTS, part, fn)
            if path is None:
                v = open(p).read().split()[0]
            else:
                v = get(json.load(open(p)), path)
            ok = (v == disk)
            all_ok &= ok
            rec.append({"file": fn, "field": "/".join(path) if path else "(first token)", "value": v, "equal_disk": ok})
        # every 64-hex token in the part's RESULTS.md / results.json that names a registration
        text_hits = {}
        for fn in ("RESULTS.md", "results.json"):
            p = os.path.join(PARTS, part, fn)
            if os.path.exists(p):
                for h in HEX.findall(open(p, encoding="utf-8", errors="replace").read()):
                    if h == disk or h in KNOWN_OTHER_REG:
                        text_hits[h[:8]] = text_hits.get(h[:8], 0) + 1
        # verdict field
        r = json.load(open(os.path.join(PARTS, part, "results.json")))
        verdict = r.get("verdict")
        if isinstance(verdict, dict):
            verdict = verdict.get(part, verdict)
        parts[part] = {"recorded": rec, "all_equal_disk": all(x["equal_disk"] for x in rec),
                       "registration_hex_tokens_in_reports": text_hits, "verdict_field": verdict}
    # H2 verdict is in RESULTS.md only (results.json has no verdict key)
    h2md = open(os.path.join(PARTS, "H2/RESULTS.md"), encoding="utf-8").read()
    parts["H2"]["verdict_field"] = "MET (from RESULTS.md table)" if "**H2 등록(v4.1)** | **MET**" in h2md else "NOT FOUND"
    res = {
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "disk_sha256": disk,
        "published_sha256_file": pub,
        "published_equal_disk": pub == disk,
        "revisions_latest_new_sha256": rev[-1]["new_sha256"],
        "revisions_latest_equal_disk": rev[-1]["new_sha256"] == disk,
        "revisions_base_old_sha256": rev[-1]["old_sha256"],
        "parts": parts,
        "parts_present": sorted(os.path.basename(p) for p in glob.glob(os.path.join(PARTS, "H*"))),
        "all_recorded_equal_disk": all_ok,
    }
    json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ("time_utc", "disk_sha256", "published_equal_disk",
                                          "revisions_latest_equal_disk", "parts_present",
                                          "all_recorded_equal_disk")}, indent=1))
    for p, v in parts.items():
        print(p, v["all_equal_disk"], len(v["recorded"]), v["registration_hex_tokens_in_reports"], str(v["verdict_field"])[:80])
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
