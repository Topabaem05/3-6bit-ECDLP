> **w13 사본 주의 (2026-12-07):** 이 문서는 w12 `w12_hw_package/secrets/`의 실행 기록을 그대로 복사한 것이다. w13 PART fixes가 고친 점과 고친 사본으로 다시 실행한 결과는 패키지 `../RESULTS.md`에 있다. 아래 수치·경로는 w12 당시 값이다.

# W12 하드웨어 패키지 — secrets 파트: 봉인 자료 처리와 제출 직전 재블라인드

- 작성일: 2026-12-07 · 디렉터리: `research/r6_m4_redesign/w12_hw_package/secrets/`
- 범위: IBM 제출 **직전까지**. IBM에 아무것도 제출하지 않았다. 자격 증명을 쓰지 않았다. qiskit-ibm-runtime을 설치하거나 불러오지 않았다.
- 실제 저장소에서는 git을 실행하지 않았다. git은 저장소 밖의 임시 저장소(시험 t2)에서만 실행했다. w8–w11과 verification/의 파일은 바꾸지 않았다(읽기와 바이트 사본 1개, `PROVENANCE.json`).
- 이 디렉터리의 어떤 파일에도 파일 ID와 키를 잇는 정보가 없다. 시험이 만든 봉인 자료(가짜 실행의 새 ID 지도)는 저장소 밖 임시 디렉터리에만 있었고 시험 끝에 지웠다. 이 디렉터리 전체를 옛 심판 지도로 누설 검사했다(§3.5).
- llm-wiki CLI 경로가 없고 Hindsight 엔드포인트가 연결을 거부해, 지식 저장소는 쓰지 않았다.

## 0. 결론

| 요구 | 결과 |
|:--|:--|
| 1. 제출 직전 재블라인드 | `reblind.py prepare`가 새 무작위 ID(OS CSPRNG, 문자 8개, 36.7비트)를 뽑아 13개 회로 파일의 이름을 바꾸고, 봉인 지도는 `.gitignore`(`*`)가 있는 봉인 디렉터리에만 쓴다. 공개 파일(analyst_view.json, 공개 manifest, 파생 등록, 파생 허용 목록, COMMITMENT.txt)에는 키 연결이 없다. 공약 C = sha256(TAG ‖ salt[32바이트] ‖ canonical_json(봉인 지도))를 실행 전에 공개하고 실행 뒤에 연다. |
| 2. git과 누설 검사 시험 | 임시 저장소에서 `tools/autosync.sh` 바이트 사본을 실제로 돌렸다. 봉인 파일이 원격(로컬 bare 저장소)에 올라간 수: 중첩 규칙만 0/24, 루트 규칙만 0/22, 둘 다 0/24, 두 번째 동기화 0/25. 음성 대조(규칙 없음)는 22/22가 올라갔다. 공개 파일 6개 전부에서 고정 누설 검사기(사본과 원본 둘 다)와 추가 검사의 발견 0. 심어 둔 누설 15종은 15종 모두 검출. |
| 3. 역할 문서 | §4. 사용자가 세 역할을 모두 맡으면 표시는 "pre-registered, unblinded"이고, prepare의 `--blinding unblinded-single-person`이 이 표시를 공개 manifest와 COMMITMENT.txt에 실행 전에 적는다. |
| 기존 도구와의 호환 | 고정된 분석자·내보내기·납품 감사·심판 코드를 바꾸지 않고 그대로 쓴다(t4). 빈 디렉터리 분석자 입력 검사 통과, 새 이름 회로 13개 납품 감사 통과(최대 TVD 1.8e-15), 무잡음 끝에서 끝까지 캠페인 `success`(10/10 정답 인증, 거짓 0). |

