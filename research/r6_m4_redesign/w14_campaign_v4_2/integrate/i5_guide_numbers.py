"""i5_guide_numbers.py -- w14 PART integrate, step 5: every number the Korean guide and checklist (integrate copy) print
must equal the value the pinned chain computes from the DRAFT registration.

  $PY -I -B i5_guide_numbers.py     # -> out/i5_guide_numbers.json

Checked: guide section 4.1 table (minimum remaining allowance by declared probe set; rule W), section 8 table (PUBs,
shots, caps, reserves, pessimistic per-PUB R5 cost, break-even), F9 ratio limit, rep_delay limit, the rolled-cap
formula and capB_min (sections 6.3, 8), U-2 / checklist allowance numbers, worst cap and reserve sums.
"""
import importlib.util
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
GUIDE = os.path.join(HERE, "chain", "guide", "OPERATOR_GUIDE_KO.md")
CHECK = os.path.join(HERE, "chain", "guide", "CHECKLIST_KO.md")
DRAFT = os.path.join(HERE, "campaign_v4_2_DRAFT.json")


def main():
    spec = importlib.util.spec_from_file_location("i5_bv", os.path.join(HERE, "chain", "protocol42", "budget_v42.py"))
    BV = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(BV)
    c = json.load(open(DRAFT))
    R = BV.rules(c)
    g = open(GUIDE, encoding="utf-8").read()
    ck = open(CHECK, encoding="utf-8").read()
    res = {}
    g41 = g[g.index("### 4.1"):g.index("### 4.2")]
    g8 = g[g.index("## 8."):g.index("## 9.")]

    def num(s):
        s = s.strip().replace(",", "")
        return None if s in ("–", "-", "") else float(s)

    # section 4.1 table
    sets = {"P1": [], "P1 + P1b": ["P1b"], "P1 + P2": ["P2"], "P1 + P1b + P2": ["P1b", "P2"]}
    cols = ["P1", "P1b", "P2", "PRE", "A", "B"]
    for label, opt in sets.items():
        m = re.search(r"^\| " + re.escape(label) + r" \|(.+)\|$", g41, re.M)
        got = [num(x) for x in m.group(1).split("|")] if m else None
        want_t = BV.min_remaining_table(R, BV.plan(R, opt))
        want = [want_t.get(k) for k in cols]
        res[f"4.1 table {label}"] = dict(ok=got == want, guide=got, draft=want)
    # section 8 table
    for name in ("P1", "P1b", "P2", "PRE", "A", "B"):
        lab = {"P1b": r"P1b \(선택\)", "P2": r"P2 \(선택\)"}.get(name, name)
        m = re.search(r"^\| " + lab + r" \| ([^|]+)\| ([^|]+)\| ([^|]+)\| ([^|]+)\| ([^|]+)\| ([^|]+)\|$", g8, re.M)
        j = c["budget"]["jobs"][name]
        want = dict(n_pubs=j["n_pubs"], shots=j["shots"], cap=j["max_execution_time_s"], reserve=j["reserve_s"],
                    pess_per_pub=round(j["r5_cost_s"]["pess_per_pub"], 2),
                    break_even=None if name == "P2" else round(j["break_even_ms"]["pess_5s_per_pub"], 3))
        if not m:
            res[f"8 table {name}"] = dict(ok=False, guide=None, draft=want)
            continue
        cap_txt = m.group(3).strip()
        capm = re.match(r"(\d+)(?: \(최소 (\d+)\))?", cap_txt)
        got = dict(n_pubs=int(num(m.group(1))), shots=int(num(m.group(2))), cap=int(capm.group(1)),
                   reserve=int(num(m.group(4))), pess_per_pub=num(m.group(5)),
                   break_even=None if name == "P2" else num(m.group(6)))
        ok = got == want
        if name == "B":
            ok = ok and capm.group(2) is not None and int(capm.group(2)) == R["capB_min"]
        res[f"8 table {name}"] = dict(ok=ok, guide=got, draft=want)
    f9 = BV.f9_ratio_max(c, R)["max_ratio"]
    rd = BV.rep_delay_max_s(c, R)["max_s"] * 1e3
    res["4.3 F9 ratio limit"] = dict(ok="초안 1.43, 묶는 job PRE" in g and round(f9, 2) == 1.43 and
                                     BV.f9_ratio_max(c, R)["binding_job"] == "PRE", draft=f9)
    res["3 rep_delay limit"] = dict(ok="초안 값 1.60 ms" in g and round(rd, 2) == 1.60, draft_ms=rd)
    capB, lim, tol, cmin = R["jobs"]["B"]["cap_s"], R["limit"], R["tol"], R["capB_min"]
    res["6.3 rolled cap formula"] = dict(ok=f"cap_B' = min({capB}, floor({int(lim)} − S_L − {int(tol)}))" in g and
                                         f"cap_B' ≥ {cmin}" in g, draft=dict(capB=capB, limit=lim, tol=tol,
                                                                             capB_min=cmin))
    full = BV.min_remaining_table(R, BV.plan(R, ["P1b", "P2"]))["P1"]
    p1 = BV.min_remaining_table(R, BV.plan(R, []))["P1"]
    res["0.3 U-2 / checklist allowance"] = dict(ok=f"{int(full)} s 이상이면 P1 + P1b + P2" in g and
                                                f"P1만({int(p1)} s 이상)" in g and f"전체 선언 {int(full)} s" in ck and
                                                f"P1만 {int(p1)} s" in ck, draft=dict(full=full, p1_only=p1))
    worst = c["budget"]["paths"]
    res["8 worst sums"] = dict(ok=f"최악 cap 합 {worst['worst_cap_sum_s']} s" in g and
                               f"예약 합 {worst['worst_reserve_sum_s']} s" in g,
                               draft=dict(cap_sum=worst["worst_cap_sum_s"], reserve_sum=worst["worst_reserve_sum_s"]))
    caps_line = "/".join(str(R["jobs"][n]["cap_s"]) for n in ("P1", "P1b", "P2", "PRE", "A", "B"))
    res["header caps"] = dict(ok=f"cap {caps_line} s" in g, draft=caps_line)
    out = dict(format="w14-integrate-guide-numbers/1", n=len(res), n_ok=sum(v["ok"] for v in res.values()),
               checks=res, ok=all(v["ok"] for v in res.values()))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "i5_guide_numbers.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps({k: v["ok"] for k, v in res.items()}, indent=1, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
