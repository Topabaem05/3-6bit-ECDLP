"""amendment.py -- PROTOCOL-AMENDMENT HOOK of the w12 hardened tools (item 6).  Standard library only.

A later protocol amendment (e.g. v4.1 with frame randomisation from kf_gap/mitigation/THEOREM_FRAME.md, or more KF
shots) is CONFIG-DRIVEN: it lives in an optional top-level block "amendment" of the campaign JSON (so the campaign
sha256 covers it).  When the block is absent, null, or every part is disabled, the hardened tools behave exactly as
without the hook (tested in tests/t6_amendment.py).

Schema (all parts optional):
  "amendment": {
    "format": "r6-campaign-v4-amendment/1",
    "id": "v4.1-draft",
    "frames": {"enabled": true, "F": 2, "rule": "F-C", "frame_alarm": true, "jobs": ["B"], "shots": 8192},
    "kf":     {"shots_by_job": {"A": 16384}, "extra_pubs": [{"id": "KFXXXX", "job": "A", "shots": 8192}]},
    "budget": {"forecast_factor": 1.5, "reserve_s": 5.0, "overrun_tolerance_s": 5.0},
    "note": "free text"
  }

Frames (THEOREM_FRAME procedure F-C).  Frame PUBs are compiled by the operator from Q_f = [c_f]Q (coordinates only)
and get fresh random IDs.  In every ANALYST-VISIBLE file they carry role "target" (the frozen analyst analyses them
exactly like targets and cannot tell which PUB is a frame of which target).  Only the referee's sealed map links them:
  sealed["circuits"][frame_id] = {"role": "frame", "target": <target id>, "c": c_f, "key": c_f * d mod 11}.
The referee reports target tau's key l_1 iff every frame certified and l_f = c_f l_1 (mod 11) for all f; with
frame_alarm, two certified frames of one target that disagree invalidate the whole target job (blocks only).

Extra KF shots: "kf.shots_by_job" changes the shot count of the registered KF PUB(s) of a job; "kf.extra_pubs" adds
key-free PUBs (each analysed and alarmed separately by the frozen analyst/gate).  Both are applied at REGISTRATION
time by apply_amendment(), which writes the explicit job list (so the analyst, exporter and budget read plain PUB
lists) and recomputes the caps with the registered caps rule.  apply_amendment() returns a DRAFT, never a
registration: the registration step must compile circuits, write the sealed map, update pins and freeze it.
"""
from __future__ import annotations

import copy
import json
import math

AMENDMENT_FORMAT = "r6-campaign-v4-amendment/1"
R = 11
_TOP = {"format", "id", "frames", "kf", "budget", "note"}
_FRAMES = {"enabled", "F", "rule", "frame_alarm", "jobs", "shots"}
_KF = {"shots_by_job", "extra_pubs"}
_BUDGET = {"forecast_factor", "reserve_s", "overrun_tolerance_s"}


class AmendmentError(ValueError):
    pass


def _check_keys(d, allowed, where):
    if not isinstance(d, dict):
        raise AmendmentError(f"{where} must be an object")
    bad = set(d) - allowed
    if bad:
        raise AmendmentError(f"unknown key(s) in {where}: {sorted(bad)}")


