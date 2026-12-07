"""commitment.py -- recompute the analyst's decode commitment (frozen w10_tools/analyst/analyst.py, analyze_job).

commitment = sha256(canonical({job, campaign_sha256, tables: {id: core fields}, canary: {cal id: canary_ok}, flags}))
canonical = json.dumps(sort_keys=True, separators=(",", ":")).  Decode files are written by the frozen analyst with
json.dump (floats as repr), so the recomputation from the decode file is exact.  Standard library only.
"""
from __future__ import annotations

import hashlib
import json

CORE_FIELDS = ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI", "pair_margin", "indep_margin")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def recompute_commitment(decode):
    core = {c: {k: t.get(k) for k in CORE_FIELDS} for c, t in decode["tables"].items()}
    return hashlib.sha256(canonical(dict(job=decode["job"], campaign_sha256=decode["inputs"]["campaign_sha256"],
                                         tables=core,
                                         canary={c: v["canary_ok"] for c, v in decode.get("calibration", {}).items()},
                                         flags=decode["job_flags"]))).hexdigest()
