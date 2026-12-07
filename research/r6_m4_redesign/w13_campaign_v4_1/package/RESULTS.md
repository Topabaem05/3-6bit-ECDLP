# w13 캠페인 v4.1 — PART fixes: 하드웨어 패키지 수정, 강화 ISA 감사 의무화, v4.1 운영 안내서

- 작성일: 2026-12-07 · 디렉터리 `research/r6_m4_redesign/w13_campaign_v4_1/package/` · 작성: Claude 에이전트(같은 모델, 사람 검토 없음)
- 근거 결정: `MILESTONE_H.md` H-D6 항목 (4)(하드웨어 패키지 수정 5건 + 강화 ISA 감사 의무화)와, 운영 안내서에 들어갈 항목 (1) KF-G, (2) Job B PUB 순서 무작위화, (3) 보정 사전 job. F-C는 채택하지 않았으므로 개정 훅은 꺼 둔 채로 두었다.
- **시뮬레이션만 했다.** IBM에 아무것도 제출하지 않았다. IBM 서비스에 연결하지 않았다. 자격 증명을 쓰지 않았다. qiskit-ibm-runtime을 설치하거나 불러오지 않았다. 실제 저장소에서 git을 실행하지 않았다(git은 저장소 밖 스크래치 저장소에서만).
- w8–w12, 이전 회차의 verification/*, kf_gap/은 고치지 않았다. w12 파트는 이 디렉터리로 **복사한 뒤** 고쳤고, 원본·사본의 sha256과 바뀐 파일마다 이유를 `PROVENANCE_COPY.json`(복사 직후)과 `PROVENANCE.json`(최종)에 적었다. kf_gap/의 KF-G 함수는 복사하고 원본 sha256을 모듈 안에 적었다. 점검 c0이 작업 전후로 읽기 전용 트리가 바뀌지 않았음을 확인했다.
- 같은 회차의 protocol 파트(`w13_campaign_v4_1/protocol/`, v4.1 등록 블록 **초안**)는 읽기만 했다(정렬과 대조용).
- 파일 ID와 키를 잇는 정보는 저장소 밖 스크래치 디렉터리의 `referee_sealed/`에만 생겼다. 이 디렉터리의 파일에는 ID가 없다(점검 c5).
- 지식 저장소: llm-wiki와 Hindsight는 쓸 수 없었다(지시대로). 저장소 파일만 근거로 썼다.

RESULTS_BODY_PLACEHOLDER
