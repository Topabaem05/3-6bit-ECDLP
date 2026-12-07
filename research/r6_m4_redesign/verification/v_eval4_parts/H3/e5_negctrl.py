"""e5_negctrl.py -- per-trial (scalar) second implementation of the v4.1 decision chain + negative controls.

The evaluator below is written independently of e3's vectorised code (same h3lib primitives).  N0 (honest) checks that
both implementations agree; N1..N10 inject failures and check that the v4.1 procedure blocks them (or, for the known
uncovered class N10, that the outcome table reports them).  Scenario K-median unless noted.
Usage: python -I e5_negctrl.py [TRIALS]  -> out/e5_negctrl.json
"""
import json
import os
import secrets  # noqa: F401  (seeds come from the numpy generator for reproducibility)
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402
from e3_protocol import truth_in_memory  # noqa: E402

OUT = os.path.join(HERE, "out")


# ------------------------------------------------------------------ law transforms
def swap_ab(P):
    x = np.arange(256)
    return P[16 * (x & 15) + (x >> 4)]


def crosstalk(P, eps, bu=3, bv=0):
    x = np.arange(256)
    y = x ^ ((1 << bu) << 4) ^ (1 << bv)
    Q = (1 - eps) * P.copy()
    np.add.at(Q, y, eps * P)
    return Q


def bitswap_cells(X):
    """record wiring error: ca[0] <-> cb[0]."""
    u, v = X >> 4, X & 15
    u2 = (u & ~1) | (v & 1)
    v2 = (v & ~1) | (u & 1)
    return 16 * u2 + v2


