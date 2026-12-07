"""t3: referee decisions.  Own implementation of the campaign_v4.json rule text (gate.rules, job_b_validity.rules,
outcome_table) vs the pinned w10_tools/referee/referee.py (system under test) on randomly generated, internally
consistent analyst states (synthetic IDs, synthetic sealed map held in memory only).
Also: kat_verdict exhaustive (k = 1..10 x cert key 0..10) and referee_canary on synthetic shot files.
Writes out/t3_referee.json."""
import base64
import hashlib
import importlib.util
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

camp = json.load(open(H.CAMPAIGN))
rp = os.path.join(H.ROOT, "w10_tools", "referee", "referee.py")
assert H.sha256_file(rp) == camp["pins"]["w10_tools/referee/referee.py"]
spec = importlib.util.spec_from_file_location("referee_pinned", rp)
RF = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RF)
rng = np.random.default_rng(424242)
res = {"campaign_sha256": H.sha256_file(H.CAMPAIGN), "strict_replica_in_campaign": bool(camp.get("job_b_validity", {}).get("strict_replica", False))}
RV = None
rv_path = os.path.join(H.ROOT, "w11_campaign_v4", "referee_v4.py")
if "w11_campaign_v4/referee_v4.py" in camp["pins"]:
    assert H.sha256_file(rv_path) == camp["pins"]["w11_campaign_v4/referee_v4.py"]
    spec2 = importlib.util.spec_from_file_location("referee_v4_pinned", rv_path)
    RV = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(RV)

# ------------------------------------------------------------------ synthetic campaign skeleton (same structure)
syn = json.loads(json.dumps(camp))
idmap = {}
for j in syn["jobs"]:
    for p in j["pubs"]:
        if p["role"] == "cal":
            continue
        if p["id"] not in idmap:
            idmap[p["id"]] = f"S{len(idmap):02d}"
        p["id"] = idmap[p["id"]]
A_pubs = syn["jobs"][0]["pubs"]
B_pubs = syn["jobs"][1]["pubs"]
kat_ids = [p["id"] for p in A_pubs if p["role"] == "kat"]
kf_id = [p["id"] for p in A_pubs if p["role"] == "kf"][0]
tgt_ids = [p["id"] for p in B_pubs if p["role"] == "target"]


def new_sealed():
    keys = rng.permutation(10) + 1
    kk = rng.permutation([2, 3])
    circ = {t: dict(role="target", key=int(k)) for t, k in zip(tgt_ids, keys)}
    circ.update({c: dict(role="kat", key=int(k)) for c, k in zip(kat_ids, kk)})
    circ[kf_id] = dict(role="kf", key=None)
    return {"circuits": circ}


# ------------------------------------------------------------------ own referee (from the rule text)
def own_kat(cert, k):
    return H.kat_verdict(cert, k)


def own_gate(st, sealed):
    """st: abstract state of job A."""
    if not st["complete"]:
        return "STOP"
    if not st["canary_ok"] or st["recheck"] is False:
        return "STOP"
    v = [own_kat(st["cert"][c], sealed["circuits"][c]["key"]) if st["analyzed"][c] else "NOT_ANALYZED" for c in kat_ids]
    if any(x in ("SWAP_ALARM", "PIPELINE_ERROR") for x in v):
        return "STOP"
    if (not st["kf_present"]) or st["kf_cert_before"] or st["kf_indep"] or st["guard"].get(kf_id, False):
        return "STOP"
    if any(st["guard"].values()):
        return "STOP"
    return "RUN_B" if all(x == "PASS" for x in v) else "STOP"


def own_validity(st, sealed):
    if not st["complete"]:
        return "INVALID"
    if not st["canary_ok"] or st["recheck"] is False:
        return "INVALID"
    v = [own_kat(st["cert"][c], sealed["circuits"][c]["key"]) if st["analyzed"][c] else "NOT_ANALYZED" for c in kat_ids]
    if any(x in ("SWAP_ALARM", "PIPELINE_ERROR") for x in v):
        return "INVALID"
    if st["kf_present"] and (st["kf_cert_before"] or st["kf_indep"] or st["guard"].get(kf_id, False)):
        return "INVALID"
    if any(f for c, f in st["guard"].items() if c not in tgt_ids):
        return "INVALID"
    if any(x in ("NOT_CERTIFIED", "NOT_ANALYZED") for x in v):
        return "VALID_WITH_WARNING"
    return "VALID"


def own_outcome(stA, stB, sealed):
    if own_gate(stA, sealed) != "RUN_B":
        return "no-conclusion", 0
    if stB is None:
        return "no-conclusion", 0
    val = own_validity(stB, sealed)
    if val == "INVALID":
        return "no-conclusion", 0
    ok = sum(1 for t in tgt_ids if stB["analyzed"][t] and stB["cert"][t] == sealed["circuits"][t]["key"])
    bad = sum(1 for t in tgt_ids if stB["analyzed"][t] and stB["cert"][t] and stB["cert"][t] != sealed["circuits"][t]["key"])
    if bad:
        return "failure-false-certification", bad
    if ok == len(tgt_ids):
        return "success", 0
    if ok:
        return "partial", 0
    return "no-conclusion", 0


