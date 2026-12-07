"""export_hw.py -- HARDENED operator export of campaign v4 (w12).  Wraps the PINNED frozen exporter.

What it adds to w10_tools/operator/export_shots.py (executed byte-identically from tools/frozen/, sha256 checked
against the registration pin before execution, so the shot-file format and the exporter_sha256 field are unchanged):

  (1) mandatory campaign sha256: every entry point takes a PinnedCampaign (pinning.load_campaign(path, sha256));
  (3) per-PUB circuit metadata ids REQUIRED by default (require_metadata_id=True): a PUB result without
      metadata["circuit_metadata"]["id"] is refused, a mismatched or duplicated id is refused (mis-paired results),
      a result count different from the registered PUB count is refused;  the frozen check runs as well;
  (2) operator manifest: every export is recorded (shot-file sha256, registered PUB order, exporter pins, optional
      submitted max_execution_time and measured usage).  The referee compares the analyst's decode inputs with it;
  * the shot file is written to a temporary name and moved into place only after every check passed (a refused
    export leaves no shot file), an existing shot file is never overwritten unless overwrite=True.

IBM Runtime: the code only reads result objects; it never imports qiskit-ibm-runtime and never contacts a service.
Whether IBM Runtime echoes `circuit_metadata` in PubResult.metadata is NOT verified here (offline).  Run
inspect_result() on a small result from your own account first; if the echo is missing, every export is refused
(the campaign then ends with no conclusion, never with an unverified pairing).
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOLS = os.path.dirname(_HERE)


def _common(name):
    key = f"w12_common_{name}"
    mod = sys.modules.get(key)
    if mod is None:
        spec = importlib.util.spec_from_file_location(key, os.path.join(_TOOLS, "common", f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


P = _common("pinning")
PinError = P.PinError
EXPORT_PIN = "w10_tools/operator/export_shots.py"
MANIFEST_FORMAT = "r6-campaign-v4-operator-manifest/1"


class ExportRefused(ValueError):
    """The export was refused; no shot file was written."""


def frozen_exporter(campaign, frozen_dir=None):
    return P.load_frozen(campaign, EXPORT_PIN, "frozen_export_shots", frozen_dir)


def registered_pubs(campaign, job):
    for j in campaign["jobs"]:
        if j["name"] == job:
            return [(str(p["id"]), int(p["shots"]), p["role"]) for p in j["pubs"]]
    raise ExportRefused(f"job {job!r} is not registered")


# ============================================================================================ preparation
def prepare_pubs(campaign, job, circuits_by_id, frozen_dir=None, reg_a="ca", reg_b="cb", ma=4, mb=4):
    """Registered PUB tuples (circuit with metadata {'id': ID}, None, shots) of `job`, in the registered order.
    Refuses unless the campaign is pinned, every registered circuit is given, and each circuit declares the two
    record registers by name with the registered widths."""
    P.require_pinned(campaign)
    reg = registered_pubs(campaign, job)
    missing = [cid for cid, _, _ in reg if cid not in circuits_by_id]
    if missing:
        raise ExportRefused(f"{len(missing)} registered circuit(s) of job {job} not given")
    for cid, _, _ in reg:
        regs = {c.name: c.size for c in circuits_by_id[cid].cregs}
        if regs.get(reg_a) != ma or regs.get(reg_b) != mb:
            raise ExportRefused(f"a circuit of job {job} does not declare {reg_a}[{ma}] and {reg_b}[{mb}] by name")
    ex = frozen_exporter(campaign, frozen_dir)
    pubs, ids = ex.prepare_pubs(campaign.path, job, circuits_by_id)
    P.require_pinned(campaign)
    if P.sha256_file(campaign.path) != campaign.sha256:
        raise PinError("campaign file changed on disk during prepare_pubs (refused)")
    if [str(i) for i in ids] != [r[0] for r in reg]:
        raise ExportRefused("prepared PUB order differs from the registered order")
    for (qc, _, shots), (cid, want, _) in zip(pubs, reg):
        if (qc.metadata or {}).get("id") != cid or int(shots) != want:
            raise ExportRefused("prepared PUB metadata id or shot count differs from the registration")
    return pubs, ids


# ============================================================================================ pairing checks
def _pub_list(result):
    if hasattr(result, "data") and hasattr(result, "metadata") and not hasattr(result, "__len__"):
        return [result]
    try:
        return list(result)
    except TypeError:
        raise ExportRefused("result must be iterable over PUB results") from None


def metadata_ids(result):
    """Per-PUB circuit metadata id (None when absent) in the primitive's PUB order."""
    out = []
    for pr in _pub_list(result):
        md = getattr(pr, "metadata", None) or {}
        cm = md.get("circuit_metadata") if isinstance(md, dict) else None
        mid = cm.get("id") if isinstance(cm, dict) else None
        out.append(None if mid is None else str(mid))
    return out


