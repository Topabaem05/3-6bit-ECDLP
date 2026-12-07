"""referee_v41.py -- REFEREE wrapper of campaign v4.1 (H-D6 items 1 and 2).  Simulation-tested only; submits nothing.

Wraps the PINNED rev-1 referee chain (w11_campaign_v4/referee_v4.py -> w10_tools/referee/referee.py; both sha256-checked
against the registration pins before they are executed) and adds ONLY blocking rules:

  KF-G (item 1)     Job A: STOP if the KF-G file of Job A is missing / inconsistent / not the commitment published in the
                    PUBLIC record / does not match the referee's own recomputation from the shot file, or if KF-G
                    alarms (log E >= ln(1/alpha_KF)).
                    Job B: INVALID on the same conditions for the KF replica ("KF_REPLICA_KF_G_*").
  PUB order (item 2) Job B: INVALID unless the sealed seed opens the registered commitment, the operator's submitted
                    order equals pub_order_v41.derive_order(seed, registered Job B IDs) and the returned metadata order
                    equals the submitted order ("PUB_ORDER_*").
Every addition turns RUN_B into STOP or VALID into INVALID and never the reverse, so the reported false-certification
event of v4.1 is a subset of rev 1's on the same data (THEOREM_v4 proposition 2, monotonicity): the per-key bound
9e-7 of rev 1 carries over unchanged.
Outputs that pair IDs with keys are REFEREE-SIDE material (store them only in a referee_sealed/ directory).
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os

import numpy as np

V41_FORMAT = "r6-campaign-v4.1-referee/1"


def _load_json(obj_or_path):
    if isinstance(obj_or_path, dict):
        return obj_or_path
    with open(obj_or_path) as fh:
        return json.load(fh)


def _load_mod(path, name, sha):
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != sha:
        raise RuntimeError(f"{os.path.basename(path)} sha256 {got} != pinned {sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


class Ctx:
    """Pinned modules of one registration.  r6_dir: research/r6_m4_redesign; the v4.1 modules are read from the paths
    registered in the kf_g / job_b_pub_order blocks (relative to r6_dir)."""

    def __init__(self, campaign_path, campaign_sha256, r6_dir):
        with open(campaign_path, "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != campaign_sha256:
            raise RuntimeError("registration sha256 mismatch")
        self.sha = campaign_sha256
        self.c = json.loads(raw.decode("utf-8"))
        self.r6 = r6_dir
        rel = "w11_campaign_v4/referee_v4.py"
        self.RV4 = _load_mod(os.path.join(r6_dir, rel), "referee_v4_pinned_v41", self.c["pins"][rel])
        self.RF = self.RV4.load_x3(self.c, r6_dir)
        kg = self.c["kf_g"]
        self.KG = _load_mod(os.path.join(r6_dir, kg["module_file"]), "kfg_pinned_ref_v41", kg["module_sha256"])
        po = self.c["job_b_pub_order"]
        self.PO = _load_mod(os.path.join(r6_dir, po["module_file"]), "pub_order_pinned_ref_v41", po["module_sha256"])


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def kfg_check(ctx, decode, kfg_file, shot_path, published=None):
    """Referee check of one job's KF-G file.  published: the PUBLIC record {"decode": sha, "kfg": sha} of this job's
    commitments (read from the public record, not from the analyst's files); None -> PUBLISHED_RECORD_MISSING.
    Returns dict(alarm, reasons, log_E)."""
    cfg = ctx.c["kf_g"]
    if kfg_file is None:
        return dict(alarm=True, reasons=["KF_G_FILE_MISSING"], log_E={})
    k = _load_json(kfg_file)
    reasons = []
    if published is None:
        reasons.append("KF_G_PUBLISHED_RECORD_MISSING")
    elif published.get("kfg") != k.get("commitment_sha256") or published.get("decode") != decode["commitment_sha256"]:
        reasons.append("KF_G_NOT_THE_PUBLISHED_COMMITMENT")
    core = {kk: vv for kk, vv in k.items() if kk != "commitment_sha256"}
    if hashlib.sha256(_canonical(core)).hexdigest() != k.get("commitment_sha256"):
        reasons.append("KF_G_COMMITMENT_MISMATCH")
    if k.get("job") != decode["job"] or k.get("campaign_sha256") != ctx.sha or \
            k.get("decode_commitment_sha256") != decode["commitment_sha256"] or \
            k.get("kfg_module_sha256") != cfg["module_sha256"] or k.get("wrapper_sha256") != cfg["wrapper_sha256"]:
        reasons.append("KF_G_FILE_INCONSISTENT")
    with open(shot_path, "rb") as fh:
        sraw = fh.read()
    if k.get("shot_file_sha256") != hashlib.sha256(sraw).hexdigest():
        reasons.append("KF_G_SHOT_FILE_MISMATCH")
    shots = json.loads(sraw.decode("utf-8"))
    recs = {str(r["id"]): r for r in shots.get("pubs", [])}
    num, den = (int(x) for x in cfg["split"])
    les = {}
    kf_ids = [c for c, t in decode["tables"].items() if t["role"] == "kf"]
    if not kf_ids:
        reasons.append("KF_G_NO_KF_PUB")
    for cid in kf_ids:
        t = decode["tables"][cid]
        if t.get("status") != "ANALYZED" or not decode["job_flags"]["complete"] or cid not in recs:
            reasons.append("KF_G_NOT_ANALYZED")
            continue
        raw = base64.b64decode(recs[cid]["cells_b64"])
        if hashlib.sha256(raw).hexdigest() != recs[cid]["cells_sha256"]:
            reasons.append("KF_G_SHOT_FILE_MISMATCH")
            continue
        x = np.frombuffer(raw, np.uint8).astype(np.int64)
        r = ctx.KG.kfg_table(x, float(cfg["alpha_KF"]), num, den)
        les[cid] = r["log_E"]
        row = k.get("kf", {}).get(cid)
        if row is None or abs(float(row.get("log_E", np.inf)) - r["log_E"]) > 1e-9 or bool(row.get("alarm")) != r["alarm"]:
            reasons.append("KF_G_RECHECK_MISMATCH")
        if r["alarm"]:
            reasons.append("KF_G_ALARM")
    if k.get("alarm"):
        reasons += [x for x in k.get("reasons", [])] or ["KF_G_ALARM"]
    return dict(alarm=bool(reasons), reasons=sorted(set(reasons)), log_E=les)


def order_check(ctx, submission_record, sealed_order):
    """Job B PUB-order check (after the sealed map is opened)."""
    po = ctx.c["job_b_pub_order"]
    if not po.get("enabled", False):
        return dict(ok=True, reasons=[], skipped=True)
    if submission_record is None:
        return dict(ok=False, reasons=["PUB_ORDER_RECORD_MISSING"])
    if sealed_order is None or "seed" not in sealed_order:
        return dict(ok=False, reasons=["PUB_ORDER_SEAL_MISSING"])
    rec = _load_json(submission_record)
    reg = [p["id"] for j in ctx.c["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    reasons = []
    if rec.get("job") != po["job"] or rec.get("campaign_sha256") != ctx.sha or list(rec.get("registered_ids", [])) != reg:
        reasons.append("PUB_ORDER_RECORD_INCONSISTENT")
    v = ctx.PO.verify(sealed_order["seed"], po["commitment_sha256"], reg, rec.get("submitted_ids"),
                      rec.get("returned_metadata_ids"))
    reasons += v["reasons"]
    return dict(ok=not reasons, reasons=sorted(set(reasons)))


def gate_decision_v41(ctx, decode_A, sealed, shot_A_path, kfg_A, published_A=None, canary_recheck=None):
    RF = ctx.RF
    kat = RF.referee_kat(decode_A, sealed, ctx.c)
    rc = canary_recheck if canary_recheck is not None else RF.referee_canary(_load_json(shot_A_path), ctx.c)
    g = RF.gate_decision(decode_A, kat, ctx.c, rc)
    kc = kfg_check(ctx, decode_A, kfg_A, shot_A_path, published_A)
    out = dict(g, frozen_action=g["action"], kfg=kc)
    if kc["alarm"]:
        out.update(action="STOP", alarm=True, reasons=sorted(set(g["reasons"] + kc["reasons"])))
    return out


def job_b_validity_v41(ctx, decode_B, sealed, shot_B_path, kfg_B, submission_record, sealed_order,
                       published_B=None, canary_recheck=None):
    RF = ctx.RF
    kat = RF.referee_kat(decode_B, sealed, ctx.c)
    rc = canary_recheck if canary_recheck is not None else RF.referee_canary(_load_json(shot_B_path), ctx.c)
    v = ctx.RV4.job_b_validity(decode_B, kat, ctx.c, rc)
    kc = kfg_check(ctx, decode_B, kfg_B, shot_B_path, published_B)
    oc = order_check(ctx, submission_record, sealed_order)
    reasons = list(v["reasons"])
    if kc["alarm"]:
        reasons += ["KF_REPLICA_" + r for r in kc["reasons"]]
    if not oc["ok"]:
        reasons += oc["reasons"]
    out = dict(v, frozen_validity=v["validity"], kfg=kc, order=oc)
    if reasons != list(v["reasons"]):
        out.update(validity="INVALID", reasons=sorted(set(reasons)))
    return out, kat


def campaign_referee_v41(ctx, decodes, kfgs, sealed, shot_paths, submission_record_B=None, sealed_order=None,
                         published=None):
    """Walk A -> (RUN_B) -> B with the v4.1 blocking rules.  sealed_order: the sealed map's "pub_order" block
    (if None, read from the sealed map file itself).  published: {job: {"decode": sha, "kfg": sha}} read from the
    PUBLIC commitment record (required: a missing record blocks)."""
    published = published or {}
    RF = ctx.RF
    if sealed_order is None:
        s = _load_json(sealed)
        sealed_order = s.get("pub_order")
    trail = []
    name = RF.first_job(ctx.c)
    while True:
        job = next(j for j in ctx.c["jobs"] if j["name"] == name)
        dec = decodes.get(name)
        if dec is None:
            return dict(format=V41_FORMAT, outcome="no-conclusion", reason=f"job {name} has no analysed data",
                        trail=trail, n_false_reported=0, n_false_raw=0, n_certified_correct=0)
        if job.get("kind") == "gate":
            g = gate_decision_v41(ctx, dec, sealed, shot_paths[name], kfgs.get(name), published.get(name))
            trail.append(dict(job=name, kind="gate", action=g["action"], frozen_action=g["frozen_action"],
                              reasons=g["reasons"], kat=g["kat"]))
            if g["action"] != "RUN_B":
                return dict(format=V41_FORMAT, outcome="no-conclusion", reason="gate STOP: " + ",".join(g["reasons"]),
                            trail=trail, n_false_reported=0, n_false_raw=0, n_certified_correct=0)
            name = RF.next_job(ctx.c, name, "RUN_B")
            continue
        if job.get("kind") == "targets":
            v, kat = job_b_validity_v41(ctx, dec, sealed, shot_paths[name], kfgs.get(name), submission_record_B,
                                        sealed_order, published.get(name))
            t = RF.referee_targets(dec, sealed, ctx.c, v)
            trail.append(dict(job=name, kind="targets", validity=v["validity"], frozen_validity=v["frozen_validity"],
                              reasons=v["reasons"], warnings=v["warnings"], kat={c: r["verdict"] for c, r in kat.items()}))
            return dict(format=V41_FORMAT, outcome=t["outcome"], reason=t["reason"], trail=trail, targets=t["rows"],
                        n_false_reported=t["n_false_reported"], n_false_raw=t["n_false_raw"],
                        n_certified_correct=t["n_certified_correct"], n_targets=t["n_targets"])
        raise ValueError(f"job {name}: unknown kind {job.get('kind')!r}")
