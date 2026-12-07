"""hwlib.py -- TEST utilities of w12_hw_package/tools (not part of any analyst/operator/referee package).

* Loads the hardened tools (tools/*) and the FROZEN rev-1 tools (byte-identical copies in tools/frozen/).
* Builds SYNTHETIC campaigns from the frozen rev-1 template (w11_campaign_v4/campaign_v4.json, read only): same job
  structure, shots, caps, rules and constants, but fresh letter-only IDs, a synthetic analyst view / allow-list, and a
  synthetic sealed map that is written ONLY under <tmp>/referee_sealed/ (temporary, deleted after each test).
* Generates SamplerV2-like PUB results either from exact stand-in laws (W4 dmsim laws, key-indexed, public file
  w4_eval/out/s2_noise.npz) or from qiskit-aer SamplerV2 runs of real H-direct circuits (W4 key-named QASM3, the
  delivered key-free KF circuit, CALA..CALD).
* Runs the FROZEN chain (export_shots -> analyst.analyze -> referee_v4) and the HARDENED chain (export_hw ->
  preflight/run_analyst -> referee_hw) on the same results and compares the decisions.
Outputs of tests are aggregates only (no IDs, no keys).  Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import random
import shutil
import string
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PKG = os.path.dirname(TOOLS)
R6 = _find_r6(TOOLS)
FROZEN = os.path.join(TOOLS, "frozen")
OUT = os.path.join(TOOLS, "out")
TEMPLATE_CAMPAIGN = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
TEMPLATE_SHA_FILE = os.path.join(R6, "w11_campaign_v4", "campaign_v4.sha256")
TEMPLATE_ALLOWLIST = os.path.join(R6, "w11_campaign_v4", "analyst_allowlist_v4.json")
S2_NOISE = os.path.join(R6, "w4_eval", "out", "s2_noise.npz")
W4Q = os.path.join(R6, "w4_eval", "circuits", "qasm3")
CAL_QASM = {"CALA": os.path.join(R6, "w7_campaign", "circuits", "CALA.qasm"),
            "CALB": os.path.join(R6, "w7_campaign", "circuits", "CALB.qasm"),
            "CALC": os.path.join(R6, "w11_campaign_v4", "circuits", "CALC.qasm"),
            "CALD": os.path.join(R6, "w11_campaign_v4", "circuits", "CALD.qasm")}
E_RO = {"K-median": 0.015, "K-layered": 0.015, "K-good": 0.010, "K-slow": 0.015, "K-mcm3": 0.03, "K-mcm5": 0.05}
PY = "/Users/topamini/code/양자연구/.venv/bin/python"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# hardened tools (they register tools/common/* as w12_common_* in sys.modules)
EXH = load(os.path.join(TOOLS, "operator", "export_hw.py"), "w12_export_hw")
RFH = load(os.path.join(TOOLS, "referee", "referee_hw.py"), "w12_referee_hw")
BUH = load(os.path.join(TOOLS, "budget", "budget_hw.py"), "w12_budget_hw")
RA = load(os.path.join(TOOLS, "preflight", "run_analyst.py"), "w12_run_analyst")
P = sys.modules["w12_common_pinning"]
AM = sys.modules["w12_common_amendment"]
CM = sys.modules["w12_common_commitment"]
# frozen tools (byte-identical copies)
FA = load(os.path.join(FROZEN, "w10_tools", "analyst", "analyst.py"), "frozen_analyst_t")
FEX = load(os.path.join(FROZEN, "w10_tools", "operator", "export_shots.py"), "frozen_export_t")
FRV4 = load(os.path.join(FROZEN, "w11_campaign_v4", "referee_v4.py"), "frozen_referee_v4_t")
FB = load(os.path.join(FROZEN, "w10_tools", "budget", "budget.py"), "frozen_budget_t")


def sha(path):
    return P.sha256_file(path)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=_jd)


def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o).__name__)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


def refused(fn, exc=(Exception,)):
    try:
        fn()
        return False
    except exc:
        return True


# ============================================================================================ laws
_LAWS = {}


def laws(setting):
    if setting not in _LAWS:
        z = np.load(S2_NOISE)
        _LAWS[setting] = {d: (lambda P: P / P.sum())(np.asarray(z[f"H-direct|T5|4,4|{d}|{setting}"], float).ravel())
                          for d in range(1, 11)}
    return _LAWS[setting]


def kf_standin(setting):
    m = np.mean([laws(setting)[d] for d in range(1, 11)], axis=0).reshape(16, 16)
    return np.outer(m.sum(1), m.sum(0)).ravel()


def cal_law(pattern, e):
    bits = [int(c) for c in pattern]
    P_ = np.ones(256)
    for x in range(256):
        u, v = x >> 4, x & 15
        rec = [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]
        for p, r in zip(bits, rec):
            P_[x] *= (1 - e) if r == p else e
    return P_ / P_.sum()


def correlated_kf(setting, strength=0.3):
    base = kf_standin(setting).reshape(16, 16)
    return ((1 - strength) * base + strength * np.diag(base.sum(1))).ravel()


# ============================================================================================ fixture
def _new_id(rng, taken):
    while True:
        c = "".join(rng.choice(string.ascii_uppercase) for _ in range(6))
        if c not in taken and not c.startswith("CAL"):
            taken.add(c)
            return c


def build_fixture(root, seed, frames_F=None, kf_spec=None, budget_spec=None):
    """Synthetic campaign from the rev-1 template.  Returns a dict of paths and in-memory truth (the truth is
    written only into root/referee_sealed/)."""
    rng = random.Random(seed)
    with open(TEMPLATE_CAMPAIGN) as fh:
        tpl = json.load(fh)
    taken = set()
    keys = list(range(1, 11))
    rng.shuffle(keys)
    targets = {_new_id(rng, taken): k for k in keys}
    kat_keys = [2, 3]
    rng.shuffle(kat_keys)
    kats = {_new_id(rng, taken): k for k in kat_keys}
    kf = _new_id(rng, taken)
    old_kats = [p["id"] for p in tpl["jobs"][0]["pubs"] if p["role"] == "kat"]
    old_kf = [p["id"] for p in tpl["jobs"][0]["pubs"] if p["role"] == "kf"][0]
    kat_ids = list(kats)
    idmap = {old_kats[0]: kat_ids[0], old_kats[1]: kat_ids[1], old_kf: kf}
    c = copy.deepcopy(tpl)
    c["status"] = "SYNTHETIC TEST FIXTURE (w12 tools tests) -- NOT the registration; fresh IDs, synthetic sealed map"
    for j in c["jobs"]:
        new = []
        for p in j["pubs"]:
            if p["role"] == "target":
                continue
            new.append(dict(p, id=idmap.get(p["id"], p["id"])))
        if j["kind"] == "targets":
            new = [dict(id=t, role="target", shots=8192) for t in sorted(targets)] + new
        j["pubs"] = new
    view = dict(note="SYNTHETIC analyst view (w12 tests): IDs and roles only",
                design=copy.deepcopy(tpl["design"]), target_ids=sorted(targets), kat_ids=sorted(kats),
                kat_key_set=[2, 3], kf_id=kf, cal_ids=["CALA", "CALB", "CALC", "CALD"],
                cal_patterns=dict(tpl["calibration"]["patterns"], order="ca[0..3], cb[0..3]"))
    sealed = {t: dict(role="target", key=k) for t, k in targets.items()}
    sealed.update({t: dict(role="kat", key=k) for t, k in kats.items()})
    sealed[kf] = dict(role="kf", key=None)
    frames = {}
    if frames_F or kf_spec or budget_spec:
        spec = dict(format=AM.AMENDMENT_FORMAT, id="w12-test-amendment")
        fids = {}
        if frames_F:
            spec["frames"] = dict(enabled=True, F=int(frames_F), rule="F-C", frame_alarm=True, jobs=["B"], shots=8192)
            frames = AM.draw_frames(sorted(targets), int(frames_F), rng, lambda: _new_id(rng, taken))
            fids["B"] = sorted(frames)
        if kf_spec:
            spec["kf"] = copy.deepcopy(kf_spec)
            for e in spec["kf"].get("extra_pubs", []):
                if e["id"] is None:
                    e["id"] = _new_id(rng, taken)
                sealed[e["id"]] = dict(role="kf", key=None)
        if budget_spec:
            spec["budget"] = dict(budget_spec)
        built = AM.apply_amendment(c, spec, frame_ids_by_job=fids, analyst_view=view)
        c, view = built["campaign"], built["view"]
        sealed.update(AM.seal_frames(frames, targets))
    os.makedirs(root, exist_ok=True)
    cdir = os.path.join(root, "campaign")
    os.makedirs(cdir, exist_ok=True)
    vpath = os.path.join(cdir, "analyst_view.json")
    with open(vpath, "w") as fh:
        fh.write(json.dumps(view, indent=1) + "\n")
    vsha = sha(vpath)
    c["analyst"]["analyst_view_sha256"] = vsha
    c["pins"]["w11_campaign_v4/analyst_view.json"] = vsha
    with open(TEMPLATE_ALLOWLIST) as fh:
        al = json.load(fh)
    al["title"] = "SYNTHETIC allow-list (w12 tests)"
    for m in al["fixed_members"]:
        if m["file"] == "analyst_view.json":
            m["sha256"] = vsha
    apath = os.path.join(cdir, "analyst_allowlist_v4.json")
    with open(apath, "w") as fh:
        fh.write(json.dumps(al, indent=1) + "\n")
    asha = sha(apath)
    c["analyst"]["allowlist_sha256"] = asha
    c["pins"]["w11_campaign_v4/analyst_allowlist_v4.json"] = asha
    cpath = os.path.join(cdir, "campaign_v4.json")
    with open(cpath, "w") as fh:
        fh.write(json.dumps(c, indent=1) + "\n")
    csha = sha(cpath)
    sfile = os.path.join(cdir, "campaign_v4.sha256")
    with open(sfile, "w") as fh:
        fh.write(f"{csha}  campaign_v4.json\n")
    pkg = os.path.join(root, "analyst_pkg")
    os.makedirs(pkg, exist_ok=True)
    for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json"):
        shutil.copy2(os.path.join(FROZEN, "w10_tools", "analyst", f), os.path.join(pkg, f))
    shutil.copy2(vpath, os.path.join(pkg, "analyst_view.json"))
    sdir = os.path.join(root, "referee_sealed")
    os.makedirs(sdir, exist_ok=True)
    spath = os.path.join(sdir, "sealed.json")
    with open(spath, "w") as fh:
        json.dump({"note": "SYNTHETIC test sealed map (w12)", "circuits": sealed}, fh, indent=1)
    truth = {k: v["key"] for k, v in sealed.items() if v.get("key") is not None}
    return dict(root=root, campaign=cpath, sha=csha, sha_file=sfile, view=vpath, allowlist=apath, sealed=spath,
                pkg=pkg, prereg=os.path.join(pkg, "prereg_rule_s_v3.json"), truth=truth, targets=targets, kats=kats,
                kf=kf, frames=frames, campaign_obj=c, sealed_obj={"circuits": sealed})


def pinned(fx):
    return P.load_campaign(fx["campaign"], fx["sha"])


def jobs_of(fx):
    return {j["name"]: j for j in fx["campaign_obj"]["jobs"]}


# ============================================================================================ results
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
        e = 0.45 if err == "huge_readout" else E_RO[setting]
        return cal_law(fx["campaign_obj"]["calibration"]["patterns"][cid], e)
    if role == "kf":
        if err == "kf_dependent":
            return correlated_kf(setting)
        return kf_standin(setting)
    if err == "kat_uniform" and role == "kat":
        return np.full(256, 1 / 256)                       # replica KAT carries no signal (not certified)
    d = fx["truth"][cid]
    if err == "gq_swap":
        return laws(setting)[pow(d, -1, 11)]
    if err == "wrong_key_compile" and role == "target" and cid == fx.get("wrong_target"):
        return laws(setting)[fx["wrong_key"]]
    if err == "label_constant_device" and role == "target":
        return laws(setting)[fx["lambda"]]                 # key-free device: every target-role PUB shows label lambda
    return laws(setting)[d]


def bitrev4(a):
    a = np.asarray(a)
    return ((a & 1) << 3) | ((a & 2) << 1) | ((a & 4) >> 1) | ((a & 8) >> 3)


def simulate_job(fx, job, setting, err, rng):
    """(pub_results, ids) of one job from stand-in laws, registered order, with a data-level error injected."""
    if err.endswith("_Bonly"):
        err = err[:-6] if job["kind"] == "targets" else "none"
    prs, ids = [], []
    for p in job["pubs"]:
        cid, role, n = p["id"], p["role"], int(p["shots"])
        cells = rng.choice(256, size=n, p=law_for(fx, cid, role, setting, err))
        if err == "rows_sorted":
            cells = np.sort(cells, kind="stable")
        u, v = cells >> 4, cells & 15
        if err == "transpose":
            u, v = v.copy(), u.copy()
        if err == "one_register_reversed":
            v = bitrev4(v)
        if err == "truncated" and role == "target" and cid == fx.get("trunc_target"):
            u, v = u[: n - n // 10], v[: n - n // 10]
        prs.append(pub_result(u, v, cid, with_metadata=(err != "mispaired_no_metadata")))
        ids.append(cid)
    if err in ("mispaired", "mispaired_no_metadata") and job["kind"] == "targets":
        tpos = [i for i, p in enumerate(job["pubs"]) if p["role"] == "target"]
        perm = tpos[1:] + tpos[:1]
        prs2 = list(prs)
        for a, b in zip(tpos, perm):
            prs2[a] = prs[b]
        prs = prs2
    return prs, ids


# ============================================================================================ Aer circuits
def aer_circuits(fx):
    """{id: QuantumCircuit} for every PUB of the fixture: targets/KATs/frames = W4 H-direct circuit of their key,
    KF = the delivered key-free circuit (no key), CALA..CALD = registered calibration circuits."""
    import qiskit.qasm3
    tpl = json.load(open(TEMPLATE_CAMPAIGN))
    kf_old = [p["id"] for p in tpl["jobs"][0]["pubs"] if p["role"] == "kf"][0]
    kf_path = os.path.join(R6, "w8_hdirect", "qasm", f"{kf_old}.qasm")
    cache = {}

    def w4(d):
        if d not in cache:
            cache[d] = qiskit.qasm3.loads(open(os.path.join(W4Q, f"H-direct_T5_m44_d{d}.qasm")).read())
        return cache[d]
    out = {cid: w4(k) for cid, k in fx["truth"].items()}
    for cid, v in fx["sealed_obj"]["circuits"].items():
        if v["role"] == "kf":
            out[cid] = qiskit.qasm3.loads(open(kf_path).read())
    for name, path in CAL_QASM.items():
        out[name] = qiskit.qasm3.loads(open(path).read())
    return out


def aer_noise_model(p2=3e-3, p1=3e-4, ro=0.012):
    from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(p2, 2), ["cz"])
    nm.add_all_qubit_quantum_error(depolarizing_error(p1, 1), ["sx", "x"])
    nm.add_all_qubit_readout_error(ReadoutError([[1 - ro, ro], [ro, 1 - ro]]))
    return nm


# ============================================================================================ chains
def first_job(c):
    return [j["name"] for j in c["jobs"] if not j.get("after")][0]


def next_job(c, name, decision):
    for j in c["jobs"]:
        a = j.get("after")
        if a and a.get("job") == name and a.get("decision") == decision:
            return j["name"]
    return None


def make_analyst_dir(fx, shot_paths, dest):
    os.makedirs(dest, exist_ok=True)
    for f in os.listdir(fx["pkg"]):
        shutil.copy2(os.path.join(fx["pkg"], f), os.path.join(dest, f))
    shutil.copy2(fx["campaign"], os.path.join(dest, "campaign_v4.json"))
    for job, p in shot_paths.items():
        shutil.copy2(p, os.path.join(dest, f"shots_{job}.json"))
    return dest


def run_frozen_chain(fx, get_results, work, require_metadata_id=False, campaign_sha=None):
    """Frozen rev-1 chain: frozen export_shots (as the registration calls it) -> frozen analyst -> frozen referee_v4.
    get_results(job_name) -> (pub_results, ids).  Returns dict(verdict, shots{job: path}, decodes{job: dict})."""
    c = fx["campaign_obj"]
    J = {j["name"]: j for j in c["jobs"]}
    os.makedirs(work, exist_ok=True)
    decodes, shots, shot_paths = {}, {}, {}
    name = first_job(c)
    rf = FRV4.load_x3(c)
    while name is not None:
        prs, ids = get_results(name)
        sp = os.path.join(work, f"shots_{name}.json")
        try:
            ex = FEX.export_shots(prs, ids, sp, name, campaign_path=fx["campaign"], require_metadata_id=require_metadata_id)
        except ValueError as e:
            return dict(verdict=dict(outcome="no-conclusion", reason=f"export refused: {str(e)[:60]}", trail=[],
                                     n_false_reported=0, n_false_raw=0, n_certified_correct=0),
                        shots=shot_paths, decodes=decodes, export_refused=True)
        shots[name], shot_paths[name] = ex, sp
        dec = FA.analyze([sp], fx["view"], fx["campaign"], fx["prereg"], os.path.join(work, "decode"),
                         expected_campaign_sha256=campaign_sha)[name]
        decodes[name] = dec
        if J[name]["kind"] == "gate":
            kat = rf.referee_kat(dec, fx["sealed"], c)
            g = rf.gate_decision(dec, kat, c, rf.referee_canary(ex, c))
            name = next_job(c, name, g["action"]) if g["action"] != "STOP" else None
        else:
            name = None
    v = FRV4.campaign_referee(decodes, fx["sealed"], c, shot_files=shots)
    return dict(verdict=v, shots=shot_paths, decodes=decodes, export_refused=False)


def run_hardened_chain(fx, get_results, work, hooks=None):
    """Hardened chain: export_hw (mandatory sha, metadata ids, manifest) -> preflight/run_analyst (allow-list check,
    staged execution) -> referee_hw (input cross-check).  hooks: optional dict of callables to inject tampering:
      after_export(job, shot_path, manifest_path), before_analyst(job, analyst_dir), after_analyst(job, out_dir).
    Any refusal ends the chain with a refusal record (no conclusion)."""
    hooks = hooks or {}
    os.makedirs(work, exist_ok=True)
    man = os.path.join(work, "operator_manifest.json")
    decode_paths, shot_paths, coms, pres = {}, {}, [], []
    stage = "load_campaign"
    try:
        campaign = pinned(fx)
        J = {j["name"]: j for j in campaign["jobs"]}
        name = first_job(campaign)
        while name is not None:
            prs, ids = get_results(name)
            sp = os.path.join(work, f"shots_{name}.json")
            stage = f"export:{name}"
            EXH.export_shots(prs, ids, sp, name, campaign, manifest_path=man)
            shot_paths[name] = sp
            if "after_export" in hooks:
                hooks["after_export"](name, sp, man)
            adir = make_analyst_dir(fx, {name: sp}, os.path.join(work, f"analyst_dir_{name}"))
            if "before_analyst" in hooks:
                hooks["before_analyst"](name, adir)
            stage = f"analyst:{name}"
            odir = os.path.join(work, f"analyst_out_{name}")
            RA.run(adir, fx["allowlist"], fx["sha"], man, odir)
            if "after_analyst" in hooks:
                hooks["after_analyst"](name, odir)
            decode_paths[name] = os.path.join(odir, f"decode_{name}.json")
            coms.append(os.path.join(odir, "commitments.json"))
            pres.append(os.path.join(odir, "preflight_record.json"))
            stage = f"referee:{name}"
            if J[name]["kind"] == "gate":
                v = RFH.campaign_referee(dict(decode_paths), fx["sealed"], campaign, dict(shot_paths), man,
                                         list(coms), [json.load(open(p)) for p in pres])
                act = v["trail"][-1].get("action")
                name = next_job(campaign, name, act) if act and act != "STOP" else None
            else:
                name = None
        stage = "referee:final"
        if "before_final_referee" in hooks:
            hooks["before_final_referee"](decode_paths, shot_paths, man, coms)
        v = RFH.campaign_referee(dict(decode_paths), fx["sealed"], campaign, dict(shot_paths), man,
                                 list(coms), [json.load(open(p)) for p in pres])
        return dict(verdict=v, refused=False, stage=None, shots=shot_paths, decodes=decode_paths, manifest=man)
    except (EXH.ExportRefused, P.PinError, RA.PreflightRefused, RFH.RefereeInputError) as e:
        probs = getattr(e, "problems", None) or [type(e).__name__]
        return dict(verdict=dict(outcome="no-conclusion", refused=True, problems=probs, n_false_reported=0,
                                 n_false_raw=0, n_certified_correct=0),
                    refused=True, stage=stage, error_type=type(e).__name__, problems=probs, shots=shot_paths,
                    decodes=decode_paths, manifest=man)


def same_decisions(vf, vh):
    a, b = RFH.decision_signature(vf), RFH.decision_signature(vh)
    return a == b, a, b
