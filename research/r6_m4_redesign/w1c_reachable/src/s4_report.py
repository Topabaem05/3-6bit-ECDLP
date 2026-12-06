#!/usr/bin/env python3
"""s4_report.py - tables (Markdown) and results.json for R6/W1c from out/table_blocks.json and out/endtoend.json."""
from __future__ import annotations

import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402

OUTD = os.path.join(L.HERE, "out")
# package (full-domain, L-direct, T5) a-stage costs for constants [8]G, [4]G, [2]G, [1]G (R1 audit, SPEC/task statement)
PKG_T5 = {8: 330, 4: 302, 2: 259, 1: 327}


def main():
    rows = json.load(open(os.path.join(OUTD, "table_blocks.json")))
    e2e = json.load(open(os.path.join(OUTD, "endtoend.json")))
    idx = {(r["m_a"], r["k"], r["layout"], tuple(r["register_qubits"])): r for r in rows}
    lines = []
    P = lines.append
    # ---------------------------------------------------------------- stage list
    P("### 단계 목록 (G에서만 유도; Q, d 미사용)\n")
    P("| m_a | 단계 | 상수 C_k | 정의역 D_k (사전식 라벨) | c=1 상 (라벨) | 제약 열 수 |")
    P("|:--|:--|:--|:--|:--|--:|")
    stages_js = []
    for m in (2, 3, 4):
        for st in L.stages(m):
            P(f"| {m} | {st['stage']} | [{st['c_mult']}]G = {st['C']} | {st['domain']} | {st['image']} | {2 * len(st['domain'])} |")
            stages_js.append({"m_a": m, "stage": st["stage"], "constant": f"[{st['c_mult']}]G", "point": list(st["C"]),
                              "domain": st["domain"], "domain_multiples_of_G": st["dom_mults"], "image": st["image"]})
    P("")
    # ---------------------------------------------------------------- per-stage summary
    P("### 단계별 요약 (배치 24개에 대한 최소/중앙값/최대 CZ, 괄호 안은 그 배치의 CZ 깊이)\n")
    P("| m_a | 단계 | 레이아웃 | 해가 있는 배치 수 / 24 | min CZ (깊이) [배치] | 중앙값 | max | 전수 탐색으로 최소가 확인된 배치 수 | 풀도메인 패키지 (T5) |")
    P("|:--|:--|:--|--:|--:|--:|--:|--:|--:|")
    summ = []
    for m in (2, 3, 4):
        for st in L.stages(m):
            for layout in ("T5", "path5"):
                rs = [r for r in rows if r["m_a"] == m and r["k"] == st["k"] and r["layout"] == layout]
                if not rs:
                    continue
                cz = [r["cz"] for r in rs]
                best = min(rs, key=lambda r: (r["cz"], r["cz_depth"]))
                nmin = sum(1 for r in rs if r["lower_bound_cz"] == r["cz"])
                pk = PKG_T5.get(st["c_mult"]) if layout == "T5" else None
                P(f"| {m} | {st['stage']} | {layout} | {len(rs)} | {best['cz']} ({best['cz_depth']}) {best['register_qubits']} | {statistics.median(cz):g} | {max(cz)} | {nmin} | {pk if pk else '–'} |")
                summ.append({"m_a": m, "stage": st["stage"], "layout": layout, "min_cz": best["cz"],
                             "min_cz_depth": best["cz_depth"], "best_assignment": best["register_qubits"],
                             "median_cz": statistics.median(cz), "max_cz": max(cz), "n_assignments": len(rs),
                             "n_exhaustive_min": nmin, "package_full_domain_T5": pk})
    P("")
    # ---------------------------------------------------------------- per-assignment tables
    totals = []
    for layout in ("T5", "path5"):
        P(f"### 배치별 CZ (깊이) — {layout} (제어 = local {L.LAYOUTS[layout]['control']}; register_qubits = [b0,b1,b2,b3]의 물리 local 큐비트)\n")
        hdr = ["register_qubits"]
        for m in (2, 3, 4):
            hdr += [f"m{m}:a{k}" for k in range(m)] + [f"m{m} 합"]
        P("| " + " | ".join(hdr) + " |")
        P("|:--|" + "--:|" * (len(hdr) - 1))
        for rq in L.assignments(layout):
            cells = [str(rq)]
            for m in (2, 3, 4):
                tot, dsum, ok = 0, 0, True
                for k in range(m):
                    r = idx.get((m, k, layout, tuple(rq)))
                    if r is None:
                        cells.append("–")
                        ok = False
                        continue
                    star = "*" if r["lower_bound_cz"] == r["cz"] else ""
                    cells.append(f"{r['cz']}{star} ({r['cz_depth']})")
                    tot += r["cz"]
                    dsum += r["cz_depth"]
                cells.append(f"**{tot}**" if ok else "–")
                if ok:
                    totals.append({"m_a": m, "layout": layout, "register_qubits": rq, "total_cz": tot,
                                   "sum_cz_depth": dsum,
                                   "per_stage_cz": [idx[(m, k, layout, tuple(rq))]["cz"] for k in range(m)]})
            P("| " + " | ".join(cells) + " |")
        P("\n`*` = 전수(수치) 탐색에서 더 적은 CZ의 해가 없었음(수치적 최소). 그 밖은 휴리스틱 상한.\n")
    # ---------------------------------------------------------------- totals vs full domain
    P("### a-레지스터 합계: R-변형 vs 풀도메인\n")
    P("| m_a | 레이아웃 | R-변형 최소 합 (배치) | R-변형 중앙값 | R-변형 최대 | 풀도메인 패키지 a-단계 합 (T5) | 절감 (최소 기준) |")
    P("|:--|:--|--:|--:|--:|--:|--:|")
    tot_summary = []
    for m in (2, 3, 4):
        pk = sum(PKG_T5[2 ** (m - 1 - k)] for k in range(m))
        for layout in ("T5", "path5"):
            ts = [t for t in totals if t["m_a"] == m and t["layout"] == layout]
            if not ts:
                continue
            b = min(ts, key=lambda t: (t["total_cz"], t["sum_cz_depth"]))
            med = statistics.median([t["total_cz"] for t in ts])
            mx = max(t["total_cz"] for t in ts)
            sav = f"{pk - b['total_cz']} ({100 * (pk - b['total_cz']) / pk:.0f}%)" if layout == "T5" else "–"
            P(f"| {m} | {layout} | {b['total_cz']} ({b['register_qubits']}) | {med:g} | {mx} | {pk if layout == 'T5' else '(' + str(pk) + ', T5 값)'} | {sav} |")
            tot_summary.append({"m_a": m, "layout": layout, "min_total_cz": b["total_cz"],
                                "min_total_assignment": b["register_qubits"], "median_total_cz": med, "max_total_cz": mx,
                                "package_full_domain_total_T5": pk})
    # m_a = 4 without a3 (a3 must come from a full-domain W1a/W1b block where no R-variant a3 exists)
    sub = []
    for layout in ("T5", "path5"):
        for rq in L.assignments(layout):
            rs = [idx.get((4, k, layout, tuple(rq))) for k in range(3)]
            if all(rs):
                sub.append({"layout": layout, "register_qubits": rq, "a0_a2_cz": sum(r["cz"] for r in rs),
                            "a3_available": (4, 3, layout, tuple(rq)) in idx,
                            "a3_cz": idx[(4, 3, layout, tuple(rq))]["cz"] if (4, 3, layout, tuple(rq)) in idx else None})
    for layout in ("T5", "path5"):
        ss = [x for x in sub if x["layout"] == layout]
        if ss:
            b = min(ss, key=lambda x: x["a0_a2_cz"])
            P(f"| 4 (a0–a2만; a3는 풀도메인 대체) | {layout} | {b['a0_a2_cz']} ({b['register_qubits']}) | {statistics.median([x['a0_a2_cz'] for x in ss]):g} | {max(x['a0_a2_cz'] for x in ss)} | {PKG_T5[8] + PKG_T5[4] + PKG_T5[2] if layout == 'T5' else '–'} (a0–a2) | – |")
    P("")
    md = "\n".join(lines)
    open(os.path.join(OUTD, "tables.md"), "w").write(md)
    res = {
        "track": "R6/W1c (R-variant a-stages, SPEC section 8)",
        "date": "2026-12-07",
        "policy": "L-direct (lexicographic frames in/out), R-variant: exact only on the reachable domain D_k",
        "uses_only": "curve, G and multiples of G (no Q, no d)",
        "stages": stages_js,
        "per_stage_summary": summ,
        "totals_summary": tot_summary,
        "totals_per_assignment": totals,
        "m4_a0_a2_subtotals": sub,
        "blocks": rows,
        "endtoend": {k: v for k, v in e2e.items() if k != "chains"},
        "endtoend_chains": e2e["chains"],
        "verification": {
            "max_abs_dev_over_all_blocks": max(r["max_abs_dev"] for r in rows),
            "paths": ["r1lib.unitary_of (R1)", "qiskit.quantum_info.Operator"],
            "rule": "2|D_k| domain columns |c>|l> -> e^{i phi}|c>|pi_C^c(l)>, ONE phi; lexicographic frame in/out; "
                    "every cz on a layout edge; no routing (placement unchanged)"},
        "package_full_domain_T5_a_stage_cz": {f"[{k}]G": v for k, v in PKG_T5.items()},
    }
    json.dump(res, open(os.path.join(L.HERE, "results.json"), "w"), indent=1)
    print(md)


if __name__ == "__main__":
    main()