def amendment_config(campaign):
    """Normalised amendment block, or None when there is no active amendment (=> no behaviour change)."""
    am = campaign.get("amendment")
    if am in (None, {}, False):
        return None
    _check_keys(am, _TOP, "amendment")
    if am.get("format") != AMENDMENT_FORMAT:
        raise AmendmentError(f"amendment.format must be {AMENDMENT_FORMAT!r}")
    out = dict(id=str(am.get("id", "")), frames=None, kf=None, budget=None)
    jobs = {j["name"]: j for j in campaign["jobs"]}
    fr = am.get("frames")
    if fr not in (None, {}):
        _check_keys(fr, _FRAMES, "amendment.frames")
        if fr.get("enabled", False):
            F = fr.get("F")
            if not isinstance(F, int) or isinstance(F, bool) or not 2 <= F <= R - 1:
                raise AmendmentError("amendment.frames.F must be an integer 2..10")
            if fr.get("rule", "F-C") != "F-C":
                raise AmendmentError("only the F-C frame rule (per-frame certification + agreement) is implemented")
            fj = fr.get("jobs", [])
            if not fj or any(j not in jobs or jobs[j].get("kind") != "targets" for j in fj):
                raise AmendmentError("amendment.frames.jobs must name registered target jobs")
            out["frames"] = dict(F=F, rule="F-C", frame_alarm=bool(fr.get("frame_alarm", True)), jobs=list(fj),
                                 shots=fr.get("shots"))
    kf = am.get("kf")
    if kf not in (None, {}):
        _check_keys(kf, _KF, "amendment.kf")
        sbj = kf.get("shots_by_job", {}) or {}
        for j, n in sbj.items():
            if j not in jobs or not isinstance(n, int) or n <= 0:
                raise AmendmentError("amendment.kf.shots_by_job must map registered jobs to positive integers")
        extra = kf.get("extra_pubs", []) or []
        for e in extra:
            _check_keys(e, {"id", "job", "shots"}, "amendment.kf.extra_pubs[]")
            if e.get("job") not in jobs or not isinstance(e.get("shots"), int) or e["shots"] <= 0 or not e.get("id"):
                raise AmendmentError("amendment.kf.extra_pubs entries need id, a registered job and positive shots")
        if sbj or extra:
            out["kf"] = dict(shots_by_job=dict(sbj), extra_pubs=[dict(e) for e in extra])
    bu = am.get("budget")
    if bu not in (None, {}):
        _check_keys(bu, _BUDGET, "amendment.budget")
        for k, v in bu.items():
            if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0 or (k == "forecast_factor" and v < 1):
                raise AmendmentError(f"amendment.budget.{k} must be a number (forecast_factor >= 1)")
        out["budget"] = {k: float(v) for k, v in bu.items()}
    if out["frames"] is None and out["kf"] is None and out["budget"] is None:
        return None
    return out


def frames_config(campaign):
    am = amendment_config(campaign)
    return None if am is None else am["frames"]


def budget_overrides(campaign):
    am = amendment_config(campaign)
    return {} if am is None or am["budget"] is None else dict(am["budget"])


# ============================================================================================ R5 cost (same formula)
def _dur(campaign, pub, variant):
    b = campaign["budget"]
    per_id = b.get("durations_us_by_id", {})
    if pub["id"] in per_id:
        return float(per_id[pub["id"]][variant]) * 1e-6
    return float(b["durations_us"][pub["role"]][variant]) * 1e-6


def job_cost(campaign, job, variant, mode):
    m = campaign["budget"]["models"][variant]
    nsub = 1 if mode == "per_job" else len(job["pubs"])
    return nsub * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) + _dur(campaign, p, variant))
                                               for p in job["pubs"])


def full_paths(campaign):
    J = {j["name"]: j for j in campaign["jobs"]}
    children = {n: [] for n in J}
    roots = []
    for j in campaign["jobs"]:
        if j.get("after"):
            children[j["after"]["job"]].append(j["name"])
        else:
            roots.append(j["name"])
    out = []

    def walk(n, acc):
        acc = acc + [n]
        if not children[n]:
            out.append(acc)
        for c in children[n]:
            walk(c, acc)
    for r in roots:
        walk(r, [])
    return out