**하드웨어 실행 전에 사람이 정할 것 1개:** 파생 등록(rev 1에서 ID만 바꾼 파일)은 campaign sha256을 바꾼다. 검증 보고서 §4.1은 등록을 바꾸면 H2–H8을 다시 확인하라고 한다. 이 파트는 "ID 치환 외에는 바뀐 것이 없다"를 기계로 확인하는 검사(`verify-public`)와 고정 도구 호환 시험(t4)을 제공한다. 이것을 등록 개정(예: v4.1 개정문에 "제출 시 ID 재추첨" 조항 추가)으로 기록할지, 개정 없이 "등록의 인스턴스"로 둘지는 오케스트레이터와 사용자가 정한다(§6의 1번).

## 1. 문제와 위협 모형

- `tools/autosync.sh`는 30초마다 `git add -A`, 커밋, `origin/main` 푸시를 한다. `.gitignore`와 `.git/info/exclude`는 `referee_sealed/`, `qasm/`, `ops/`를 빼지 않는다. 그래서 지금까지 등록된 ID는 모두 **노출**로 본다(옛 심판 지도 `w8_hdirect/referee_sealed/sealed_manifest.json`이 원격에 있다).
- 지켜야 할 비밀은 **새 ID → 키(그리고 새 ID → 옛 ID)의 대응**이다. 새 ID 목록과 역할은 공개해도 된다.
- r = 11에서는 회로 하나를 읽으면 고전 계산으로 키를 바로 안다. 그러므로 회로를 보는 사람(운영자, IBM 계정 접근자)은 블라인드될 수 없다. 블라인드의 대상은 **분석자**다.
- 공격 경로로 본 것: (가) 봉인 지도가 커밋됨, (나) 공개 파일에 ID별 값(해시, 크기, CZ 수, 키, 옛 ID)이 적힘, (다) 공개 목록의 순서가 옛 순서나 키 순서를 따름, (라) 봉인 자료의 **무염(unsalted)** 다이제스트 공개, (마) 회로 텍스트가 공개 디렉터리에 들어감, (바) 원시 job 결과·메타데이터가 분석자에게 감.

## 2. 설계

### 2.1 파일 배치

| 위치 | 내용 | 공개 |
|:--|:--|:--|
| `research/r6_m4_redesign/hw_sealed/.gitignore` | `*` (prepare가 비밀보다 먼저 쓰고 다시 읽어 확인) | 아니요 |
| `hw_sealed/<RUN>/.gitignore` | `*` (두 번째 겹) | 아니요 |
| `hw_sealed/<RUN>/operator/circuits/<새ID>.qasm` ×13, `CALA–CALD.qasm` | 이름 바꾼 회로(바뀐 줄은 `// file id:` 한 줄뿐), CAL 사본 | 아니요 |
| `hw_sealed/<RUN>/operator/operator_manifest.json` | 새 ID별 파일, sha256, CZ 수·깊이(운영자의 CZ 수 검사용) | 아니요 |
| `hw_sealed/<RUN>/referee/sealed_map.json` | 새 ID → 역할, 키, 옛 ID, 옛·새 QASM sha256, CZ 자료(공약 대상, `referee.load_sealed` 형식) | 아니요(개봉 때 공개) |
| `hw_sealed/<RUN>/referee/commitment_secret.json` | salt(32바이트), 공약 값 | 아니요(개봉 때 공개) |
| `hw_sealed/<RUN>/run_record.json`, `README_SEALED.txt` | 입력 sha256, git 검사, 누설 검사 결과 | 아니요 |
| `research/r6_m4_redesign/hw_public/<RUN>/` | `public_manifest.json`, `analyst_view.json`, `campaign_v4_reblinded.json`, `analyst_allowlist_reblinded.json`, `COMMITMENT.txt`, `public_scan.json` | 예(autosync가 푸시) |

- 봉인 파일 권한 0600, 디렉터리 0700. 회로 파일은 새 ID 정렬 순서로 쓰고 수정 시각을 하나로 맞춘다(쓰기 순서가 키 순서를 드러내지 않게).
- 공개 파일은 먼저 봉인 실행 디렉터리 안의 `.public_staging/`(무시됨)에 쓰고, 모든 검사를 통과한 뒤에만 `hw_public/<RUN>/`로 옮긴다. 어느 단계에서든 실패하면 이번 실행이 만든 디렉터리를 모두 지운다(t1 e).

