"""f5_leakscan.py -- pinned leak scanner (w10_tools/leakscan.py, sha256 = the frozen registration's pin) over every
public / analyst file of campaign v4.1.

Scanned: the whole w13_campaign_v4_1 tree (registration, allow-list, revision log, sha256 file, freeze outputs and the
three other parts' public files; paths with a referee_sealed component are skipped by the scanner itself) and the
analyst allow-list members that live outside it (w10 analyst files, w11 analyst view).  Referee input (read only): the
X1 sealed ID -> key map.  The sealed Job B order seed lives outside the repository and is not scanned (it holds no ID).
Output: freeze/out/f5_leakscan.json (scanner report: paths, leak types and counts only) + summary.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f5_leakscan.py
"""
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    t0 = time.time()
    reg = F.loadj(F.REG_PATH)
    scanner = F.ab("w10_tools/leakscan.py")
    assert F.sha256_file(scanner) == reg["pins"]["w10_tools/leakscan.py"]
    targets = [F.W13] + [F.ab(p) for p in ("w10_tools/analyst/analyst.py", "w10_tools/analyst/rule_s_v3.py",
                                            "w10_tools/analyst/prereg_rule_s_v3.json",
                                            "w11_campaign_v4/analyst_view.json")]
    rep = os.path.join(F.OUT, "f5_leakscan_report.json")
    r = subprocess.run([F.PY, "-I", "-B", scanner, "--sealed", F.ab(F.SEALED_KEYS_REL), "--rel-to", F.R6,
                        "--json", rep] + targets, capture_output=True, text=True, timeout=900)
    report = F.loadj(rep) if os.path.exists(rep) else {}
    summ = {k: report.get(k) for k in ("n_files_scanned", "n_findings", "by_type", "files_flagged",
                                         "skipped_sealed_or_large", "n_ids_in_sealed", "n_keyed")}
    out = dict(scanner_sha256=reg["pins"]["w10_tools/leakscan.py"], exit=r.returncode, summary=summ,
               targets=[F.rel(p) for p in targets], sec=round(time.time() - t0, 1))
    F.dumpj(out, os.path.join(F.OUT, "f5_leakscan.json"))
    print(json.dumps(out, indent=1, default=F._jd))
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
