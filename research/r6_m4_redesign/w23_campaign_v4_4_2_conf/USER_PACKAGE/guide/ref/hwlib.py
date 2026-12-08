"""hwlib.py -- shared helpers of chain R for a v4.x registration (w23_campaign_v4_4_2_conf/USER_PACKAGE/guide/ref; v4.4
remediation package derived from the frozen w17 v4.3.2 package).

The reference scripts of OPERATOR_GUIDE_KO.md only CALL the registered decision-path modules (w10/w11 tools, the v4.1
protocol modules pub_order_v41 / operator_v41 / referee_v41, the v4.4 analyst files (analyst_v44 / rule_s_v4 / kfg_v44 / rule_v44_guards), and the chain modules
protocol44/budget_v44 + referee_v44 + prejob_v44 and rule_v44_extras) after checking every file's sha256 against the
registration pins AT LOAD, and the qiskit / qiskit-ibm-runtime API.  They never modify a pinned file.

Built-in rules (w14 PART chain; Fable hardware-package review and V-eval4 C1-C5):
  * run_config.json is BUILT from the registration (no template to fill), VALIDATED before it is written, hashed into
    RUN_FILES.sha256 and re-verified at every step; a different configuration needs a new workspace ($WS = one attempt).
  * every decision-relevant number (caps, tolerances, alpha_KF, split, windows, sampler options, layout filters,
    transpile settings, probe plan) is read from the REGISTRATION (operator_chain settings when present, else the
    defaults below, which are themselves fixed by RUN_FILES.sha256).
  * usage: job.metrics()['usage']['qpu_charge_time_seconds'] counts only when usage.status == 'complete' (REST
    2026-03-15; API facts M02); remaining allowance read BY NAME (usage_remaining_seconds, else limit/allocation -
    consumed), never a *_ru value (M03); a dashboard value can only lower it (min).
  * idempotent submission: an intent record is written BEFORE sampler.run; a retry needs `reconcile` (IBM jobs listed
    by the registered tags; one -> adopt; none -> only after the user checked the dashboard; several -> the earliest is
    the registered job, the others are cancelled and never fetched).
  * fetch reads the status first: QUEUED / RUNNING is "wait and fetch again", never "no conclusion" (M06).
  * the hardened ISA audit files are hash-checked against the registration pins at load (C2).
  * v4.3 (H-D8 item 2): every reference script runs through verified_run.py (python -I -B -X pycache_prefix=<fresh
    empty directory>; the script, this file and every package module executed from bytes equal to their pins); the
    package, the workspace and the instance are re-checked for bytecode, links, extra files and pins at every step.
  * rehearsal configurations can only submit to the STUB runtime (module attribute __r6_stub__).
  * no credential is read, written or printed; no file pairs an ID with a key outside referee_sealed/.
  * sigma hygiene (w15 FIXER sigma, V-eval5 H2-f; THEOREM_v4_2 B4 requirements 3, 6, 12): S1 every run record holds
    the run-file inventory in PUBLIC form only (the operator manifest as its salted commitment; no plain hash of it, no
    digest over one); S3 the SIGMA seal opens only when a verdict on the targets is due (verdict_due); S4 instance use
    ledger $INST/USE_LEDGER.jsonl: opening SIGMA or the targets job's submission intent BURNS the instance, a burned
    instance is refused for a new attempt; S5 sigma_dependent_digests / hygiene_scan: the return package of every
    attempt is searched for every unsalted sigma-dependent value the operator / referee side holds.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import itertools
import json
import math
import os
import secrets
import sys


def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/."""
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
R6_DEFAULT = _find_r6(HERE)
REPO_DEFAULT = os.path.abspath(os.path.join(R6_DEFAULT, "..", ".."))
PKG_DEFAULT = os.path.dirname(os.path.dirname(HERE))
PKG_REL = os.path.relpath(PKG_DEFAULT, R6_DEFAULT)

CONFIG_FORMAT = "r6-hw-run-config/2"
CHAIN = "r6-chain-R/v4.4"
WINDOW_DAYS = 28

# Operator settings used when the registration has no operator_chain.settings block (v4.1).  They are fixed by
# RUN_FILES.sha256 (this file is hashed); the v4.2 chain fragment registers the same values.
DEFAULT_SETTINGS = {
    "local_qubits": [2, 3, 4, 16, 23],
    "local_edges": [[2, 3], [3, 4], [3, 16], [16, 23]],
    "control_local": 3,
    "transpile": {"levels_allowed": [0, 1], "default_level": 1, "seed_transpiler": 11, "qubits_initially_zero": False},
    "layout": {"cz_error_max": 5.0e-3, "readout_error_max_control": 3.0e-2, "t1_min_us": 100.0, "t2_min_us": 50.0,
               "sim_region": {"cz_error_max": 3.35e-3, "readout_error_max": 5.0e-2, "t1_min_us": 176.6,
                              "t2_min_us": 90.6, "sq_error_max": 3.75e-4},
               "outside_sim_region": "do_not_run"},
    "windows_h": {"prejob_verdict_max_age": 2.0, "job_b_after_a_results": 2.0},
    "sampler": {"twirling": False, "dynamical_decoupling": False, "init_qubits": True, "rep_delay": None},
    "runtime": {"package": "qiskit-ibm-runtime", "pin": ">=0.52.0", "min_version": "0.52.0", "mixed_shots_allowed": False,
                "sampler_module": "qiskit_ibm_runtime.executor_sampler.sampler",
                "qiskit": "2.6.3", "qiskit_aer": "0.18.4", "qiskit_qasm3_import": "0.6.0", "numpy": "2.4.6",
                "python": "3.11"},
    "usage": {"read_interval_s": 60, "max_reads": 30},
    "job_tags": {"prefix": "r6v442"},
    "probe_circuits": {"dir": "w23_campaign_v4_4_2_conf/USER_PACKAGE/guide/probe_circuits", "manifest": "probe_manifest.json",
                      "manifest_sha256": "e589f2385dceddd6073f5d8315ff171d15d9eb59c40f6910189b6ebaa49a453b"},
    "probe_jobs": {"P1": [["PRB_ALIGN", 1024], ["PRB_PAT", 1024], ["PRB_PATC", 1024]],
                   "P1b": [["PRB_MEMORY", 2048]], "P2": [["PRB_ALIGN", 16384]]},
    "probe_sampler_overrides": {"P1b": {"init_qubits": False}},
    "probe_caps_v41": {"P1": 20, "P1b": 10, "P2": 3},
}


# ============================================================================================ basics
def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(s):
    return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


def age_h(stamp):
    return (datetime.datetime.now(datetime.timezone.utc) - parse_utc(stamp)).total_seconds() / 3600.0


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def sha256_text(s):
    return sha256_bytes(s.encode("utf-8"))


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str).encode()


def dump_json(obj, path, mode=None):
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=str, ensure_ascii=False)
    if mode is not None:
        os.chmod(tmp, mode)
    os.replace(tmp, path)
    return sha256_file(path)


def load_json(path):
    with open(path) as fh:
        return json.load(fh)


def say(*a):
    print(*a, flush=True)


def valid_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def window_days(campaign):
    """Length of the rolling allowance window of rule H's window accounting: budget.allowance_window_days of the
    registration (w14 PART integrate fix F6); WINDOW_DAYS only for a registration without it (v4.1 shape)."""
    v = ((campaign or {}).get("budget") or {}).get("allowance_window_days")
    if v is None:
        return WINDOW_DAYS
    if not valid_number(v) or int(v) != v or v <= 0:
        raise SystemExit("REFUSED: registration budget.allowance_window_days is not a positive integer")
    return int(v)


