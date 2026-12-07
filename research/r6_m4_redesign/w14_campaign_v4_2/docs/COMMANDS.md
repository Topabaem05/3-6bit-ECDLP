# PART docs 명령 기록

모든 Python은 `/Users/topamini/code/양자연구/.venv/bin/python -I`로 실행했다. 경로는 인자로 넘겼다. git 명령은 쓰지 않았다. IBM 호출은 없다.

## 1. 원문 사본과 출처 해시 (편집 전, 2026-12-07 20:36)

```bash
D=/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/docs
F1=/Users/topamini/code/양자연구/research/r8_followup/REPORT_F1.md
M4=/Users/topamini/code/양자연구/research/r6_m4_redesign/REPORT_M4_재설계.md
mkdir -p "$D/orig" "$D/diffs"
cp -p "$F1" "$D/orig/REPORT_F1.md.orig"
cp -p "$M4" "$D/orig/REPORT_M4_재설계.md.orig"
cd "$D/orig" && { echo "# sha256 before edit"; shasum -a 256 "$F1" "$M4"; shasum -a 256 REPORT_F1.md.orig REPORT_M4_재설계.md.orig; } > SHA256_PRE.txt
```

## 2. 편집

- 대부분은 Claude Code의 Edit 도구로 정확한 문자열을 바꿨다(편집마다 `DIFF_LOG.md`의 번호).
- 참조 절 번호 두 개를 sed로 고쳤다(`frontier_curves/RESULTS.md`의 한계 절은 §7):

```bash
cd /Users/topamini/code/양자연구/research/r8_followup
/usr/bin/sed -i '' 's/`frontier_curves\/RESULTS.md` §3, §9 항목 9)/`frontier_curves\/RESULTS.md` §3, §7 항목 9)/; s/(`frontier_curves\/RESULTS.md` §9 항목 8)/(`frontier_curves\/RESULTS.md` §7 항목 8)/' REPORT_F1.md
```

- REPORT_M4 §7.3 표 3단계의 긴 칸은 스크립트로 바꿨다. 시작·끝 표지가 정확히 한 번 나올 때만 바꾸고, 원래 칸을 따로 저장한다:

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign
/Users/topamini/code/양자연구/.venv/bin/python -I w14_campaign_v4_2/docs/tools/edit_cell.py REPORT_M4_재설계.md w14_campaign_v4_2/docs/orig/REPORT_M4_table_row3_cell.orig.txt
# (실제 실행 때는 같은 내용의 scratchpad 사본을 썼다)
```

- ADDENDUM의 JSON 경로 이름 두 개를 sed로 고쳤다(`rule.independence.*`, `rule.designs`).

## 3. 통합 diff

```bash
cd /Users/topamini/code/양자연구/research
D=r6_m4_redesign/w14_campaign_v4_2/docs
diff -u $D/orig/REPORT_F1.md.orig r8_followup/REPORT_F1.md > $D/diffs/REPORT_F1.diff
diff -u "$D/orig/REPORT_M4_재설계.md.orig" "r6_m4_redesign/REPORT_M4_재설계.md" > $D/diffs/REPORT_M4.diff
```

## 4. 사실 확인에 쓴 읽기 명령 (예)

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign
shasum -a 256 w6_rigorous/THEOREM.md w9_rules3/THEOREM_v4.md kf_gap/mitigation/THEOREM_FRAME.md w13_campaign_v4_1/campaign_v4_1.json w9_rules3/rule_s_v3.py w9_rules3/prereg_rule_s_v3.json
/Users/topamini/code/양자연구/.venv/bin/python -I -c "import json; d=json.load(open('w6_rigorous/out/s5b_margins.json')); [print(e['f'], e['MI_min'], e['MI_max'], e['frozen']['n_keys_negative']) for e in d['designs']['L-direct/T5/(4,4)']]"
```

## 5. 자기 점검

```bash
cd /private/tmp   # 임의의 다른 작업 폴더
/Users/topamini/code/양자연구/.venv/bin/python -I \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/docs/check_docs.py \
  /Users/topamini/code/양자연구/research \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/docs/out/check_docs.json
# 기대 출력: 여섯 점검 모두 true, all_ok True
```

## 6. 수정 금지 폴더 확인

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign
touch -t 202612072030 /private/tmp/claude-501/s/460337186513/scratchpad/since_marker
for d in w8_hdirect w9_rules3 w10_tools w11_campaign_v4 w12_hw_package w13_campaign_v4_1 verification kf_gap w6_rigorous; do
  echo "$d $(find "$d" -type f -newer /private/tmp/claude-501/s/460337186513/scratchpad/since_marker | wc -l)"; done
```

## 7. results.json 만들기

```bash
cd /private/tmp   # 임의의 다른 작업 폴더
/Users/topamini/code/양자연구/.venv/bin/python -I \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/docs/tools/mk_results.py \
  /Users/topamini/code/양자연구/research
# check_docs.json을 읽고, 고친 보고서 2개와 이 폴더 파일(RESULTS.md, results.json 제외)의 sha256을 적는다.
```
