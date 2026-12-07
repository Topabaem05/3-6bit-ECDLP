# V-eval6 H3 & H5 독립 검증 재현 명령어 (`COMMANDS.md`)

모든 명령은 시뮬레이션 전용이며 IBM 계정·자격 증명·git·`referee_sealed/`에 접근하지 않는다. 바이트코드(`.pyc`/`__pycache__`)를 남기지 않고 2코어 이내로 실행한다.

```bash
DIR="/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5"
PY="/Users/topamini/code/양자연구/.venv/bin/python"
ENV="PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2"

# 0. 대상 동결 파일 sha256 확인
sha256sum \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/theory/THEOREM_v4_3.md \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/USER_PACKAGE/guide/ref/s4a_layout.py

# 1. 독립 정확 법칙(1Q Kraus + 5Q dmsim), F8 12개 문턱 정확 합성곱 재보정, 모서리/검출력 MC, s4a_layout 검사 (~22 s)
mkdir -p "$DIR/out"
env $ENV "$PY" -I -B "$DIR/v1_laws_and_f8.py"

# 2. 행 순서 표본기 공유 라이브러리 컴파일 (Vose alias + xoshiro256++ + exact order_guard)
clang -O3 -shared -fPIC -o "$DIR/out/librow_sampler.so" "$DIR/row_sampler.c" -lm

# 3. H5 분석 상한, Rule S/KF-G 독립 재구현 교차 확인, 소격자 열거, 중복 차단/무작위화 2/10! 3중 검증,
#    클래스 (ii) 여유, NOT COMPUTED 예외 주입 시험 (~23 s)
env $ENV "$PY" -I -B "$DIR/v3_h5_analytic_and_not_computed.py"

# 4. H3 전체 등록 절차 90,000 캠페인 끝에서 끝까지 OC 시뮬레이션 (9시나리오 x 10,000회, ~577 s)
env $ENV "$PY" -I -B "$DIR/v2_h3_full_oc.py"

# 5. H5 4대 귀무 계열 독립 몬테카를로 (총 418,000표: 균일 10만, 곱 10만, 오답회로 10만, KF 잡음 11.8만, ~184 s)
env $ENV "$PY" -I -B "$DIR/v4_h5_nulls_mc.py"

# 6. results.json 통합 생성 (< 1 s)
env $ENV "$PY" -I -B "$DIR/v5_consolidate.py"

# 7. __pycache__ / .pyc 잔류 0건 확인
find "$DIR" \( -name '__pycache__' -o -name '*.pyc' \)
```
