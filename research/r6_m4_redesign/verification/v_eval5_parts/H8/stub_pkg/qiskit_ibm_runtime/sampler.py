import types
import warnings

from . import _core
from .exceptions import IBMInputValueError
from .job import LocalJob, RuntimeJobV2


class _Opts(types.SimpleNamespace):
    def __str__(self):
        return repr(self)


class SamplerV2:
    def __init__(self, mode=None, options=None):
        ns = _Opts
        self._mode = mode
        self.options = ns(max_execution_time=None, default_shots=None, dynamical_decoupling=ns(enable=True),
                          twirling=ns(enable_gates=False, enable_measure=True),
                          execution=ns(init_qubits=True, rep_delay=None), environment=ns(job_tags=[]))

    def run(self, pubs, shots=None):
        c = _core.control()
        pubs = list(pubs)
        sh = [int(p[2]) if len(p) > 2 and p[2] is not None else (shots or 4096) for p in pubs]
        if len(set(sh)) > 1:
            if c.get("refuse_mixed_shots"):
                raise IBMInputValueError("All pubs must have the same number of shots (stub of 0.52+)")
            warnings.warn("different shots across pubs (deprecated)", DeprecationWarning)
        if getattr(self._mode, "_r6_local", False):
            rows = _core.run_pubs(pubs, "LOCAL", 0)
            return LocalJob(_core.to_result(rows))
        tags = list(self.options.environment.job_tags or [])
        job = next((t[4:] for t in tags if t.startswith("job-")), "?")
        cap = self.options.max_execution_time
        if self.options.dynamical_decoupling.enable is not False or self.options.twirling.enable_gates is not False \
                or self.options.twirling.enable_measure is not False:
            raise IBMInputValueError("stub: unregistered sampler options (DD / twirling must be off)")
        if _core.take("raise_before_accept", job):
            raise ConnectionError("stub: connection dropped before the service accepted the job")
        import zlib
        seed = zlib.crc32((job + str(len(pubs))).encode())
        rows = _core.run_pubs(pubs, job, seed)
        jid = _core.store(job, tags, cap, rows, self.options.execution.init_qubits)
        if _core.take("duplicate_on_submit", job):
            _core.store(job, tags, cap, rows, self.options.execution.init_qubits)
            raise TimeoutError("stub: client timed out; the service had accepted the job twice")
        if _core.take("raise_after_accept", job):
            raise TimeoutError("stub: client timed out after the service accepted the job")
        return RuntimeJobV2(jid)


SamplerV2.__module__ = "qiskit_ibm_runtime.sampler"
