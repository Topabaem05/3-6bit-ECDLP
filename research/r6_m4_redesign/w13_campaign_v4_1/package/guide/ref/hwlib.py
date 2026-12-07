"""hwlib.py -- shared helpers of the OPERATOR GUIDE reference scripts (w13_campaign_v4_1/package/guide/ref; copied
from w12_hw_package/guide/ref and amended by the w13 PART fixes, see the package PROVENANCE.json).

These scripts are the reference commands of OPERATOR_GUIDE_KO.md.  They only CALL the pinned campaign tools
(w10_tools/*, w11_campaign_v4/referee_v4.py) after checking each file's sha256 against the registration pins, and the
standard qiskit / qiskit-ibm-runtime API.  They never modify a pinned file.

Safety rules built in:
  * qiskit-ibm-runtime is imported LAZILY, only inside functions that talk to IBM (runtime_service, submit, fetch).
    Every other function (and the whole offline self-test) runs without it.
  * No credential is ever read, written or printed here.  The account must be saved by the user with
    QiskitRuntimeService.save_account(...) (default file ~/.qiskit/qiskit-ibm.json, outside the repository).
  * Nothing here writes a file-ID -> key pairing outside a directory named referee_sealed/.
  * The run workspace must be OUTSIDE the research repository (tools/autosync.sh pushes every repository change).
  * Every path and constant comes from a run_config.json, so a protocol amendment (e.g. v4.1, or a re-blinded
    delivery with new IDs) only changes the configuration, not the scripts.
w13 additions (PART fixes):
  * fix 5: s0_preflight records the sha256 of every reference script and every package file chain R executes or
    reads (hardened audit, KF-G, calibration circuits) and writes $WS/publish/RUN_FILES.sha256 (registration sha256 +
    those files) for publication BEFORE any data; every later step re-hashes the files and refuses on a difference
    (verify_inventory);
  * the HARDENED ISA audit (package audit_tests/isa_audit.py: KF fixed law, CAL pattern, placement E1-E3, CZ
    skeleton, instrument equality) is MANDATORY in s4c_audit next to the registered audit; s4d_submit refuses
    without both;
  * the referee reads every commitment from the PUBLIC RECORD (--public-commitment JOB=HEX), never only from the
    local publish/ copy;
  * v4.1 operating features (run_config "v41" block): KF-G (alpha_KF = 1e-3, blocking only), sealed + committed
    Job B PUB-order randomisation, calibration pre-job (KF0, CALZ, CALT, CALZXT; results only lead to "do not start").
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import itertools
import json
import math
import os
import sys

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
R6_DEFAULT = _find_r6(HERE)                                                   # research/r6_m4_redesign
REPO_DEFAULT = os.path.abspath(os.path.join(R6_DEFAULT, "..", ".."))       # repository root
PKG_DEFAULT = os.path.dirname(os.path.dirname(HERE))                         # the package holding guide/ and audit_tests/
PKG_REL = os.path.relpath(PKG_DEFAULT, R6_DEFAULT)

CONFIG_FORMAT = "r6-hw-run-config/1"

DEFAULT_CONFIG = {
    "format": CONFIG_FORMAT,
    "protocol": "campaign v4 rev 1",
    "r6_dir": R6_DEFAULT,
    "repo_root": REPO_DEFAULT,
    # registration (paths relative to r6_dir)
    "campaign": "w11_campaign_v4/campaign_v4.json",
    "campaign_sha256": "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a",
    "revisions": "w11_campaign_v4/campaign_v4_revisions.json",
    # operator-side circuit bundle and referee-side sealed map
    "manifest": "w8_hdirect/qasm/manifest.json",
    "manifest_base": "w8_hdirect",
    "sealed": "w8_hdirect/referee_sealed/sealed_manifest.json",
    "allowlist": "w11_campaign_v4/analyst_allowlist_v4.json",
    # pinned code (every one must appear in campaign["pins"] with the same relative path)
    "modules": {
        "export_shots": "w10_tools/operator/export_shots.py",
        "circuit_audit": "w10_tools/referee/circuit_audit.py",
        "referee_x3": "w10_tools/referee/referee.py",
        "referee": "w11_campaign_v4/referee_v4.py",
        "budget": "w10_tools/budget/budget.py",
        "analyst": "w10_tools/analyst/analyst.py",
        "leakscan": "w10_tools/leakscan.py",
    },
    # T5 layout of the delivered circuits (physical-qubit QASM): local qubits and edges, control = hub
    "local_qubits": [2, 3, 4, 16, 23],
    "local_edges": [[2, 3], [3, 4], [3, 16], [16, 23]],
    "control_local": 3,
    "transpile": {"optimization_level": 1, "seed_transpiler": 11},
    # layout filters (operator heuristics, NOT registered rules; see guide section 4.1)
    "layout": {
        "cz_error_max": 5.0e-3,           # w11 checklist item 4
        "readout_error_max_control": 3.0e-2,
        "t1_min_us": 100.0,
        "t2_min_us": 50.0,
        # region covered by the registered simulations (K-layered e2, K-mcm5 e_ro, K-median x1.5 T1/T2)
        "sim_region": {"cz_error_max": 3.35e-3, "readout_error_max": 5.0e-2, "t1_min_us": 176.7, "t2_min_us": 90.7,
                       "sq_error_max": 3.75e-4},
    },
    # sampler options (registration: operator_procedure item 4)
    "sampler": {"twirling": False, "dynamical_decoupling": False, "init_qubits": True, "rep_delay": None},
    "account_name": None,
    "backend": None,
    # probe (guide section 3; NOT part of the campaign registration)
    "probe": {"P1_cap_s": 20, "P1b_cap_s": 10, "P2_cap_s": 3, "P2_shots": 16384,
              "reserve_s": 45},
    # protocol amendment placeholder (guide section 0.4).  null for v4 rev 1.
    "amendment": None,
    # w13: package files chain R executes or reads (paths relative to r6_dir); hashed at preflight and published
    "package": PKG_REL,
    "hardened_audit": {"dir": PKG_REL + "/audit_tests", "config": "audit_config.json", "required": True},
    # w13: v4.1 operating features (guide section 0.4); null = rev 1 procedure.  Template: guide/v41_config_template.json
    "v41": None,
}

V41_DEFAULT = {
    "id": "v4.1 (decision H-D6)",
    "kfg": {"enabled": True, "alpha_kf": 1e-3, "module": PKG_REL + "/guide/ref/kfg_v41.py",
            "on_gate_job": "STOP", "on_later_job": "INVALID"},
    "pub_order": {"jobs": ["B"], "mode": "sealed_runtime"},
    # block: rehearsal stand-in; a registration with a "calibration_prejob" block overrides it (s3c_calib.block)
    "calib_prejob": {"required": True, "block": PKG_REL + "/guide/calib/calib_prejob_block_rehearsal.json",
                     "max_age_h": 2},
}


# ============================================================================================ basics
def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def sha256_text(s):
    return sha256_bytes(s.encode("utf-8"))


def dump_json(obj, path):
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=str, ensure_ascii=False)
    os.replace(tmp, path)
    return sha256_file(path)


def load_json(path):
    with open(path) as fh:
        return json.load(fh)


def say(*a):
    print(*a, flush=True)


# ============================================================================================ workspace / config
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


def check_workspace(ws, cfg, allow_inside_repo=False):
    """The run workspace must be outside the repository and outside any git work tree (autosync pushes it)."""
    problems = []
    if inside(ws, cfg["repo_root"]):
        problems.append("workspace is inside the research repository (tools/autosync.sh would push it)")
    g = git_ancestor(ws)
    if g is not None:
        problems.append(f"workspace is inside a git work tree ({g})")
    if problems and not allow_inside_repo:
        raise SystemExit("REFUSED: " + "; ".join(problems))
    return problems


def ws_paths(ws):
    d = dict(ws=ws, operator=os.path.join(ws, "operator"), isa=os.path.join(ws, "operator", "isa"),
             sealed=os.path.join(ws, "referee_sealed"), publish=os.path.join(ws, "publish"),
             handoff=os.path.join(ws, "handoff"), probe=os.path.join(ws, "operator", "probe"),
             ret=os.path.join(ws, "return"))
    return d


def make_workspace(ws):
    p = ws_paths(ws)
    for k in ("operator", "isa", "sealed", "publish", "handoff", "probe"):
        os.makedirs(p[k], exist_ok=True)
    try:
        os.chmod(p["sealed"], 0o700)
    except OSError:
        pass
    return p


def load_config(ws, verify=True):
    """run_config.json of the workspace.  verify=True (every step after the preflight): the package files must equal
    the preflight inventory, i.e. the published RUN_FILES.sha256 (w13 fix 5)."""
    path = os.path.join(ws, "run_config.json")
    if not os.path.exists(path):
        raise SystemExit(f"no run_config.json in {ws}: run s0_preflight.py --ws {ws} first")
    cfg = load_json(path)
    if cfg.get("format") != CONFIG_FORMAT:
        raise SystemExit("run_config.json has an unknown format")
    if verify:
        verify_inventory(ws, cfg)
    return cfg


def rp(cfg, rel):
    """Path relative to r6_dir (absolute paths are kept)."""
    return rel if os.path.isabs(rel) else os.path.join(cfg["r6_dir"], rel)


# ============================================================================================ registration
def load_campaign(cfg):
    """Read the campaign file ONCE, check its sha256 against the expected value, parse those bytes."""
    path = rp(cfg, cfg["campaign"])
    with open(path, "rb") as fh:
        raw = fh.read()
    sha = sha256_bytes(raw)
    if sha != cfg["campaign_sha256"]:
        raise SystemExit(f"REFUSED: campaign sha256 {sha} != expected {cfg['campaign_sha256']}")
    return json.loads(raw.decode("utf-8")), sha, path


def load_pinned(cfg, campaign, key, modname=None):
    """Execute a pinned module from exactly the bytes whose sha256 equals the registration pin."""
    rel = cfg["modules"][key]
    pin = campaign["pins"].get(rel)
    if pin is None:
        raise SystemExit(f"REFUSED: {rel} is not pinned in the campaign file")
    path = rp(cfg, rel)
    with open(path, "rb") as fh:
        raw = fh.read()
    if sha256_bytes(raw) != pin:
        raise SystemExit(f"REFUSED: {rel} sha256 differs from the registration pin")
    name = modname or f"pinned_{key}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def manifest_circuits(cfg):
    """Operator-side: {id: (absolute qasm path, sha256, role)} from the delivery manifest."""
    man = load_json(rp(cfg, cfg["manifest"]))
    base = rp(cfg, cfg["manifest_base"])
    return {str(c["id"]): (os.path.join(base, c["file"]), c["sha256"], c.get("role")) for c in man["circuits"]}


def calibration_circuits(cfg, campaign):
    out = {}
    for cid, rel in campaign["calibration"]["circuits"].items():
        out[str(cid)] = (rp(cfg, rel), campaign["pins"].get(rel), "cal")
    return out


def all_circuit_sources(cfg, campaign):
    src = dict(manifest_circuits(cfg))
    src.update(calibration_circuits(cfg, campaign))
    return src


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


def verify_registration(cfg):
    """Counts only (no per-ID output): campaign sha, revision log, pins on disk, delivery manifest, CAL circuits."""
    campaign, sha, path = load_campaign(cfg)
    res = dict(campaign_sha256=sha, revision=campaign.get("revision"), pins_total=0, pins_ok=0, pins_bad=[],
               manifest_total=0, manifest_ok=0, cal_total=0, cal_ok=0, job_ids_resolved=True)
    for rel, pin in campaign.get("pins", {}).items():
        res["pins_total"] += 1
        p = rp(cfg, rel)
        if os.path.exists(p) and sha256_file(p) == pin:
            res["pins_ok"] += 1
        else:
            res["pins_bad"].append(rel)
    for cid, (p, pin, _role) in manifest_circuits(cfg).items():
        res["manifest_total"] += 1
        res["manifest_ok"] += int(os.path.exists(p) and sha256_file(p) == pin)
    for cid, (p, pin, _role) in calibration_circuits(cfg, campaign).items():
        res["cal_total"] += 1
        res["cal_ok"] += int(pin is not None and os.path.exists(p) and sha256_file(p) == pin)
    src = all_circuit_sources(cfg, campaign)
    for j in campaign["jobs"]:
        for pub in j["pubs"]:
            if str(pub["id"]) not in src:
                res["job_ids_resolved"] = False
    rev = rp(cfg, cfg["revisions"]) if cfg.get("revisions") else None
    if rev and os.path.exists(rev):
        log = load_json(rev)
        res["revision_log_last_sha256"] = log[-1]["new_sha256"] if log else None
        res["revision_log_matches"] = bool(log) and log[-1]["new_sha256"] == sha
    for key in cfg["modules"]:
        if cfg["modules"][key] not in campaign["pins"]:
            res.setdefault("modules_not_pinned", []).append(key)
    res["ok"] = (not res["pins_bad"] and res["manifest_ok"] == res["manifest_total"] and res["cal_ok"] == res["cal_total"]
                 and res["job_ids_resolved"] and res.get("revision_log_matches", True)
                 and not res.get("modules_not_pinned"))
    return res, campaign


def read_delivered(cfg, campaign, cid):
    """Delivered QASM text of one ID after the sha256 check (operator side)."""
    src = all_circuit_sources(cfg, campaign)
    p, pin, _role = src[str(cid)]
    with open(p, "rb") as fh:
        raw = fh.read()
    if pin is None or sha256_bytes(raw) != pin:
        raise SystemExit("REFUSED: a delivered circuit differs from its pinned sha256")
    return raw.decode("utf-8")


# ============================================================================================ circuits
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
            # blocks use the outer circuit's qubits in qiskit >= 1; map by position
            for bq in used_qubits(blk):
                s.add(circ.find_bit(ci.qubits[bq]).index if bq < len(ci.qubits) else bq)
    return s


def register_shape(circ):
    return {r.name: r.size for r in circ.cregs}


def t5_embeddings(edges):
    """All placements (p2, p3, p4, p16, p23) of the T5 tree on an undirected coupling graph:
    hub h = p3 with neighbours a = p2, b = p4, c = p16; d = p23 a neighbour of c, all distinct."""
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
    """initial_layout for a delivered circuit with n_virtual qubits: local qubit q -> emb position; unused virtual
    qubits are parked on distinct physical qubits outside the embedding (they carry no operation)."""
    m = dict(zip(local_qubits, emb))
    bad = sorted(set(used) - set(m))
    if bad:
        raise SystemExit(f"REFUSED: the circuit uses qubits outside the T5 template: {bad}")
    free = iter([p for p in range(n_physical) if p not in set(emb)])
    return [m[v] if v in m else next(free) for v in range(n_virtual)]


# ============================================================================================ backend / calibration
def backend_basics(backend):
    out = dict(name=getattr(backend, "name", None), num_qubits=getattr(backend, "num_qubits", None))
    tgt = backend.target
    ops = sorted(tgt.operation_names)
    out["operation_names"] = ops
    out["if_else"] = "if_else" in ops
    out["measure_2_in_target"] = "measure_2" in ops
    conf = None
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
        out["max_shots"] = getattr(conf, "max_shots", None)
        out["max_experiments"] = getattr(conf, "max_experiments", None)
        out["processor_type"] = getattr(conf, "processor_type", None)
        out["basis_gates"] = list(getattr(conf, "basis_gates", []) or [])
    out["dt_s"] = getattr(backend, "dt", None)
    for k in ("cz", "ecr", "cx"):
        if k in ops:
            out["two_qubit_gate"] = k
            break
    return out


def calibration_snapshot(backend):
    """Per-qubit and per-edge numbers from backend.target (works for IBM backends and offline fakes)."""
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
            snap["properties_raw"] = props.to_dict()
    except Exception as exc:                                     # offline fakes, or a deprecated call
        snap["properties_raw_error"] = f"{type(exc).__name__}: {exc}"[:300]
    return snap


def edge_error(snap, a, b):
    for k in (f"{a}-{b}", f"{b}-{a}"):
        if k in snap["edges"] and snap["edges"][k]["error"] is not None:
            return float(snap["edges"][k]["error"])
    return None


def snapshot_edges(snap):
    out = set()
    for k in snap["edges"]:
        a, b = (int(x) for x in k.split("-"))
        out.add((min(a, b), max(a, b)))
    return sorted(out)


def score_layout(snap, emb, weights, cfg):
    """Heuristic infidelity proxy of one T5 placement (lower is better) + filter flags.  NOT a registered rule."""
    L = cfg["layout"]
    loc = cfg["local_qubits"]
    m = dict(zip(loc, emb))
    h = m[cfg["control_local"]]
    reasons, sim_out = [], []
    s = 0.0
    edges = {}
    for (u, v) in cfg["local_edges"]:
        a, b = m[u], m[v]
        err = edge_error(snap, a, b)
        edges[f"{u}-{v}"] = err
        if err is None:
            reasons.append(f"edge {u}-{v} has no calibration")
            continue
        if err >= 1.0:
            reasons.append(f"edge {u}-{v} reported non-operational (error 1)")
        if err > L["cz_error_max"]:
            reasons.append(f"edge {u}-{v} CZ error {err:.2e} > {L['cz_error_max']:.1e}")
        if err > L["sim_region"]["cz_error_max"]:
            sim_out.append(f"edge {u}-{v} CZ error {err:.2e} > simulated {L['sim_region']['cz_error_max']:.2e}")
        s += weights.get(f"{u}-{v}", 1.0) * err
    qrow = {lq: snap["qubits"].get(str(m[lq]), {}) for lq in loc}
    ro = qrow[cfg["control_local"]].get("measure_error")
    if ro is None:
        reasons.append("control readout error unknown")
    else:
        if ro > L["readout_error_max_control"]:
            reasons.append(f"control readout {ro:.2e} > {L['readout_error_max_control']:.1e}")
        if ro > L["sim_region"]["readout_error_max"]:
            sim_out.append(f"control readout {ro:.2e} > simulated {L['sim_region']['readout_error_max']:.1e}")
        s += 8.0 * ro
    for lq, r in qrow.items():
        t1, t2 = r.get("t1_us"), r.get("t2_us")
        if t1 is not None and t1 < L["t1_min_us"]:
            reasons.append(f"qubit {lq} T1 {t1:.0f} us < {L['t1_min_us']:.0f}")
        if t2 is not None and t2 < L["t2_min_us"]:
            reasons.append(f"qubit {lq} T2 {t2:.0f} us < {L['t2_min_us']:.0f}")
        if t1 is not None and t1 < L["sim_region"]["t1_min_us"]:
            sim_out.append(f"qubit {lq} T1 {t1:.0f} us < simulated {L['sim_region']['t1_min_us']:.0f}")
        if t2 is not None and t2 < L["sim_region"]["t2_min_us"]:
            sim_out.append(f"qubit {lq} T2 {t2:.0f} us < simulated {L['sim_region']['t2_min_us']:.0f}")
        sqe = r.get("sx_error")
        if sqe is not None and sqe > L["sim_region"]["sq_error_max"]:
            sim_out.append(f"qubit {lq} sx error {sqe:.1e} > simulated {L['sim_region']['sq_error_max']:.2e}")
        dur = 42.7e-6
        if t1:
            s += dur / (t1 * 1e-6) / 2
        if t2:
            s += dur / (t2 * 1e-6) / 2
    return dict(embedding=list(emb), control_physical=h, score=s, ok=not reasons, reasons=reasons,
                inside_simulated_region=not sim_out, outside_reasons=sim_out, edge_errors=edges,
                control_readout_error=ro, qubits={str(k): qrow[k] for k in qrow})


# ============================================================================================ probe circuits
PROBE_PAT = "10000111"            # ca[0..3] = 1,0,0,0 -> u = 1; cb[0..3] = 0,1,1,1 -> v = 14; cell 30
PROBE_PATC = "01111000"           # u = 14, v = 1; cell 225


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def probe_circuits():
    """Single-qubit probe circuits with the campaign's classical registers (ca[4], cb[4]); metadata ids are set by
    the caller.  ALIGN: per round, H, measure into ca[i], measure again into cb[i], conditional X reset -> ca[i] = cb[i]
    up to readout error (row alignment of the two registers).  PAT/PATC: CAL-like deterministic patterns (bit order).
    MEMORY: measure into ca[0], then X without reset (with init_qubits=False the next shot starts from this state)."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister

    def base():
        return QuantumCircuit(QuantumRegister(1, "q"), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb"))

    al = base()
    ca, cb = al.cregs
    for i in range(4):
        al.h(0)
        al.measure(0, ca[i])
        al.measure(0, cb[i])
        with al.if_test((cb[i], 1)):
            al.x(0)

    def pat(bits):
        qc = base()
        ca, cb = qc.cregs
        regs = [ca[0], ca[1], ca[2], ca[3], cb[0], cb[1], cb[2], cb[3]]
        for i, c in enumerate(bits):
            if c == "1":
                qc.x(0)
            qc.measure(0, regs[i])
            with qc.if_test((regs[i], 1)):
                qc.x(0)
        return qc

    mem = base()
    mem.measure(0, mem.cregs[0][0])
    mem.x(0)
    return dict(PRB_ALIGN=al, PRB_PAT=pat(PROBE_PAT), PRB_PATC=pat(PROBE_PATC), PRB_MEMORY=mem)


PROBE_JOBS = {
    # name: (list of (id, shots), sampler overrides)
    "P1": ([("PRB_ALIGN", 2048), ("PRB_PAT", 512), ("PRB_PATC", 1024)], {}),
    "P1b": ([("PRB_MEMORY", 2048)], {"init_qubits": False}),
    "P2": ([("PRB_ALIGN", None)], {}),            # shots from config probe.P2_shots
}


def r5_cost(shots_by_pub, duration_us, overhead_s, rep_delay_s, per_pub):
    n_sub = len(shots_by_pub) if per_pub else 1
    return n_sub * overhead_s + sum(shots_by_pub) * (rep_delay_s + duration_us * 1e-6)


def probe_prediction(shots_by_pub):
    """R5 model numbers for a probe job (probe circuits <= 30 us pessimistic, 20 us base)."""
    return dict(base_per_job=r5_cost(shots_by_pub, 20.0, 2.0, 250e-6, False),
                base_per_pub=r5_cost(shots_by_pub, 20.0, 2.0, 250e-6, True),
                pess_per_job=r5_cost(shots_by_pub, 30.0, 5.0, 500e-6, False),
                pess_per_pub=r5_cost(shots_by_pub, 30.0, 5.0, 500e-6, True))


# ============================================================================================ result readers
def pub_rows(pr, reg_a="ca", reg_b="cb"):
    """Row-order integers of both registers of one SamplerPubResult (no counts, no regrouping)."""
    import numpy as np
    out = {}
    for r in (reg_a, reg_b):
        ba = getattr(pr.data, r)
        arr = np.asarray(ba.array)
        v = np.zeros(arr.shape[0], dtype=np.int64)
        for j in range(arr.shape[1]):
            v = (v << 8) | arr[:, j].astype(np.int64)
        out[r] = v
    return out


def runtime_metrics(job):
    """Best-effort extraction of usage numbers from an IBM runtime job (field names vary by version)."""
    out = {}
    for attr in ("metrics",):
        try:
            m = getattr(job, attr)()
            out["metrics"] = m
            u = (m or {}).get("usage", {}) if isinstance(m, dict) else {}
            out["quantum_seconds"] = u.get("quantum_seconds")
            out["seconds"] = u.get("seconds")
        except Exception as exc:
            out["metrics_error"] = f"{type(exc).__name__}: {exc}"[:300]
    try:
        out["usage_estimation"] = getattr(job, "usage_estimation")
    except Exception as exc:
        out["usage_estimation_error"] = f"{type(exc).__name__}: {exc}"[:200]
    try:
        out["usage_method"] = job.usage()
    except Exception as exc:
        out["usage_method_error"] = f"{type(exc).__name__}: {exc}"[:200]
    try:
        out["status"] = str(job.status())
    except Exception as exc:
        out["status_error"] = f"{type(exc).__name__}: {exc}"[:200]
    try:
        out["error_message"] = job.error_message()
    except Exception:
        pass
    return out


def execution_spans(result):
    """Number and extent of execution spans in result.metadata (qiskit-ibm-runtime; absent offline)."""
    md = getattr(result, "metadata", None) or {}
    ex = md.get("execution") if isinstance(md, dict) else None
    if not ex:
        return dict(available=False)
    spans = ex.get("execution_spans") if isinstance(ex, dict) else None
    if spans is None:
        return dict(available=False, execution_keys=list(ex.keys()) if isinstance(ex, dict) else None)
    rows = []
    try:
        for s in spans:
            rows.append(dict(start=str(getattr(s, "start", None)), stop=str(getattr(s, "stop", None)),
                             size=getattr(s, "size", None)))
    except Exception as exc:
        return dict(available=True, error=f"{type(exc).__name__}: {exc}"[:200])
    return dict(available=True, n_spans=len(rows), spans=rows)


# ============================================================================================ IBM runtime (lazy)
def runtime_service(cfg):
    """QiskitRuntimeService from the account the USER saved (never a token argument)."""
    try:
        from qiskit_ibm_runtime import QiskitRuntimeService
    except ImportError:
        raise SystemExit("qiskit-ibm-runtime is not installed in this Python (install it in the operator venv, "
                         "guide section 1)")
    name = cfg.get("account_name")
    return QiskitRuntimeService(name=name) if name else QiskitRuntimeService()


def make_sampler(backend, cfg, cap_s, overrides=None, offline=False, tags=None):
    """SamplerV2 with the registered options: no twirling, no DD, no other mitigation, init_qubits=True, default
    rep_delay, max_execution_time = cap.  offline=True returns the qiskit-aer SamplerV2 (no IBM)."""
    so = dict(cfg["sampler"])
    so.update(overrides or {})
    record = dict(max_execution_time=int(cap_s), twirling_enable_gates=False, twirling_enable_measure=False,
                  dynamical_decoupling=False, init_qubits=bool(so["init_qubits"]), rep_delay=so.get("rep_delay"),
                  job_tags=tags or [])
    if offline:
        from qiskit_aer.primitives import SamplerV2 as AerSampler
        return AerSampler(options=dict(run_options=dict(seed_simulator=20261207))), dict(record, offline=True)
    from qiskit_ibm_runtime import SamplerV2
    s = SamplerV2(mode=backend)
    s.options.max_execution_time = int(cap_s)
    s.options.dynamical_decoupling.enable = False
    s.options.twirling.enable_gates = False
    s.options.twirling.enable_measure = False
    s.options.execution.init_qubits = bool(so["init_qubits"])
    if so.get("rep_delay") is not None:
        s.options.execution.rep_delay = float(so["rep_delay"])
    if tags:
        s.options.environment.job_tags = list(tags)
    try:
        record["options_dump"] = str(s.options)
    except Exception:
        pass
    return s, record


def remaining_usage(service):
    """Best-effort read of the instance's remaining usage (seconds).  Returns (value or None, raw)."""
    try:
        u = service.usage()
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"[:300]
    rem = None
    clean = None
    if isinstance(u, dict):
        for k, v in u.items():
            if "remaining" in str(k).lower() and isinstance(v, (int, float)):
                rem = float(v)
        if rem is None and isinstance(u.get("usage_limit_seconds"), (int, float)) and \
                isinstance(u.get("usage_consumed_seconds"), (int, float)):
            rem = float(u["usage_limit_seconds"]) - float(u["usage_consumed_seconds"])
        # keep only numbers and booleans: account identifiers (instance CRN etc.) are never stored
        clean = {str(k): v for k, v in u.items() if isinstance(v, (int, float, bool))}
        clean["_other_keys"] = sorted(str(k) for k, v in u.items() if not isinstance(v, (int, float, bool)))
    else:
        clean = dict(_type=type(u).__name__)
    return rem, clean


# ============================================================================================ w13: file inventory (fix 5)
INVENTORY_FORMAT = "r6-hw-run-files/1"


def inventory_files(cfg):
    """Files of the package that chain R executes or reads, relative to r6_dir: every reference script, the hardened
    audit (code, config, vendor copy of the registered audit, provenance), the KF-G module and the calibration-pre-job
    circuits and manifest (if the run uses v4.1)."""
    r6 = cfg["r6_dir"]
    out = []
    ref = os.path.join(r6, cfg.get("package", PKG_REL), "guide", "ref")
    out += sorted(os.path.relpath(os.path.join(ref, f), r6) for f in os.listdir(ref) if f.endswith(".py"))
    ha = cfg.get("hardened_audit") or {}
    if ha:
        d = ha["dir"]
        out += [f"{d}/isa_audit.py", f"{d}/referee_isa_audit.py", f"{d}/common.py", f"{d}/{ha['config']}",
                f"{d}/vendor/circuit_audit_w10.py", f"{d}/vendor/PROVENANCE.json"]
    v = cfg.get("v41") or {}
    if v.get("kfg", {}).get("module"):
        out.append(v["kfg"]["module"])
    cp = v.get("calib_prejob") or {}
    if cp.get("block"):
        out.append(cp["block"])
        out += [p["circuit"] for p in load_json(rp(cfg, cp["block"]))["pubs"]]
    return sorted(set(out))


def inventory(cfg):
    return {rel: sha256_file(rp(cfg, rel)) for rel in inventory_files(cfg)}


def inventory_digest(inv):
    return sha256_text("".join(f"{k}:{v}\n" for k, v in sorted(inv.items())))


def verify_inventory(ws, cfg):
    """Every step: the package files must be byte-identical to the preflight record (and to the published list)."""
    pre = os.path.join(ws, "operator", "preflight.json")
    if not os.path.exists(pre):
        raise SystemExit(f"REFUSED: no preflight record in {ws} (run s0_preflight.py first)")
    rec = load_json(pre).get("run_files")
    if not rec:
        raise SystemExit("REFUSED: the preflight record has no run-file inventory (re-run s0_preflight.py)")
    now = inventory(cfg)
    if now != rec["sha256"]:
        diff = sorted(k for k in set(now) | set(rec["sha256"]) if now.get(k) != rec["sha256"].get(k))
        raise SystemExit(f"REFUSED: {len(diff)} package file(s) differ from the preflight / published list: "
                         + ", ".join(diff[:5]))
    return rec


def write_run_files(ws, cfg, campaign_sha, campaign_rel):
    """$WS/publish/RUN_FILES.sha256 (shasum format): registration + every run file.  Publish before any data."""
    inv = inventory(cfg)
    lines = [f"# R6 hardware run files ({INVENTORY_FORMAT}); publish BEFORE any data (guide 0.1, U-3)",
             f"# protocol: {cfg.get('protocol')}",
             f"# run-file set digest: {inventory_digest(inv)}",
             f"{campaign_sha}  {campaign_rel}"]
    lines += [f"{v}  {k}" for k, v in sorted(inv.items())]
    p = os.path.join(ws_paths(ws)["publish"], "RUN_FILES.sha256")
    with open(p, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return dict(sha256=inv, digest=inventory_digest(inv), publish_file=p, publish_file_sha256=sha256_file(p))


def parse_public(values):
    """--public-commitment / --public-value arguments 'NAME=HEX' -> {NAME: hex}."""
    out = {}
    for v in values or []:
        if "=" not in v:
            raise SystemExit(f"REFUSED: expected NAME=HEX, got {v!r}")
        k, h = v.split("=", 1)
        h = h.strip().lower()
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise SystemExit(f"REFUSED: {k}: not a sha256 hex value")
        out[k.strip()] = h
    return out


def require_public_run_files(ws, public_hex):
    """The sha256 of RUN_FILES.sha256 as READ FROM THE PUBLIC RECORD must equal the local file's sha256."""
    p = os.path.join(ws_paths(ws)["publish"], "RUN_FILES.sha256")
    if not public_hex:
        raise SystemExit("REFUSED: publish $WS/publish/RUN_FILES.sha256 first and pass the sha256 you read back from "
                         "the PUBLIC record: --public-run-files HEX")
    local = sha256_file(p)
    if public_hex.lower() != local:
        raise SystemExit("REFUSED: the published RUN_FILES.sha256 differs from the local one")
    return local


# ============================================================================================ w13: hardened audit
def load_hardened(cfg, campaign):
    """Package audit_tests/isa_audit.py + config, and the vendor copy of the registered audit (must equal the pin)."""
    ha = cfg["hardened_audit"]
    d = rp(cfg, ha["dir"])
    A = _load_path(os.path.join(d, "isa_audit.py"), "w13_isa_audit")
    acfg = A.load_config(os.path.join(d, ha["config"]))
    pin = campaign["pins"].get("w10_tools/referee/circuit_audit.py")
    vp = os.path.join(d, "vendor", "circuit_audit_w10.py")
    if pin is None or sha256_file(vp) != pin:
        raise SystemExit("REFUSED: the hardened audit's vendor copy differs from the registered audit pin")
    REG = _load_path(vp, "w13_registered_audit_vendor")
    codes = {os.path.relpath(p, cfg["r6_dir"]): sha256_file(p)
             for p in (os.path.join(d, "isa_audit.py"), os.path.join(d, ha["config"]), vp)}
    return A, acfg, REG, codes


def _load_path(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ============================================================================================ w13: v4.1 helpers
def v41(cfg):
    return cfg.get("v41") or None


def shot_cells(shot_file_obj, cid):
    """Row-order cells of one PUB of an exported shot file (base64 bytes, sha256 checked)."""
    import base64
    import numpy as np
    for p in shot_file_obj["pubs"]:
        if str(p["id"]) == str(cid):
            raw = base64.b64decode(p["cells_b64"])
            if sha256_bytes(raw) != p["cells_sha256"]:
                raise SystemExit("REFUSED: a PUB's cells differ from their sha256 in the shot file")
            return np.frombuffer(raw, dtype=np.uint8).astype(np.int64)
    raise SystemExit("REFUSED: a registered PUB is missing from the shot file")


def rule_split(cfg, campaign):
    """(num, den) of the rule-S index split from the PINNED prereg file."""
    rel = "w10_tools/analyst/prereg_rule_s_v3.json"
    pin = campaign["pins"].get(rel)
    p = rp(cfg, rel)
    if pin is None or sha256_file(p) != pin:
        raise SystemExit("REFUSED: the prereg file differs from its pin")
    sp = load_json(p)["rule"]["independence"]["split"]
    return int(sp["num"]), int(sp["den"])


def kfg_job(cfg, campaign, job_name, shot_file_obj):
    """KF-G (v4.1) on every KF PUB of a job.  Returns dict(alarm, rows=[{log_e, threshold_log, ...}] (no ID))."""
    v = v41(cfg)
    if not v or not v.get("kfg", {}).get("enabled"):
        return None
    K = _load_path(rp(cfg, v["kfg"]["module"]), "w13_kfg")
    num, den = rule_split(cfg, campaign)
    rows = []
    for p in job_by_name(campaign, job_name)["pubs"]:
        if p["role"] != "kf":
            continue
        rows.append(K.kfg_from_cells(shot_cells(shot_file_obj, p["id"]), num, den, float(v["kfg"]["alpha_kf"])))
    return dict(job=job_name, alpha_kf=float(v["kfg"]["alpha_kf"]), n_kf=len(rows),
                alarm=any(r["alarm"] for r in rows), rows=rows, module_sha256=sha256_file(rp(cfg, v["kfg"]["module"])))


ORDER_TAG = b"r6-hw-pub-order-commit/1\n"


def order_commitment(job, order, salt_hex):
    payload = json.dumps(dict(job=job, order=list(order)), sort_keys=True, separators=(",", ":")).encode()
    return sha256_bytes(ORDER_TAG + bytes.fromhex(salt_hex) + payload)


def pub_order_jobs(cfg):
    v = v41(cfg)
    if not v or not v.get("pub_order"):
        return []
    return list(v["pub_order"].get("jobs", []))


# ============================================================================================ offline fake backend
def fake_heavy_hex_backend(distance=5, seed=5, bad_edges=0):
    """Offline stand-in for an IBM Heron backend: heavy-hex coupling map, cz/rz/sx/x, control flow (if_else).
    Random calibration numbers from GenericBackendV2.  Used only by the self-test and the offline rehearsal."""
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
