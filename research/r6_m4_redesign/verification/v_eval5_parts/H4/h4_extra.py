"""H4 extra (V-eval5 part H4): bounds OUTSIDE the registration's honour assumption, for the 600 s question.

E1  If Job B's max_execution_time were NOT honoured, how large can B's uncut R5-model cost be, given that Job A finished
    with a valid reported usage <= cap_A + 5 s (else rule U2 stops before B)?  R5 model with a free rep_delay rho >= 0,
    a free per-PUB overhead o >= 0, and circuit durations at most the registered pessimistic values (or base, or 0).
    The maximum of a linear objective over the constraint A(o, rho) <= 116 is at a vertex (o = 0 or rho = 0).
E2  The same for every earlier job: an overrun of a non-B job is stopped by U2 after it; the worst prefix before B is
    S_true <= sum of continue bounds (201 s with the full declared set).
E3  R5 package record rates (1.03 / 1.28 ms per shot, all-in, source unknown) on every path: total vs 480 / 600.
Reads only campaign_v4_2.json.  Output: out/h4_extra.json
"""
import hashlib
import json
import os
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG = os.path.join(ROOT, "w14_campaign_v4_2", "campaign_v4_2.json")


def sha256(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def F(x):
    return Fr(str(x))


def main():
    h0 = sha256(REG)
    reg = json.load(open(REG))
    b = reg["budget"]
    pubs = {j["name"]: [(p["id"], p["role"], p["shots"]) for p in j["pubs"]] for j in reg["jobs"]}
    pubs["PRE"] = [(p["id"], "prejob", p["shots"]) for p in reg["calibration_prejob"]["pubs"]]
    for n, lst in reg["operator_chain"]["settings"]["probe_jobs"].items():
        pubs[n] = [(c, "probe", s) for c, s in lst]
    caps = {n: int(v) for n, v in b["caps"].items()}
    TOL = F(b["tolerance_s"])

    def dsum(n, m):
        if m == "zero":
            return Fr(0)
        tot = Fr(0)
        for c, r, s in pubs[n]:
            d = F(b["durations_us_by_id"][c][m]) if c in b["durations_us_by_id"] else F(b["durations_us"][r][m])
            tot += s * d / 10**6
        return tot

    shots = {n: sum(s for _, _, s in pubs[n]) for n in pubs}
    npub = {n: len(pubs[n]) for n in pubs}
    UA = Fr(caps["A"]) + TOL
    e1 = {}
    for m in ("zero", "base", "pess"):
        DA, DB = dsum("A", m), dsum("B", m)
        # vertex rho-only (o = 0)
        rho = (UA - DA) / shots["A"]
        B_rho = shots["B"] * rho + DB
        # vertex o-only (rho = 0)
        o = (UA - DA) / npub["A"]
        B_o = npub["B"] * o + DB
        e1[m] = dict(D_A=float(DA), D_B=float(DB), B_max_rho_vertex=float(B_rho), B_max_o_vertex=float(B_o),
                     B_max=float(max(B_rho, B_o)), rho_at_vertex_ms=float(rho * 1000))
    Bmax = max(v["B_max"] for v in e1.values())
    prefix_true_max = sum(caps[n] + (F(b["p2_tolerance_s"]) if n == "P2" else TOL) for n in ("P1", "P1b", "P2", "PRE", "A"))
    e2 = dict(prefix_before_B_true_max=float(prefix_true_max), B_uncut_max=Bmax,
              attempt_total_if_B_cap_ignored=float(prefix_true_max + F(Bmax)),
              le_600=bool(prefix_true_max + F(Bmax) <= 600), le_480=bool(prefix_true_max + F(Bmax) <= 480))
    # E3 record rates on every full declared path (P2 cut at its cap -> 3 s + nothing more if honoured)
    e3 = {}
    seqs = {"P1": ["P1", "PRE", "A", "B"], "P1+P1b": ["P1", "P1b", "PRE", "A", "B"],
            "P1+P2": ["P1", "P2", "PRE", "A", "B"], "P1+P1b+P2": ["P1", "P1b", "P2", "PRE", "A", "B"]}
    for rate_ms in ("1.03", "1.28"):
        r = F(rate_ms) / 1000
        rows = {}
        for k, seq in seqs.items():
            tot_all_in, tot_ov = Fr(0), Fr(0)
            for n in seq:
                c_all = shots[n] * r
                c_ov = c_all + 5 * npub[n]
                if n == "P2":       # cut at its cap when honoured
                    c_all, c_ov = min(c_all, Fr(caps[n])), min(c_ov, Fr(caps[n]))
                tot_all_in += min(c_all, Fr(caps[n]))
                tot_ov += min(c_ov, Fr(caps[n]))
            rows[k] = dict(all_in=float(tot_all_in), plus_5s_per_pub=float(tot_ov))
        e3[rate_ms] = rows
    out = dict(registration=REG, sha256_start=h0, E1_B_uncut_given_A_completed=e1, E2=e2, E3_record_rates=e3,
               sha256_end=sha256(REG))
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "h4_extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
