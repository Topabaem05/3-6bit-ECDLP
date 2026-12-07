import datetime
import os

from . import _core
from .job import RuntimeJobV2


class QiskitRuntimeService:
    def __init__(self, channel=None, token=None, name=None, instance=None, **kw):
        if token is not None:
            raise RuntimeError("stub: a token was passed (the chain must never pass credentials)")

    def backends(self, **kw):
        return [_core.backend("ibm_kingston"), _core.backend("ibm_fez")]

    def backend(self, name="ibm_kingston", **kw):
        return _core.backend(name)

    def usage(self):
        used = 0.0
        for f in os.listdir(_core.JOBS):
            if f.endswith(".json"):
                used += _core.charged(_core.load_meta(f[:-5]))
        c = _core.control()
        base = float(c.get("remaining_base", 600.0))
        out = {"usage_remaining_ru": max(base - used, 0.0) / 60.0, "usage_limit_ru": 10.0, "plan": "open",
               "instance": "crn:v1:stub::"}
        if c.get("usage_fields", "seconds") == "seconds":
            out.update(usage_consumed_seconds=used, usage_limit_seconds=600,
                       usage_remaining_seconds=max(base - used, 0.0))
        return out

    def job(self, job_id):
        if not os.path.exists(os.path.join(_core.JOBS, job_id + ".json")):
            raise KeyError(f"stub: no job {job_id}")
        return RuntimeJobV2(job_id)

    def jobs(self, job_tags=None, created_after=None, limit=10, **kw):
        out = []
        for f in sorted(os.listdir(_core.JOBS)):
            if not f.endswith(".json"):
                continue
            jid = f[:-5]
            m = _core.load_meta(jid)
            if job_tags and not set(job_tags) <= set(m["tags"]):
                continue
            j = RuntimeJobV2(jid)
            if created_after is not None and j.creation_date < created_after:
                continue
            out.append(j)
        out.sort(key=lambda j: j.creation_date, reverse=True)
        return out[:limit]
