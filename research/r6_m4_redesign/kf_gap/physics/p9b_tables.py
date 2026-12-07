"""p9b_tables.py -- print the markdown tables of RESULTS.md section 5 from out/p3_*.json and out/p6_alarms.json
(so the report is not transcribed by hand).  Run: python -I p9b_tables.py > logs/p9b_tables.md
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
ORDER = ["base", "nq", "combo", "leak", "robust", "copy", "drift"]


def main():
    p6 = {x["name"]: x for x in json.load(open(os.path.join(OUT, "p6_alarms.json")))["laws"]}
    print("| 법칙 | 거짓 인증 (10 × 600표) | 최소 P(정답 인증) | KAT2 / KAT3 PASS (틀린 키) | 동결 KF 경보 | KF에서 9개 쌍 검정 통과 | 제안 A1 / A2 | P(보고된 거짓 인증) 최대 키 | P(캠페인 성공) 근사 |")
    print("|:--|--:|--:|:--|--:|:--|:--|--:|--:|")
    for g in ORDER:
        p = os.path.join(OUT, f"p3_{g}.json")
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        for c in d["configs"]:
            t = c["targets_in_key_order"]
            fc = sum(x["n_fc"] for x in t)
            fck = {}
            for x in t:
                for k, v in x["fc_keys"].items():
                    fck[k] = fck.get(k, 0) + v
            k2, k3 = c["KAT"]["2"], c["KAT"]["3"]
            pp = c["KF"]["pair_pass_counts"]
            pps = ", ".join(f"키 {k}: {v}/{c['KF']['T']}" for k, v in pp.items()) or "0"
            a = p6.get(c["name"])
            al = f"{a['P_A1']:.3f} / {a['P_A2']:.3f}" if a else "—"
            fcs = f"{fc}" + (f" (→ {', '.join(f'키 {k}: {v}' for k, v in sorted(fck.items()))})" if fc else "")
            print(f"| {c["name"].replace("|", " · ")} | {fcs} | {min(x['P_cc'] for x in t):.3f} | {k2['P_pass']:.3f} ({k2['n_wrong']}) / "
                  f"{k3['P_pass']:.3f} ({k3['n_wrong']}) | {c['KF']['P_alarm']:.3f} | {pps} | {al} | "
                  f"{c['composite']['P_reported_fc_max']:.1e} | {c['composite']['P_success_approx']:.3f} |")


if __name__ == "__main__":
    main()
