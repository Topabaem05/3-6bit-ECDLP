"""stub_runtime_src.py -- SOURCE of the FAKE qiskit_ibm_runtime package used by rehearsal_v44.py (never installed, never
on the import path of a real run: rehearsal_v44.py writes it into a scratch directory and adds that directory to
sys.path of the rehearsal subprocesses only).  It mimics the 0.52 API surface chain R uses (API facts F03-F21):
QiskitRuntimeService(name=).backends()/.backend()/.usage()/.job()/.jobs(job_tags=, created_after=, limit=);
qiskit_ibm_runtime.sampler.SamplerV2(mode=).options.{max_execution_time, dynamical_decoupling.enable,
twirling.enable_gates/enable_measure, execution.init_qubits/rep_delay, environment.job_tags}; job.job_id(), status()
(INITIALIZING/QUEUED/RUNNING/DONE/ERROR/CANCELLED), result() (RuntimeJobMaxTimeoutError when cut), metrics()['usage']
{qpu_charge_time_seconds, value, unit, status pending/complete}, error_message(), cancel(), creation_date;
fake_provider.FakeFez (local mode: runs qiskit-aer immediately); RuntimeEncoder; exceptions.
Behaviour is steered per scenario by <stub dir>/control.json (pending reads, usage values, cut jobs, ambiguous
submissions, duplicates, injected record faults, UNCONDITIONAL 0.52 refusal of mixed shots (v4.4), missing time fields).
It CANNOT show that the real service behaves this way (guide: [미확인-IBM]).
"""

FILES = {}

FILES["__init__.py"] = r'''
"""FAKE qiskit_ibm_runtime (chain R rehearsal stub).  NOT the real package."""
import json as _json, os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_CTL = _json.load(open(_os.path.join(_os.path.dirname(_HERE), "control.json")))
__version__ = _CTL.get("version", "0.52.0")
if _CTL.get("is_stub_flag", True):
    __r6_stub__ = True
from .sampler import SamplerV2
from .service import QiskitRuntimeService
from .encoder import RuntimeEncoder
from . import fake_provider, exceptions
if _CTL.get("sampler_module"):
    SamplerV2.__module__ = _CTL["sampler_module"]
Sampler = SamplerV2
'''

FILES["exceptions.py"] = r'''
class IBMInputValueError(ValueError):
    pass
class RuntimeJobTimeoutError(Exception):
    pass
class RuntimeJobMaxTimeoutError(Exception):
    pass
class RuntimeJobFailureError(Exception):
    pass
'''

FILES["encoder.py"] = r'''
import json
class RuntimeEncoder(json.JSONEncoder):
    def default(self, o):
        return str(o)
'''

