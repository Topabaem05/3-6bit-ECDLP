# kf_gap / stress — 키 무관 의존 잡음에서 동결 v4 절차의 거짓 인증 잔여 위험 (r = 11, H-direct)

- 작성일: 2026-12-07 · 위치 `research/r6_m4_redesign/kf_gap/stress/` · 트랙 R6 / M4H 후속(F1b 후속 과제 "PART stress")
- 대상: 동결된 캠페인 v4(`w11_campaign_v4/campaign_v4.json`, sha256 `@@CAMP@@`), 규칙 S v3(`w9_rules3`), H-direct / T5 / (4,4), N_T = 8,192.
- **시뮬레이션만 했다.** IBM에 아무것도 제출하지 않았고, 자격 증명과 네트워크를 쓰지 않았다. 모든 잡음은 가정이다.
- 다른 트랙(w8–w11, verification/*)의 파일은 바꾸지 않았다. 읽기와 import만 했고, `python -I -B`와 `sys.dont_write_bytecode`로 그 디렉터리에 바이트코드도 쓰지 않았다. dmsim.py는 고치지 않고 하위 클래스로만 확장했다.
- 파일 ID와 키를 잇는 정보는 어디에도 쓰지 않았다. 이 트랙이 만든 법칙 파일은 키(`d1`..`d10`)나 역할(`KF`, `CALA`..`CALD`)로만 색인한다. 봉인 대응표는 시뮬레이터 안(메모리)에서만 읽었다(w11sim과 같은 방식). 모든 결과는 집계값이거나 키 순서 목록이다.
- 지식 저장소: `llm-wiki` CLI 경로(`/Users/topamini/Developer/llm-wiki-drive/.venv/bin/llm-wiki`)가 없고 Hindsight MCP가 연결되지 않아(ECONNREFUSED) 조회하지 못했다. 이 과제는 저장소 없이 진행했다.

@@SUMMARY@@
