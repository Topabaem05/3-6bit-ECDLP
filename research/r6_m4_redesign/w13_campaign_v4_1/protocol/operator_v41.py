"""operator_v41.py -- operator helpers of campaign v4.1 for the Job B PUB-order randomisation (H-D6 item 2).

OPERATOR CODE (pinned by sha256 in the v4.1 registration).  Standard library only; the pinned rev-1 exporter module
(w10_tools/operator/export_shots.py) is passed in by the caller after its sha256 check.  No key is read or written.

  submission_pubs(EX, campaign_path, job, circuits_by_id, order_ids)
      the registered PUB tuples of the job (pinned EX.prepare_pubs: circuit metadata {"id"}, registered shots), put in
      the committed submission order (order_ids = pub_order_v41.derive_order(seed, registered IDs)).
  reorder_to_registered(results, submitted_ids, registered_ids)
      checks that the i-th returned PUB result carries circuit-metadata id submitted_ids[i] (refuses otherwise) and
      returns the results in the REGISTERED order plus the returned metadata order.  The caller then runs the pinned
      EX.export_shots(results_in_registered_order, registered_ids, ..., campaign_path=registration,
      require_metadata_id=True), so the shot file and the analyst are exactly as in rev 1.
  submission_record(...)
      the operator's record of the submitted order and the returned metadata order (published with the shot files;
      checked by the referee with pub_order_v41.verify after the sealed map is opened).
"""
from __future__ import annotations

import hashlib
import json

RECORD_FORMAT = "r6-campaign-v4.1-submission-record/1"


def submission_pubs(EX, campaign_path, job, circuits_by_id, order_ids):
    pubs, ids = EX.prepare_pubs(campaign_path, job, circuits_by_id)
    by = dict(zip(ids, pubs))
    if sorted(order_ids) != sorted(ids) or len(set(order_ids)) != len(order_ids):
        raise ValueError("submission order is not a permutation of the registered PUB IDs")
    return [by[i] for i in order_ids], list(order_ids)


def _metadata_id(pr):
    md = getattr(pr, "metadata", None) or {}
    cm = md.get("circuit_metadata") if isinstance(md, dict) else None
    return cm.get("id") if isinstance(cm, dict) else None


def reorder_to_registered(results, submitted_ids, registered_ids):
    res = list(results)
    if len(res) != len(submitted_ids):
        raise ValueError(f"{len(res)} PUB results but {len(submitted_ids)} submitted PUBs")
    returned = [_metadata_id(r) for r in res]
    if any(m is None for m in returned):
        raise ValueError("a PUB result has no circuit metadata id: the order cannot be verified")
    returned = [str(m) for m in returned]
    if returned != [str(i) for i in submitted_ids]:
        raise ValueError("returned metadata order differs from the submitted order")
    if sorted(returned) != sorted(str(i) for i in registered_ids):
        raise ValueError("returned IDs are not the registered PUB IDs of the job")
    by = dict(zip(returned, res))
    return [by[str(i)] for i in registered_ids], returned


def submission_record(job, campaign_sha256, registered_ids, submitted_ids, returned_ids, ibm_job_id=None):
    core = dict(format=RECORD_FORMAT, job=job, campaign_sha256=campaign_sha256, registered_ids=list(registered_ids),
                submitted_ids=list(submitted_ids), returned_metadata_ids=list(returned_ids), ibm_job_id=ibm_job_id)
    core["record_sha256"] = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return core
