"""w10lib.py -- TEST utilities of track X3 (w10_tools).  Not part of the analyst package.

Builds synthetic v4 campaigns in a temporary directory (fresh random IDs, a synthetic sealed map that lives only in a
temporary referee_sealed/ directory), simulates SamplerV2 PUB results (qiskit BitArray / DataBin / SamplerPubResult)
from exact stand-in laws, injects pipeline errors, and runs the whole chain export -> analyze -> referee.

Stand-in laws (ASSUMPTION, until X1 delivers the v4 laws): H-direct / T5 / (4,4) exact dmsim laws of W4
(w4_eval/out/s2_noise.npz, keys 1..10, settings K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5).  KF stand-in:
product of the marginals of the mean target law (a product law, class (i)).  CAL: independent record-bit flips with
the setting's readout error.  Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import importlib.util
import json
import os
import random
import string

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(HERE)
ANALYST_DIR = os.path.join(HERE, "analyst")
S2_NOISE = os.path.join(R6, "w4_eval", "out", "s2_noise.npz")
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
E_RO = {"K-median": 0.015, "K-layered": 0.015, "K-good": 0.010, "K-slow": 0.015, "K-mcm3": 0.03, "K-mcm5": 0.05}
CAL_PATTERNS = {"CALA": "01001101", "CALB": "10110010"}
DUR = {"target": {"base": 42.7, "pess": 86.2}, "kat": {"base": 42.7, "pess": 86.2},
       "kf": {"base": 42.7, "pess": 86.2}, "cal": {"base": 10.0, "pess": 29.2}}
MODELS = {"base": {"overhead_s": 2.0, "rep_delay_s": 250e-6}, "pess": {"overhead_s": 5.0, "rep_delay_s": 500e-6}}


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = load_module(os.path.join(ANALYST_DIR, "analyst.py"), "w10_analyst")
EX = load_module(os.path.join(HERE, "operator", "export_shots.py"), "w10_export_shots")
RF = load_module(os.path.join(HERE, "referee", "referee.py"), "w10_referee")
BU = load_module(os.path.join(HERE, "budget", "budget.py"), "w10_budget")


def sha(path):
    return A.sha256_file(path)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=A._jdefault)


def seed_of(tag):
    import hashlib
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


# ============================================================================================ laws
_LAWS = {}


def laws(setting):
    """{d: (256,) law} of H-direct / T5 / (4,4) for one setting (W4 exact dmsim laws, key-indexed)."""
    if setting not in _LAWS:
        z = np.load(S2_NOISE)
        out = {}
        for d in range(1, 11):
            P = np.asarray(z[f"H-direct|T5|4,4|{d}|{setting}"], float).ravel()
            out[d] = P / P.sum()
        _LAWS[setting] = out
    return _LAWS[setting]


def kf_standin(setting):
    m = np.mean([laws(setting)[d] for d in range(1, 11)], axis=0).reshape(16, 16)
    return np.outer(m.sum(1), m.sum(0)).ravel()


def cal_law(pattern, e01, e10):
    bits = [int(c) for c in pattern]
    P = np.ones(256)
    for x in range(256):
        u, v = x >> 4, x & 15
        rec = [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]
        for p, r in zip(bits, rec):
            e = e01 if p == 0 else e10
            P[x] *= (1 - e) if r == p else e
    return P / P.sum()


def b_sign_flip(P):          # E6: v -> -v mod 16
    M = np.asarray(P).reshape(16, 16)
    return M[:, (-np.arange(16)) % 16].ravel()


def correlated_kf(setting, strength=0.3):
    """Key-free u-v dependence stand-in (e.g. readout crosstalk): mixture of the product law with a law on u = v."""
    base = kf_standin(setting).reshape(16, 16)
    diag = np.diag(base.sum(1))
    return ((1 - strength) * base + strength * diag).ravel()


# ============================================================================================ fixture
def new_id(rng, prefix="Z"):
    return prefix + "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(5))


def build_fixture(root, seed, kf_in_B=True, second_attempt=True, N=8192, N2=16384, cap_factor=1.5):
    """Synthetic campaign v4 in `root` (analyst files) + `root`/referee_sealed/sealed.json.  Returns a dict with paths
    and the in-memory truth (never written outside referee_sealed/)."""
    rng = random.Random(seed)
    ids = set()

    def fresh():
        while True:
            c = new_id(rng)
            if c not in ids:
                ids.add(c)
                return c
    keys = list(range(1, 11))
    rng.shuffle(keys)
    targets = {fresh(): k for k in keys}
    kats = {fresh(): 2, fresh(): 3}
    kf = fresh()
    truth = dict(targets)
    truth.update(kats)
    view = dict(note="X3 synthetic fixture: IDs and roles only", design=dict(policy="H-direct", layout="T5", ma=4, mb=4),
                target_ids=sorted(targets), kat_ids=sorted(kats), kat_key_set=[2, 3], kf_id=kf, cal_ids=["CALA", "CALB"],
                cal_patterns=dict(CAL_PATTERNS, order="ca[0..3], cb[0..3]"))
    os.makedirs(root, exist_ok=True)
    vpath = os.path.join(root, "analyst_view.json")
    dumpj(view, vpath)

    def pubs(lst):
        lst = list(lst)
        rng.shuffle(lst)
        return [dict(id=c, role=r, shots=int(s)) for c, r, s in lst]
    kl = list(kats)
    jobA = [(c, "kat", N) for c in kl] + [("CALA", "cal", N), ("CALB", "cal", N), (kf, "kf", N)]
    jobB = [(c, "target", N) for c in targets] + [(c, "kat", N) for c in kl] + [("CALA", "cal", 2048), ("CALB", "cal", 2048)]
    if kf_in_B:
        jobB.append((kf, "kf", N))
    jobs = [dict(name="A", kind="gate", attempt=1, pubs=pubs(jobA)),
            dict(name="B", kind="targets", attempt=1, after=dict(job="A", decision="RUN_B"), pubs=pubs(jobB))]
    if second_attempt:
        jobA2 = [(c, "kat", N2) for c in kl] + [("CALA", "cal", N), ("CALB", "cal", N), (kf, "kf", N)]
        jobB2 = [(c, "target", N2) for c in targets] + [(c, "kat", N2) for c in kl] + \
            [("CALA", "cal", 2048), ("CALB", "cal", 2048)] + ([(kf, "kf", N)] if kf_in_B else [])
        jobs += [dict(name="A2", kind="gate", attempt=2, after=dict(job="A", decision="RUN_SECOND_ATTEMPT"), pubs=pubs(jobA2)),
                 dict(name="B2", kind="targets", attempt=2, after=dict(job="A2", decision="RUN_B"), pubs=pubs(jobB2))]
    campaign = dict(format="r6-campaign-v4/1 (X3 synthetic fixture, NOT the registered campaign)",
                    design=dict(policy="H-direct", layout="T5", ma=4, mb=4, r=11, rule_design="H-direct/T5/(4,4)"),
                    registers=dict(a="ca", b="cb", record="ca[i] -> bit i, cb[i] -> bit 4+i; x = 16u + v"),
                    rule=dict(module_file="rule_s_v3.py", module_sha256=A.RULE_S_V3_SHA256,
                              prereg_file="prereg_rule_s_v3.json", prereg_sha256=A.PREREG_V3_SHA256),
                    analyst=dict(module_file="analyst.py", module_sha256=sha(os.path.join(ANALYST_DIR, "analyst.py")),
                                 analyst_view_sha256=sha(vpath)),
                    order_guard=dict(z=8.0, frac=0.01),
                    calibration=dict(patterns=dict(CAL_PATTERNS), order="ca[0..3], cb[0..3]"),
                    kat_key_set=[2, 3], gate=dict(require_kf=True), jobs=jobs,
                    budget=dict(limit_s=480.0, models=MODELS, durations_us=DUR))
    caps = BU.propose_caps(campaign, factor=cap_factor)["caps"]
    for j in campaign["jobs"]:
        j["max_execution_time_s"] = caps[j["name"]]
    cpath = os.path.join(root, "campaign_v4_fixture.json")
    dumpj(campaign, cpath)
    sdir = os.path.join(root, "referee_sealed")
    spath = os.path.join(sdir, "sealed.json")
    sealed = {"circuits": {c: dict(role="target", key=k) for c, k in targets.items()}}
    sealed["circuits"].update({c: dict(role="kat", key=k) for c, k in kats.items()})
    sealed["circuits"][kf] = dict(role="kf", key=None)
    dumpj(dict(note="SYNTHETIC test sealed map (X3 fixture)", **sealed), spath)
    return dict(root=root, campaign=cpath, view=vpath, sealed=spath, prereg=os.path.join(ANALYST_DIR, "prereg_rule_s_v3.json"),
                truth=truth, targets=targets, kats=kats, kf=kf, campaign_obj=campaign)


# ============================================================================================ simulated results
def pub_result(u, v, cid=None, with_metadata=True):
    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    ca = BitArray(np.asarray(u, np.uint8).reshape(-1, 1), 4)
    cb = BitArray(np.asarray(v, np.uint8).reshape(-1, 1), 4)
    md = {"shots": int(len(u))}
    if with_metadata and cid is not None:
        md["circuit_metadata"] = {"id": cid}
    return SamplerPubResult(DataBin(ca=ca, cb=cb, shape=()), metadata=md)


def law_for(fx, cid, role, setting, err):
    if role == "cal":
        e = E_RO[setting] if err != "huge_readout" else 0.45
        return cal_law(CAL_PATTERNS[cid], e, e)
    if role == "kf":
        if err == "kf_dependent":
            return correlated_kf(setting)
        if err == "kf_is_target":
            return laws(setting)[5]
        return kf_standin(setting)
    d = fx["truth"][cid]
    if err == "gq_swap":
        return laws(setting)[pow(d, -1, 11)]
    if err == "b_sign":
        return b_sign_flip(laws(setting)[d])
    if err == "wrong_key_compile" and role == "target" and cid == fx["wrong_target"]:
        return laws(setting)[fx["wrong_key"]]
    return laws(setting)[d]


def bitrev4(a):
    a = np.asarray(a)
    return ((a & 1) << 3) | ((a & 2) << 1) | ((a & 4) >> 1) | ((a & 8) >> 3)


def record_error(u, v, err, rng):
    """Operator-side record errors applied to one PUB's per-shot registers (row order kept unless stated)."""
    if err == "transpose":
        return v.copy(), u.copy()
    if err == "msb_first_each":
        return bitrev4(u), bitrev4(v)
    if err == "joined_reversed":           # 8-bit record read backwards: new bit i = old bit 7 - i
        return bitrev4(v), bitrev4(u)
    if err == "one_register_reversed":
        return u, bitrev4(v)
    if err == "misaligned_rows":
        return u, np.roll(v, 1)
    return u, v