### 2.2 저장소 .gitignore에 더할 줄 (정확한 문자열)

```
/research/r6_m4_redesign/hw_sealed/
```

- 이 줄은 사용자가 직접 저장소 루트 `.gitignore`에 더한다(이 파트는 루트 파일을 바꾸지 않았다). t2 S2가 이 문자열 그대로 시험했다.
- 이 줄이 없어도 prepare가 만드는 `hw_sealed/.gitignore`(`*`)가 막는다(t2 S1). 하위 디렉터리의 `.gitignore`가 상위 규칙보다 우선하므로, 루트에서 부정 규칙(`!…`)을 써도 중첩 `*`를 이기지 못한다. `*`는 `.gitignore` 자신도 무시하므로 이 규칙 파일이 커밋되어 지워지는 일도 없다.
- prepare는 `--git-check require`(기본)에서 git을 **읽기 전용**으로 묻는다: `git ls-files`(봉인 루트 아래 추적 파일이 있으면 거부, t2 G1), `git check-ignore`(봉인 경로 3개가 무시되지 않으면 거부). 기존 `hw_sealed/.gitignore`에 `*` 줄이 없으면 고쳐 쓰지 않고 거부한다(t2 G2).

### 2.3 새 ID와 순서

- 알파벳 `ABCDEFGHJKLMNPQRSTUVWXYZ`(I, O 제외, 숫자 없음: 검증 보고서 권고 10), 길이 8, `secrets.choice`. 노출 ID(등록·manifest·옛 지도·L-direct 등 29개)와 CAL 이름과 겹치면 다시 뽑는다. 할당은 `secrets.SystemRandom().shuffle`.
- 공개 파일의 모든 ID 목록은 역할 안에서 **정렬**한다. 파생 등록의 PUB 목록은 역할 블록 구조(Job A: KAT, KAT, KF, CAL×4; Job B: 표적×10, KAT×2, KF, CAL×4)를 그대로 두고 블록 안에서만 새 ID로 정렬한다. 옛 순서를 유지하면 위치 → 옛 ID → 키가 이어지므로 금지한다(검사 `unsorted_ids`, 심은 누설 P05·P14).

### 2.4 파생 등록 (rev 1 + ID 치환)

고정된 분석자는 `analyst_view.json`의 sha256이 등록 파일의 `analyst.analyst_view_sha256`과 같아야 하고, 내보내기·심판은 등록 파일의 `jobs[].pubs[].id`를 쓴다. 그래서 새 ID로 돌리려면 등록 파일의 ID도 바뀌어야 한다. prepare는 rev 1(`6763d569…1d1a`)에서 다음만 바꾼 `campaign_v4_reblinded.json`을 만든다.

1. 재블라인드 역할(target, kat, kf)의 ID를 새 ID로 바꾸고, PUB을 역할 블록 안에서 정렬한다.
2. `analyst.analyst_view_sha256`, `analyst.allowlist_sha256`, `analyst.allowlist_file`과 이에 맞는 고정값 2개(키를 `hw_public/<RUN>/…`로)를 바꾼다.
3. `reblinding` 블록을 더한다: 기준 등록 sha256, 공약 값, 규칙 문장, 도구 sha256.

`verify-public`(분석자도 돌릴 수 있음, 봉인 입력 없음)은 두 파일의 모든 ID를 `<ID:역할>`로 바꾼 뒤 나머지가 **완전히 같은지** 비교하고, 역할별 출현 횟수 분포(전단사 치환), 정렬, PUB 필드(id, role, shots만), 바뀐 고정값 2개의 키·값을 확인한다. 판정 상수, cap, 규칙, 경로, 코드 고정값은 하나도 바뀌지 않는다. 분석자의 decode 파일은 `inputs.campaign_sha256`으로 파생 등록을 가리키고, 파생 등록은 공약 값을 품으므로 decode → 공약이 이어진다(t4 c).