def registered_caps_rule(campaign, safety_s=None):
    """The rev-1 caps rule: caps sum to limit - safety on the worst full path and give one per-shot break-even c*
    under the pessimistic overhead per PUB: cap_j = floor(ov * n_pubs_j + shots_j * c*)."""
    b = campaign["budget"]
    limit = float(b["limit_s"])
    safety = float(campaign.get("constants", {}).get("caps_safety_s", 10.0) if safety_s is None else safety_s)
    ov = float(b["models"]["pess"]["overhead_s"])
    J = {j["name"]: j for j in campaign["jobs"]}
    cs = []
    for p in full_paths(campaign):
        npub = sum(len(J[n]["pubs"]) for n in p)
        shots = sum(int(q["shots"]) for n in p for q in J[n]["pubs"])
        cs.append((limit - safety - ov * npub) / shots)
    c_star = min(cs)
    caps = {n: int(math.floor(ov * len(j["pubs"]) + sum(int(q["shots"]) for q in j["pubs"]) * c_star))
            for n, j in J.items()}
    return c_star, caps


def budget_check(campaign):
    J = {j["name"]: j for j in campaign["jobs"]}
    limit = float(campaign["budget"]["limit_s"])
    rows = []
    for p in full_paths(campaign):
        for i in range(1, len(p) + 1):
            rows.append(dict(path=p[:i], sum_caps_s=sum(int(J[n]["max_execution_time_s"]) for n in p[:i])))
    worst = max(r["sum_caps_s"] for r in rows)
    costs = {n: {f"{v}_{m}": job_cost(campaign, j, v, m) for v in ("base", "pess") for m in ("per_job", "per_pub")}
             for n, j in J.items()}
    covered = {n: all(c <= int(J[n]["max_execution_time_s"]) for c in costs[n].values()) for n in J}
    return dict(limit_s=limit, worst_sum_caps_s=worst, hard_cap_ok=worst <= limit, expected_costs_s=costs,
                caps_cover_all_variants=covered, ok=bool(worst <= limit and all(covered.values())))


# ============================================================================================ builder (registration)
def _view_bytes(view):
    return (json.dumps(view, indent=1) + "\n").encode("utf-8")


def apply_amendment(campaign, spec, frame_ids_by_job=None, analyst_view=None, recompute_caps=True):
    """Build a DRAFT amended campaign (plain dicts) from a base campaign and an amendment spec.
    frame_ids_by_job: {job: [fresh frame IDs]} ((F-1) per target of that job).  Returns dict(campaign, view,
    view_bytes, view_sha256, report).  Raises AmendmentError if the spec is invalid or the budget does not fit."""
    import hashlib
    c = copy.deepcopy(dict(campaign))
    c["amendment"] = copy.deepcopy(spec)
    cfg = amendment_config(c)                         # validates the spec against the base job list
    view = copy.deepcopy(analyst_view) if analyst_view is not None else None
    J = {j["name"]: j for j in c["jobs"]}
    report = dict(added_frame_pubs={}, kf_changes=[], stale_pins=[], caps_before={n: j.get("max_execution_time_s")
                                                                                     for n, j in J.items()})
    if cfg and cfg["frames"]:
        fr = cfg["frames"]
        for jn in fr["jobs"]:
            job = J[jn]
            tg = [p for p in job["pubs"] if p["role"] == "target"]
            ids = list((frame_ids_by_job or {}).get(jn, []))
            if len(ids) != (fr["F"] - 1) * len(tg):
                raise AmendmentError(f"job {jn}: need {(fr['F'] - 1) * len(tg)} frame IDs, got {len(ids)}")
            existing = {p["id"] for jj in c["jobs"] for p in jj["pubs"]}
            if len(set(ids)) != len(ids) or set(ids) & existing:
                raise AmendmentError("frame IDs must be fresh and distinct")
            shots = int(fr["shots"] or tg[0]["shots"])
            allt = tg + [dict(id=i, role="target", shots=shots) for i in ids]
            rest = [p for p in job["pubs"] if p["role"] != "target"]
            job["pubs"] = sorted(allt, key=lambda p: p["id"]) + rest      # frames indistinguishable by order
            report["added_frame_pubs"][jn] = len(ids)
            if view is not None:
                view["target_ids"] = sorted(set(view.get("target_ids", [])) | set(ids))
    if cfg and cfg["kf"]:
        for jn, n in cfg["kf"]["shots_by_job"].items():
            kfs = [p for p in J[jn]["pubs"] if p["role"] == "kf"]
            if not kfs:
                raise AmendmentError(f"job {jn} has no KF PUB to change")
            for p in kfs:
                report["kf_changes"].append(dict(job=jn, change="shots", old=p["shots"], new=n))
                p["shots"] = n
        for e in cfg["kf"]["extra_pubs"]:
            pubs = J[e["job"]]["pubs"]
            if any(p["id"] == e["id"] for p in pubs):
                raise AmendmentError("extra KF id already in the job")
            last = max([i for i, p in enumerate(pubs) if p["role"] == "kf"], default=len(pubs) - 1)
            pubs.insert(last + 1, dict(id=e["id"], role="kf", shots=e["shots"]))
            report["kf_changes"].append(dict(job=e["job"], change="extra_pub", shots=e["shots"]))
            if view is not None:
                kfs = list(view.get("kf_ids", []) or [])
                if view.get("kf_id"):
                    kfs = [view.pop("kf_id")] + kfs
                view["kf_ids"] = kfs + [e["id"]]
    if recompute_caps:
        c_star, caps = registered_caps_rule(c)
        for n, j in J.items():
            j["max_execution_time_s"] = caps[n]
        c["budget"]["c_star_ms"] = 1e3 * c_star
        report["caps_after"] = caps
    chk = budget_check(c)
    report["budget"] = chk
    if not chk["ok"]:
        raise AmendmentError("amended campaign does not fit the hard budget (caps > limit or caps below expected cost)")
    c["status"] = "DRAFT amendment (NOT frozen; the registration step must compile, seal, pin and freeze it)"
    out = dict(campaign=c, report=report)
    if view is not None:
        vb = _view_bytes(view)
        vsha = hashlib.sha256(vb).hexdigest()
        c.setdefault("analyst", {})["analyst_view_sha256"] = vsha
        out.update(view=view, view_bytes=vb, view_sha256=vsha)
    for k in (c.get("pins") or {}):
        if k.endswith("analyst_view.json"):
            report["stale_pins"].append(k)
    return out


