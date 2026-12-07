"""Physics and job store of the H8 stub runtime.

control.json knobs (all optional):
  version, stub_flag                      runtime identity
  setting                                 noise setting of the exact noisy laws (K-median, K-layered, K-median-x1.5, K-good)
  family                                  null or {"kind": "mix", "name": <faults.cellmap name>, "eps": e}
                                          or {"kind": "npz", "family": n3_all|n3_cross|n2f_all|n2f_cross, "eps": "0.2000"}
  scope                                   "all" | "targets" | "kf" | "keys_not_kat" | "slots" (with "slots": [..]) |
                                          "jobs" (with "jobs": [..]) -- which PUBs get the family
  target_ids                              PUBLIC role list used by scope "targets" (from the derived registration)
  pattern_flip                            bit-flip rate on point-mass circuits outside the campaign laws (probes, PRE)
  seed                                    base seed
  pending_reads {job: n}                  first n status() calls answer QUEUED
  usage {job: number | "nan" | "missing" | "negative" | "string"}
  usage_pending_reads {job: n}            first n metrics() calls answer status pending
  usage_never [job]                       usage stays pending forever
  cut [job]                               job ends in ERROR 1305 (cap); P2 is cut unless in p2_not_cut
  raise_before_accept [job]               sampler.run raises before the job exists (connection drop)
  raise_after_accept [job]                job is created, then sampler.run raises (client timeout)
  duplicate_on_submit [job]               two jobs are created, then sampler.run raises
  drop_metadata [job]                     results carry no circuit_metadata
  remaining_base                          allowance (s) before this attempt (default 600)
  usage_fields                            "seconds" (default) | "ru_only"
  alter_after_first_result {job: true}    the stored result changes after the first result() call (service-side
                                          inconsistency; not used for the operator-edit test)
"""
import datetime
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JOBS = os.path.join(ROOT, "_jobs")
os.makedirs(JOBS, exist_ok=True)
DEFAULT_USAGE = {"P1": 4.4, "P1b": 3.2, "P2": 3.4, "PRE": 9.8, "A": 27.0, "B": 63.0}


def control():
    with open(os.path.join(ROOT, "control.json")) as fh:
        return json.load(fh)


def save_control(c):
    with open(os.path.join(ROOT, "control.json"), "w") as fh:
        json.dump(c, fh, indent=1)


def take(key, job):
    c = control()
    lst = list(c.get(key, []))
    if job in lst:
        lst.remove(job)
        c[key] = lst
        save_control(c)
        return True
    return False


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


# ------------------------------------------------------------------------------------------------ backend
def backend(name="ibm_kingston", local=False):
    from qiskit.providers import QubitProperties
    from qiskit.providers.fake_provider import GenericBackendV2
    from qiskit.transpiler import CouplingMap
    c = control()
    cm = CouplingMap.from_heavy_hex(int(c.get("heavy_hex_distance", 7)))
    b = GenericBackendV2(cm.size(), basis_gates=["cz", "id", "rz", "sx", "x"], coupling_map=cm, control_flow=True,
                         seed=int(c.get("backend_seed", 17)))
    rng = np.random.default_rng(int(c.get("backend_seed", 17)))
    t = b.target
    n = b.num_qubits
    bad = set(int(q) for q in c.get("bad_qubits", []))
    qp = []
    for q in range(n):
        t1 = rng.uniform(200e-6, 340e-6) if q not in bad else 60e-6
        t2 = rng.uniform(120e-6, 250e-6) if q not in bad else 40e-6
        qp.append(QubitProperties(t1=t1, t2=t2, frequency=5e9))
    t.qubit_properties = qp
    for q in range(n):
        t["measure"][(q,)].error = float(rng.uniform(0.006, 0.022)) if q not in bad else 0.08
        for g in ("sx", "x"):
            t[g][(q,)].error = float(rng.uniform(1.2e-4, 2.8e-4))
    for qa, ip in t["cz"].items():
        if ip is not None:
            ip.error = float(rng.uniform(1.4e-3, 3.0e-3)) if not (set(qa) & bad) else 9e-3
    b.name = name
    b._r6_local = local

    class _St:
        operational = c.get("operational", True)
        pending_jobs = 2
        status_msg = "active"

    b.status = lambda: _St()

    class _Conf:
        default_rep_delay = c.get("default_rep_delay_s", 250e-6)
        rep_delay_range = [0.0, 500e-6]
        dynamic_reprate_enabled = True
        processor_type = {"family": "Heron", "revision": "2"}
        supported_features = ["qasm3"]
        supported_instructions = ["cz", "id", "rz", "sx", "x", "measure", "delay", "if_else", "reset"]
        basis_gates = ["cz", "id", "rz", "sx", "x"]

    b.configuration = lambda: _Conf()
    b.properties = lambda refresh=False: None
    return b


# ------------------------------------------------------------------------------------------------ physics
_LAWS = None


def laws():
    global _LAWS
    if _LAWS is None:
        z = np.load(os.path.join(ROOT, "laws.npz"))
        _LAWS = {k: z[k] for k in z.files}
    return _LAWS


def _family_law(cls, base, c):
    """the law of one PUB class under the configured family (class: d1..d10, KF, CALA..CALD, or None)."""
    from . import _faults as F
    fam = c.get("family")
    if not fam:
        return base
    if fam["kind"] == "mix":
        return F.mix(base, fam["name"], float(fam["eps"]))
    if fam["kind"] == "npz":
        key = f"{fam['family']}|{cls}|{c.get('setting', 'K-median')}|{fam['eps']}"
        L = laws()
        if cls is not None and key in L:
            return L[key]
        return base
    raise ValueError(fam)