# ------------------------------------------------------------------ scalar evaluator
class Evaluator:
    def __init__(self, c, rs, key_of):
        self.c, self.rs, self.key_of = c, rs, key_of
        self.jobs = {j["name"]: j for j in c["jobs"]}
        self.regB = [p["id"] for p in self.jobs["B"]["pubs"]]
        self.z, self.fr = float(c["order_guard"]["z"]), float(c["order_guard"]["frac"])
        self.thr_kfg = float(c["kf_g"]["threshold_log_E"])
        self.pats = {k: H.pattern_cell(v) for k, v in c["calibration"]["patterns"].items()}
        self.pj = c["calibration_prejob"]

    def table(self, cells, role, pid):
        cells = np.asarray(cells, dtype=np.int64)
        N = len(cells)
        g = bool(H.order_guard_batch(cells[None, :], self.z, self.fr)[0])
        if role == "cal":
            cnt = np.bincount(cells, minlength=256)
            return dict(role=role, guard=g, canary_ok=int(np.argmax(cnt)) == self.pats[pid])
        full, d0, d1 = H.counts_batch(cells[None, :], self.rs.split_mask(N))
        dec = self.rs.decide(full, d0, d1)
        cert_s = bool(dec["certified"][0])
        cert = cert_s and not g
        t = dict(role=role, guard=g, cert_s=cert_s, cert=cert, ckey=int(dec["d_hat"][0]) if cert else 0,
                 indep=bool(dec["indep_reject"][0]))
        if role == "kf":
            t["kfg"] = float(H.kfg_log_e(d0, d1)[0])
        return t

    def kat_verdict(self, ck, k):
        if ck == k:
            return "PASS"
        if ck == 0:
            return "NOT_CERTIFIED"
        return "SWAP_ALARM" if ck == H.inv11(k) else "PIPELINE_ERROR"

    def prejob(self, pre_records):
        reasons = []
        reg = [(p["id"], p["shots"]) for p in self.pj["pubs"]]
        if [r[0] for r in pre_records] != [i for i, _ in reg]:
            reasons.append("P0_PUB_LIST_OR_ORDER_MISMATCH")
        cnts = {}
        for (pid, cells), (_, n) in zip(pre_records, reg):
            if len(cells) != n:
                reasons.append("P0_SHOTS_MISMATCH")
            cnts[pid] = np.bincount(np.asarray(cells, np.int64), minlength=256)
        for p in self.pj["pubs"]:
            if int(np.argmax(cnts[p["id"]])) != int(p["expected_cell"]):
                reasons.append("P1_MODAL_CELL_MISMATCH")
        for r, rule in self.pj["rules"].items():
            if float(cnts[rule["circuit"]] @ H.prejob_h(r, rule)) > int(rule["count_threshold"]):
                reasons.append(rule["reason"])
        return sorted(set(reasons))

    def job_tables(self, jname, recs):
        roles = {p["id"]: p["role"] for p in self.jobs[jname]["pubs"]}
        if [r[0] for r in recs] != [p["id"] for p in self.jobs[jname]["pubs"]] or \
                any(len(c_) != p["shots"] for (_, c_), p in zip(recs, self.jobs[jname]["pubs"])):
            return None
        return {pid: self.table(cells, roles[pid], pid) for pid, cells in recs}

    def gate(self, T):
        reasons = []
        if not all(t["canary_ok"] for t in T.values() if t["role"] == "cal"):
            reasons.append("CANARY_FAILURE")
        v = [self.kat_verdict(t["ckey"], self.key_of[p]) for p, t in T.items() if t["role"] == "kat"]
        if "SWAP_ALARM" in v:
            reasons.append("SWAP_ALARM")
        if "PIPELINE_ERROR" in v:
            reasons.append("PIPELINE_ERROR")
        kf = [t for t in T.values() if t["role"] == "kf"][0]
        if kf["cert_s"]:
            reasons.append("KF_CERTIFIED")
        if kf["indep"]:
            reasons.append("KF_INDEPENDENCE_REJECT")
        if kf["guard"]:
            reasons.append("KF_ORDER_GUARD")
        if any(t["guard"] for t in T.values()):
            reasons.append("ORDER_GUARD")
        rev1 = "STOP" if reasons or not all(x == "PASS" for x in v) else "RUN_B"
        if not reasons and rev1 == "STOP":
            reasons.append("KAT_NOT_CERTIFIED")
        r41 = list(reasons)
        if kf["kfg"] >= self.thr_kfg:
            r41.append("KF_G_ALARM")
        v41 = "RUN_B" if rev1 == "RUN_B" and "KF_G_ALARM" not in r41 else "STOP"
        return rev1, v41, sorted(set(r41)), kf["kfg"]

    def validity(self, T, po_reasons):
        reasons = []
        if not all(t["canary_ok"] for t in T.values() if t["role"] == "cal"):
            reasons.append("CANARY_FAILURE")
        v = [self.kat_verdict(t["ckey"], self.key_of[p]) for p, t in T.items() if t["role"] == "kat"]
        if any(x in ("SWAP_ALARM", "PIPELINE_ERROR") for x in v):
            reasons.append("REPLICA_KAT_WRONG_KEY")
        if any(x == "NOT_CERTIFIED" for x in v):
            reasons.append("REPLICA_KAT_NOT_CERTIFIED")
        kf = [t for t in T.values() if t["role"] == "kf"][0]
        if kf["cert_s"] or kf["indep"] or kf["guard"]:
            reasons.append("KF_REPLICA_ALARM")
        if any(t["guard"] for t in T.values() if t["role"] != "target"):
            reasons.append("ORDER_GUARD_NON_TARGET")
        rev1 = "INVALID" if reasons else "VALID"
        if kf["kfg"] >= self.thr_kfg:
            reasons.append("KF_REPLICA_KF_G_ALARM")
        reasons += po_reasons
        return rev1, ("INVALID" if reasons else "VALID"), sorted(set(reasons))

    def outcome(self, T):
        n_c = n_f = 0
        for p, t in T.items():
            if t["role"] != "target":
                continue
            if t["cert"] and t["ckey"] == self.key_of[p]:
                n_c += 1
            elif t["cert"]:
                n_f += 1
        if n_f:
            return "failure-false-certification", n_c, n_f
        if n_c == 10:
            return "success", n_c, n_f
        if n_c >= 1:
            return "partial", n_c, n_f
        return "no-conclusion", n_c, n_f

    def campaign(self, pre_records, recA, po, resB_by_position):
        """po: dict(seed, commitment, submitted, returned); resB_by_position: [(metadata_id, cells)] as returned."""
        out = dict(stage=None, reasons=[], outcome41="no-conclusion", outcome_rev1="no-conclusion", n_false41=0,
                   n_false_raw=0)
        pre_r = self.prejob(pre_records)
        TA = self.job_tables("A", recA)
        if TA is None:
            out.update(stage="A_MALFORMED")
            return out
        rev1A, v41A, rA, kfgA = self.gate(TA)
        # Job B (run whenever rev-1 or v4.1 would run it, to evaluate both)
        TB = None
        po_reasons = []
        try:
            recB = H.po_reorder([c_ for _, c_ in resB_by_position], [m for m, _ in resB_by_position],
                                po["submitted"], self.regB)
            recB = list(zip(self.regB, recB))
            TB = self.job_tables("B", recB)
        except ValueError:
            po_reasons.append("EXPORT_REFUSED_METADATA_ORDER")
        if TB is not None:
            po_reasons += H.po_verify(po["seed"], po["commitment"], self.regB, po["submitted"], po["returned"])
            rev1B, v41B, rB = self.validity(TB, po_reasons)
            oc, n_c, n_f = self.outcome(TB)
            out["n_false_raw"] = n_f
        if rev1A == "RUN_B" and TB is not None and rev1B == "VALID":
            out["outcome_rev1"] = oc
        if pre_r:
            out.update(stage="PRE_DO_NOT_START", reasons=pre_r)
            return out
        if v41A != "RUN_B":
            out.update(stage="A_STOP", reasons=rA)
            return out
        if TB is None:
            out.update(stage="B_EXPORT_REFUSED_OR_MALFORMED", reasons=po_reasons or ["INCOMPLETE_OR_MALFORMED_JOB"])
            return out
        if v41B != "VALID":
            out.update(stage="B_INVALID", reasons=rB)
            return out
        out.update(stage="B_VALID", outcome41=oc, n_false41=n_f)
        return out


