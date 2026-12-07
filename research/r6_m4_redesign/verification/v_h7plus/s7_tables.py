"""s7_tables -- Markdown tables for RESULTS.md, generated from results.json and out/ (no hand transcription).
Usage: python -I s7_tables.py > out/tables.md
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402


def f(x, n=4, sign=True):
    if x is None:
        return "—"
    return f"{x:+.{n}f}" if sign else f"{x:.{n}f}"


def main():
    r = json.load(open(os.path.join(L.HERE, "results.json")))
    print("### 표 A. 설정별 Aer 법칙 대 dmsim 법칙 (키 있는 설정)\n")
    print("| 설정 | 라벨 | Aer 샷 | TVD/귀무 99 % | 귀무 p | χ² p | 조각 동질성 p | η* | η̂ − η* | 95 % 구간 |")
    print("|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|")
    for c in r["configs"]["per_config"]:
        if c["label"] == "kf":
            continue
        print(f"| {c['setting']} | {c['label']} | {c['shots']:,} | {c['tvd_ratio']:.3f} | {c['p_null']:.3f} | "
              f"{c['p_chi2']:.3f} | {c['p_hom']:.3f} | {c['eta_star']:.4f} | {f(c['d_eta'], 5)} | "
              f"[{f(c['ci95'][0], 5)}, {f(c['ci95'][1], 5)}] |")
    print("\n### 표 B. 가파른 구간 점 (규칙 S v3, 점마다 공통 난수 표 20,000개)\n")
    print("| 설정 | 라벨 | N | 집합 | P dmsim | ΔP 재표본 | SD 샷 | SE 표 | 95 % 구간 | z | 직접 표 | ΔP 직접 | 95 % 구간(직접) | Fisher p |")
    print("|:--|:--|--:|:--|--:|--:|--:|--:|:--|--:|--:|--:|:--|--:|")
    for p in r["points"]["rows"]:
        tag = {"steep57": "57", "boundary_in": "경계"}[p["set"]]
        print(f"| {p['setting']} | {p['label']} | {p['N']:,} | {tag} | {p['P_dmsim']:.4f} | {f(p['dP_rs'])} | "
              f"{p['sd_shot_delta']:.4f} | {p['se_table']:.4f} | [{f(p['ci95_rs'][0])}, {f(p['ci95_rs'][1])}] | "
              f"{p['z_rs']:+.2f} | {p['T_direct']:,} | {f(p['dP_direct'])} | "
              f"[{f(p['ci95_direct'][0])}, {f(p['ci95_direct'][1])}] | {p['fisher_p_direct']:.3f} |")
    if r.get("prejob"):
        d = json.load(open(os.path.join(L.OUT, "s3_prejob.json")))
        print("\n### 표 C. 사전 작업 회로: 규칙 통계 (Aer 대 PhysBranchDM 정확 법칙)\n")
        print("| 기제 | 설정 | 회로 | 규칙 | 샷 | TVD/귀무 99 % | χ² p | 샷당 평균 Aer | 정확 | z | P(초과) Aer [붓스트랩 95 %] | P(초과) 정확 | 직접 2,048샷 초과 / 기대 |")
        print("|:--|:--|:--|:--|--:|--:|--:|--:|--:|--:|:--|--:|:--|")
        for k, v in d["configs"].items():
            mech, s, cid = k.split("|")
            for rr, x in v["rules"].items():
                b = x["P_exceed_aer_boot95"]
                print(f"| {mech} | {s} | {cid} | {rr} | {v['aer_shots']:,} | {v['tvd_ratio_to_q99']:.3f} | "
                      f"{v['p_chi2']:.3f} | {x['per_shot_mean_aer']:.5f} | {x['per_shot_mean_exact']:.5f} | "
                      f"{x['z_mean']:+.2f} | {x['P_exceed_aer']:.2e} [{b[0]:.1e}, {b[1]:.1e}] | {x['P_exceed_exact']:.2e} | "
                      f"{x['direct_exceed']} / {x['direct_expected']:.2f} ({v['direct_prejobs']}회) |")
        print("\n### 표 D. 사전 작업 음성 대조 (일부러 틀린 Aer 의미, 같은 샷 수)\n")
        print("| 대조 | 틀린 점 | TVD/귀무 99 % | 귀무 p | χ² p | 규칙 통계 z |")
        print("|:--|:--|--:|--:|--:|:--|")
        for k, v in d["negative_controls"].items():
            zz = ", ".join(f"{rr} {x['z_mean']:+.1f}" for rr, x in v["rules"].items()) or "—"
            print(f"| {k} | {v['what_is_wrong']} | {v['tvd_ratio_to_q99']:.3f} | {v['tvd_p_null']:.4f} | "
                  f"{v['p_chi2']:.2e} | {zz} |")
        print("\n### 표 E. 문턱 재도출 (모서리 C*, 설정 9개의 최댓값, α_pre = 0.005)\n")
        print("| 규칙 | 등록 문턱 | Aer 법칙에서 | 정확 법칙에서 |")
        print("|:--|--:|--:|--:|")
        for rr, x in d["threshold_rederivation"].items():
            print(f"| {rr} | {x['registered']} | {x['max_aer']} | {x['max_exact']} |")


if __name__ == "__main__":
    main()