def classify(P, pats):
    """(class, noiseless law) without writing anything: Shor key 'd<k>', 'KF', CAL name, 'POINT', 'OTHER'."""
    from . import _ownsim as S
    if P.max() > 1 - 1e-9:
        cell = int(P.argmax())
        for name, pc in pats.items():
            if pc == cell:
                return name
        return "POINT"
    best, bd = None, 1.0
    for d in range(1, 11):
        t = S.tvd(P, S.ideal_law(d))
        if t < bd:
            best, bd = d, t
    if bd < 1e-6:
        return f"d{best}"
    if P[(np.arange(256) >> 4) != 0].sum() < 1e-12:
        return "KF"
    return "OTHER"


def pub_law(circ, job, pos, cid, c):
    from . import _faults as F
    from . import _ownsim as S
    P0 = S.law_of(circ)
    cls = classify(P0, {k: int(v) for k, v in c.get("cal_cells", {}).items()})
    setting = c.get("setting", "K-median")
    L = laws()
    if job in ("A", "B") and f"base|{cls}|{setting}" in L:
        base = L[f"base|{cls}|{setting}"]
    else:
        base = F.flip_bits(P0, float(c.get("pattern_flip", 0.0)))
    scope = c.get("scope", "all")
    hit = False
    if job in ("A", "B") and c.get("family"):
        if scope == "all":
            hit = True
        elif scope == "targets":
            hit = cid in set(c.get("target_ids", []))
        elif scope == "kf":
            hit = cls == "KF"
        elif scope == "keys_not_kat":
            hit = cls.startswith("d") and int(cls[1:]) not in (2, 3)
        elif scope == "slots":
            hit = job == "B" and pos in set(c.get("slots", []))
        elif scope == "jobs":
            hit = job in set(c.get("jobs", []))
    law = _family_law(cls, base, c) if hit else base
    return F.normalise(law), hit


def run_pubs(pubs, job, jid_seed):
    from . import _faults as F
    c = control()
    rng = np.random.default_rng([int(c.get("seed", 20261208)), jid_seed])
    out = []
    for pos, p in enumerate(pubs):
        circ, shots = p[0], int(p[2]) if len(p) > 2 and p[2] is not None else 4096
        md = dict(circ.metadata or {})
        cid = md.get("id")
        law, hit = pub_law(circ, job, pos, cid, c)
        cells = F.sample_cells(law, shots, rng)
        out.append(dict(cells=cells, metadata=md, hit=hit))
    return out


def to_result(rows, drop_metadata=False):
    from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult
    res = []
    for r in rows:
        x = np.asarray(r["cells"], dtype=np.int64)
        A = (x >> 4).astype(np.uint8).reshape(-1, 1)
        B = (x & 15).astype(np.uint8).reshape(-1, 1)
        md = {"shots": int(len(x))}
        if not drop_metadata:
            md["circuit_metadata"] = dict(r["metadata"])
        res.append(SamplerPubResult(DataBin(ca=BitArray(A, 4), cb=BitArray(B, 4), shape=()), metadata=md))
    return PrimitiveResult(res, metadata={"version": 2})


# ------------------------------------------------------------------------------------------------ job store
def store(job, tags, cap, rows, init_qubits):
    c = control()
    n = len([f for f in os.listdir(JOBS) if f.endswith(".json")])
    jid = f"stub-{job}-{n}-{os.urandom(3).hex()}"
    np.savez_compressed(os.path.join(JOBS, jid + ".npz"), **{f"c{i}": r["cells"] for i, r in enumerate(rows)})
    meta = dict(job=job, tags=list(tags), cap=cap, init_qubits=init_qubits,
                created=now_utc().strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                metadata=[r["metadata"] for r in rows], n_hit=int(sum(r["hit"] for r in rows)),
                pending_reads=int((c.get("pending_reads") or {}).get(job, 0)),
                usage_pending_reads=int((c.get("usage_pending_reads") or {}).get(job, 0)),
                usage=(c.get("usage") or {}).get(job, DEFAULT_USAGE.get(job, 1.0)),
                usage_never=job in c.get("usage_never", []),
                cut=(job in c.get("cut", [])) or (job == "P2" and job not in c.get("p2_not_cut", [])),
                cancelled=False, drop_metadata=job in c.get("drop_metadata", []), n_result_reads=0)
    with open(os.path.join(JOBS, jid + ".json"), "w") as fh:
        json.dump(meta, fh)
    return jid


def load_meta(jid):
    with open(os.path.join(JOBS, jid + ".json")) as fh:
        return json.load(fh)


def save_meta(jid, m):
    with open(os.path.join(JOBS, jid + ".json"), "w") as fh:
        json.dump(m, fh)


def load_rows(jid):
    m = load_meta(jid)
    z = np.load(os.path.join(JOBS, jid + ".npz"))
    return [dict(cells=z[f"c{i}"], metadata=md, hit=False) for i, md in enumerate(m["metadata"])]


def charged(m):
    """seconds the stub service charges for a job (for usage())."""
    if m["cut"] and m["job"] != "P2":
        return float(m["cap"]) + 0.3
    u = m["usage"]
    try:
        u = float(u)
    except (TypeError, ValueError):
        u = DEFAULT_USAGE.get(m["job"], 1.0)
    return u if np.isfinite(u) and u >= 0 else DEFAULT_USAGE.get(m["job"], 1.0)