### 2.5 공약

- C = sha256(`b"r6-hw-reblind-commit/1\n"` ‖ salt ‖ canonical_json(sealed_map)), salt = `secrets.token_bytes(32)`, canonical = `json.dumps(sort_keys=True, separators=(',', ':'), ensure_ascii=True)`. salt 길이가 고정이라 이어 붙이기에 모호함이 없다.
- 덮는 것: 새 ID → 역할, 키, 옛 ID, 옛·새 QASM sha256, CZ 자료; 기준 등록 sha256, 분석자 뷰 sha256, 역할별 ID 목록, run_label, 생성 시각.
- 공개 시점: prepare 직후(공개 manifest, 파생 등록, COMMITMENT.txt). autosync 푸시의 GitHub 커밋 시각이 실행 전 공개의 증거다. 개봉: 모든 분석자 decode 공약이 공개된 뒤 `reblind.py open --confirm-unblind`(플래그 없으면 거부). 확인: `reblind.py verify-opening --deep`이 공약, 공개 파일과의 일치, 그리고 열린 지도가 w8 납품(H1에서 검증된 회로)을 이름만 바꾼 것인지(옛 QASM에서 새 파일 sha256을 다시 계산, 옛 지도의 키와 비교)를 확인한다.
- **salt가 꼭 필요한 이유(t1 f, 실제로 실행):** 가능한 지도는 역할을 지키는 치환 10!·2!·1! = 7,257,600개뿐이고, 지도의 나머지 내용은 공개 파일과 노출된 저장소에서 모두 계산된다. 무염 다이제스트를 공개했다면 전수 탐색이 참 지도를 17.0초(1,454,958개 시도, 전체 공간 약 85초)에 찾았다. ID별 QASM 해시를 공개했다면 해시 169개로 키 13/13을 0.03초에 찾았다(옛 ID는 9/13만 유일: KAT 2개와 같은 키의 표적 2개는 회로 본문이 바이트 단위로 같다). salt를 모르면 참 지도도 C를 재현하지 못한다(256비트).

### 2.6 v4.1 개정에 대비한 설정 (하드코딩 없음)

- 기준 등록, manifest, 옛 지도와 그 sha256, 재블라인드 역할, 키가 있는 역할과 없는 역할, PUB 허용 필드, 봉인 지도로 옮길 속성(`sealed_passthrough`), ID 방식, QASM ID 주석 정규식, 출력 파일 이름이 모두 `reblind_config.json`에 있다. 회로 수(13)와 역할 이름은 코드에 없다.
- 프레임 무작위화(kf_gap/mitigation의 F-C 절차)가 들어오면: 프레임 회로를 별도 PUB로 등록하고, 그 승수·표적 묶음은 옛(원천) 봉인 지도의 속성으로 두고 `sealed_passthrough`에 이름을 더하면 새 봉인 지도와 공약에 들어간다. 공개 파일에는 역할별 정렬 ID만 나가므로 분석자는 어떤 PUB가 같은 표적의 프레임인지 모른다(F-C의 요구). PUB에 새 공개 필드가 생기면 `allowed_pub_fields`에 넣어야 하며, 넣지 않으면 prepare가 거부한다.
- `per_circuit_secrets`: 회로마다 CSPRNG 값을 뽑아 봉인 지도에만 두는 확장점이다. t3 C에서 표적별 16바이트 값 10개를 만들고, 공개 파일에 0개, 공개 파일에 심으면 검출됨을 보였다.

## 3. 시험 (명령은 COMMANDS.md §1; 결과 파일 `out/`)

### 3.1 t1 — 단위·적대 시험 (14/14 통과, 20.1초)

