# secrets 파트 명령 모음

모든 명령은 저장소 루트(`/Users/topamini/code/양자연구`)에서 실행한다. 파이썬은 `.venv/bin/python -I`이다.
`S=research/r6_m4_redesign/w13_campaign_v4_1/package/secrets`, `R6=research/r6_m4_redesign`로 쓴다.

## 1. 시험 다시 실행하기 (IBM 연결 없음, 저장소에 git을 실행하지 않음)

시험은 봉인 자료를 저장소 밖의 임시 디렉터리(`W12_SCRATCH`, 없으면 시스템 임시 디렉터리)에만 쓰고 끝나면 지운다.

```sh
S=research/r6_m4_redesign/w13_campaign_v4_1/package/secrets
export OMP_NUM_THREADS=1            # W12_SCRATCH=/some/tmp/dir 도 지정할 수 있다
.venv/bin/python -I $S/tests/t1_reblind_unit.py      # 약 20–60 s (무염 다이제스트 공격 시연 포함)
.venv/bin/python -I $S/tests/t2_git_autosync.py      # 약 15 s (임시 git 저장소 + autosync.sh 사본)
.venv/bin/python -I $S/tests/t3_leakscan_public.py   # 약 5 s
.venv/bin/python -I $S/tests/t4_pipeline_compat.py   # 약 4–6 분 (납품 감사 13회 + 무잡음 끝에서 끝까지)
.venv/bin/python -I $S/s9_results.py                 # results.json, PROVENANCE.json, 이 파트의 자체 누설 검사
```

## 2. 제출일 절차 (사용자 컴퓨터, 제출 직전)

`<RUN>`은 prepare가 출력하는 run_label이다(기본 `hw-YYYYMMDDTHHMMSSZ`).

### 2.0 미리 한 번: 저장소 .gitignore에 한 줄 더하기 (사용자가 직접)

```
/research/r6_m4_redesign/hw_sealed/
```

이 줄이 없어도 prepare가 `hw_sealed/.gitignore`(내용 `*`)를 먼저 만들므로 봉인 파일은 올라가지 않는다(t2 S1). 두 겹으로 두는 것을 권한다(t2 S3).

### 2.1 재블라인드 (봉인 파일과 공개 파일 생성)

```sh
S=research/r6_m4_redesign/w13_campaign_v4_1/package/secrets
# 사용자가 운영자·분석자·심판을 모두 맡으면 unblinded-single-person, 분석자가 다른 사람이면 analyst-blinded
.venv/bin/python -I $S/reblind.py prepare --blinding unblinded-single-person
#   --git-check require (기본): 봉인 디렉터리가 git에서 무시되고 추적 파일이 없을 때만 봉인 자료를 쓴다
#   --leakscan auto (기본): numpy가 있으면 공개 파일 전체에 고정 누설 검사기를 돌린다 (require 권장)
.venv/bin/python -I $S/reblind.py verify-public --public-dir research/r6_m4_redesign/hw_public/<RUN>
```

출력의 `commitment_sha256`을 기록한다. 공개 디렉터리 `research/r6_m4_redesign/hw_public/<RUN>/`는 autosync가 푸시한다. GitHub에서 `COMMITMENT.txt`가 보이는지, 커밋 시각이 첫 job 생성 시각보다 앞서는지 확인한 뒤 제출한다.

### 2.2 심판: 제출 전 납품 감사 (봉인 지도 사용; 출력은 봉인 디렉터리에만)

```sh
.venv/bin/python -I - <<'EOF' > research/r6_m4_redesign/hw_sealed/<RUN>/referee/delivery_audit.json
import importlib.util, json, os
R6 = "research/r6_m4_redesign"; RUN = "<RUN>"
def load(p, n):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
AU = load(f"{R6}/w10_tools/referee/circuit_audit.py", "au"); RF = load(f"{R6}/w10_tools/referee/referee.py", "rf")
sealed = RF.load_sealed(f"{R6}/hw_sealed/{RUN}/referee/sealed_map.json")
d = f"{R6}/hw_sealed/{RUN}/operator/circuits"
print(json.dumps(AU.referee_circuit_audit({i: f"{d}/{i}.qasm" for i in sealed}, sealed), indent=1))
EOF
```

