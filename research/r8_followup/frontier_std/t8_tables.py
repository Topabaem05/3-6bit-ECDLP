"""t8_tables.py -- markdown tables for RESULTS.md, generated from the JSON outputs (numbers come from evidence files).
Output: out/t8_tables.md
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t8_tables.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402


def f(x, nd=3):
    if x is None:
        return "–"
    if isinstance(x, str):
        return x
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    return f"{x:.{nd}g}"


def main():
    mg = FS.loadj(os.path.join(FS.OUT, "t3_margins.json"))
    fz = FS.loadj(os.path.join(FS.OUT, "t5_feasibility.json"))
    L = []
    L.append("## 표 M. 모든 키의 클래스 (ii) 여유 (최솟값, 괄호는 그 키; 음수 키 수)\n")
    L.append("| r | 구성 | 설정 | B | ×1 | ×1.5 | ×2 | 음수 키 수 ×1 / ×1.5 / ×2 | KF 최대 쌍 여유 ×1 |")
    L.append("|--:|:--|:--|--:|:--|:--|:--|:--|--:|")
    for gk, g in sorted(mg["groups"].items(), key=lambda kv: (kv[1]["r"], kv[1]["cfg"], kv[1]["B"], kv[1]["setting"])):
        s = g["scales"]
        cell = lambda sc: (f"{s[sc]['min_margin']:.3g} ({s[sc]['argmin_key']})" if sc in s else "–")  # noqa: E731
        neg = " / ".join(str(s[sc]["n_negative_margin"]) if sc in s else "–" for sc in ("x1", "x1.5", "x2"))
        L.append(f"| {g['r']} | ({g['cfg'][0]},{g['cfg'][1]}) | {g['setting']} | {g['B']:g} | {cell('x1')} | {cell('x1.5')} | "
                 f"{cell('x2')} | {neg} | {s['x1']['kf']['max_pair_margin']:.2g} |")
    d = mg["r11_delivered_dmsim"]["settings"]
    L.append(f"| 11 (납품 dmsim) | (4,4) | K-median | 측정 | {d['K-median']['min_margin']:.3g} ({d['K-median']['argmin_key']}) | "
             f"{d['K-median-x1.5']['min_margin']:.3g} ({d['K-median-x1.5']['argmin_key']}) | "
             f"{d['K-median-x2']['min_margin']:.3g} ({d['K-median-x2']['argmin_key']}) | 0 / 0 / 0 | "
             f"{d['K-median']['kf']['max_pair_margin']:.2g} |")
    L.append("")
    L.append("## 표 P. 고정 N 캠페인 (모든 키), 예산, 판정\n")
    L.append("| 설계 | 모드 | N (1,024 격자) | 2의 거듭제곱 N | P(성공) ×1 / ×1.5 / ×2 | H4 한도 N (c≥1.28 / c≥1.5) | "
             "cap PRE/A/B (s) | 묶는 c* (ms) | R5 기준 s (job당) / 비관 s (PUB당) | 판정 H4 | 판정 c*≥1.5 | 사유 |")
    L.append("|:--|:--|--:|--:|:--|:--|:--|--:|:--|:--|:--|:--|")
    for row in sorted(fz["rows"], key=lambda r: (r["r"], r["cfg"], str(r["B"]), r["setting"])):
        nm = row["n_max"]
        lim = f"{nm['h4']:,} ({nm['c1.28']:,} / {nm['c1.5']:,})"
        if row["mode"] == "selected":
            p = row["p_success"]
            pp = " / ".join(f(p.get(sc), 4) for sc in ("x1", "x1.5", "x2"))
            b = row["budget"]["P"]
            caps = f"{b['caps']['PRE']:g}/{b['caps']['A']}/{b['caps']['B']}"
            cost = f"{b['base_per_job_s']:.1f} / {b['pess_per_pub_s']:.1f}"
            L.append(f"| {row['name']} | 선택 | {row['N']:,} | {row['N_pow2']:,} | {pp} | {lim} | {caps} | "
                     f"{b['c_binding_ms']:.3f} | {cost} | {'가능' if row['feasible_h4'] else '불가'} | "
                     f"{'가능' if row['feasible_billing_1p5'] else '불가'} | {row['reason']} |")
        else:
            br = row.get("N_req_bracket")
            nreq = f"({br[0]:,}, {br[1]:,}]" if br else str(row.get("N_req", "–"))
            extra = ""
            if "p15_at_h4_limit" in row:
                extra = f"한도에서 ×1.5 {row['p15_at_h4_limit']:.3g}, ×1 {row['p10_at_h4_limit']:.3g}"
            elif "p_success_x1_at_h4_limit" in row:
                extra = f"한도에서 ×1 {row['p_success_x1_at_h4_limit']:.3g}"
            L.append(f"| {row['name']} | {row['mode']} | {nreq} | – | {extra} | {lim} | – | – | – | 불가 | 불가 | {row['reason']} |")
    L.append("")
    L.append(f"best_at_B_opt: {fz['best_at_B_opt']}")
    path = os.path.join(FS.OUT, "t8_tables.md")
    with open(path, "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