- 실행 2회: 새 ID 13+13개가 방식에 맞고(문자만), 실행 안에서 서로 다르고, 두 실행 사이 겹침 0, 노출 ID 29개와 겹침 0, W8/W10/W11/W7/verification 트리의 영숫자 토큰 33,735개와 겹침 0. salt(32바이트)와 공약이 실행마다 다름. CAL ID 유지, 모든 목록 정렬.
- 이름 바꾼 13개 파일 모두 원래 파일과 정확히 한 줄(`// file id:`)만 다르다(개봉된 지도로 독립 재확인). 봉인 파일 0600, 디렉터리 0700, `.gitignore` 두 개 모두 `*`, 회로 파일 17개의 수정 시각 1개.
- 개봉: 플래그 없이 거부, 정직한 개봉 통과(deep 13/13), 다른 실행의 공개 파일과는 불일치. 변조 9종(표적 키 교환, KAT 키 교환, salt 1비트, 옛 ID 중복, 회로 하나 삭제, run_label, QASM 해시, 두 표적의 일관된 전체 교환, KF에 키) 모두 거부.
- 입력 변조(저장소 밖 사본): 깨끗한 사본 통과, 변조 7종(QASM 1바이트, manifest 필드, 등록 1바이트, 뷰, 허용 목록, 옛 지도, CAL 1바이트) 모두 거부하고 아무것도 쓰지 않음. 같은 run_label 재사용과 서로 포함하는 루트도 거부.
- 되돌리기: 봉인 파일을 쓴 뒤 검사 실패를 주입하면 봉인 루트까지 지워지고 공개 디렉터리는 생기지 않는다.

### 3.2 t2 — autosync 방식 `git add -A` (8/8 통과, 15.3초)

임시 디렉터리에 저장소와 로컬 bare "origin"을 만들고(GIT_CEILING_DIRECTORIES, 별도 HOME, 시스템·전역 설정 없음), `tools/autosync.sh`의 바이트 사본(sha256 `ef58f619…89eb9`)을 `once`로 실행해 **원격까지 간 파일**을 셌다. 루트 `.gitignore`는 실제 저장소의 내용을 복사했다.

| 시나리오 | 봉인 파일(디스크) | check-ignore로 무시됨 | 원격에 올라감 | 공개 파일 원격 |
|:--|--:|--:|--:|--:|
| S1 중첩 `*`만 (루트 줄 없음) | 24 | 24 | **0** | 6 |
| S2 루트 줄만 (중첩 파일 삭제) | 22 | 22 | **0** | 6 |
| S3 둘 다 | 24 | 24 | **0** | 6 |
| S5 S1 + 봉인 파일 수정·추가 후 두 번째 동기화 | 25 | 25 | **0** | 6 |
| S4 규칙 없음 (음성 대조) | 22 | 0 | **22** | 6 |

- G1: 봉인 루트 아래 이미 추적되는 파일이 있으면 prepare가 거부(`TRACKED`)하고 아무 디렉터리도 만들지 않는다. G2: `*` 없는 기존 `.gitignore`는 고치지 않고 거부.
- L1(정직한 한계): `git add -f`는 모든 무시 규칙을 넘는다. prepare는 준비 시점에만 추적 파일을 확인한다.

### 3.3 t3 — 공개 파일 누설 검사 (5/5 통과, 6.7초)

- 정직한 실행의 공개 파일 6개 전부: 고정 누설 검사기 사본(`vendor/leakscan.py`, 등록 고정값 `19c98152…c1a9`와 같음을 실행 전 확인)과 **원본** `w10_tools/leakscan.py`(별도 프로세스) 모두 새 지도와 옛 지도의 합집합으로 발견 0. 추가 검사(봉인 값, 봉인 파일·무염 다이제스트, 옛 ID 토큰, 역할별 첫 등장 순서 정렬, 봉인 파일 사본, 회로 텍스트) 0. `verify-public` 실패 0. prepare 자체도 공개 전에 같은 검사를 돌린다.
- 심은 누설 15종, 15종 검출(검출기별): 새 ID별 키(P01), ID별 QASM 해시(P02), 새↔옛 ID 쌍(P03), 키 순서 목록(P04), **옛 순서 목록(P05: 고정 검사기는 못 잡고 추가 검사가 잡음)**, CZ 표(P06), "ID -> 키" 텍스트(P07), 무염 지도 다이제스트(P08), 운영자 manifest 다이제스트(P09), salt 조기 공개(P10), PUB별 CZ 필드(P11), 옛 ID–키 표(P12), 이름 바꾼 회로 사본(P13), ID 줄을 지운 회로 본문(P15), Job B 표적 역순(P14). P08–P10, P13, P15는 고정 검사기만으로는 검출되지 않아 추가 검사를 만들었다(처음 P13이 통과해 버려 회로 사본·회로 텍스트 검사를 더했다).
- 확장점: 표적별 비밀 값 10개, 공개 파일에 0개, 심으면 검출.