트랜스파일한 ISA 회로의 감사(등록 절차 3번째 항목)는 operator/ISA 파트의 도구로 하고, ISA 파일과 sha256도 `hw_sealed/<RUN>/operator/` 아래에 둔다.

### 2.3 운영자: PUB 만들기와 내보내기 (등록 파일 = 파생 등록)

```python
# 회로: hw_sealed/<RUN>/operator/circuits/<ID>.qasm, 등록: hw_public/<RUN>/campaign_v4_reblinded.json
pubs, ids = export_shots.prepare_pubs(CAMPAIGN_REBLINDED, "A", circuits_by_id)       # 메타데이터 {"id": ...}
# ... 사용자 계정으로 제출 (이 파트는 제출 코드를 두지 않는다)
export_shots.export_shots(result, ids, "shots_A.json", "A", campaign_path=CAMPAIGN_REBLINDED,
                          require_metadata_id=True)
```

분석자에게는 `shots_*.json`만 넘긴다. 원시 결과 객체, job ID, job 메타데이터(PUB별 실행 시간 포함), 회로는 넘기지 않는다.

### 2.4 분석자: 빈 디렉터리에서 (허용 목록 파일만)

```sh
# 빈 디렉터리에 복사: analyst.py, rule_s_v3.py, prereg_rule_s_v3.json (w10_tools/analyst),
#                    analyst_view.json, campaign_v4_reblinded.json (hw_public/<RUN>), shots_A.json [, shots_B.json]
python -I -B analyst.py --shots shots_A.json --view analyst_view.json --campaign campaign_v4_reblinded.json \
    --prereg prereg_rule_s_v3.json --out decode_out \
    --campaign-sha256 <public_manifest.json 의 derived_registration.sha256>
```

출력의 `commitment_sha256`을 공개한다(심판이 봉인 지도를 열기 전).

### 2.5 심판: 판정 (출력은 봉인 디렉터리에만)

```sh
.venv/bin/python -I research/r6_m4_redesign/w11_campaign_v4/referee_v4.py \
    --campaign research/r6_m4_redesign/hw_public/<RUN>/campaign_v4_reblinded.json \
    --sealed research/r6_m4_redesign/hw_sealed/<RUN>/referee/sealed_map.json \
    --decode decode_out/decode_A.json decode_out/decode_B.json --shots shots_A.json shots_B.json \
    > research/r6_m4_redesign/hw_sealed/<RUN>/referee/verdict.json
```

### 2.6 개봉 (모든 분석자 공약이 공개된 뒤)

```sh
S=research/r6_m4_redesign/w13_campaign_v4_1/package/secrets
.venv/bin/python -I $S/reblind.py open --sealed-run-dir research/r6_m4_redesign/hw_sealed/<RUN> \
    --out research/r6_m4_redesign/hw_public/<RUN>/opening.json --confirm-unblind
.venv/bin/python -I $S/reblind.py verify-opening --public-dir research/r6_m4_redesign/hw_public/<RUN> \
    --opening research/r6_m4_redesign/hw_public/<RUN>/opening.json --deep
```

`verify-opening --deep`은 누구나 저장소만으로 실행할 수 있다. 공약이 열리는지, 열린 지도가 등록된 납품(w8 QASM, 이름만 바뀜)과 같은지 확인한다.

## 3. 다른 등록(예: v4.1 개정)에 쓰기

`reblind_config.json`을 복사해 `base_registration`(파일, sha256), `source_manifest`, `source_sealed_map`(sha256), 새 역할(`reblind_roles`), 새 봉인 속성(`sealed_passthrough`), 필요하면 `per_circuit_secrets`를 바꾸고 `--config <새 파일>`로 실행한다.