def event(ws, step, **kw):
    """Append one line to $WS/operator/events.jsonl (the attempt's record of steps and stop reasons; no key)."""
    p = os.path.join(ws, "operator", "events.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as fh:
        fh.write(json.dumps(dict(time_utc=now_utc(), step=step, **kw), sort_keys=True, default=str) + "\n")


def events(ws):
    p = os.path.join(ws, "operator", "events.jsonl")
    if not os.path.exists(p):
        return []
    with open(p) as fh:
        return [json.loads(x) for x in fh if x.strip()]


# ============================================================================================ workspace
def inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


def git_ancestor(path):
    p = os.path.realpath(path)
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            return p
        q = os.path.dirname(p)
        if q == p:
            return None
        p = q


def outside_repo_problems(path, repo_root):
    probs = []
    if inside(path, repo_root):
        probs.append(f"{path} is inside the research repository (tools/autosync.sh pushes it)")
    g = git_ancestor(path if os.path.exists(path) else os.path.dirname(os.path.abspath(path)))
    if g is not None:
        probs.append(f"{path} is inside a git work tree ({g})")
    return probs


def ws_paths(ws):
    return dict(ws=ws, operator=os.path.join(ws, "operator"), isa=os.path.join(ws, "operator", "isa"),
                sealed=os.path.join(ws, "referee_sealed"), publish=os.path.join(ws, "publish"),
                handoff=os.path.join(ws, "handoff"), probe=os.path.join(ws, "operator", "probe"),
                calib=os.path.join(ws, "operator", "calib"), ret=os.path.join(ws, "return"))


def make_workspace(ws):
    p = ws_paths(ws)
    for k in ("operator", "isa", "sealed", "publish", "handoff", "probe", "calib"):
        os.makedirs(p[k], exist_ok=True)
    os.chmod(p["sealed"], 0o700)
    return p


def rp(cfg, rel):
    return rel if os.path.isabs(rel) else os.path.join(cfg["r6_dir"], rel)


# ============================================================================================ registration
def read_registration(path, expected_sha):
    with open(path, "rb") as fh:
        raw = fh.read()
    sha = sha256_bytes(raw)
    if sha != expected_sha:
        raise SystemExit(f"REFUSED: registration sha256 {sha} != expected {expected_sha}")
    return json.loads(raw.decode("utf-8")), sha


def load_campaign(cfg):
    path = rp(cfg, cfg["campaign"])
    c, sha = read_registration(path, cfg["campaign_sha256"])
    return c, sha, path


def settings(campaign):
    s = ((campaign.get("operator_chain") or {}).get("settings"))
    return s if isinstance(s, dict) else DEFAULT_SETTINGS


def job_by_name(campaign, name):
    for j in campaign["jobs"]:
        if j["name"] == name:
            return j
    raise SystemExit(f"job {name!r} is not registered")


def first_job(campaign):
    roots = [j["name"] for j in campaign["jobs"] if not j.get("after")]
    if len(roots) != 1:
        raise SystemExit("the campaign must have exactly one first job")
    return roots[0]


def next_job(campaign, name, decision="RUN_B"):
    for j in campaign["jobs"]:
        a = j.get("after")
        if a and a.get("job") == name and a.get("decision") == decision:
            return j["name"]
    return None


def _pin_key_with_sha(campaign, sha):
    keys = sorted(k for k, v in campaign["pins"].items() if v == sha)
    return keys[0] if keys else None


def _pin_suffix(campaign, suffix):
    hits = [k for k in campaign["pins"] if k.endswith(suffix)]
    return hits[0] if len(hits) == 1 else None


def module_paths(campaign):
    """Pinned module paths (relative to r6_dir) of a v4.4 registration.  v4.4: the analyst files live in
    w23_campaign_v4_4_2_conf/analyst/ (analyst_v44.py = the single analyst entry point, rule_s_v4.py, prereg_rule_s_v4.json,
    kfg_v44.py, rule_v44_guards.py); the chain modules in protocol44/ and rule/; the shared read-only modules of earlier
    waves (exporter, circuit audit, rev-1 referee chain, PUB-order modules) keep their w10 / w11 / w13 locations."""
    kg, po, pj = campaign["kf_g"], campaign["job_b_pub_order"], campaign["calibration_prejob"]
    gd = campaign["guards_v44"]
    oc = (campaign.get("operator_chain") or {}).get("modules") or {}
    AREL = "w23_campaign_v4_4_2_conf/analyst"
    m = {"export_shots": "w10_tools/operator/export_shots.py", "circuit_audit": "w10_tools/referee/circuit_audit.py",
         "referee_x3": "w10_tools/referee/referee.py", "referee_v4": "w11_campaign_v4/referee_v4.py",
         "budget_w10": "w10_tools/budget/budget.py", "analyst": AREL + "/analyst_v44.py",
         "rule_s": AREL + "/rule_s_v4.py", "prereg": AREL + "/prereg_rule_s_v4.json", "guards": gd["module_file"],
         "leakscan": "w10_tools/leakscan.py", "kfg": kg["module_file"], "analyst_v44": kg["wrapper_file"],
         "pub_order": po["module_file"], "operator_v41": po["operator_module_file"], "prejob": pj["module_file"],
         "referee_v41": _pin_suffix(campaign, "/referee_v41.py"),
         "budget_v44": (oc.get("budget_v44") or {}).get("file", PKG_REL + "/protocol44/budget_v44.py"),
         "referee_v44": (oc.get("referee_v44") or {}).get("file", PKG_REL + "/protocol44/referee_v44.py")}
    dk = campaign.get("duplicate_key_block") or {}
    if dk.get("enabled"):
        m["rule_extras"] = str(dk["code"]).split(":")[0].strip()
    return m


def module_sha(campaign, key, rel):
    """The registered sha256 of a module: registration pins (or the operator_chain / rule blocks); None if the
    registration does not pin it (then RUN_FILES.sha256 is its only fixation)."""
    if rel in campaign.get("pins", {}):
        pin = campaign["pins"][rel]
        if key == "prejob":
            p_sha = (campaign.get("calibration_prejob") or {}).get("module_sha256")
            if p_sha and p_sha != pin:
                raise SystemExit("REFUSED: calibration_prejob.module_sha256 differs from registration pins")
        return pin
    oc = (campaign.get("operator_chain") or {}).get("modules") or {}
    if key in oc and oc[key].get("sha256"):
        return oc[key]["sha256"]
    if key == "rule_extras":
        return (campaign.get("duplicate_key_block") or {}).get("module_sha256")
    return None


def _exec_verified(path, sha, name):
    with open(path, "rb") as fh:
        raw = fh.read()
    if sha256_bytes(raw) != sha:
        raise SystemExit(f"REFUSED: {os.path.basename(path)} sha256 differs from its registered / published value")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def load_module(cfg, campaign, key, ws=None):
    """Execute a decision-path module from exactly the bytes whose sha256 is registered (or, for chain modules the
    registration does not pin, the sha256 in the preflight inventory = the published RUN_FILES.sha256)."""
    rel = cfg["modules"][key]
    sha = module_sha(campaign, key, rel)
    if sha is None:
        if key not in ("budget_v44", "referee_v44") or ws is None:
            raise SystemExit(f"REFUSED: {rel} is not pinned by the registration")
        sha = load_json(os.path.join(ws, "operator", "preflight.json"))["run_files"]["sha256"].get(rel)
        if sha is None:
            raise SystemExit(f"REFUSED: {rel} is neither registered nor in the preflight run-file list")
    return _exec_verified(rp(cfg, rel), sha, f"pinned_{key}")


def budget_rules(cfg, campaign, ws):
    BV = load_module(cfg, campaign, "budget_v44", ws)
    return BV, BV.rules(campaign)


# ============================================================================================ circuits
def manifest_commitment_now(cfg):
    """SALTED commitment of the operator manifest's CURRENT bytes (operator-side salt; w15 FIXER sigma S1).  Equals the
    registered reblinding.operator_manifest_commitment_sha256 iff the manifest is unchanged.  This is the only form in
    which the manifest ever enters a run record: its plain sha256 is an unsalted function of sigma (THEOREM_v4_2 B4
    requirement 6; V-eval5 H2-f)."""
    sec = load_json(rp(cfg, cfg["manifest_secret"]))
    with open(rp(cfg, cfg["manifest"]), "rb") as fh:
        raw = fh.read()
    return sha256_bytes(sec["tag"].encode() + bytes.fromhex(sec["salt_hex"]) + raw)


def manifest_ok(cfg):
    """The operator manifest equals its registration binding: for a re-blinded instance the SALTED commitment
    reblinding.operator_manifest_commitment_sha256 opened with the operator-side salt (w14 PART integrate fix F8: no
    plain sha256 of the manifest exists in any public file); otherwise the registration pin of the w8 manifest."""
    mp = rp(cfg, cfg["manifest"])
    if cfg.get("manifest_commitment_sha256"):
        return manifest_commitment_now(cfg) == cfg["manifest_commitment_sha256"]
    return sha256_file(mp) == cfg["manifest_sha256"]


def manifest_circuits(cfg):
    """Operator-side {id: (absolute qasm path, sha256, role)} from the delivery manifest (registration-bound)."""
    mp = rp(cfg, cfg["manifest"])
    if not manifest_ok(cfg):
        raise SystemExit("REFUSED: the operator circuit manifest differs from its registration binding")
    man = load_json(mp)
    base = rp(cfg, cfg["manifest_base"])
    return {str(c["id"]): (os.path.join(base, c["file"]), c["sha256"], c.get("role")) for c in man["circuits"]}


def calibration_circuits(cfg, campaign):
    return {str(cid): (rp(cfg, rel), campaign["pins"].get(rel), "cal")
            for cid, rel in campaign["calibration"]["circuits"].items()}


def all_circuit_sources(cfg, campaign):
    src = dict(manifest_circuits(cfg))
    src.update(calibration_circuits(cfg, campaign))
    return src


def read_delivered(cfg, campaign, cid):
    p, pin, _role = all_circuit_sources(cfg, campaign)[str(cid)]
    with open(p, "rb") as fh:
        raw = fh.read()
    if pin is None or sha256_bytes(raw) != pin:
        raise SystemExit("REFUSED: a delivered circuit differs from its pinned sha256")
    return raw.decode("utf-8")


def prejob_block(cfg, campaign):
    """The registered calibration_prejob block and its circuit texts (sha256-checked)."""
    blk = campaign["calibration_prejob"]
    texts = {}
    for p in blk["pubs"]:
        with open(rp(cfg, p["circuit"]), "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != p["sha256"]:
            raise SystemExit("REFUSED: a pre-job circuit differs from its registered sha256")
        texts[p["id"]] = raw.decode("utf-8")
    return blk, texts


def probe_circuits_files(cfg, campaign):
    """{id: QuantumCircuit} of the probe circuits from the pinned QASM files."""
    import qiskit.qasm3 as Q3
    st = settings(campaign)["probe_circuits"]
    d = rp(cfg, st["dir"])
    mp = os.path.join(d, st["manifest"])
    if sha256_file(mp) != st["manifest_sha256"]:
        raise SystemExit("REFUSED: probe manifest differs from its registered sha256")
    out = {}
    for c in load_json(mp)["circuits"]:
        with open(os.path.join(d, c["file"]), "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != c["sha256"]:
            raise SystemExit("REFUSED: a probe circuit differs from the probe manifest")
        out[c["id"]] = Q3.loads(raw.decode("utf-8"))
    return out


def cz_count(circ):
    n = 0
    for ci in circ.data:
        if ci.operation.name == "cz":
            n += 1
        for blk in getattr(ci.operation, "blocks", ()) or ():
            n += cz_count(blk)
    return n


def used_qubits(circ):
    s = set()
    for ci in circ.data:
        for q in ci.qubits:
            s.add(circ.find_bit(q).index)
        for blk in getattr(ci.operation, "blocks", ()) or ():
            for bq in used_qubits(blk):
                s.add(circ.find_bit(ci.qubits[bq]).index if bq < len(ci.qubits) else bq)
    return s


def register_shape(circ):
    return {r.name: r.size for r in circ.cregs}


def t5_embeddings(edges):
    G = {}
    for a, b in edges:
        if a == b:
            continue
        G.setdefault(a, set()).add(b)
        G.setdefault(b, set()).add(a)
    out = []
    for h, nb in G.items():
        if len(nb) < 3:
            continue
        for c in nb:
            for d in G[c] - {h}:
                rest = sorted(nb - {c, d})
                for a, b in itertools.permutations(rest, 2):
                    if len({a, h, b, c, d}) == 5:
                        out.append((a, h, b, c, d))
    return out


def layout_list(n_virtual, local_qubits, emb, n_physical, used):
    m = dict(zip(local_qubits, emb))
    bad = sorted(set(used) - set(m))
    if bad:
        raise SystemExit(f"REFUSED: the circuit uses qubits outside the T5 template: {bad}")
    free = iter([p for p in range(n_physical) if p not in set(emb)])
    return [m[v] if v in m else next(free) for v in range(n_virtual)]


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


# ============================================================================================ backend / calibration
def backend_basics(backend):
    out = dict(name=getattr(backend, "name", None), num_qubits=getattr(backend, "num_qubits", None))
    ops = sorted(backend.target.operation_names)
    out["operation_names"] = ops
    out["if_else"] = "if_else" in ops
    out["measure_2_in_target"] = "measure_2" in ops
    try:
        conf = backend.configuration()
    except Exception:
        conf = None
    if conf is not None:
        si = list(getattr(conf, "supported_instructions", []) or [])
        out["supported_instructions_has_measure_2"] = "measure_2" in si
        out["supported_features"] = list(getattr(conf, "supported_features", []) or [])
        out["default_rep_delay_s"] = getattr(conf, "default_rep_delay", None)
        out["rep_delay_range_s"] = getattr(conf, "rep_delay_range", None)
        out["dynamic_reprate_enabled"] = getattr(conf, "dynamic_reprate_enabled", None)
        out["processor_type"] = getattr(conf, "processor_type", None)
        out["basis_gates"] = list(getattr(conf, "basis_gates", []) or [])
    out["dt_s"] = getattr(backend, "dt", None)
    for k in ("cz", "ecr", "cx"):
        if k in ops:
            out["two_qubit_gate"] = k
            break
    return out


def calibration_snapshot(backend):
    tgt = backend.target
    n = backend.num_qubits
    two = backend_basics(backend).get("two_qubit_gate")
    q = {}
    for i in range(n):
        row = {}
        qp = tgt.qubit_properties[i] if tgt.qubit_properties else None
        if qp is not None:
            row["t1_us"] = None if getattr(qp, "t1", None) is None else qp.t1 * 1e6
            row["t2_us"] = None if getattr(qp, "t2", None) is None else qp.t2 * 1e6
        for g in ("measure", "sx", "x"):
            if g in tgt.operation_names:
                ip = tgt[g].get((i,))
                if ip is not None:
                    row[f"{g}_error"] = ip.error
                    row[f"{g}_duration_s"] = ip.duration
        q[str(i)] = row
    e = {}
    if two:
        for qargs, ip in tgt[two].items():
            if ip is None or qargs is None:
                continue
            a, b = qargs
            e[f"{a}-{b}"] = dict(error=ip.error, duration_s=ip.duration)
    snap = dict(format="r6-hw-calibration-snapshot/1", taken_utc=now_utc(), backend=backend_basics(backend),
                two_qubit_gate=two, qubits=q, edges=e)
    try:
        props = backend.properties()
        if props is not None:
            snap["properties_last_update"] = str(getattr(props, "last_update_date", None))
    except Exception as exc:
        snap["properties_error"] = f"{type(exc).__name__}"
    return snap


def edge_error(snap, a, b):
    edges = snap.get("edges") if isinstance(snap, dict) else None
    if not isinstance(edges, dict):
        return None
    for k in (f"{a}-{b}", f"{b}-{a}"):
        rec = edges.get(k)
        if not isinstance(rec, dict):
            continue
        err = rec.get("error")
        if err is None or isinstance(err, (bool, str)):
            continue
        try:
            return float(err)
        except (TypeError, ValueError):
            continue
    return None


def snapshot_edges(snap):
    out = set()
    for k in snap["edges"]:
        a, b = (int(x) for x in k.split("-"))
        out.add((min(a, b), max(a, b)))
    return sorted(out)


def _num_ok(x):
    """a real, non-bool, finite number (None / bool / NaN / inf / strings are not)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _valid_pos(x):
    """finite real number > 0 (T1, T2)."""
    return _num_ok(x) and x > 0


def _valid_err(x):
    """finite error rate strictly inside (0, 1) (sx error, readout error, edge error)."""
    return _num_ok(x) and 0.0 < x < 1.0


def score_layout(snap, emb, weights, st):
    """Heuristic infidelity proxy of one T5 placement + the REGISTERED filters (operator_chain.settings.layout).

    v4.4 (defect A1, FAIL CLOSED): EVERY mapped qubit must carry finite t1_us > 0, t2_us > 0, sx_error in (0, 1) and
    measure_error in (0, 1) (control AND non-control), and EVERY mapped edge a finite error in (0, 1).  None, bool,
    NaN, inf, <= 0 or >= 1 -> ok=False and inside_simulated_region=False with a reason; penalties are accumulated
    on validated values only, so an invalid layout can never win the ranking of s4a_layout.py."""
    L = st["layout"]
    loc = st["local_qubits"]
    m = dict(zip(loc, emb))
    reasons, sim_out, s, edges = [], [], 0.0, {}
    invalid = False

    def bad(msg):
        nonlocal invalid
        invalid = True
        reasons.append(msg)
        sim_out.append(msg)

    for (u, v) in st["local_edges"]:
        err = edge_error(snap, m[u], m[v])
        edges[f"{u}-{v}"] = err
        if err is None:
            bad(f"edge {u}-{v} has no calibration")
            continue
        if not _valid_err(err):
            bad(f"edge {u}-{v} error {err!r} is not a finite value in (0, 1) (fail closed)")
            continue
        if err > L["cz_error_max"]:
            reasons.append(f"edge {u}-{v} CZ error {err:.2e} > {L['cz_error_max']:.1e}")
        if err > L["sim_region"]["cz_error_max"]:
            sim_out.append(f"edge {u}-{v} CZ error {err:.2e} > simulated {L['sim_region']['cz_error_max']:.2e}")
        s += weights.get(f"{u}-{v}", 1.0) * err
    raw_q = snap.get("qubits") if isinstance(snap.get("qubits"), dict) else {}
    qrow = {lq: (raw_q.get(str(m[lq])) if isinstance(raw_q.get(str(m[lq])), dict) else {}) for lq in loc}
    ro = qrow[st["control_local"]].get("measure_error")
    for lq, r in qrow.items():
        role = "control" if lq == st["control_local"] else "register"
        t1, t2 = r.get("t1_us"), r.get("t2_us")
        sqe, mer = r.get("sx_error"), r.get("measure_error")
        ok_q = True
        if not _valid_pos(t1):
            bad(f"qubit {lq} ({role}) T1 {t1!r} is not a finite value > 0 (fail closed)")
            ok_q = False
        if not _valid_pos(t2):
            bad(f"qubit {lq} ({role}) T2 {t2!r} is not a finite value > 0 (fail closed)")
            ok_q = False
        if not _valid_err(sqe):
            bad(f"qubit {lq} ({role}) sx error {sqe!r} is not a finite value in (0, 1) (fail closed)")
            ok_q = False
        if not _valid_err(mer):
            bad(f"qubit {lq} ({role}) measure error {mer!r} is not a finite value in (0, 1) (fail closed)")
            ok_q = False
        if not ok_q:
            continue
        if lq == st["control_local"]:
            if mer > L["readout_error_max_control"]:
                reasons.append(f"control readout {mer:.2e} > {L['readout_error_max_control']:.1e}")
            if mer > L["sim_region"]["readout_error_max"]:
                sim_out.append(f"control readout {mer:.2e} > simulated {L['sim_region']['readout_error_max']:.1e}")
            s += 8.0 * mer
        if t1 < L["t1_min_us"]:
            reasons.append(f"qubit {lq} T1 {t1:.0f} us < {L['t1_min_us']:.0f}")
        if t2 < L["t2_min_us"]:
            reasons.append(f"qubit {lq} T2 {t2:.0f} us < {L['t2_min_us']:.0f}")
        if t1 < L["sim_region"]["t1_min_us"]:
            sim_out.append(f"qubit {lq} T1 {t1:.1f} us < simulated {L['sim_region']['t1_min_us']:.1f}")
        if t2 < L["sim_region"]["t2_min_us"]:
            sim_out.append(f"qubit {lq} T2 {t2:.1f} us < simulated {L['sim_region']['t2_min_us']:.1f}")
        if sqe > L["sim_region"]["sq_error_max"]:
            sim_out.append(f"qubit {lq} sx error {sqe:.1e} > simulated {L['sim_region']['sq_error_max']:.2e}")
        s += 42.7e-6 / (t1 * 1e-6) / 2
        s += 42.7e-6 / (t2 * 1e-6) / 2
    if invalid:
        s = None                  # no rank for an unvalidated layout (ok is False; s4a_layout ranks only ok rows)
    return dict(embedding=list(emb), control_physical=m[st["control_local"]], score=s, ok=(not reasons) and not invalid,
                reasons=reasons, inside_simulated_region=(not sim_out) and not invalid, outside_reasons=sim_out,
                edge_errors=edges, control_readout_error=ro, qubits={str(k): qrow[k] for k in qrow})


# ============================================================================================ result readers
def pub_rows(pr, reg_a="ca", reg_b="cb"):
    import numpy as np
    out = {}
    for r in (reg_a, reg_b):
        arr = np.asarray(getattr(pr.data, r).array)
        v = np.zeros(arr.shape[0], dtype=np.int64)
        for j in range(arr.shape[1]):
            v = (v << 8) | arr[:, j].astype(np.int64)
        out[r] = v
    return out


def execution_spans(result):
    md = getattr(result, "metadata", None) or {}
    ex = md.get("execution") if isinstance(md, dict) else None
    if not ex:
        return dict(available=False)
    spans = ex.get("execution_spans") if isinstance(ex, dict) else None
    if spans is None:
        return dict(available=False)
    rows = []
    try:
        for s in spans:
            rows.append(dict(start=str(getattr(s, "start", None)), stop=str(getattr(s, "stop", None)),
                             size=getattr(s, "size", None)))
    except Exception as exc:
        return dict(available=True, error=f"{type(exc).__name__}")
    return dict(available=True, n_spans=len(rows), spans=rows)


# ============================================================================================ usage (API facts M02 / M03)
def parse_usage(metrics):
    """job.metrics() -> dict(usage_s or None, status, valid, value_ru, unit, raw_keys).  usage_s counts only if
    usage.status == 'complete' and qpu_charge_time_seconds is a finite number >= 0 (REST 2026-03-15; job.usage()
    returns 0 while pending and is never used as a measurement)."""
    u = (metrics or {}).get("usage") if isinstance(metrics, dict) else None
    if not isinstance(u, dict):
        return dict(usage_s=None, status=None, valid=False, reason="NO_USAGE_BLOCK")
    st = u.get("status")
    v = u.get("qpu_charge_time_seconds")
    out = dict(status=st, value_ru=u.get("value") if valid_number(u.get("value")) else None, unit=u.get("unit"),
               raw_keys=sorted(str(k) for k in u))
    if "quantum_seconds" in u:
        out["legacy_quantum_seconds_present"] = True           # recorded only (removed by REST 2026-03-15)
    if str(st).lower() != "complete":
        return dict(out, usage_s=None, valid=False, reason="USAGE_STATUS_NOT_COMPLETE")
    if not valid_number(v):
        return dict(out, usage_s=None, valid=False, reason="QPU_CHARGE_TIME_INVALID")
    return dict(out, usage_s=float(v), valid=True, reason="OK")


def remaining_usage(service):
    """Remaining allowance in SECONDS read by name (M03).  Returns (seconds or None, clean record without ids)."""
    try:
        u = service.usage()
    except Exception as exc:
        return None, dict(error=f"{type(exc).__name__}")
    if not isinstance(u, dict):
        return None, dict(_type=type(u).__name__)
    clean = {str(k): v for k, v in u.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    clean["_other_keys"] = sorted(str(k) for k, v in u.items() if not (isinstance(v, (int, float))
                                                                        and not isinstance(v, bool)))
    rem = u.get("usage_remaining_seconds")
    if valid_number(rem):
        return float(rem), dict(clean, _source="usage_remaining_seconds")
    lim = u.get("usage_limit_seconds") if valid_number(u.get("usage_limit_seconds")) else u.get("usage_allocation_seconds")
    con = u.get("usage_consumed_seconds")
    if valid_number(lim) and valid_number(con):
        return max(float(lim) - float(con), 0.0), dict(clean, _source="limit_or_allocation_minus_consumed")
    return None, dict(clean, _source="none (no time field; *_ru values are never read as seconds)")


def remaining_for_rule(service_value, dashboard_value):
    """Value used by rule W: the smaller of the service value (by name) and the dashboard value (--remaining-s); at
    least one must be a valid number.  Returns (value or None, record)."""
    vals = [v for v in (service_value, dashboard_value) if valid_number(v)]
    rec = dict(service_s=service_value, dashboard_s=dashboard_value)
    if dashboard_value is not None and not valid_number(dashboard_value):
        return None, dict(rec, used=None, reason="DASHBOARD_VALUE_INVALID")
    if not vals:
        return None, dict(rec, used=None, reason="REMAINING_NOT_GIVEN")
    return min(vals), dict(rec, used=min(vals), reason="OK")


def runtime_metrics(job):
    out = {}
    try:
        out["metrics"] = job.metrics()
    except Exception as exc:
        out["metrics_error"] = f"{type(exc).__name__}: {exc}"[:300]
    out["usage"] = parse_usage(out.get("metrics"))
    try:
        out["status"] = str(job.status())
    except Exception as exc:
        out["status_error"] = f"{type(exc).__name__}"
    try:
        out["error_message"] = job.error_message()
    except Exception:
        pass
    return out


# ============================================================================================ IBM runtime (lazy)
def runtime_module():
    try:
        import qiskit_ibm_runtime as QR
    except ImportError:
        raise SystemExit("qiskit-ibm-runtime is not installed in this Python (operator venv, guide section 1.1)")
    return QR


def _semver_ge(ver, minimum=(0, 52)):
    """True iff the version string is a final numeric release major.minor[.patch...] (no rc/a/b/dev) and >= minimum."""
    if not isinstance(ver, str) or not ver.strip():
        return False
    toks = ver.strip().split(".")
    if len(toks) < 2 or any((not t.isdigit()) for t in toks):
        return False
    parts = (int(toks[0]), int(toks[1]))
    return parts >= tuple(minimum)


def runtime_check(cfg, campaign, submitting):
    """The installed qiskit-ibm-runtime must satisfy the registered pin >= 0.52.0 (or be the chain's STUB for a
    rehearsal).  A rehearsal configuration can never submit to the real service.  v4.4: every registered job uses ONE
    shot count for all its PUBs (0.52+ refuses per-PUB shots inside one job)."""
    QR = runtime_module()
    st = settings(campaign)["runtime"]
    is_stub = bool(getattr(QR, "__r6_stub__", False))
    ver = getattr(QR, "__version__", None)
    if cfg.get("rehearsal") and submitting and not is_stub:
        raise SystemExit("REFUSED: this is a REHEARSAL workspace; it submits only to the chain's stub runtime")
    if not is_stub and not _semver_ge(ver, (0, 52)):
        raise SystemExit(f"REFUSED: qiskit-ibm-runtime {ver} installed, registered pin {st['pin']} (API facts M01: "
                         "0.52+ requires ONE shot count per job); install a version >= 0.52.0 and repeat api_smoke.py")
    return dict(version=ver, stub=is_stub, pin=st["pin"])


def runtime_service(cfg):
    QR = runtime_module()
    name = cfg.get("account_name")
    return QR.QiskitRuntimeService(name=name) if name else QR.QiskitRuntimeService()


def make_sampler(backend, campaign, cap_s, overrides=None, offline=False, tags=None):
    """SamplerV2 with the REGISTERED options: no twirling, no DD, no other mitigation, init_qubits as registered,
    default rep_delay, max_execution_time = cap (top-level), job tags.  offline=True -> qiskit-aer (no IBM)."""
    so = dict(settings(campaign)["sampler"])
    so.update(overrides or {})
    if not valid_number(cap_s) or int(cap_s) != cap_s or cap_s <= 0:
        raise SystemExit(f"REFUSED: cap {cap_s!r} is not a positive integer number of seconds")
    record = dict(max_execution_time=int(cap_s), twirling_enable_gates=False, twirling_enable_measure=False,
                  dynamical_decoupling=False, init_qubits=bool(so["init_qubits"]), rep_delay=so.get("rep_delay"),
                  job_tags=list(tags or []))
    if offline:
        from qiskit_aer.primitives import SamplerV2 as AerSampler
        return AerSampler(options=dict(run_options=dict(seed_simulator=20261207))), dict(record, offline=True)
    QR = runtime_module()
    s = QR.SamplerV2(mode=backend)
    s.options.max_execution_time = int(cap_s)
    s.options.dynamical_decoupling.enable = False
    s.options.twirling.enable_gates = False
    s.options.twirling.enable_measure = False
    s.options.execution.init_qubits = bool(so["init_qubits"])
    if so.get("rep_delay") is not None:
        s.options.execution.rep_delay = float(so["rep_delay"])
    if tags:
        s.options.environment.job_tags = list(tags)
    record["sampler_class"] = f"{type(s).__module__}.{type(s).__name__}"
    record["runtime_version"] = getattr(QR, "__version__", None)
    try:
        record["options_dump"] = str(s.options)[:4000]
    except Exception:
        pass
    return s, record


def job_tags(cfg, campaign, job_name):
    """Registered tags of one job of this registration (environment.job_tags: <= 8 tags of <= 86 characters)."""
    pre = settings(campaign)["job_tags"]["prefix"]
    return [pre, f"reg-{cfg['campaign_sha256'][:16]}", f"job-{job_name}", f"att-{cfg['attempt_id']}"]


# ============================================================================================ idempotent submission
def intent_path(ws, job):
    return os.path.join(ws, "operator", f"intent_{job}.json")


def record_path(ws, job):
    return os.path.join(ws, "operator", f"job_{job}.json")


def guard_before_submit(ws, job):
    if os.path.exists(record_path(ws, job)):
        raise SystemExit(f"REFUSED: job {job} already has an IBM job record (one registered job = one IBM job)")
    ip = intent_path(ws, job)
    if os.path.exists(ip):
        st = load_json(ip).get("state")
        if st != "void":
            raise SystemExit(f"REFUSED: an earlier submission of {job} may have reached IBM (intent state {st}). Run "
                             f"`... reconcile --job {job}` (lists IBM jobs by tag; adopts an existing one)")


def submit_job(ws, cfg, campaign, job, sampler, pubs, tags, plan_record):
    """Write the intent record, call sampler.run ONCE, write the job record.  Any exception after the intent is
    written leaves the intent 'ambiguous' (reconcile before any retry)."""
    guard_before_submit(ws, job)
    if job == targets_job(campaign) and cfg.get("instance"):         # w15/w16 sigma S4 + L1-N3: one sigma, one data batch
        burns = [u for u in instance_uses(cfg["instance"]) if u.get("burn") and not (
            u.get("attempt_id") == cfg.get("attempt_id") and u.get("kind") == "targets_job_submission_intent")]
        if burns:
            raise SystemExit(f"REFUSED: the instance is BURNED ({burns[0]['kind']}, attempt "
                             f"{burns[0].get('attempt_id')}): job {job} is not submitted with this sigma; a new attempt "
                             "needs a NEW re-blinded instance")
    ip = intent_path(ws, job)
    prev = load_json(ip) if os.path.exists(ip) else None
    nonce = secrets.token_hex(4)
    intent = dict(job=job, state="submitting", time_utc=now_utc(), tags=list(tags), nonce=nonce,
                  campaign_sha256=cfg["campaign_sha256"], attempt_id=cfg["attempt_id"],
                  n_pubs=len(pubs), shots=[int(p[2]) for p in pubs], cap_s=plan_record.get("cap_s"),
                  plan_record=plan_record,
                  previous_void_intents=(prev or {}).get("previous_void_intents", []) + ([prev] if prev else []))
    dump_json(intent, ip)
    if job == targets_job(campaign):        # w15 FIXER sigma S4: the target circuits (with their IDs) leave the operator
        instance_record(cfg, ws, "targets_job_submission_intent", job=job, nonce=nonce)    # side -> instance burned
    event(ws, "submit_intent", job=job, nonce=nonce)
    try:
        rjob = sampler.run(pubs)
        jid = rjob.job_id()
    except BaseException as exc:
        intent.update(state="ambiguous", error=f"{type(exc).__name__}: {exc}"[:600], error_time_utc=now_utc())
        dump_json(intent, ip)
        event(ws, "submit_ambiguous", job=job, error=intent["error"][:200])
        raise SystemExit(f"SUBMISSION OF {job} AMBIGUOUS ({type(exc).__name__}). Do NOT run submit again. Run "
                         f"`reconcile --job {job}`: it lists IBM jobs with tags {tags} and adopts an existing one.")
    rec = dict(plan_record, step="submit", job=job, job_id=jid, submitted=True, submit_time_utc=now_utc(),
               tags=list(tags), nonce=nonce, adopted=False)
    sha = dump_json(rec, record_path(ws, job))
    intent.update(state="submitted", job_id=jid)
    dump_json(intent, ip)
    ledger_add(ws, job, jid, plan_record.get("cap_s"), rec["submit_time_utc"])
    event(ws, "submitted", job=job, job_id=jid, cap_s=plan_record.get("cap_s"))
    return rec, sha


def reconcile_job(ws, cfg, campaign, job, service, dashboard_shows_none=False, cancel_duplicates=False,
                  plan_record=None):
    """After an ambiguous submission (or before any retry): list IBM jobs of this registration with the job's tags.
    Returns the decision dict and writes the job record when a job is adopted."""
    ip = intent_path(ws, job)
    if not os.path.exists(ip):
        raise SystemExit(f"nothing to reconcile: no intent record for {job}")
    intent = load_json(ip)
    if os.path.exists(record_path(ws, job)) and intent.get("state") == "submitted":
        return dict(decision="ALREADY_RECORDED", job_id=load_json(record_path(ws, job))["job_id"])
    tags = intent["tags"]
    after = parse_utc(intent["time_utc"]) - datetime.timedelta(hours=1)
    found = list(service.jobs(job_tags=list(tags), created_after=after, limit=50))
    rows = []
    for j in found:
        try:
            cd = getattr(j, "creation_date", None)
            cd = cd.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if hasattr(cd, "astimezone") else str(cd)
        except Exception:
            cd = None
        rows.append(dict(job_id=j.job_id(), creation_utc=cd, status=str(j.status())))
    rows.sort(key=lambda r: (r["creation_utc"] or "", r["job_id"]))
    out = dict(job=job, time_utc=now_utc(), tags=tags, n_found=len(rows), found=rows)
    if not rows:
        if not dashboard_shows_none:
            out["decision"] = "NONE_FOUND_CHECK_DASHBOARD"
            dump_json(out, os.path.join(ws, "operator", f"reconcile_{job}.json"))
            return out
        intent.update(state="void", void_time_utc=now_utc(), void_reason="no IBM job with the tags; dashboard "
                      "checked by the user (--dashboard-shows-none)")
        dump_json(intent, ip)
        out["decision"] = "VOID_RETRY_ALLOWED"
        dump_json(out, os.path.join(ws, "operator", f"reconcile_{job}.json"))
        event(ws, "reconcile_void", job=job)
        return out
    reg = rows[0]                                       # registered rule: earliest creation = the registered job
    dups = rows[1:]
    plan_record = dict(intent.get("plan_record") or {}, **(plan_record or {}))
    rec = dict(plan_record, step="submit", job=job, job_id=reg["job_id"], submitted=True,
               submit_time_utc=reg["creation_utc"] or intent["time_utc"], tags=tags, adopted=True,
               duplicates=[d["job_id"] for d in dups], cap_s=(plan_record or {}).get("cap_s", intent.get("cap_s")))
    dump_json(rec, record_path(ws, job))
    intent.update(state="submitted", job_id=reg["job_id"], adopted=True)
    dump_json(intent, ip)
    ledger_add(ws, job, reg["job_id"], rec["cap_s"], rec["submit_time_utc"])
    cancelled = []
    for d in dups:
        ledger_add(ws, job + "#dup", d["job_id"], rec["cap_s"], d["creation_utc"] or now_utc(), duplicate=True)
        if cancel_duplicates:
            try:
                service.job(d["job_id"]).cancel()
                cancelled.append(d["job_id"])
            except Exception as exc:
                cancelled.append(f"{d['job_id']}: cancel failed ({type(exc).__name__})")
    out.update(decision="ADOPTED" if not dups else "ADOPTED_EARLIEST_DUPLICATES_PRESENT", adopted=reg["job_id"],
               duplicates=[d["job_id"] for d in dups], cancelled=cancelled,
               rule="the earliest-created IBM job carrying the registered tags is the registered job; later ones are "
                    "cancelled, never fetched or analysed, and their usage counts (cap + tolerance if not reported)")
    dump_json(out, os.path.join(ws, "operator", f"reconcile_{job}.json"))
    event(ws, "reconcile", job=job, decision=out["decision"], n_found=len(rows))
    return out


def fetch_status(job):
    """Status-first fetch (API facts M06).  Returns dict(state, result or None, detail).  state in PENDING, DONE,
    CUT_BY_CAP, FAILED, CANCELLED."""
    st = str(job.status()).upper().split(".")[-1]
    if st in ("INITIALIZING", "QUEUED", "RUNNING", "VALIDATING"):
        return dict(state="PENDING", status=st, result=None)
    if st == "DONE":
        return dict(state="DONE", status=st, result=job.result())
    msg = None
    try:
        msg = job.error_message()
    except Exception:
        pass
    if st == "CANCELLED":
        return dict(state="CANCELLED", status=st, result=None, error_message=msg)
    cut = False
    try:
        job.result()
    except Exception as exc:
        cut = type(exc).__name__ == "RuntimeJobMaxTimeoutError"
        msg = msg or f"{type(exc).__name__}: {exc}"[:300]
    if msg and ("1305" in str(msg) or "max_execution_time" in str(msg).lower()
                or "maximum execution time" in str(msg).lower()):
        cut = True
    return dict(state="CUT_BY_CAP" if cut else "FAILED", status=st, result=None, error_message=msg)


# ============================================================================================ ledger (window accounting)
def ledger_path(ws):
    return os.path.join(ws, "operator", "ledger.json")


def ledger(ws):
    p = ledger_path(ws)
    return load_json(p) if os.path.exists(p) else dict(format="r6-hw-ledger/1", entries=[], R_start=None)


def ledger_add(ws, job, job_id, cap_s, time_utc, duplicate=False):
    L = ledger(ws)
    L["entries"].append(dict(job=job, job_id=job_id, cap_s=cap_s, submit_time_utc=time_utc, usage_s=None,
                             usage_status=None, duplicate=duplicate))
    dump_json(L, ledger_path(ws))


def ledger_set_usage(ws, job, usage_s, status):
    L = ledger(ws)
    for e in L["entries"]:
        if e["job"] == job:
            e["usage_s"], e["usage_status"] = usage_s, status
    dump_json(L, ledger_path(ws))


def ledger_set_R_start(ws, value):
    L = ledger(ws)
    if L.get("R_start") is None:
        L["R_start"] = value
        L["R_start_time_utc"] = now_utc()
        dump_json(L, ledger_path(ws))
    return L["R_start"]


def executed_for_budget(ws):
    """[(name, submitted cap, usage or None)] of this attempt (registered jobs; duplicates counted as extra entries)."""
    out = []
    for e in ledger(ws)["entries"]:
        out.append((e["job"].split("#")[0], e["cap_s"], e["usage_s"]))
    return out


def prior_window_usage(cfg, BV, R):
    """Counted usage of earlier attempts (other workspaces) of this registration inside the rolling window, from the
    ledgers recorded at preflight (frozen then: entries only leave the window later, so this is conservative)."""
    return float(sum(a["counted_s"] for a in cfg.get("prior_attempts", [])))


# ============================================================================================ run-file inventory
INVENTORY_FORMAT = "r6-hw-run-files/3"          # /3 (w15 FIXER sigma S1): public form only
MANIFEST_PUBLIC_KEY = "INSTANCE:operator manifest (salted commitment)"


def inventory_files(cfg, campaign):
    """Files chain R executes or reads (relative to r6_dir, or absolute for an instance): every reference script, the
    chain modules, the probe circuits, the hardened-audit files (registration list), every pinned decision-path module,
    the pre-job circuits, the analyst view and allow-list, the operator manifest (hash only: never the circuits one by
    one), and the run configuration itself (key WS:run_config.json)."""
    out = set()
    ref = os.path.join(cfg["r6_dir"], cfg["package"], "guide", "ref")
    out |= {os.path.relpath(os.path.join(ref, f), cfg["r6_dir"]) for f in os.listdir(ref) if f.endswith(".py")}
    pd = os.path.join(cfg["r6_dir"], cfg["package"], "protocol44")
    out |= {os.path.relpath(os.path.join(pd, f), cfg["r6_dir"]) for f in os.listdir(pd) if f.endswith(".py")}
    st = settings(campaign)["probe_circuits"]
    pdir = rp(cfg, st["dir"])
    for f in sorted(os.listdir(pdir)):
        if f.endswith((".qasm", ".json")):
            out.add(os.path.relpath(os.path.join(pdir, f), cfg["r6_dir"]))
    out |= set(cfg["hardened_audit"]["files"])
    out |= set(v for v in cfg["modules"].values())
    out |= {p["circuit"] for p in campaign["calibration_prejob"]["pubs"]}
    for k in ("analyst_view", "allowlist", "manifest"):
        out.add(cfg[k])
    rd = campaign.get("reblind_derivation") or {}          # w14 PART integrate fix F2: registered re-blind files
    for k in ("rule_file", "tool_file", "check_file"):
        if rd.get(k):
            out.add(rd[k])
    return sorted(out)


def inventory(cfg, campaign, ws):
    """The run-file inventory, PUBLIC FORM ONLY (w15 FIXER sigma S1; V-eval5 H2-f).  Keys: paths relative to r6_dir,
    'INSTANCE:<basename>' for an instance's public files (analyst view, allow-list; their sha256 are in the derived
    registration), 'INSTANCE:operator manifest (salted commitment)' for an instance's operator manifest and
    'WS:run_config.json'.  The operator manifest enters ONLY as the salted commitment of its CURRENT bytes
    (manifest_commitment_now; equal to the registered value iff unchanged), never as its plain sha256: that value is an
    unsalted function of sigma (THEOREM_v4_2 B4 requirement 6) and v4.2 wrote it into operator/preflight.json, which
    the return package publishes (sigma recoverable by enumerating the 10! x 2! assignments).  The same public form is
    what operator/preflight.json records, what load_config re-verifies and what RUN_FILES.sha256 publishes; no
    unsalted sigma-dependent value (and no digest over one) is ever computed for a run record."""
    inv = {}
    for rel in inventory_files(cfg, campaign):
        if cfg.get("manifest_commitment_sha256") and rel == cfg["manifest"]:
            inv[MANIFEST_PUBLIC_KEY] = manifest_commitment_now(cfg)
        elif os.path.isabs(rel):
            inv["INSTANCE:" + os.path.basename(rel)] = sha256_file(rel)
        else:
            inv[rel] = sha256_file(rp(cfg, rel))
    inv["WS:run_config.json"] = sha256_file(os.path.join(ws, "run_config.json"))
    return inv


def inventory_digest(inv):
    return sha256_text("".join(f"{k}:{v}\n" for k, v in sorted(inv.items())))


def public_inventory(cfg, inv):
    """Kept for callers of v4.2: the inventory is already in public form (S1); returned unchanged."""
    return dict(inv)


def write_run_files(ws, cfg, campaign):
    inv = inventory(cfg, campaign, ws)
    lines = [f"# R6 hardware run files ({INVENTORY_FORMAT}); publish BEFORE any data (guide 0.3)",
             f"# chain: {CHAIN}; attempt {cfg['attempt_id']}; rehearsal={cfg.get('rehearsal')}",
             f"# run-file set digest (public form): {inventory_digest(inv)}",
             f"{cfg['campaign_sha256']}  REGISTRATION {os.path.basename(cfg['campaign'])}"]
    lines += [f"{v}  {k}" for k, v in sorted(inv.items())]
    p = os.path.join(ws_paths(ws)["publish"], "RUN_FILES.sha256")
    with open(p, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return dict(form="public", sha256=inv, digest=inventory_digest(inv), publish_file=p,
                publish_file_sha256=sha256_file(p))


# ============================================================================================ code integrity (v4.3)
# Campaign v4.3, decision H-D8 item 2 (V-eval5 H2-c2, H6 probe K27): the bytes that run must be the bytes whose sha256
# is the registration pin.  guide/ref/verified_run.py starts every chain R entry point with python -I -B
# -X pycache_prefix=<fresh empty directory> and executes the script and every package module from verified bytes; the
# checks below (called by verified_run.py before the script runs, by s0_preflight before anything is written and by
# load_config at every step) refuse cached / native code, links, extra files and pin differences in the package and
# bytecode in the workspace (with its analyst directories) and in the instance.
BYTECODE_DIR = "__pycache__"
BYTECODE_SUFFIXES = (".pyc", ".pyo")
NATIVE_SUFFIXES = (".so", ".pyd", ".dylib", ".pth")
LAUNCHER = os.path.join(HERE, "verified_run.py")


def bytecode_problems(root, label):
    """Every __pycache__ directory and .pyc / .pyo file under root (links are not followed)."""
    out = []
    if not root or not os.path.lexists(root):
        return out
    for dp, dn, fs in os.walk(root, followlinks=False):
        for x in sorted(dn + fs):
            xl = x.lower()
            if xl == BYTECODE_DIR or xl.endswith(BYTECODE_SUFFIXES):
                out.append(f"{label}: bytecode {os.path.relpath(os.path.join(dp, x), root)}")
        dn[:] = [x for x in dn if x.lower() != BYTECODE_DIR]
    return out


def package_tree_problems(r6_dir, package_rel, pins):
    """The package directory against the registration pins: no symbolic link, special file, bytecode, native module or
    .pth anywhere; in a CODE directory (one holding a pinned .py file) every entry is a pinned file; every pinned file
    of the package exists and equals its pin."""
    import stat as _st
    root = os.path.join(r6_dir, package_rel)
    pre = package_rel.rstrip("/") + "/"
    pinned = {k: v for k, v in pins.items() if k.startswith(pre)}
    code_dirs = {os.path.dirname(k) for k in pinned if k.endswith(".py")}
    if os.path.islink(root) or not os.path.isdir(root):
        return [f"package directory {package_rel} is missing or a link"]
    P, seen = [], set()
    for dp, dn, fs in os.walk(root, followlinks=False):
        rel_dp = os.path.relpath(dp, r6_dir)
        keep = []
        for x in sorted(dn + fs):
            p = os.path.join(dp, x)
            rel = os.path.relpath(p, r6_dir)
            mode = os.lstat(p).st_mode
            xl = x.lower()
            if _st.S_ISLNK(mode):
                P.append(f"symbolic link {rel}")
            elif not (_st.S_ISDIR(mode) or _st.S_ISREG(mode)):
                P.append(f"not a regular file or directory: {rel}")
            elif xl == BYTECODE_DIR or xl.endswith(BYTECODE_SUFFIXES):
                P.append(f"bytecode {rel}")
            elif xl.endswith(NATIVE_SUFFIXES):
                P.append(f"native module or path hook {rel}")
            elif rel_dp in code_dirs and rel not in pinned and not (
                    _st.S_ISDIR(mode) and any(k.startswith(rel + "/") for k in pinned)):   # v4.4: a sub-directory of pinned files is allowed
                P.append(f"extra {'directory' if _st.S_ISDIR(mode) else 'file'} {rel} in a code directory (not "
                         "pinned)")
            elif _st.S_ISDIR(mode):
                keep.append(x)
            elif rel in pinned:
                seen.add(rel)
                if sha256_file(p) != pinned[rel]:
                    P.append(f"{rel} differs from its registration pin")
        dn[:] = [x for x in dn if x in keep]
    P += [f"pinned file {rel} is missing" for rel in sorted(set(pinned) - seen)]
    return P


def boot_problems(r6_dir, package_rel, pins, ws=None, instance=None):
    """verified_run.py before any script byte runs: the package tree, the workspace and the instance."""
    return package_tree_problems(r6_dir, package_rel, pins) + bytecode_problems(ws, "workspace") + \
        bytecode_problems(instance, "instance")


def integrity_problems(cfg, campaign, ws):
    """s0_preflight (before anything is written) and load_config (every step): the same checks for a configuration."""
    P = []
    if ((campaign.get("operator_chain") or {}).get("package")) != cfg.get("package"):
        P.append("the registration's operator_chain.package is not this package")
    return P + boot_problems(cfg["r6_dir"], cfg["package"], campaign.get("pins") or {}, ws, cfg.get("instance"))


def launcher_cmd(cfg, python, script):
    """Command that runs a pinned script (e.g. the leak scan) through verified_run.py with this registration."""
    return [python, "-I", "-B", LAUNCHER, "--registration", rp(cfg, cfg["campaign"]), "--registration-sha256",
            cfg["campaign_sha256"], script]


def fresh_pycache_dir():
    """An empty 0700 directory outside the repository for `-X pycache_prefix=` of a child interpreter (the caller
    removes it with shutil.rmtree)."""
    import tempfile
    d = tempfile.mkdtemp(prefix="r6_pyc_")
    os.chmod(d, 0o700)
    if inside(d, REPO_DEFAULT):
        raise SystemExit(f"REFUSED (integrity): temporary directory {d} inside the research repository")
    return d


def load_config(ws, verify=True):
    """run_config.json of the workspace.  verify=True (every step after the preflight): the configuration and every
    run file must equal the preflight record (= the published RUN_FILES.sha256), and the package, the workspace and
    the instance must pass integrity_problems (v4.3)."""
    path = os.path.join(ws, "run_config.json")
    if not os.path.exists(path):
        raise SystemExit(f"no run_config.json in {ws}: run s0_preflight.py first")
    cfg = load_json(path)
    if cfg.get("format") != CONFIG_FORMAT:
        raise SystemExit("REFUSED: run_config.json has an unknown format (a w13 configuration?)")
    if verify:
        pre = os.path.join(ws, "operator", "preflight.json")
        if not os.path.exists(pre):
            raise SystemExit(f"REFUSED: no preflight record in {ws}")
        rec = load_json(pre).get("run_files")
        if not rec:
            raise SystemExit("REFUSED: the preflight record has no run-file inventory (preflight failed)")
        campaign, _, _ = load_campaign(cfg)
        now = inventory(cfg, campaign, ws)
        if now != rec["sha256"]:
            diff = sorted(k for k in set(now) | set(rec["sha256"]) if now.get(k) != rec["sha256"].get(k))
            raise SystemExit(f"REFUSED: {len(diff)} run file(s) differ from the preflight / published list: "
                             + ", ".join(diff[:6]))
        probs = integrity_problems(cfg, campaign, ws)
        if probs:
            raise SystemExit(f"REFUSED (integrity): {len(probs)} problem(s): " + "; ".join(probs[:6]))
    return cfg


def parse_hex(v, what):
    h = (v or "").strip().lower()
    if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
        raise SystemExit(f"REFUSED: {what}: not a sha256 hex value")
    return h


def require_public_run_files(ws, public_hex):
    p = os.path.join(ws_paths(ws)["publish"], "RUN_FILES.sha256")
    if not public_hex:
        raise SystemExit("REFUSED: publish publish/RUN_FILES.sha256 first, download it back and pass its sha256 "
                         "(s5_publish.py readback prints it): --public-run-files HEX")
    if parse_hex(public_hex, "--public-run-files") != sha256_file(p):
        raise SystemExit("REFUSED: the published RUN_FILES.sha256 differs from the local one")
    return sha256_file(p)


# ============================================================================================ hardened audit (C2)
def load_hardened(cfg, campaign):
    """C2: every hardened-audit file listed by the registration (isa_audit.py, referee_isa_audit.py, common.py,
    audit_config.json, vendor copy + provenance) must equal its registration pin AT LOAD; the audit module and its
    config are executed / parsed from exactly those verified bytes."""
    files = cfg["hardened_audit"]["files"]
    raw = {}
    for rel in files:
        pin = campaign["pins"].get(rel)
        if pin is None:
            raise SystemExit(f"REFUSED: hardened-audit file {rel} is not pinned by the registration")
        with open(rp(cfg, rel), "rb") as fh:
            b = fh.read()
        if sha256_bytes(b) != pin:
            raise SystemExit(f"REFUSED: hardened-audit file {os.path.basename(rel)} differs from its registration pin")
        raw[os.path.basename(rel)] = (rel, b)
    need = ("isa_audit.py", "referee_isa_audit.py", "common.py", "audit_config.json", "circuit_audit_w10.py")
    miss = [n for n in need if n not in raw]
    if miss:
        raise SystemExit(f"REFUSED: the registration's hardened-audit list lacks {miss}")
    rel, b = raw["isa_audit.py"]
    spec = importlib.util.spec_from_file_location("w14_isa_audit", rp(cfg, rel))
    A = importlib.util.module_from_spec(spec)
    sys.modules["w14_isa_audit"] = A
    exec(compile(b, rp(cfg, rel), "exec"), A.__dict__)
    acfg = json.loads(raw["audit_config.json"][1].decode("utf-8"))
    if acfg.get("format") != "w12-isa-audit-config/1":
        raise SystemExit("REFUSED: unknown hardened-audit config format")
    vrel, vb = raw["circuit_audit_w10.py"]
    if sha256_bytes(vb) != campaign["pins"].get("w10_tools/referee/circuit_audit.py"):
        raise SystemExit("REFUSED: the hardened audit's vendor copy differs from the registered audit pin")
    spec = importlib.util.spec_from_file_location("w14_registered_audit_vendor", rp(cfg, vrel))
    REG = importlib.util.module_from_spec(spec)
    sys.modules["w14_registered_audit_vendor"] = REG
    exec(compile(vb, rp(cfg, vrel), "exec"), REG.__dict__)
    codes = {r: sha256_bytes(b_) for _n, (r, b_) in raw.items()}
    return A, acfg, REG, codes


# ============================================================================================ sealed material (referee)
# w14 PART integrate fix F9 (THEOREM_v4_2 section B4 requirement 12 (i); orchestrator item 2): TWO seals.
#   PSI   = S0: KAT IDs -> key, KF ID -> none (+ the Job B order seed, cfg["pub_order_seed"]); read by the gate, Job B
#           validity, the audits and the order tools BEFORE any data.
#   SIGMA = target IDs -> key; opened ONLY by s4g_referee.py final, after the decode commitments and the duplicate-key
#           block are public, and ONLY when a verdict on the targets is due (w15 FIXER sigma S3: the targets job has
#           exported and analysed data; load_sigma_checked refuses otherwise; close-out and s6_package never open it).
# A canonical (non-instance) REHEARSAL registration has one exposed map (w8): its non-target part is PSI, its target
# part SIGMA (rehearsal only; hardware needs an instance).
def _open_commitment(cfg, campaign, which):
    rb = campaign["reblinding"]
    m = load_json(rp(cfg, cfg[f"{which}_map"]))
    sec = load_json(rp(cfg, cfg[f"{which}_secret"]))
    tag = rb["commitment_scheme"]["tags"][which]
    if sec.get("tag") not in (None, tag):
        raise SystemExit(f"REFUSED: the {which.upper()} seal secret carries another tag")
    com = sha256_bytes(tag.encode() + bytes.fromhex(sec["salt_hex"]) + canonical(m))
    if com != rb[f"{which}_commitment_sha256"]:
        raise SystemExit(f"REFUSED: the {which.upper()} seal does not open its registered commitment")
    return m


def _canonical_rehearsal_map(cfg, campaign, roles):
    RF = load_module(cfg, campaign, "referee_x3")
    full = RF.load_sealed(rp(cfg, cfg["sealed_map"]))
    reg = {str(p["id"]): p["role"] for j in campaign["jobs"] for p in j["pubs"]}
    return {"circuits": {cid: dict(role=v["role"] or reg.get(cid), key=v["key"]) for cid, v in full.items()
                         if (v["role"] or reg.get(cid)) in roles and cid in reg}}


def load_psi_checked(cfg, campaign):
    """REFEREE / AUDIT.  The PSI seal {"circuits": {KAT / KF ID: {role, key}}} as a dict (never a target)."""
    if campaign.get("reblinding"):
        m = _open_commitment(cfg, campaign, "psi")
        if any(v.get("role") == "target" for v in m["circuits"].values()):
            raise SystemExit("REFUSED: the PSI seal holds a target entry")
        return {"circuits": m["circuits"]}
    return _canonical_rehearsal_map(cfg, campaign, ("kat", "kf"))


def targets_job(campaign):
    """Name of the registered job that carries the target PUBs (v4.x: B)."""
    t = [j["name"] for j in campaign["jobs"] if j.get("kind") == "targets" or
         any(p.get("role") == "target" for p in j["pubs"])]
    return t[0] if t else None


def verdict_due(campaign, ws):
    """w15 FIXER sigma S3: a verdict on the targets is due iff the targets job has exported AND analysed data in this
    workspace (handoff/decode_<T>.json and handoff/shots_<T>.json).  Only then may the SIGMA seal be opened (by
    s4g_referee.py final).  An attempt that stopped before (probe / pre-job DO_NOT_START, audit alarm, gate STOP, rule
    U2 / H, Job B window, cut / failed / refused Job A or B, ...) is closed out with the SIGMA seal CLOSED."""
    t = targets_job(campaign)
    P = ws_paths(ws)
    return bool(t) and os.path.exists(os.path.join(P["handoff"], f"decode_{t}.json")) and \
        os.path.exists(os.path.join(P["handoff"], f"shots_{t}.json"))


# ---------------------------------------------------------------------------- instance use ledger (w15 FIXER sigma S4)
# Instance reuse rule (THEOREM_v4_2 B4 requirements 3, 6, 12): an instance is BURNED as soon as
#   (a) its SIGMA seal was opened (hwlib.load_sigma_checked: recorded BEFORE the seal is read), or
#   (b) sigma-dependent material left the operator side: the submission intent of the targets job (its circuits carry
#       the target IDs to IBM; recorded BEFORE sampler.run), or the user publishes / hands over operator_side/ or
#       referee_sealed/ of a return package, an ISA / circuit file or any other per-ID file (recorded by the user with
#       `s6_package.py --ws $WS --record-burn "<what left>"`).
# A burned instance is never used for a new attempt: s0_preflight refuses a NEW workspace on it; the next attempt needs a
# NEW re-blind (reblind_v4x.py prepare).  An attempt that stopped before (a) and (b) leaves the instance reusable; its
# close-out and its return package do not open the SIGMA seal and carry no unsalted sigma-dependent value.
INSTANCE_LEDGER = "USE_LEDGER.jsonl"
BURN_KINDS = ("sigma_seal_opened", "targets_job_submission_intent", "user_recorded_release")


def instance_ledger_path(instance_dir):
    return os.path.join(instance_dir, INSTANCE_LEDGER)


def instance_record(cfg, ws, kind, **kw):
    """Append one line (no ID, no key) to $INST/USE_LEDGER.jsonl (instance runs only; mode 0600).  Burn kinds are
    written BEFORE the action they record (fail safe)."""
    inst = cfg.get("instance")
    if not inst:
        return None
    p = instance_ledger_path(inst)
    rec = dict(time_utc=now_utc(), kind=kind, burn=kind in BURN_KINDS, ws=ws, attempt_id=cfg.get("attempt_id"),
               campaign_sha256=cfg.get("campaign_sha256"), **kw)
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a") as fh:
        fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    if ws:
        event(ws, "instance_" + kind, burn=rec["burn"], **kw)
    return rec


def instance_uses(instance_dir):
    p = instance_ledger_path(instance_dir)
    if not os.path.exists(p):
        return []
    with open(p) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def instance_burn_reasons(instance_dir, campaign_sha256=None, prior_ws=()):
    """Burn records of an instance: its USE_LEDGER.jsonl plus (defense in depth) the event logs / job records of the
    given earlier workspaces of the SAME derived registration (an instance's derived sha256 is unique: salted
    commitments).  Returns a list of short reasons (no ID, no key); empty = reusable."""
    out = [f"{u['kind']} ({u.get('time_utc')}, attempt {u.get('attempt_id')})" for u in instance_uses(instance_dir)
           if u.get("burn")]
    for d in prior_ws:
        try:
            pc = load_json(os.path.join(d, "run_config.json"))
        except Exception:
            continue
        if campaign_sha256 is None or pc.get("campaign_sha256") != campaign_sha256:
            continue
        ev = events(d)
        if any(e.get("step") in ("sigma_seal_opened", "instance_sigma_seal_opened",
                                 "instance_targets_job_submission_intent", "instance_user_recorded_release")
               for e in ev):
            out.append(f"earlier workspace {d}: SIGMA opened or sigma-dependent material released (event log)")
        try:
            camp = load_json(rp(pc, pc["campaign"]))
            t = targets_job(camp)
        except Exception:
            t = "B"
        if t and (os.path.exists(intent_path(d, t)) or os.path.exists(record_path(d, t))):
            out.append(f"earlier workspace {d}: job {t} submission intent / record exists")
        if os.path.exists(os.path.join(d, "referee_sealed", "opened_map.json")):
            out.append(f"earlier workspace {d}: opened SIGMA map exists")
    return out


def load_sigma_checked(cfg, campaign, ws):
    """REFEREE FINAL VERDICT ONLY.  The SIGMA seal {"circuits": {target ID: {role, key}}}; refuses unless a verdict on
    the targets is due (w15 FIXER sigma S3: the targets job has exported and analysed data), the decode commitments are
    public (their files exist in publish/) for every job with data and no final verdict exists yet.  Burns the instance
    (USE_LEDGER.jsonl) BEFORE the seal is read."""
    P = ws_paths(ws)
    if not verdict_due(campaign, ws):
        raise SystemExit("REFUSED: no verdict is due (the targets job has no exported and analysed data): the SIGMA "
                         "seal stays closed (close-out / package of a stopped attempt never open it)")
    for j in campaign["jobs"]:
        if os.path.exists(os.path.join(P["handoff"], f"decode_{j['name']}.json")) and \
                not os.path.exists(os.path.join(P["publish"], f"commitments_{j['name']}.txt")):
            raise SystemExit(f"REFUSED: the SIGMA seal opens only after the decode commitments of job {j['name']} are "
                             "public")
    instance_record(cfg, ws, "sigma_seal_opened")
    event(ws, "sigma_seal_opened")
    if campaign.get("reblinding"):
        m = _open_commitment(cfg, campaign, "sigma")
        if any(v.get("role") != "target" for v in m["circuits"].values()):
            raise SystemExit("REFUSED: the SIGMA seal holds a non-target entry")
        return {"circuits": m["circuits"]}
    return _canonical_rehearsal_map(cfg, campaign, ("target",))


def sigma_dependent_digests(cfg, campaign, ws, exclude=()):
    """w15 FIXER sigma S5: {value: label} of every UNSALTED sigma-dependent digest the operator / referee side of this
    attempt holds, computed WITHOUT opening the SIGMA seal: the plain and canonical sha256 of the instance's operator
    manifest, every per-ID delivered circuit sha256 of the instance, the v4.2-style run-file digest with the plain
    manifest hash inside, the plain / canonical sha256 of operator/isa/isa_manifest.json and its per-ID ISA / QPY /
    delivered hashes, and the sha256 of every referee-side file in $WS/referee_sealed/ (files under `exclude` skipped).
    None of these may occur in a file that can become public (return package of every attempt, stopped or not)."""
    out = {}

    def add(v, label):
        if isinstance(v, str) and len(v) == 64:
            out.setdefault(v.lower(), label)
    P = ws_paths(ws)
    if cfg.get("instance"):
        with open(rp(cfg, cfg["manifest"]), "rb") as fh:
            raw = fh.read()
        add(sha256_bytes(raw), "operator manifest: plain sha256")
        man = json.loads(raw.decode("utf-8"))
        add(sha256_bytes(canonical(man)), "operator manifest: canonical sha256")
        for c in man.get("circuits", []):
            add(c.get("sha256"), "per-ID delivered circuit sha256")
        full = {k: v for k, v in inventory(cfg, campaign, ws).items() if not k.startswith("INSTANCE:")}
        for k in ("analyst_view", "allowlist"):
            full[cfg[k]] = sha256_file(rp(cfg, cfg[k]))
        full[cfg["manifest"]] = sha256_bytes(raw)
        add(inventory_digest(full), "v4.2 full run-file digest (plain operator-manifest sha256 inside)")
    im = os.path.join(P["isa"], "isa_manifest.json")
    if os.path.exists(im):
        add(sha256_file(im), "ISA manifest: plain sha256")
        m = load_json(im)
        add(sha256_bytes(canonical(m)), "ISA manifest: canonical sha256")
        for row in (m.get("circuits") or {}).values():
            for k in ("isa_qasm_sha256", "qpy_sha256", "delivered_sha256"):
                add(row.get(k), f"per-ID ISA manifest value ({k})")
    ex = {os.path.realpath(x) for x in exclude}
    for dp, dn, fs in os.walk(P["sealed"]):
        if os.path.realpath(dp) in ex:
            dn[:] = []
            continue
        for f in fs:
            fp = os.path.join(dp, f)
            if os.path.realpath(fp) not in ex and os.path.isfile(fp):
                add(sha256_file(fp), "referee-side file sha256 ($WS/referee_sealed)")
    return out


def hygiene_scan(paths, forbidden, rel_to=None):
    """Search files for the forbidden values: a value occurring anywhere in the (lower-cased) text, or a hex run of >= 12
    characters that is a prefix of a value (truncated hashes).  Returns dict(n_files, n_findings, findings=[{path,
    label, kind}]) -- no value, no ID, no key."""
    import re as _re
    hexrun = _re.compile(r"(?<![0-9a-f])[0-9a-f]{12,}(?![0-9a-f])")
    pre = {}
    for v in forbidden:
        pre.setdefault(v[:12], []).append(v)
    files = []
    for p in paths:
        if os.path.isdir(p):
            for dp, _dn, fs in os.walk(p):
                files += [os.path.join(dp, f) for f in sorted(fs)]
        elif os.path.isfile(p):
            files.append(p)
    findings = []
    for fp in files:
        with open(fp, "rb") as fh:
            text = fh.read().decode("utf-8", errors="ignore").lower()
        where = os.path.relpath(fp, rel_to) if rel_to else fp
        hit = set()
        for v, label in forbidden.items():
            if v in text:
                hit.add((label, "full value"))
        for t in set(hexrun.findall(text)):
            for v in pre.get(t[:12], ()):
                if len(t) < 64 and v.startswith(t):
                    hit.add((forbidden[v], "truncated prefix"))
        findings += [dict(path=where, label=lb, kind=k) for lb, k in sorted(hit)]
    return dict(n_files=len(files), n_forbidden_values=len(forbidden), n_findings=len(findings), findings=findings)


def merged_map(psi, sigma):
    out = dict(psi["circuits"])
    for k, v in sigma["circuits"].items():
        if k in out:
            raise SystemExit("REFUSED: an ID is in both seals")
        out[k] = v
    return {"circuits": out}


def circuit_bound_keys(cfg, campaign, ids):
    """LABEL-INVARIANT binding used by the audits (fix F9): ID -> key of the EXPOSED base circuit (v4.1 delivery, w8)
    of the same role whose text equals the ID's delivered circuit except its '// file id:' line.  It reads no seal of
    the instance (the base map is the exposed w8 map, read through the pinned referee).  Values: int key, None (KF) or
    'NO_MATCH'.  Kept in memory: the caller never writes a target ID -> key pairing before the final verdict."""
    RF = load_module(cfg, campaign, "referee_x3")
    base_map = rp(cfg, "w8_hdirect/referee_sealed/sealed_manifest.json")
    rd = campaign.get("reblind_derivation") or {}
    if rd.get("rule_file"):
        rf = rp(cfg, rd["rule_file"])
        rpin = rd.get("rule_sha256") or (campaign.get("pins") or {}).get(rd["rule_file"])
        if not rpin or sha256_file(rf) != rpin:
            raise SystemExit("REFUSED (integrity): the reblind derivation rule file differs from its registration pin")
        rule = load_json(rf)
        base_map = rp(cfg, rule["inputs"]["source_sealed_map"]["file"])
        if sha256_file(base_map) != rule["inputs"]["source_sealed_map"]["sha256"]:
            raise SystemExit("REFUSED: the exposed base map differs from the derivation rule's sha256")
    old = RF.load_sealed(base_map)
    man_rel = "w8_hdirect/qasm/manifest.json"
    if sha256_file(rp(cfg, man_rel)) != campaign["pins"][man_rel]:
        raise SystemExit("REFUSED: the base operator manifest differs from its pin")
    man = load_json(rp(cfg, man_rel))
    import re as _re
    rx = _re.compile(r"(?m)^// file id: [A-Za-z0-9]+$")
    base = {}
    for c in man["circuits"]:
        if c["id"] not in old:
            continue
        with open(rp(cfg, os.path.join("w8_hdirect", c["file"])), "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != c["sha256"]:
            raise SystemExit("REFUSED: a base circuit differs from the base manifest")
        base.setdefault((old[c["id"]]["role"] or c.get("role"), rx.sub("", raw.decode("utf-8"))), []).append(
            old[c["id"]]["key"])
    roles = {str(p["id"]): p["role"] for j in campaign["jobs"] for p in j["pubs"]}
    out = {}
    for cid in ids:
        t = read_delivered(cfg, campaign, cid)
        hits = base.get((roles[cid], rx.sub("", t)), [])
        out[cid] = hits[0] if len(hits) == 1 and t.count(f"// file id: {cid}") == 1 else "NO_MATCH"
    return out


def load_seed_block(cfg, campaign, BPO=None):
    """REFEREE ONLY.  The sealed Job B order block {seed, commitment_sha256}; its commitment must equal the
    registration's for the registered Job B ID list."""
    s = load_json(rp(cfg, cfg["pub_order_seed"]))
    blk = s.get("pub_order", s)
    po = campaign["job_b_pub_order"]
    if BPO is not None:
        ids = [p["id"] for p in job_by_name(campaign, po["job"])["pubs"]]
        if BPO.commitment(blk["seed"], ids) != po["commitment_sha256"]:
            raise SystemExit("REFUSED: the sealed seed does not open the registered Job B order commitment")
    return blk


# ============================================================================================ offline fake backend
def fake_heavy_hex_backend(distance=5, seed=5):
    from qiskit.providers.fake_provider import GenericBackendV2
    from qiskit.transpiler import CouplingMap
    cm = CouplingMap.from_heavy_hex(distance)
    return GenericBackendV2(cm.size(), basis_gates=["cz", "rz", "sx", "x", "id"], coupling_map=cm, control_flow=True,
                            seed=seed)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]
