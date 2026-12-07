import sys, re
p = sys.argv[1]
s = open(p, encoding='utf-8').read()
start_marker = "| 3 | (필수) 캠페인 v4를 준비하고 독립 검증한다. 공통: (a)"
end_marker = "탐침과 예산 가드는 선택 사항이다. | Claude |"
i = s.find(start_marker)
assert i >= 0 and s.count(start_marker) == 1
j = s.find(end_marker, i)
assert j > i and s.count(end_marker) == 1
old_cell = s[i + len("| 3 | "): j + len("탐침과 예산 가드는 선택 사항이다.")]
new_cell = ("(필수) 캠페인 v4를 준비하고 독립 검증한다. **[2026-12-07 갱신]** 원래 이 칸에 있던 v4 항목 (a)–(k)는 "
            "마일스톤 M4H의 판정 기준 H1–H8(`MILESTONE_H.md`)과 `SPEC_v4.md`로 대체되었다. 진행: v4 rev 1 → v4.1"
            "(V-eval4 조건부 충족, 하드웨어 전 조건 C1–C7) → v4.2(결정 H-D7, 준비 중). 원래 문구는 "
            "`w14_campaign_v4_2/docs/orig/REPORT_M4_재설계.md.orig`의 같은 표에 있다.")
s2 = s[:i + len("| 3 | ")] + new_cell + s[j + len("탐침과 예산 가드는 선택 사항이다."):]
open(p, 'w', encoding='utf-8').write(s2)
open(sys.argv[2], 'w', encoding='utf-8').write(old_cell + "\n")
print("replaced", len(old_cell), "chars ->", len(new_cell))
