"""caps_common.py -- shared definitions of PART caps (campaign v4.2 DRAFT, decision H-D7 item 2).  Arithmetic only.

Job list of one campaign attempt, in order:  P1 -> [P1b] -> [P2] -> PRE -> A -> B   (P1b, P2 optional probes).
  probes   : w13 package guide section 3.2 / ref/hwlib.py PROBE_JOBS (1-qubit probe circuits, R5 20 / 30 us)
  PRE      : registration calibration_prejob (KF0, CALZ, CALT, CALZXT x 2,048; KF0 at the H-direct duration, CAL* at
             the CAL duration, as the registered pre-job cost)
  A, B     : registration jobs (unchanged PUB and shot lists; only max_execution_time changes)
Variants (H-D7 item 2):
  S  strict : probes + PRE + A + B inside the 480 s hard budget on every allowed path
  P  partial: PRE + A + B inside 480 s; probes counted separately against the 600 s / 28-day allowance
Caps rule (registered rule of v4 rev 1 / v4.1, extended): the fixed-cap jobs (probes, PRE) are reserved first with
  reserve_j = max(cap_j, ceil(pessimistic per-PUB R5 cost_j)); the rest of (limit - safety) is shared by A and B with
  one per-shot break-even c*:  c* = (limit - safety - sum reserve_fixed - 5 n_PUB(A,B)) / shots(A,B),
  cap_j = floor(5 n_PUB_j + shots_j c*)   (j = A, B; pessimistic overhead 5 s per PUB).
Nothing here submits anything to IBM or needs credentials.
"""
import hashlib
import json
import math
import os
import re
import sys
from fractions import Fraction as F

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "out")
REG = "w13_campaign_v4_1/campaign_v4_1.json"
REG_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
HWLIB = "w13_campaign_v4_1/package/guide/ref/hwlib.py"

sys.path.insert(0, os.path.join(HERE, "vendor"))
import budget_w10 as BW  # noqa: E402  (byte copy of the pinned w10_tools/budget/budget.py, see vendor/PROVENANCE.json)

PRE_CAP_S = 35            # V-eval4 condition C7 / H-D7 item 2
P1_CAP_S = 21             # 20 s in the package; 21 s is the smallest cap with P1 break-even >= 1.5 ms (see c1)
P1B_CAP_S = 10
P2_CAP_S = 3              # by design below its cost (F12 cap-honour test)
P2_SHOTS = 16384
HONOUR_TOL_P2_S = 1.0     # F12: cut and usage <= cap + 1 s
THRESH_MS = 1.5           # H-D7 / task: choose S iff its c* >= 1.5 ms per shot
R5_RECORD_MS = (1.03, 1.28)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_registration():
    p = os.path.join(R6, REG)
    s = sha(p)
    if s != REG_SHA:
        raise SystemExit(f"registration sha256 mismatch: {s}")
    with open(p) as fh:
        return json.load(fh), s


def check_probe_source():
    """The probe definitions below are copied by hand from hwlib.py; check that the source still says the same."""
    txt = open(os.path.join(R6, HWLIB)).read()
    need = ['"P1": ([("PRB_ALIGN", 2048), ("PRB_PAT", 512), ("PRB_PATC", 1024)], {})',
            '"P1b": ([("PRB_MEMORY", 2048)], {"init_qubits": False})',
            '"P2": ([("PRB_ALIGN", None)], {})',
            '"probe": {"P1_cap_s": 20, "P1b_cap_s": 10, "P2_cap_s": 3, "P2_shots": 16384',
            'r5_cost(shots_by_pub, 20.0, 2.0, 250e-6, False)', 'r5_cost(shots_by_pub, 30.0, 5.0, 500e-6, True)']
    miss = [n for n in need if n not in txt]
    if miss:
        raise SystemExit(f"hwlib.py probe definitions changed: {miss}")
    return dict(file=HWLIB, sha256=sha(os.path.join(R6, HWLIB)), checked_strings=len(need))


def probe_jobs(p1_cap=P1_CAP_S):
    pr = lambda i, s: dict(id=i, role="probe", shots=s)  # noqa: E731
    return [dict(name="P1", kind="probe", optional=False, max_execution_time_s=p1_cap,
                 pubs=[pr("PRB_ALIGN", 2048), pr("PRB_PAT", 512), pr("PRB_PATC", 1024)]),
            dict(name="P1b", kind="probe", optional=True, max_execution_time_s=P1B_CAP_S,
                 pubs=[pr("PRB_MEMORY", 2048)]),
            dict(name="P2", kind="probe_cap_honour", optional=True, max_execution_time_s=P2_CAP_S,
                 pubs=[pr("PRB_ALIGN", P2_SHOTS)])]


def prejob(reg):
    blk = reg["calibration_prejob"]
    return dict(name="PRE", kind="prejob", optional=False, max_execution_time_s=PRE_CAP_S,
                pubs=[dict(id=p["id"], role="prejob", shots=int(p["shots"])) for p in blk["pubs"]])


