import datetime
import math

from . import _core
from .exceptions import RuntimeJobMaxTimeoutError, RuntimeJobTimeoutError, RuntimeJobFailureError


class RuntimeJobV2:
    def __init__(self, jid):
        self._id = jid

    def job_id(self):
        return self._id

    @property
    def creation_date(self):
        s = _core.load_meta(self._id)["created"]
        return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.timezone.utc)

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
        if m["cancelled"]:
            raise RuntimeJobFailureError("job cancelled")
        if m["pending_reads"] > 0:
            raise RuntimeJobTimeoutError("stub: job not finished")
        if m["cut"]:
            raise RuntimeJobMaxTimeoutError("Job was cancelled: maximum execution time exceeded (code 1305)")
        rows = _core.load_rows(self._id)
        m["n_result_reads"] = m.get("n_result_reads", 0) + 1
        _core.save_meta(self._id, m)
        c = _core.control()
        if (c.get("alter_after_first_result") or {}).get(m["job"]) and m["n_result_reads"] > 1:
            x = rows[0]["cells"].copy()
            x[0] = (x[0] + 1) % 256
            rows[0]["cells"] = x
        return _core.to_result(rows, drop_metadata=m["drop_metadata"])

    def metrics(self):
        m = _core.load_meta(self._id)
        ts = {"created": m["created"]}
        if m["usage_never"] or m["usage_pending_reads"] > 0:
            if m["usage_pending_reads"] > 0:
                m["usage_pending_reads"] -= 1
                _core.save_meta(self._id, m)
            return {"usage": {"qpu_charge_time_seconds": 0, "value": 0, "unit": "resource_units",
                              "status": "pending"}, "timestamps": ts}
        u = m["usage"]
        if m["cut"] and m["job"] != "P2":
            u = float(m["cap"]) + 0.3
        if u == "missing":
            return {"usage": {"value": 1.0, "unit": "resource_units", "status": "complete"}, "timestamps": ts}
        if u == "noblock":
            return {"timestamps": ts}
        if u == "nan":
            v = float("nan")
        elif u == "inf":
            v = float("inf")
        elif u == "negative":
            v = -5.0
        elif u == "string":
            v = "12.5"
        else:
            v = float(u)
        return {"usage": {"qpu_charge_time_seconds": v, "value": (v / 60.0 if isinstance(v, float) and
                                                                    math.isfinite(v) else 0.0),
                          "unit": "resource_units", "status": "complete", "details": []}, "timestamps": ts}

    def usage(self):
        return 0.0

    def error_message(self):
        m = _core.load_meta(self._id)
        return "Job was cancelled: maximum execution time exceeded (code 1305)" if m["cut"] else None

    def cancel(self):
        m = _core.load_meta(self._id)
        m["cancelled"] = True
        _core.save_meta(self._id, m)


class LocalJob:
    def __init__(self, res):
        self._res = res

    def job_id(self):
        return "local-0"

    def status(self):
        return "DONE"

    def result(self, timeout=None):
        return self._res
