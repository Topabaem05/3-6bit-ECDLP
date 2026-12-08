# V-eval7 PART H1, H3, H4, H5, H6, H7 — Exact Verification Commands

All commands were executed with isolated, bytecode-free Python (`PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B`), strictly simulation-only (no IBM access, no credentials, no `git`, no access to `referee_sealed/`). All temporary directories under `/tmp/v431_eval7_h_*` were created outside the repository and deleted automatically before exit.

```bash
PY=/Users/topamini/code/양자연구/.venv/bin/python
PART=/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval7_parts/H134567

# 1. H1 & H7 Continuity + Immutable Baselines (77/77 pins, 37/37 USER_PACKAGE, 13/13 QASM, v_h7plus_check)
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v1_h1_h7_continuity.py"

# 2. H3 End-to-End OC Verification on Frozen campaign_v4_3_1.json (30,000 campaigns: 10,000 x 3 gating scenarios)
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v2_h3_oc.py"

# 3. H4 Hard Budget (18 paths, 50,000-trial MC, 10k v4.3 parity) + H4-F1 Attack + prejob_v431.py (10k v4.1 parity)
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v3_h4_budget_prejob.py"

# 4. H5 False-Certification Control + p=NOT COMPUTED (25 direct + 10 unseal fallback) + 40,000-table Null MC
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v4_h5_false_cert.py"

# 5. H6 Analyst Isolation (Job A & B under sys.addaudithook) + s4f_analyst.py c3_check (26/26 mutations)
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v5_h6_isolation.py"

# 6. Consolidate results.json + End-of-Run Integrity & Zero-Leftover Hygiene Check
PYTHONDONTWRITEBYTECODE=1 "$PY" -I -B "$PART/v6_consolidate.py"
```

## Final Cleanup & Verification Check

```bash
# Confirm zero /tmp/v431_eval7_h_* directories and zero bytecode in w16 and v_eval7_parts/H134567
ls -d /tmp/v431_eval7_h_* 2>/dev/null || echo "CLEAN: 0 /tmp/v431_eval7_h_* dirs"
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w16_campaign_v4_3_1 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval7_parts/H134567 \
     \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" \)
```