def check_pairing(result, ids, require_metadata_id=True):
    """Refuse missing (if required), mismatched or duplicated circuit metadata ids, and a wrong PUB count."""
    pubs = _pub_list(result)
    ids = [str(i) for i in ids]
    if len(pubs) != len(ids):
        raise ExportRefused(f"{len(pubs)} PUB results but {len(ids)} registered IDs")
    mids = metadata_ids(pubs)
    for k, (mid, cid) in enumerate(zip(mids, ids)):
        if mid is None:
            if require_metadata_id:
                raise ExportRefused(f"PUB {k}: no circuit metadata id (pairing cannot be verified; refused)")
            continue
        if mid != cid:
            raise ExportRefused(f"PUB {k}: circuit metadata id differs from the registered ID (mis-paired results)")
    present = [m for m in mids if m is not None]
    if len(set(present)) != len(present):
        raise ExportRefused("duplicated circuit metadata ids")
    return mids


def inspect_result(result, ids=None, reg_a="ca", reg_b="cb"):
    """Diagnostic for a result object from YOUR session (e.g. a small IBM Runtime dry run): does every PUB carry the
    two registers by name, 0-d shape, and an echoed circuit metadata id?  Returns a dict; writes nothing."""
    rows = []
    for k, pr in enumerate(_pub_list(result)):
        data = getattr(pr, "data", None)
        md = getattr(pr, "metadata", None)
        cm = md.get("circuit_metadata") if isinstance(md, dict) else None
        row = dict(index=k, has_registers=bool(data is not None and hasattr(data, reg_a) and hasattr(data, reg_b)),
                   metadata_keys=sorted(md.keys()) if isinstance(md, dict) else None,
                   circuit_metadata_id_present=bool(isinstance(cm, dict) and cm.get("id") is not None))
        if row["has_registers"]:
            A, B = getattr(data, reg_a), getattr(data, reg_b)
            row.update(shape_a=list(A.shape), shape_b=list(B.shape), bits_a=int(A.num_bits), bits_b=int(B.num_bits),
                       shots_a=int(A.num_shots), shots_b=int(B.num_shots))
        if ids is not None and k < len(ids):
            row["metadata_id_matches"] = bool(isinstance(cm, dict) and str(cm.get("id")) == str(ids[k]))
        rows.append(row)
    ok = all(r["has_registers"] and r["circuit_metadata_id_present"] and r.get("shape_a") == [] for r in rows)
    return dict(n_pubs=len(rows), pubs=rows, export_would_accept_pairing=bool(ok and all(
        r.get("metadata_id_matches", True) for r in rows)))


# ============================================================================================ export
def export_shots(result, ids, path, job, campaign, manifest_path, require_metadata_id=True, overwrite=False,
                 reg_a="ca", reg_b="cb", ma=4, mb=4, max_execution_time_s=None, extra=None, frozen_dir=None):
    """Hardened export of one job.  Returns the frozen export dict (+ file_sha256, manifest_sha256).
    Raises ExportRefused / PinError and leaves no shot file when anything is wrong."""
    P.require_pinned(campaign)
    ids = [str(i) for i in ids]
    reg = registered_pubs(campaign, job)
    if ids != [r[0] for r in reg]:
        raise ExportRefused("IDs are not the registered PUB order of this job")
    check_pairing(result, ids, require_metadata_id)
    if os.path.exists(path) and not overwrite:
        raise ExportRefused(f"shot file {os.path.basename(path)} exists (refusing to overwrite)")
    if manifest_path is None:
        raise ExportRefused("an operator manifest path is mandatory (the referee checks the shot-file sha256 in it)")
    if os.path.exists(manifest_path) and job in load_manifest(manifest_path, campaign)[0]["jobs"]:
        raise ExportRefused(f"job {job} is already recorded in the operator manifest (refusing a second export)")
    ex_mod = frozen_exporter(campaign, frozen_dir)
    tmp = f"{path}.partial-{os.getpid()}"
    try:
        try:
            ex = ex_mod.export_shots(result, ids, tmp, job, campaign_path=campaign.path, reg_a=reg_a, reg_b=reg_b,
                                     ma=ma, mb=mb, require_metadata_id=require_metadata_id)
        except (ValueError, TypeError) as e:
            raise ExportRefused(f"frozen exporter refused: {e}") from None
        if ex.get("campaign_sha256") != campaign.sha256:
            raise ExportRefused("campaign file changed between the sha256 check and the export (refused)")
        if ex.get("exporter_sha256") != P.campaign_pin(campaign, EXPORT_PIN):
            raise ExportRefused("exporter sha256 recorded in the shot file is not the pinned exporter")
        if require_metadata_id and not all(p["metadata_id_checked"] for p in ex["pubs"]):
            raise ExportRefused("a PUB was exported without a verified metadata id")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    file_sha = P.sha256_file(path)
    ex["file_sha256"] = file_sha
    try:
        ex["manifest_sha256"] = record_export(manifest_path, campaign, job, path, file_sha, reg,
                                              all(p["metadata_id_checked"] for p in ex["pubs"]),
                                              max_execution_time_s=max_execution_time_s, extra=extra,
                                              frozen_dir=frozen_dir)
    except Exception:
        os.remove(path)                    # no unrecorded shot file
        raise
    return ex