def durations_by_id(reg):
    d = reg["budget"]["durations_us"]
    out = {i: dict(base=20.0, pess=30.0) for i in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC", "PRB_MEMORY")}
    out["KF0"] = dict(d["target"])
    for i in ("CALZ", "CALT", "CALZXT"):
        out[i] = dict(d["cal"])
    return out


def campaign_jobs(reg):
    return [dict(name=j["name"], kind=j["kind"], optional=False, pubs=[dict(p) for p in j["pubs"]],
                 registered_v41_cap_s=j["max_execution_time_s"]) for j in reg["jobs"]]


def synth(reg, jobs, limit):
    """In-memory campaign dict for the pinned budget functions (NOT a registration): jobs chained by 'after'."""
    js = []
    for i, j in enumerate(jobs):
        jj = dict(name=j["name"], kind=j["kind"], pubs=j["pubs"], max_execution_time_s=int(j["max_execution_time_s"]))
        if i:
            jj["after"] = dict(job=jobs[i - 1]["name"], decision="continue")
        js.append(jj)
    b = json.loads(json.dumps(reg["budget"]))
    b["limit_s"] = float(limit)
    b["durations_us_by_id"] = durations_by_id(reg)
    return dict(_note="SYNTHETIC campaign dict for arithmetic only; NOT a registration", jobs=js, budget=b)


def job_cost(reg, job, variant, mode):
    c = dict(budget=dict(reg["budget"], durations_us_by_id=durations_by_id(reg)))
    return BW.job_cost(c, job, variant, mode)


def pess_pub_cost(reg, job):
    return job_cost(reg, job, "pess", "per_pub")


def reserve(reg, job):
    """Hard-budget reserve of a fixed-cap job: its cap, or its pessimistic per-PUB R5 cost if larger (P2)."""
    return max(int(job["max_execution_time_s"]), int(math.ceil(pess_pub_cost(reg, job) - 1e-12)))


def frac_cost_pess_pub(reg, job):
    """Exact rational pessimistic per-PUB R5 cost (independent of the pinned code)."""
    b = reg["budget"]
    m = b["models"]["pess"]
    dur = durations_by_id(reg)
    tot = F(str(m["overhead_s"])) * len(job["pubs"])
    for p in job["pubs"]:
        d = dur[p["id"]]["pess"] if p["id"] in dur else b["durations_us"][p["role"]]["pess"]
        tot += int(p["shots"]) * (F(str(m["rep_delay_s"])) + F(str(d)) / 10**6)
    return tot


def shots(job):
    return sum(int(p["shots"]) for p in job["pubs"])


def build_variant(reg, variant, p1_cap=P1_CAP_S, probes_allowed=("P1", "P1b", "P2"), repeat_pre=False):
    """Return the ordered job list (with caps) of the variant, the reserves, the L-counted set and the c* data.
    repeat_pre: sensitivity only -- reserve one repeated pre-job (PRE2, same PUBs and cap) inside the 480 s."""
    limit = F(str(reg["budget"]["limit_s"]))
    safety = F(str(reg["constants"]["caps_safety_s"]))
    ov = F(str(reg["budget"]["models"]["pess"]["overhead_s"]))
    probes = [j for j in probe_jobs(p1_cap) if j["name"] in probes_allowed]
    pre = prejob(reg)
    pres = [pre]
    if repeat_pre:
        pre2 = prejob(reg)
        pre2["name"] = "PRE2"
        pres.append(pre2)
    A, B = campaign_jobs(reg)
    fixed_in_L = (probes if variant == "S" else []) + pres
    res_fixed = sum(reserve(reg, j) for j in fixed_in_L)
    n_ab = len(A["pubs"]) + len(B["pubs"])
    s_ab = shots(A) + shots(B)
    cstar = (limit - safety - res_fixed - ov * n_ab) / s_ab          # exact rational, seconds per shot
    for j in (A, B):
        j["max_execution_time_s"] = int(math.floor(ov * len(j["pubs"]) + shots(j) * cstar))
    jobs = probes + pres + [A, B]
    for j in jobs:
        j["reserve_s"] = reserve(reg, j) if j["name"] not in ("A", "B") else int(j["max_execution_time_s"])
        j["counted_in_480"] = (variant == "S") or j["name"] in ("PRE", "PRE2", "A", "B")
    return dict(variant=variant, jobs=jobs, c_star=cstar, limit=limit, safety=safety, ov=ov,
                reserve_fixed_in_L=res_fixed, p1_cap=p1_cap, probes_allowed=list(probes_allowed),
                repeat_pre=repeat_pre)


def dumpj(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, default=lambda o: float(o) if isinstance(o, F) else str(o))


def fnum(x, nd=6):
    return round(float(x), nd)