### 3.4 t4 — 고정 도구 호환과 끝에서 끝까지 (7/7 통과, 354.5초)

- 고정 모듈(analyst, export_shots, referee, circuit_audit, referee_v4)은 원래 위치에서 읽기 전용으로, 등록 고정값과 sha256이 같은지 확인한 뒤 불러왔다.
- 분석자 입력 검사(빈 디렉터리, `python -I -B`): 파생 등록 + 새 뷰 통과. 기준 등록 + 새 뷰, 파생 등록 + 옛 뷰는 둘 다 거부("analyst_view.json sha256 is not the one pinned").
- 납품 감사: 새 이름 회로 13개 모두 봉인 키와 일치(최대 TVD 1.8e-15, KF는 곱 법칙). 두 표적의 키를 바꾼 지도 → 경보 2개. 옛 지도로는 새 ID를 찾지도 못함.
- 무잡음 끝에서 끝까지(감사의 정확 법칙에서 i.i.d. 행, 시드 고정): prepare_pubs(메타데이터 ID) → 내보내기(`require_metadata_id=True`, 모든 PUB 확인) → 빈 디렉터리 분석자(디렉터리 안 파일 6개 = 허용 목록) → 관문 RUN_B → Job B → `referee_v4.campaign_referee`: **success, 정답 인증 10/10, 거짓 0**. 같은 decode를 키 2개 바꾼 지도로 판정하면 failure-false-certification(거짓 2): 판정이 공약된 지도에 실제로 묶여 있다. 옛 지도는 거부.
- 이 시험은 호환성 확인이다. 성능(H3)이나 잡음 모형을 다시 검증한 것이 아니다.

### 3.5 이 파트 자체의 누설 검사

`s9_results.py`가 이 디렉터리 전체를 옛 심판 지도로 검사한다(고정 검사기 + 추가 검사). 파일 23개(results.json과 로그 포함), 발견 0, 추가 검사 실패 0(`results.json`의 `self_scan_of_this_part`). 따로 확인한 것: 이 디렉터리의 어떤 파일에도 옛 ID 형식 토큰과 새 ID 형식(대문자 8자) 토큰이 없다. `PROVENANCE.json`의 읽은 파일 15개 중 등록 고정값이 있는 13개가 모두 고정값과 같다(나머지 2개, 등록 파일 자체와 옛 심판 지도는 `reblind_config.json`의 sha256으로 고정).

## 4. 역할