FILES["_core.py"] = r'''
import datetime, json, os, pickle, threading
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JOBS = os.path.join(ROOT, "_jobs")
os.makedirs(JOBS, exist_ok=True)
DEFAULT_USAGE = {"P1": 4.2, "P1b": 3.1, "P2": 3.3, "PRE": 9.5, "A": 26.0, "B": 61.0}

def control():
    with open(os.path.join(ROOT, "control.json")) as fh:
        return json.load(fh)

def save_control(c):
    with open(os.path.join(ROOT, "control.json"), "w") as fh:
        json.dump(c, fh, indent=1)

def consume(key, job):
    """True once per listed job (the entry is removed after use)."""
    c = control()
    lst = list(c.get(key, []))
    if job in lst:
        lst.remove(job)
        c[key] = lst
        save_control(c)
        return True
    return False

def backend(name="ibm_kingston", local=False):
    from qiskit.providers.fake_provider import GenericBackendV2
    from qiskit.providers import QubitProperties
    from qiskit.transpiler import CouplingMap
    cm = CouplingMap.from_heavy_hex(5)
    b = GenericBackendV2(cm.size(), basis_gates=["cz", "rz", "sx", "x", "id"], coupling_map=cm, control_flow=True, seed=5)
    t = b.target
    t.qubit_properties = [QubitProperties(t1=300e-6, t2=200e-6, frequency=5e9) for _ in range(b.num_qubits)]
    for q in range(b.num_qubits):
        t["measure"][(q,)].error = 0.01
        t["sx"][(q,)].error = 2e-4
        t["x"][(q,)].error = 2e-4
    for qa, ip in t["cz"].items():
        if ip is not None:
            ip.error = 2e-3
    b.name = name
    b._r6_local = local
    class _St:
        operational = control().get("operational", True)
        pending_jobs = 3
        status_msg = "active"
    b.status = lambda: _St()
    class _Conf:
        default_rep_delay = control().get("default_rep_delay_s", 250e-6)
        rep_delay_range = [20e-6, 2000e-6]
        dynamic_reprate_enabled = True
        processor_type = {"family": "Heron", "revision": 2}
        supported_features = ["qasm3"]
        supported_instructions = ["cz", "rz", "sx", "x", "measure", "if_else"]
        basis_gates = ["cz", "rz", "sx", "x", "id"]
    b.configuration = lambda: _Conf()
    return b

def run_aer(pubs, job=None):
    import numpy as np
    from qiskit_aer.primitives import SamplerV2 as Aer
    from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult
    res = Aer(options=dict(run_options=dict(seed_simulator=11))).run(pubs).result()
    c = control()
    inj = (c.get("inject") or {}).get(job or "", [])
    cp = (c.get("copy_pub") or {}).get(job or "")
    drop = job in c.get("drop_metadata", [])
    if not (inj or cp or drop):
        return res
    ids = [((p[0].metadata or {}).get("id")) for p in pubs]
    arrs = [[np.asarray(pr.data.ca.array).copy(), np.asarray(pr.data.cb.array).copy()] for pr in res]
    for rule in inj:
        i = ids.index(rule["pub"])
        n = arrs[i][0].shape[0]
        k = int(round(rule["frac"] * n))
        rows = np.arange(n)[np.arange(n) % max(1, n // max(1, k)) == 0][:k]
        arrs[i][0][rows, 0] = rule["cell"] >> 4
        arrs[i][1][rows, 0] = rule["cell"] & 15
    if cp:
        i, j = ids.index(cp["to"]), ids.index(cp["from"])
        arrs[i] = [arrs[j][0].copy(), arrs[j][1].copy()]
    out = []
    for pr, (A, B) in zip(res, arrs):
        md = dict(pr.metadata)
        if drop:
            md.pop("circuit_metadata", None)
        out.append(SamplerPubResult(DataBin(ca=BitArray(A, 4), cb=BitArray(B, 4), shape=()), metadata=md))
    return PrimitiveResult(out, metadata={})

def store(job, tags, cap, res, init_qubits):
    c = control()
    n = len([f for f in os.listdir(JOBS) if f.endswith(".json")])
    jid = f"stub-{job}-{n}"
    u = (c.get("usage") or {}).get(job, DEFAULT_USAGE.get(job, 1.0))
    meta = dict(job=job, tags=list(tags), cap=cap, init_qubits=init_qubits,
                created=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                pending_reads=int((c.get("pending_reads") or {}).get(job, 0)),
                usage_pending_reads=int((c.get("usage_pending_reads") or {}).get(job, 0)),
                usage=u, usage_never=job in c.get("usage_never", []), cut=job in c.get("cut", []),
                cancelled=False)
    if cap is not None and job == "P2" and job not in c.get("p2_not_cut", []):
        meta["cut"] = True
    with open(os.path.join(JOBS, jid + ".pkl"), "wb") as fh:
        pickle.dump(res, fh)
    with open(os.path.join(JOBS, jid + ".json"), "w") as fh:
        json.dump(meta, fh)
    return jid

def load_meta(jid):
    with open(os.path.join(JOBS, jid + ".json")) as fh:
        return json.load(fh)

def save_meta(jid, m):
    with open(os.path.join(JOBS, jid + ".json"), "w") as fh:
        json.dump(m, fh)
'''

FILES["job.py"] = r'''
import datetime, pickle, os
from . import _core
from .exceptions import RuntimeJobMaxTimeoutError, RuntimeJobTimeoutError

class RuntimeJobV2:
    def __init__(self, jid):
        self._id = jid
    def job_id(self):
        return self._id
    @property
    def creation_date(self):
        return datetime.datetime.strptime(_core.load_meta(self._id)["created"], "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc)
    def status(self):
        m = _core.load_meta(self._id)
        if m["cancelled"]:
            return "CANCELLED"
        if m["pending_reads"] > 0:
            m["pending_reads"] -= 1
            _core.save_meta(self._id, m)
            return "QUEUED"
        return "ERROR" if m["cut"] else "DONE"
    def result(self, timeout=None):
        m = _core.load_meta(self._id)
        if m["pending_reads"] > 0:
            raise RuntimeJobTimeoutError("stub: job still queued")
        if m["cut"]:
            raise RuntimeJobMaxTimeoutError("Job was cancelled: maximum execution time exceeded (code 1305)")
        with open(os.path.join(_core.JOBS, self._id + ".pkl"), "rb") as fh:
            return pickle.load(fh)
    def metrics(self):
        m = _core.load_meta(self._id)
        u = m["usage"]
        if m["cut"] and m["job"] != "P2":
            u = float(m["cap"]) + 0.4
        if m["usage_never"] or m["usage_pending_reads"] > 0:
            if m["usage_pending_reads"] > 0:
                m["usage_pending_reads"] -= 1
                _core.save_meta(self._id, m)
            return {"usage": {"qpu_charge_time_seconds": 0, "value": 0, "unit": "resource_units", "status": "pending"},
                    "timestamps": {"created": m["created"]}}
        v = float("nan") if u == "nan" else float(u)
        return {"usage": {"qpu_charge_time_seconds": v, "value": v / 60.0, "unit": "resource_units", "status": "complete",
                          "details": []}, "timestamps": {"created": m["created"]}}
    def usage(self):
        return 0.0
    def error_message(self):
        m = _core.load_meta(self._id)
        return "Job was cancelled: maximum execution time exceeded (code 1305)" if m["cut"] else None
    def cancel(self):
        m = _core.load_meta(self._id)
        m["cancelled"] = True
        _core.save_meta(self._id, m)

class _LocalJob:
    def __init__(self, res):
        self._res = res
    def job_id(self):
        return "local"
    def status(self):
        return "DONE"
    def result(self, timeout=None):
        return self._res
'''

