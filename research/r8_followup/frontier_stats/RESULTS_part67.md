## 6. 한계 (정직한 목록)

1. **검정력 수치는 모형 법칙에서 나왔다.** 단계별 가시도와 η를 K-median 적합값에 고정하고 r만 바꾼 법칙이다. 실제 회로는 r이 커지면 오라클 블록이 커지고(작업 레지스터 ⌈log₂(r+1)⌉ 큐비트 이상), 단계 수도 늘어 가시도와 η가 떨어진다. 이 효과는 F-B의 회로 자원 과제와 합쳐야 한다. 여기 N90은 "같은 단계 품질이면"이라는 조건부 값이다.
2. **m = 5 연장은 가정이다.** profile(보간)과 uniform(기하평균) 두 가지로 감도를 보였다. 다른 연장(예: 추가 단계에 최솟값)을 쓰면 r ≥ 17의 수치가 바뀐다.
3. **표본 내 비교.** 통계량은 데이터 모형과 같은 가시도를 쓴다. r = 11에서도 동결 통계량은 같은 시뮬레이션 법칙으로 골랐다. r = 29, 31의 L profile에서는 이상 통계량이 일치형보다 낫다는 정규 근사 결과도 있어(§2.4), r마다 통계량 선택을 다시 해야 한다.
4. **r ≠ 11 규칙은 사전 등록되지 않았다.** 이 문서의 규칙(α 배분 A, 가시도 연장, θ 격자, 분할)은 제안이다. 하드웨어 데이터에 쓰기 전에 동결 파일과 sha256으로 등록해야 한다.
5. **규칙 C의 (ii)_C는 가정이다.** 약한 신호(η ≲ 0.02–0.05)에서 깨진다(§4.4). 큰 n용 독립성 e-값은 설계만 제시했고 시험하지 않았다.
6. **정리 7은 절차에 기댄다.** 키의 무작위 추출과 키 블라인드 파이프라인이 실제로 지켜졌는지는 통계로 확인할 수 없다.
7. **기존 주장에 대한 서술 범위.** §4.5는 성공 기준의 형식적 성질만 다룬다. 각 주장의 데이터 재분석(키 정보 유무, 회로가 답을 썼는지)은 F-A 트랙의 몫이다. 외부 자료는 다른 트랙이 받아 `DATA_SOURCES.md`에 기록한 사본 두 개를 텍스트로 읽었을 뿐이다(아래).
8. CPU를 다른 작업과 크게 나눠 쓴 상태(load average 75–195)에서 시간을 쟀다. 계산량 표의 ms 값은 상대 비교용이다.
9. 이 과제 중 한 번, 다중처리 풀의 작업자 프로세스가 외부 요인으로 모두 사라져 1단계 실행이 멈췄다. 결과는 버리고, 키 단위로 디스크에 저장하며 재시작하는 방식(`f3_power.py`의 `run_jobs`)으로 처음부터 다시 실행했다. 첫 `f5_validity.py` 실행도 기울기 근 찾기의 구간 방향 오류로 중단되어, 고친 뒤 처음부터 다시 실행했다. 남은 결과는 모두 고친 코드의 한 번 실행에서 나왔다.

## 7. 재현

```sh
cd /Users/topamini/code/양자연구/research/r8_followup/frontier_stats
sh run_all.sh        # f0 → f1 → f2 → f2b → f3(s1, s2) → f4 → f5 → f9, 마지막에 HASHES.sha256
```

개별 명령(모두 `/Users/topamini/code/양자연구/.venv/bin/python -I`, 데이터 경로는 인자로 넘김):

| 스크립트 | 인자 | 출력 | 내용 |
|:--|:--|:--|:--|
| `f0_selftest.py` | W4 `s2_noise.npz`, `w6_rigorous/` | `out/f0_selftest.json` | 동결 v2 재현, 법칙, 이중 중심화, 교환, 규칙 C 보조정리 |
| `f1_alpha.py` | — | `out/f1_alpha.json` | α 배분표 |
| `f2_family.py` | `prereg_rule_s.json`, `s1_visfit.json`, W4 `s2_noise.npz` | `out/f2_family.json` | 여유, 성장률, 정규 근사 N90, r = 11 보정, 계산량 |
| `f2b_extra_stage.py` | `out/f2_family.json` | `out/f2b_extra_stage.json` | 단계 하나 추가, b_ji > 0 |
| `f3_power.py` | `out/f2_family.json` `s1`/`s2` 작업자 수 T1 T2 | `out/f3_stage1.json`, `out/f3_power.json`, `out/f3_parts/` | 몬테카를로 N90(규칙 S, 규칙 C, 무작위화 기준), 분해 |
| `f4_candidate.py` | `out/f2_family.json`, `out/f3_stage1.json` | `out/f4_candidate.json` | 후보 귀무 분포, (ii)_C 여유, 무작위화 바닥과 샷 수, 기존 기준의 잡음 통과율, 큰 n 계산량 |
| `f5_validity.py` | `out/f2_family.json` 작업자 수 | `out/f5_validity.json` | 느슨한 α 보정 |
| `f9_results.py` | — | `results.json` | 핵심 수치 모음 |

- 입력은 모두 프로젝트 파일이다: `research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json`(동결 가시도), `.../w6_rigorous/out/s1_visfit.json`(적합 η), `.../w4_eval/out/s2_noise.npz`(r = 11 정확 법칙, 보정과 동등성 검정에만 사용), `.../w6_rigorous/rule_s.py`(동등성 검정에서 읽기 전용 import).
- **다운로드: 없음.** 이 과제는 외부 파일을 받지 않았고 `DATA_SOURCES.md`에 추가할 항목이 없다. 성공 기준의 문구 확인을 위해 다른 트랙이 받은 사본 두 개를 텍스트로 읽었다: `external/GiancarloLelli_quantum/README.md`(sha256 4cf3efba…60f3), `external/arxiv_2507.10592/2507.10592v1.txt`(sha256 5126c36b…b2a). 두 해시는 `DATA_SOURCES.md` 기록과 같다. 받은 코드는 실행하지 않았다.
- 난수: 모든 몬테카를로는 작업 문자열의 sha256에서 시드를 만든다(재현 가능).
- IBM에는 아무것도 제출하지 않았다. git은 쓰지 않았다(저장소 자동 커밋).