# ------------------------------------------------------------------ trial generator with injections
def make_trial(ev, laws, rng, inj):
    c = ev.c
    pre = []
    for p in c["calibration_prejob"]["pubs"]:
        P = laws["pre"][p["id"]]
        if inj.get("pre_law") and p["id"] in inj["pre_law"]:
            P = inj["pre_law"][p["id"]]
        pre.append((p["id"], H.sample_cells(P, 1, p["shots"], rng)[0]))

    def law_of(job, pid, role):
        o = inj.get("law", {}).get((job, pid)) or inj.get("law", {}).get((job, role))
        if o is not None:
            return o(laws[role](pid)) if callable(o) else o
        return laws[role](pid)

    recA = []
    for p in ev.jobs["A"]["pubs"]:
        X = H.sample_cells(law_of("A", p["id"], p["role"]), 1, p["shots"], rng)[0]
        if inj.get("bitswap_A"):
            X = bitswap_cells(X)
        recA.append((p["id"], X))
    seed = rng.bytes(32).hex()
    commitment = H.po_commit(seed, ev.regB)
    released = seed if not inj.get("wrong_seed") else rng.bytes(32).hex()
    submitted = H.po_derive(released, ev.regB) if not inj.get("registered_order") else list(ev.regB)
    shots = {p["id"]: p["shots"] for p in ev.jobs["B"]["pubs"]}
    roles = {p["id"]: p["role"] for p in ev.jobs["B"]["pubs"]}
    res = [(pid, H.sample_cells(law_of("B", pid, roles[pid]), 1, shots[pid], rng)[0]) for pid in submitted]
    returned = [m for m, _ in res]
    if inj.get("returned_swap"):
        res = res[1:2] + res[:1] + res[2:]
        returned = [m for m, _ in res]
    if inj.get("mislabel_by_position"):
        # operator ignores the metadata ids: the i-th returned result is attached to the i-th REGISTERED id
        S = [c_ for _, c_ in res]
        relabel = dict(zip(ev.regB, S))
        res = [(pid, relabel[pid]) for pid in submitted]      # so that the by-id re-order yields the wrong labels
    po = dict(seed=released, commitment=commitment, submitted=submitted, returned=returned)
    return pre, recA, po, res


def run_control(name, ev, laws, trials, rng, inj):
    t0 = time.time()
    stages, reasons, oc41, ocr1 = {}, {}, {}, {}
    nf41 = nfraw = 0
    for _ in range(trials):
        pre, recA, po, res = make_trial(ev, laws, rng, inj)
        o = ev.campaign(pre, recA, po, res)
        stages[o["stage"]] = stages.get(o["stage"], 0) + 1
        for r in o["reasons"]:
            reasons[r] = reasons.get(r, 0) + 1
        oc41[o["outcome41"]] = oc41.get(o["outcome41"], 0) + 1
        ocr1[o["outcome_rev1"]] = ocr1.get(o["outcome_rev1"], 0) + 1
        nf41 += o["n_false41"]
        nfraw += o["n_false_raw"]
    r = dict(trials=trials, stages=stages, reasons=reasons, outcomes_v41=oc41, outcomes_rev1=ocr1,
             reported_false_cert_tables_v41=nf41, raw_false_cert_tables_jobB=nfraw, seconds=time.time() - t0)
    print(name, json.dumps(r), flush=True)
    return r


