"""fs_lib.py -- TRACK F-B frontier under the r = 11 hardware standard (r8_followup/frontier_std).  Shared helpers.

Simulation only.  Nothing is submitted to IBM.  Upstream code is imported READ-ONLY (bytecode writing disabled; every
upstream file's sha256 is recorded by t0_selftest.py into out/t0_provenance.json):
  frontier_curves/fc_sim.py, fc_lib.py     n-qubit branch density-matrix simulator + proxy circuits (FR-C)
  r1_qasm_audit/dmsim.py, r1lib.py         superoperator helpers (imported by fc_sim)
  r6_m4_redesign/w9_rules3/rule_s_v3.py    frozen rule S v3 (r = 11 reference for the generalised rule)
  r6_m4_redesign/w13_campaign_v4_1/...     campaign v4.1 registration (read), kfg_v41.py (r = 11 reference)
This track never opens a referee_sealed/ directory and never writes a file-ID -> key mapping.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R8 = os.path.dirname(HERE)
RESEARCH = os.path.dirname(R8)
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
FC = os.path.join(R8, "frontier_curves")
FSTAT = os.path.join(R8, "frontier_stats")
W9 = os.path.join(R6, "w9_rules3")
W13P = os.path.join(R6, "w13_campaign_v4_1", "protocol")
CAMPAIGN_V41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
CAMPAIGN_V41_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
OUT = os.path.join(HERE, "out")
LAWS = os.path.join(OUT, "laws")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

for _p in (FC,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

UPSTREAM = {
    "fc_sim": os.path.join(FC, "fc_sim.py"),
    "fc_lib": os.path.join(FC, "fc_lib.py"),
    "fc_rules": os.path.join(FC, "fc_rules.py"),
    "dmsim": os.path.join(RESEARCH, "r1_qasm_audit", "dmsim.py"),
    "r1lib": os.path.join(RESEARCH, "r1_qasm_audit", "r1lib.py"),
    "rule_s_v3": os.path.join(W9, "rule_s_v3.py"),
    "prereg_rule_s_v3": os.path.join(W9, "prereg_rule_s_v3.json"),
    "kfg_v41": os.path.join(W13P, "kfg_v41.py"),
    "campaign_v4_1": CAMPAIGN_V41,
    "rule_sr": os.path.join(FSTAT, "rule_sr.py"),
    "s6a_proxy_calib": os.path.join(FC, "out", "s6a_proxy_calib.json"),
    "s1_catalog": os.path.join(FC, "out", "s1_catalog.json"),
    "laws_dmsim_r11": os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"),
}


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def provenance():
    return {k: dict(path=os.path.relpath(v, RESEARCH), sha256=sha256_file(v)) for k, v in UPSTREAM.items()
            if os.path.exists(v)}


def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        x = float(o)
        return None if x != x else x
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)


def _clean(o):
    if isinstance(o, float):
        if o != o:
            return None
        if o in (math.inf, -math.inf):
            return "inf" if o > 0 else "-inf"
        return o
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(_clean(json.loads(json.dumps(obj, default=_jd))), fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def limit_threads(n=1):
    for v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS",
              "MKL_NUM_THREADS"):
        os.environ[v] = str(n)


# ============================================================================ campaign v4.1 (r = 11) reference
def load_campaign_v41():
    s = sha256_file(CAMPAIGN_V41)
    if s != CAMPAIGN_V41_SHA:
        raise RuntimeError(f"campaign_v4_1.json sha256 {s} != registered {CAMPAIGN_V41_SHA}")
    return loadj(CAMPAIGN_V41)


# ============================================================================ design table (FR-C inputs)
# B_opt: W1a-level optimistic block CZ (FR-C s7: B_cons / 3.14, x 1.04 common-placement factor); B_cons: verified
# FR-C s4 pipeline blocks (upper bound).  Totals reproduce FR-C s7 ("총 CZ" 388 / 884 / 1,346 / 2,114).
DESIGNS = {
    13: dict(L=4, cfg=(4, 4), B_opt=80.5, B_cons=243.0),
    17: dict(L=5, cfg=(4, 4), B_opt=201.0, B_cons=606.0),
    19: dict(L=5, cfg=(4, 4), B_opt=316.25, B_cons=955.0),
    23: dict(L=5, cfg=(5, 5), B_opt=353.6, B_cons=1068.0),
    11: dict(L=4, cfg=(4, 4), B_opt=63.0, B_cons=None),
}
LAYS = {4: dict(n=5, edges=[(0, 1), (1, 2), (1, 3), (3, 4)], ctrl=1, reg=[0, 2, 3, 4]),
        5: dict(n=6, edges=[(0, 3), (0, 4), (1, 4), (1, 5), (2, 4)], ctrl=4, reg=[0, 1, 2, 3, 5])}
ONEQ = 2.2


def stage_budgets(r, ma, mb, B):
    """H-direct-like stage CZ budgets (FR-C s6b/s6c): a-stages R-variant, b-stages full-domain blocks B."""
    L = (r - 1).bit_length()
    if L == 4:
        a = [4, 9, 20, 33][:ma]
    else:
        a = [4, 10, 22, 45, 0.75 * B][:ma]
    return a + [B] * mb


def kappas():
    js = loadj(UPSTREAM["s6a_proxy_calib"])
    return {st: js["fitted"][f"H-direct|{st}"]["kappa_mean"] for st in ("K-median", "K-good")}


def curve_of(r):
    import fc_lib as F
    if r == 11:
        return F.Curve(7, 2, 6, (1, 3))
    c = loadj(UPSTREAM["s1_catalog"])["canonical"][str(r)]
    return F.Curve(c["p"], c["a"], c["b"], tuple(c["G"]))


def setting_params(name, scale):
    """SPEC section 6 settings (fc_sim.SETTINGS), x scale as REPORT 0.3: e1, e2, e_ro x f; T1, T2 / f."""
    import fc_sim as S
    s = dict(S.SETTINGS[name])
    f = float(scale)
    for k in ("e1", "e2", "e_ro"):
        s[k] *= f
    s["T1"] /= f
    s["T2"] /= f
    return s


def law_key(r, cfg, setting, scale, B, d):
    """d: key 1..r-1 or 'KF'."""
    return f"r{r}|{cfg[0]},{cfg[1]}|{setting}|x{scale:g}|B{B:g}|{d}"