| 역할 | 받는 것 | 받지 않는 것 | 하는 일 |
|:--|:--|:--|:--|
| **운영자**(IBM 계정 소유자) | `hw_sealed/<RUN>/operator/`(새 이름 회로, operator_manifest), 공개 파생 등록, 예산 도구 | 봉인 지도·salt는 필요 없음(역할 분리 시) | prepare 실행(또는 심판이 실행해 operator/만 넘김), 트랜스파일(level 0/1, CZ 수 확인), ISA 파일·해시를 `hw_sealed/<RUN>/operator/`에 기록, job A·B 제출, `export_shots(..., campaign_path=파생 등록, require_metadata_id=True)`, 내보낸 파일 sha256 공개. **회로를 보므로 블라인드되지 않는다**(r = 11). |
| **분석자** | 허용 목록 파일만: `analyst.py`, `rule_s_v3.py`, `prereg_rule_s_v3.json`, 공개 `analyst_view.json`, 공개 `campaign_v4_reblinded.json`, `shots_A.json`·`shots_B.json` | `hw_sealed/` 전체, 회로(새·옛), operator_manifest, IBM 계정·job ID·원시 결과·job 메타데이터(PUB별 실행 시간은 회로 길이 → 키를 드러낼 수 있음), 개봉 전의 opening | 빈 디렉터리에서 `python -I -B`로 `analyze(..., expected_campaign_sha256=공개 manifest의 파생 등록 sha256)`, decode의 `commitment_sha256`을 심판이 지도를 열기 **전에** 공개 |
| **심판** | `hw_sealed/<RUN>/referee/`(봉인 지도, salt), 납품 감사용 회로·ISA, shot 파일(카나리아 재계산), decode | — | 제출 전 job마다 납품 감사(새 이름 QASM과 정확히 제출할 ISA), 관문 판정, Job B 유효성·표적 판정(`referee_v4.py`, 출력은 봉인 디렉터리에만), 분석자 공약 공개 뒤 `open` → 공개 → 누구나 `verify-opening --deep` |

- 공개 전 결과 보고는 job 단위 합계만 쓴다(PUB별 사용 시간·실행 구간은 개봉 전 공개 금지).
- 분석자가 저장소에 접근해도(옛 지도가 노출되어 있어도) 새 ID와의 연결이 없으므로 블라인드는 유지된다. 깨지는 경우는 위 "받지 않는 것" 중 하나가 분석자에게 갈 때다.

### 4.1 사용자가 운영자·분석자·심판을 모두 맡을 때

- 이 실행의 표시는 **"pre-registered, unblinded"**다. prepare의 `--blinding unblinded-single-person`이 이 문구를 공개 manifest와 COMMITMENT.txt에 실행 전에 적는다. 보고서와 논문에도 같은 문구를 쓴다. "blind"라는 말을 쓰지 않는다.
- 그대로 남는 보증: 판정 경로의 모든 코드와 상수가 데이터 전에 고정(sha256), 키 배정이 실행 전 공약으로 묶임(사후 변경 불가), 분석은 고정 코드의 결정적 계산(분석자의 선택 여지 없음), decode 공약이 개봉 전에 공개, 두 번째 시도 미등록과 하드 예산 cap.
- 잃는 것: 분석을 돌리는 사람이 키를 알 수 있다는 점. 남는 위험은 주로 선택적 보고(실행을 여러 번 하고 하나만 보고)다. 줄이는 방법: 모든 IBM job ID와 제출 시각을 job마다 바로 기록·공개, 실행 하나에 공약 하나, 실패·결론 없음도 같은 형식으로 보고, 분석은 봉인 디렉터리를 읽을 수 없는 샌드박스(H6에서 쓴 sandbox-exec 방식)에서 실행, 개봉 전에는 `hw_sealed/`를 열지 않기. 이 방법들은 표시를 "blinded"로 바꾸지 않는다.

## 5. 제출일 순서 (요약; 명령은 COMMANDS.md §2)

1. (한 번) 루트 `.gitignore`에 `/research/r6_m4_redesign/hw_sealed/` 추가. kf_gap 결정에 따라 기준 등록(rev 1 또는 v4.1)과 설정 파일 확정.
2. `reblind.py prepare --blinding …` → `verify-public` → autosync 푸시 확인(공약의 공개 시각).
3. 심판: 새 이름 회로 납품 감사, 트랜스파일한 ISA 감사(다른 파트), ISA 해시는 봉인 디렉터리에.
4. 운영자: Job A 제출, 내보내기 → 분석자 → 공약 공개 → 심판 관문.
5. RUN_B이면 2시간 안에 Job B, 같은 순서.
6. 분석자 공약이 모두 공개된 뒤 `open --confirm-unblind` → `opening.json` 공개 → `verify-opening --deep` → 심판 판정 공개.

## 6. 한계와 열린 문제