def main():
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    c, csha = H.load_campaign()
    rs = H.RuleS(H.load_prereg(c))
    key_of = truth_in_memory(c)
    ev = Evaluator(c, rs, key_of)
    L = np.load(os.path.join(OUT, "laws.npz"))
    s = "K-median"
    laws = dict(pre={p["id"]: L[f"{s}|prejob|{p['id']}"] for p in c["calibration_prejob"]["pubs"]},
                target=lambda pid: L[f"{s}|target_by_key"][key_of[pid] - 1],
                kat=lambda pid: L[f"{s}|katfile|{key_of[pid]}"],
                kf=lambda pid: L[f"{s}|kf"], cal=lambda pid: L[f"{s}|cal|{pid}"])
    rng = np.random.default_rng(np.random.SeedSequence([41207, 5]))
    kfK = L[f"{s}|kf"]
    # pre-job injections
    leak = L[f"{s}|prejob|KF0"].copy()
    lk = H.prejob_h("S_leak", None)
    leak = 0.94 * leak + 0.06 * lk / lk.sum()
    nonqnd = L[f"{s}|prejob|CALZ"].copy()
    iso = np.zeros(256)
    for i in range(1, 7):                                   # single isolated error at cycle i (record bit i set)
        b = 1 << i
        u, v = b & 15, b >> 4
        iso[16 * u + v] += 1 / 6
    nonqnd = 0.88 * nonqnd + 0.12 * iso                     # q0 = 2 % per cycle (6 cycles)
    kat2 = [p for p in ev.jobs["A"]["pubs"] if p["role"] == "kat" and key_of[p["id"]] == 2][0]["id"]
    controls = {
        "N0_honest": {},
        "N1a_KF_crosstalk_ca3cb3_eps0.05_A_and_B": {"law": {("A", "kf"): lambda P: crosstalk(P, 0.05, 3, 3),
                                                            ("B", "kf"): lambda P: crosstalk(P, 0.05, 3, 3)}},
        "N1b_KF_crosstalk_ca3cb3_eps0.01_A_and_B": {"law": {("A", "kf"): lambda P: crosstalk(P, 0.01, 3, 3),
                                                            ("B", "kf"): lambda P: crosstalk(P, 0.01, 3, 3)}},
        "N1c_KF_crosstalk_ca3cb3_eps0.05_only_B": {"law": {("B", "kf"): lambda P: crosstalk(P, 0.05, 3, 3)}},
        "N1e_KF_crosstalk_ca3cb3_eps0.2_A_and_B": {"law": {("A", "kf"): lambda P: crosstalk(P, 0.2, 3, 3),
                                                           ("B", "kf"): lambda P: crosstalk(P, 0.2, 3, 3)}},
        "N1f_KF_crosstalk_ca3cb3_eps0.2_only_B": {"law": {("B", "kf"): lambda P: crosstalk(P, 0.2, 3, 3)}},
        "N1d_KF_crosstalk_ca3cb0_eps0.05_A_and_B": {"law": {("A", "kf"): lambda P: crosstalk(P, 0.05, 3, 0),
                                                            ("B", "kf"): lambda P: crosstalk(P, 0.05, 3, 0)}},
        "N2_operator_submits_registered_order": {"registered_order": True},
        "N3_returned_metadata_order_differs": {"returned_swap": True},
        "N4_wrong_seed_released": {"wrong_seed": True},
        "N5_operator_labels_results_by_position": {"mislabel_by_position": True},
        "N6_prejob_leakage_6pct": {"pre_law": {"KF0": leak}},
        "N7_prejob_nonQND_q0_2pct": {"pre_law": {"CALZ": nonqnd}},
        "N8_KAT_k2_ab_swap_in_A": {"law": {("A", kat2): lambda P: swap_ab(P)}},
        "N9_record_bit_swap_ca0_cb0_in_A": {"bitswap_A": True},
        "N10_targets_ab_swap_in_B_only": {"law": {("B", "target"): lambda P: swap_ab(P)}},
    }
    out = dict(campaign_sha256=csha, scenario=s, trials_per_control=trials, controls={})
    for name, inj in controls.items():
        n = trials if name != "N0_honest" else max(trials, 300)
        out["controls"][name] = run_control(name, ev, laws, n, rng, inj)
    out["prejob_injection_expected_counts"] = dict(
        S_leak=float(2048 * (leak @ lk)), S_q0=float(2048 * (nonqnd @ H.prejob_h("S_q0", None))),
        thresholds={r: int(v["count_threshold"]) for r, v in c["calibration_prejob"]["rules"].items()})
    out["campaign_sha256_at_end"] = H.sha256_file(os.path.join(H.R6, H.CAMPAIGN_REL))
    json.dump(out, open(os.path.join(OUT, "e5_negctrl.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