def order_error(cells, err, rng):
    if err == "rows_sorted":
        return np.sort(cells, kind="stable")
    if err == "rows_sorted_by_u":
        return cells[np.argsort(cells >> 4, kind="stable")]
    if err.startswith("rows_block_sorted_"):
        b = int(err.rsplit("_", 1)[1])
        c = cells.copy()
        for s in range(0, len(c), b):
            c[s:s + b] = np.sort(c[s:s + b])
        return c
    return cells


def simulate_job(fx, job, setting, err, rng, err_roles=("target", "kat", "kf", "cal")):
    """-> (pub_results list, ids list) in the registered PUB order, with the injected error."""
    prs, ids = [], []
    for p in job["pubs"]:
        cid, role, n = p["id"], p["role"], int(p["shots"])
        P = law_for(fx, cid, role, setting, err)
        cells = rng.choice(256, size=n, p=P)
        if err.startswith("rows_") and role in err_roles:
            cells = order_error(cells, err, rng)
        u, v = cells >> 4, cells & 15
        if role in err_roles:
            u, v = record_error(u, v, err, rng)
        if err == "truncated" and role == "target" and cid == fx["trunc_target"]:
            u, v = u[: n - n // 10], v[: n - n // 10]
        prs.append(pub_result(u, v, cid, with_metadata=(err != "mispaired_no_metadata")))
        ids.append(cid)
    if err in ("mispaired", "mispaired_no_metadata") and job["kind"] == "targets":
        tpos = [i for i, p in enumerate(job["pubs"]) if p["role"] == "target"]
        perm = tpos[1:] + tpos[:1]                   # results of target i are delivered as target i+1
        prs2 = list(prs)
        for a, b in zip(tpos, perm):
            prs2[a] = prs[b]
        prs = prs2
    return prs, ids


def run_campaign(fx, setting, err, rng, work, err_jobs=("A", "B", "A2", "B2"), err_roles=("target", "kat", "kf", "cal"),
                 keep_files=False):
    """One full campaign: simulate each job reached by the registered decisions -> export -> analyze -> referee.
    Returns an AGGREGATE record (no IDs, no keys)."""
    c = fx["campaign_obj"]
    J = {j["name"]: j for j in c["jobs"]}
    decodes, shots = {}, {}
    name = RF.first_job(c)
    export_refused = None
    while name is not None:
        e = err if name in err_jobs else "none"
        prs, ids = simulate_job(fx, J[name], setting, e, rng, err_roles)
        sp = os.path.join(work, f"shots_{name}.json")
        try:
            ex = EX.export_shots(prs, ids, sp, name, campaign_path=fx["campaign"])
        except ValueError as exc:
            export_refused = f"{name}: {str(exc)[:80]}"
            break
        shots[name] = ex
        dec = A.analyze([sp], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "decode"))[name]
        decodes[name] = dec
        kat = RF.referee_kat(dec, fx["sealed"], c)
        if J[name]["kind"] == "gate":
            g = RF.gate_decision(dec, kat, c, RF.referee_canary(ex, c))
            name = RF.next_job(c, name, g["action"]) if g["action"] != "STOP" else None
        else:
            name = None
    if export_refused:
        res = dict(outcome="no-conclusion", reason="export refused: " + export_refused, n_false_reported=0, n_false_raw=0,
                   n_certified_correct=0, trail=[])
    else:
        res = RF.campaign_referee(decodes, fx["sealed"], c, shot_files=shots)
    alarms = sorted({r for t in res.get("trail", []) for r in t.get("reasons", [])})
    out = dict(outcome=res["outcome"], n_false_reported=res.get("n_false_reported", 0), n_false_raw=res.get("n_false_raw", 0),
               n_correct=res.get("n_certified_correct", 0), jobs=[t["job"] for t in res.get("trail", [])],
               alarms=alarms, export_refused=bool(export_refused))
    if not keep_files:
        for f in os.listdir(work):
            p = os.path.join(work, f)
            if os.path.isfile(p):
                os.remove(p)
    return out