1. **파생 등록의 지위(결정 필요).** campaign sha256이 바뀐다. 이 파트는 "ID 치환 외 동일"을 구조적으로 확인하고(verify-public), 고정 도구가 그대로 받아들이며 무잡음 캠페인이 성공함을 보였다(t4). H3·H5·H8의 수치는 ID 이름과 무관한 함수이지만, 검증 보고서 §4.1 규칙상 공식 재확인 범위는 오케스트레이터가 정해야 한다. 권고: v4.1 개정문에 "ID는 제출 직전 `reblind.py`(sha256 고정)로 다시 뽑고, 파생 등록이 실행 인스턴스다"를 넣고, 개정 확인 때 H2(고정값·누설)와 H6(허용 목록 파일 이름)만 파생 파일에서 다시 돌린다.
2. 등록의 `operator_procedure` 문장은 여전히 `w8_hdirect/qasm/<ID>.qasm`을 가리킨다(파생 등록에서 바꾸지 않음: 허용된 변경만 함). 새 이름 회로와 등록된 묶음의 연결은 봉인 지도(옛 QASM sha256)와 `verify-opening --deep`, 제출 전 납품 감사로 지킨다.
3. 공약의 공개 시각은 GitHub 커밋·푸시 시각에 기댄다(신뢰 타임스탬프 서비스 아님). 필요하면 사용자가 COMMITMENT.txt를 다른 곳에도 남긴다(이 파트는 네트워크를 쓰지 않았다).
4. `git add -f`, 이미 추적된 파일(준비 시점에만 확인), 백업·클라우드 동기화(Time Machine, iCloud 등)는 막지 못한다. mkdir과 `.gitignore` 쓰기 사이 수 마이크로초 동안 autosync가 돌면 `.gitignore` 자신만 커밋될 수 있다(비밀은 그 뒤에 씀).
5. IBM 쪽 동작은 시험하지 않았다: 회로 메타데이터 `{"id"}`가 결과에 돌아오는지, job 메타데이터에 PUB별 실행 정보가 있는지. 분석자에게는 내보낸 파일만 넘기는 규칙으로 막는다.
6. 분석자 격리(H6)의 폐포 감사는 파생 파일로 다시 돌리지 않았다. t4는 빈 디렉터리의 파일 6개가 허용 목록과 같고 고정 분석자가 통과함만 확인했다.
7. KAT 2개와 같은 키의 표적 2개는 회로 본문이 바이트 단위로 같다(기존 납품의 성질). 분석자에게 새 정보를 주지는 않지만, 운영자 쪽 ID별 CZ 수가 짝을 이룬다는 점은 봉인 자료다.
8. kf_gap 조사는 이 파트 작성 중에도 실행 중이었다. 프레임 무작위화가 들어오면 설정만 바꾸면 되도록 했지만(§2.6), v4.1의 실제 파일로는 시험하지 않았다.
9. 이 판단과 코드의 검토자는 같은 모델의 에이전트다. 사람의 검토는 없었다.

## 7. 파일

| 파일 | 내용 |
|:--|:--|
| `reblind.py` | prepare / verify-public / open / verify-opening (표준 라이브러리만) |
| `reblind_config.json` | rev 1용 설정 (v4.1은 복사해 수정) |
| `public_scan.py` | 고정 누설 검사기 + 추가 검사 (심판 쪽, 개수만 출력) |
| `vendor/leakscan.py` | `w10_tools/leakscan.py` 바이트 사본 (sha256 `19c98152…c1a9` = 등록 고정값) |
| `tests/t1_reblind_unit.py` … `t4_pipeline_compat.py`, `tests/common.py` | 시험 |
| `s9_results.py` | results.json, PROVENANCE.json, 자체 누설 검사 |
| `out/t1…t4 *.json`, `logs/` | 시험 결과 (개수와 판정만) |
| `COMMANDS.md` | 재현 명령과 제출일 명령 |
| `PROVENANCE.json` | 복사·읽은 파일의 출처와 sha256 |
| `results.json` | 기계 판독 요약 |