# ============================================================================================ operator manifest
def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_manifest(manifest_path, campaign):
    """Load an operator manifest and check that it belongs to the pinned campaign."""
    P.require_pinned(campaign)
    with open(manifest_path, "rb") as fh:
        raw = fh.read()
    m = json.loads(raw.decode("utf-8"))
    if m.get("format") != MANIFEST_FORMAT:
        raise PinError("operator manifest has an unknown format")
    if m.get("campaign_sha256") != campaign.sha256:
        raise PinError("operator manifest belongs to another campaign file")
    return m, P.sha256_bytes(raw)


def _check_submitted_cap(campaign, job, max_execution_time_s):
    """w13 fix (check RESULTS 3-1): a submitted cap must be a positive number <= the registered cap of the job."""
    if max_execution_time_s is None:
        return None
    if isinstance(max_execution_time_s, (bool, str)):
        raise ExportRefused("the submitted cap must be a number of seconds")
    cap_sub = float(max_execution_time_s)
    reg_cap = next((int(j["max_execution_time_s"]) for j in campaign["jobs"] if j["name"] == job), None)
    if not (cap_sub > 0 and cap_sub < 1e6) or reg_cap is None or cap_sub > reg_cap:
        raise ExportRefused(f"submitted cap {max_execution_time_s} of job {job} is not a positive number <= the "
                            f"registered cap {reg_cap} s (SUBMITTED_CAP_ABOVE_REGISTERED)")
    return cap_sub


def record_export(manifest_path, campaign, job, shot_path, shot_sha, reg, metadata_ok, max_execution_time_s=None,
                  extra=None, frozen_dir=None):
    if os.path.exists(manifest_path):
        m, _ = load_manifest(manifest_path, campaign)
    else:
        m = dict(format=MANIFEST_FORMAT, campaign_sha256=campaign.sha256, jobs={},
                 note="operator-side record; per-job shot-file sha256 checked by the referee against the decodes")
    if job in m["jobs"]:
        raise ExportRefused(f"job {job} is already recorded in the operator manifest (refusing a second export)")
    _check_submitted_cap(campaign, job, max_execution_time_s)          # w13 fix (check RESULTS 3-1)
    m["jobs"][job] = dict(shot_file=os.path.basename(shot_path), shot_file_sha256=shot_sha,
                          pubs=[dict(id=cid, shots=n) for cid, n, _ in reg],
                          metadata_ids_verified=bool(metadata_ok),
                          exporter=dict(frozen_export_shots_sha256=P.campaign_pin(campaign, EXPORT_PIN),
                                        export_hw_sha256=P.sha256_file(os.path.abspath(__file__)),
                                        pinning_sha256=P.sha256_file(P.__file__)),
                          max_execution_time_s=max_execution_time_s, usage_s=None, recorded_utc=_now(),
                          extra=extra or {})
    return P.write_json_atomic(manifest_path, m)


def record_usage(manifest_path, campaign, job, usage_s, max_execution_time_s=None):
    """Record the MEASURED usage of a finished job (and the cap it was submitted with) for the rolling-cap rule."""
    m, _ = load_manifest(manifest_path, campaign)
    if job not in m["jobs"]:
        raise ExportRefused(f"job {job} is not in the operator manifest")
    u = float(usage_s)
    if not (u >= 0.0 and u < 1e6):
        raise ExportRefused("usage must be a finite non-negative number of seconds")
    cap_sub = _check_submitted_cap(campaign, job, max_execution_time_s)   # w13 fix (check RESULTS 3-1)
    m["jobs"][job]["usage_s"] = u
    if cap_sub is not None:
        m["jobs"][job]["max_execution_time_s"] = int(cap_sub)
    m["jobs"][job]["usage_recorded_utc"] = _now()
    return P.write_json_atomic(manifest_path, m)