FILES["sampler.py"] = r'''
import types, warnings
from . import _core
from .exceptions import IBMInputValueError
from .job import RuntimeJobV2, _LocalJob

class SamplerV2:
    __module__ = "qiskit_ibm_runtime.executor_sampler.sampler"
    def __init__(self, mode=None, options=None):
        ns = types.SimpleNamespace
        self._mode = mode
        self.options = ns(max_execution_time=None, default_shots=None, dynamical_decoupling=ns(enable=None),
                          twirling=ns(enable_gates=None, enable_measure=None),
                          execution=ns(init_qubits=True, rep_delay=None), environment=ns(job_tags=[]))
    def run(self, pubs, shots=None):
        c = _core.control()
        shots = [int(p[2]) for p in pubs]
        if len(set(shots)) > 1:               # v4.4: qiskit-ibm-runtime >= 0.52 -- ALWAYS refused (no control flag)
            raise IBMInputValueError("All pubs must have the same number of shots.")
        if getattr(self._mode, "_r6_local", False):
            return _LocalJob(_core.run_aer(pubs))
        tags = list(self.options.environment.job_tags or [])
        job = next((t[4:] for t in tags if t.startswith("job-")), "?")
        cap = self.options.max_execution_time
        assert self.options.dynamical_decoupling.enable is False and self.options.twirling.enable_gates is False
        if c.get("min_cap") is not None and cap is not None and cap < c["min_cap"]:
            raise ValueError(f"max_execution_time {cap} below the service minimum {c['min_cap']} (stub)")
        if _core.consume("raise_before_accept", job):
            raise ConnectionError("stub: connection dropped before the service accepted the job")
        res = _core.run_aer(pubs, job)
        jid = _core.store(job, tags, cap, res, self.options.execution.init_qubits)
        if _core.consume("duplicate_on_submit", job):
            _core.store(job, tags, cap, res, self.options.execution.init_qubits)
            raise TimeoutError("stub: client timed out after the service accepted (twice)")
        if _core.consume("raise_after_accept", job):
            raise TimeoutError("stub: client timed out after the service accepted the job")
        return RuntimeJobV2(jid)
'''

FILES["service.py"] = r'''
import datetime, os, json
from . import _core
from .job import RuntimeJobV2

class QiskitRuntimeService:
    def __init__(self, channel=None, token=None, name=None, **kw):
        if token:
            raise RuntimeError("the chain must never pass a token")
    def backends(self, **kw):
        return [_core.backend()]
    def backend(self, name):
        return _core.backend(name)
    def usage(self):
        used = 0.0
        for f in os.listdir(_core.JOBS):
            if f.endswith(".json"):
                m = json.load(open(os.path.join(_core.JOBS, f)))
                u = m["usage"]
                if m["cut"] and m["job"] != "P2":
                    u = float(m["cap"]) + 0.4
                used += float(u) if u != "nan" else 0.0
        c = _core.control()
        out = {"usage_consumed_seconds": used, "usage_limit_seconds": 600}
        if not c.get("usage_no_seconds"):
            out["usage_remaining_seconds"] = max(600 - used, 0)
        else:
            out = {}
        out.update({"usage_remaining_ru": max(600 - used, 0) / 60.0, "usage_limit_ru": 10,
                    "instance": "crn:v1:bluemix:public:quantum-computing:us-east:a/FAKE::", "plan": "open"})
        return out
    def job(self, jid):
        return RuntimeJobV2(jid)
    def jobs(self, job_tags=None, created_after=None, limit=10, **kw):
        out = []
        for f in sorted(os.listdir(_core.JOBS)):
            if not f.endswith(".json"):
                continue
            jid = f[:-5]
            m = _core.load_meta(jid)
            if job_tags and not set(job_tags) <= set(m["tags"]):
                continue
            cd = datetime.datetime.strptime(m["created"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
            if created_after is not None and cd < created_after:
                continue
            out.append(RuntimeJobV2(jid))
        return out[:limit]
'''

FILES["fake_provider.py"] = r'''
from . import _core
class FakeFez:
    def __new__(cls):
        return _core.backend("fake_fez", local=True)
'''


def write(stub_root, control):
    """Write the stub package into stub_root/qiskit_ibm_runtime and the control file into stub_root/control.json."""
    import json
    import os
    pkg = os.path.join(stub_root, "qiskit_ibm_runtime")
    os.makedirs(pkg, exist_ok=True)
    for name, src in FILES.items():
        with open(os.path.join(pkg, name), "w") as fh:
            fh.write(src.lstrip("\n"))
    with open(os.path.join(stub_root, "control.json"), "w") as fh:
        json.dump(control, fh, indent=1)
    return pkg