# ============================================================================================ frames (referee side)
def inverse(k):
    return pow(int(k) % R, -1, R)


def draw_frames(target_ids, F, rng, new_id):
    """REFEREE/REGISTRATION side: for each target draw F-1 distinct multipliers c in {2..10} (uniform, without
    replacement) and a fresh frame ID.  Returns {frame_id: {"role": "frame", "target": tid, "c": c}}.  Store only in
    a sealed directory (it links IDs)."""
    out = {}
    for tid in target_ids:
        cs = rng.sample(range(2, R), F - 1)
        for cval in cs:
            fid = new_id()
            out[fid] = dict(role="frame", target=tid, c=int(cval))
    return out


def seal_frames(frames, target_keys):
    """Add key = c * d mod 11 to the frame entries (target_keys: {target id: d}).  Sealed material."""
    return {fid: dict(v, key=(int(v["c"]) * int(target_keys[v["target"]])) % R) for fid, v in frames.items()}


def frame_report(labels, mults):
    """F-C rule on one target.  labels: certified keys l_f (0 = not certified), mults: c_f (c_1 = 1 first).
    Returns dict(reported, consistent, alarm): reported = l_1 iff all l_f != 0 and l_f = c_f l_1 mod 11."""
    if mults[0] != 1:
        raise AmendmentError("the first frame must be the original target (c_1 = 1)")
    l1 = int(labels[0])
    consistent = all(int(l) != 0 for l in labels) and all((int(l) - int(cf) * l1) % R == 0
                                                         for l, cf in zip(labels, mults))
    normed = [(int(l) * inverse(cf)) % R for l, cf in zip(labels, mults) if int(l) != 0]
    alarm = len(normed) >= 2 and len(set(normed)) > 1
    return dict(reported=l1 if consistent else 0, consistent=bool(consistent), alarm=bool(alarm),
                n_certified=len(normed))