# ------------------------------------------------------------------ random abstract states -> analyst-like decode
def rand_state(pubs, sealed, p_bad):
    ids = [p["id"] for p in pubs if p["role"] != "cal"]
    st = dict(complete=bool(rng.random() > p_bad), canary_ok=bool(rng.random() > p_bad),
              recheck=[None, True, False][int(rng.choice(3, p=[0.4, 0.6 - p_bad / 2, p_bad / 2]))],
              kf_present=bool(rng.random() > p_bad / 2), kf_cert_before=bool(rng.random() < p_bad / 2),
              kf_indep=bool(rng.random() < p_bad / 2), cert={}, cert_before={}, analyzed={}, guard={})
    for c in ids:
        role = [p["role"] for p in pubs if p["id"] == c][0]
        if role == "kf" and not st["kf_present"]:
            continue
        st["analyzed"][c] = bool(st["complete"] or rng.random() < 0.7)
        k = sealed["circuits"][c]["key"]
        r = rng.random()
        if role == "kf":
            before = 0
        elif r < 0.75:
            before = k
        elif r < 0.85:
            before = 0
        elif r < 0.92:
            before = H.inv_mod(k)
        else:
            before = int(rng.integers(1, 11))
        st["cert_before"][c] = before
        st["guard"][c] = bool(rng.random() < p_bad / 3)
        st["cert"][c] = 0 if (st["guard"][c] or not st["complete"]) else before
    for cal in [p["id"] for p in pubs if p["role"] == "cal"]:
        st["guard"][cal] = bool(rng.random() < p_bad / 4)
    return st


def to_decode(job, pubs, st):
    tables = {}
    for p in pubs:
        c, role = p["id"], p["role"]
        if role == "cal":
            tables[c] = dict(role="cal", status="ANALYZED", certified=False, cert_key=0, canary_ok=st["canary_ok"],
                             order_guard=dict(flag=st["guard"][c]))
            continue
        if role == "kf" and not st["kf_present"]:
            continue
        if not st["analyzed"][c]:
            tables[c] = dict(role=role, status="MISSING", certified=False, cert_key=0)
            continue
        cb = st["cert_before"][c]
        if role == "kf":
            cb = 1 if st["kf_cert_before"] else 0
        tables[c] = dict(role=role, status="ANALYZED", certified=bool(st["cert"].get(c, 0)), cert_key=int(st["cert"].get(c, 0)),
                         d_hat=int(cb or 1), rule_s_certified_before_guard=bool(cb),
                         indep_reject=bool(st["kf_indep"]) if role == "kf" else True,
                         order_guard=dict(flag=st["guard"][c]))
    kf_reasons = []
    if st["kf_present"]:
        t = tables[kf_id]
        if t["status"] != "ANALYZED":
            kf_reasons.append("KF_NOT_ANALYZED")
        else:
            if t["rule_s_certified_before_guard"]:
                kf_reasons.append("KF_CERTIFIED")
            if t["indep_reject"]:
                kf_reasons.append("KF_INDEPENDENCE_REJECT")
            if t["order_guard"]["flag"]:
                kf_reasons.append("KF_ORDER_GUARD")
    flagged = [c for c, t in tables.items() if t.get("order_guard", {}).get("flag")]
    flags = dict(complete=st["complete"], canary_present=True, canary_ok=st["canary_ok"], kf_present=st["kf_present"],
                 kf_alarm=bool(kf_reasons), kf_reasons=sorted(set(kf_reasons)),
                 order_guard_flagged_roles=sorted({tables[c]["role"] for c in flagged}), n_order_guard_flags=len(flagged))
    return dict(job=job, tables=tables, job_flags=flags)


def recheck_obj(st):
    if st["recheck"] is None:
        return None
    return {"CALA": dict(ok=bool(st["recheck"]))}


# own gate must treat a missing KF table (kf analysed False) as alarm; align abstract state: KF analysed always if present
n = dict(gate=0, gate_dis=0, validity=0, validity_dis=0, outcome=0, outcome_dis=0, nfalse_dis=0,
         rev1_validity=0, rev1_validity_dis=0, rev1_outcome=0, rev1_outcome_dis=0, rev1_nfalse_dis=0)
rev1_hist = {}
dis_examples = []
outcome_hist = {}
for trial in range(30000):
    sealed = new_sealed()
    p_bad = [0.0, 0.05, 0.2, 0.5][trial % 4]
    stA = rand_state(A_pubs, sealed, p_bad)
    if stA["kf_present"]:
        stA["analyzed"][kf_id] = stA["analyzed"].get(kf_id, True) if stA["complete"] else stA["analyzed"][kf_id]
    decA = to_decode("A", A_pubs, stA)
    katA = RF.referee_kat(decA, sealed, syn)
    g = RF.gate_decision(decA, katA, syn, recheck_obj(stA))
    mine_g = own_gate(stA, sealed)
    # KF table present but not analysed -> producer alarm KF_NOT_ANALYZED; own rule [3] treats KF data missing as STOP
    if stA["kf_present"] and not stA["analyzed"].get(kf_id, True):
        mine_g = "STOP"
    n["gate"] += 1
    if g["action"] != mine_g:
        n["gate_dis"] += 1
        if len(dis_examples) < 5:
            dis_examples.append(dict(kind="gate", producer=g, mine=mine_g))
    stB = rand_state(B_pubs, sealed, p_bad)
    decB = to_decode("B", B_pubs, stB)
    katB = RF.referee_kat(decB, sealed, syn)
    v = RF.job_b_validity(decB, katB, syn, recheck_obj(stB))
    mine_v = own_validity(stB, sealed)
    if stB["kf_present"] and not stB["analyzed"].get(kf_id, True):
        mine_v = "INVALID"
    n["validity"] += 1
    if v["validity"] != mine_v:
        n["validity_dis"] += 1
        if len(dis_examples) < 10:
            dis_examples.append(dict(kind="validity", producer=v, mine=mine_v))
    shots = None
    out = RF.campaign_referee({"A": decA, "B": decB}, sealed, syn, shot_files=None)
    # recheck enters campaign_referee only through shot files; compare with recheck disabled
    stA2 = dict(stA, recheck=None)
    stB2 = dict(stB, recheck=None)
    mo, mf = own_outcome(stA2, stB2, sealed)
    if stA2["kf_present"] and not stA2["analyzed"].get(kf_id, True):
        mo, mf = "no-conclusion", 0
    if mo != "no-conclusion" and stB2["kf_present"] and not stB2["analyzed"].get(kf_id, True):
        mo, mf = "no-conclusion", 0
    n["outcome"] += 1
    outcome_hist[out["outcome"]] = outcome_hist.get(out["outcome"], 0) + 1
    if out["outcome"] != mo:
        n["outcome_dis"] += 1
        if len(dis_examples) < 15:
            dis_examples.append(dict(kind="outcome", producer=out["outcome"], mine=mo))
    if out["n_false_reported"] != mf:
        n["nfalse_dis"] += 1
    if RV is not None:
        v1 = RV.job_b_validity(decB, katB, syn, recheck_obj(stB))
        mine_v1 = "INVALID" if mine_v == "VALID_WITH_WARNING" else mine_v
        n["rev1_validity"] += 1
        n["rev1_validity_dis"] += int(v1["validity"] != mine_v1)
        out1 = RV.campaign_referee({"A": decA, "B": decB}, sealed, syn, shot_files=None)
        mo1, mf1 = mo, mf
        if own_gate(stA2, sealed) == "RUN_B" and own_validity(stB2, sealed) == "VALID_WITH_WARNING":
            mo1, mf1 = "no-conclusion", 0
        if stB2["kf_present"] and not stB2["analyzed"].get(kf_id, True):
            mo1, mf1 = "no-conclusion", 0
        n["rev1_outcome"] += 1
        n["rev1_outcome_dis"] += int(out1["outcome"] != mo1)
        n["rev1_nfalse_dis"] += int(out1["n_false_reported"] != mf1)
        rev1_hist[out1["outcome"]] = rev1_hist.get(out1["outcome"], 0) + 1
res["random_states"] = n
res["outcome_histogram"] = outcome_hist
res["rev1_outcome_histogram"] = rev1_hist
res["disagreement_examples"] = dis_examples

# exhaustive kat_verdict
kd = 0
for k in range(1, 11):
    for ck in range(0, 11):
        kd += int(RF.kat_verdict(ck, k) != H.kat_verdict(ck, k))
res["kat_verdict_exhaustive"] = dict(cases=110, disagreements=kd)

# referee_canary on synthetic per-shot files (own modal check vs tool)
cd = 0
cases = 0
for trial in range(200):
    recs = []
    own_ok = {}
    for nm, pat in camp["calibration"]["patterns"].items():
        pc = H.pattern_cell(pat)
        N = 2048
        rows = np.where(rng.random(N) < 0.85, pc, rng.integers(0, 256, N))
        if trial % 3 == 1 and nm == "CALC":
            rows = H.perm_cell_map(H.SIG_TRANSPOSE)[rows]
        if trial % 3 == 2 and nm == "CALD":
            rows = H.perm_cell_map((0, 1, 2, 3, 4, 5, 7, 6))[rows]
        raw = rows.astype(np.uint8).tobytes()
        recs.append(dict(id=nm, cells_b64=base64.b64encode(raw).decode(), cells_sha256=hashlib.sha256(raw).hexdigest()))
        own_ok[nm] = bool(H.canary_ok_rows(rows[None, :], pat)[0])
    rc = RF.referee_canary(dict(pubs=recs), camp)
    for nm in own_ok:
        cases += 1
        cd += int(rc[nm]["ok"] != own_ok[nm])
res["referee_canary"] = dict(cases=cases, disagreements=cd)
json.dump(res, open(os.path.join(H.HERE, "out", "t3_referee.json"), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
