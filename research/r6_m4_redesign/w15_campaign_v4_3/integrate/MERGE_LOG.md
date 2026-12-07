# Campaign v4.3 Integration Merge Log (Decision H-D8)

- **Date (UTC):** 2026-12-07
- **Base pinned input:** `w14_campaign_v4_2/integrate/{chain,rule}` + `w14_campaign_v4_2/campaign_v4_2.json` (`sha256: 6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3`)
- **Merged fixer inputs (all read-only, untouched):**
  1. `w15_campaign_v4_3/fix_probe/` (H-D8 item 1): F8 exact 6-statistic integer count thresholds (`DO_NOT_START` / `other_placement_advised`), `sim_region` T1/T2 floor (`176.6` / `90.6` µs) + `.1f` formatting, guide probe updates.
  2. `w15_campaign_v4_3/fix_integrity/` (H-D8 items 2 & 5): `guide/ref/verified_run.py`, entry-point guards on all 18 CLI scripts, at-load pin checks (`hwlib`, `protocol42`, `reblind_derivation.rule_file`), preflight/`load_config` bytecode/symlink/extra-file refusal, `s4f_analyst.py` K25/K26/K27/T13 fixes, `rule/rule_v42_extras.py` v3 (`p = NOT COMPUTED` on every `Exception`) + `protocol42/referee_v42.py` `unseal` `compute_p=False` fallback.
  3. `w15_campaign_v4_3/fix_sigma/` (H-D8 item 3): S1–S5 σ hygiene (`r6-hw-run-files/3` public-only run files, private `audit_binding_{A,B}.json`, `verdict_due` SIGMA-closed guard on stopped close-outs & `s6_package`, `USE_LEDGER.jsonl` burn/reuse rule + `s0_preflight`/`submit_job` refusal, split `SHA256SUMS` + `hygiene_scan`), plus unpinned verification tool `tools/t_sigma_leak_enum.py` (placed outside `USER_PACKAGE/` at `w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py`).
  4. `w15_campaign_v4_3/fix_package/` (H-D8 item 4): single `w15_campaign_v4_3/USER_PACKAGE/` layout (`guide/`, `protocol42/`, `secrets/`, `rule/`, `tools/`), `tools/check_user_package.py`, `tools/r6env.sh`, G1–G8 fixes in `OPERATOR_GUIDE_KO.md` and `CHECKLIST_KO.md`, `s5_publish.py readback-instance`, `s4g_referee.py require_refetch()`, `s3_probe.py` `PUBLISH NOW` sha256, `rehearsal_v42.py` (`--phase stubenv`, B10/B15/B25 30-read alignment, B39–B41).
- **Integrated outputs:**
  - `w15_campaign_v4_3/USER_PACKAGE/` (36 pinned regular files; `tree_digest = 2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff`; `draft/` excluded; 0 `__pycache__`/`.pyc`/symlinks)
  - `w15_campaign_v4_3/campaign_v4_3_DRAFT.json` + `.sha256` (`sha256: 0ac88bd3a413797b68ae34caad1e3d4e650e74ecd13516c16adb93d3dded3965`, 75 total pins including all 36 `USER_PACKAGE/` files)
  - `w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py` (unpinned verification tool, outside `USER_PACKAGE/`)
  - `w15_campaign_v4_3/integrate/out/theory_edits_unified.json` (23 conflict-free verbatim edits dry-verified against `w14_campaign_v4_2/theory/THEOREM_v4_2.md`, leaving `THEOREM_v4_2.md` untouched)

---

## 1. Complete 36-File Composition of `USER_PACKAGE/`

| Category | Count | Files |
|---|---:|---|
| Untouched base v4.2 (`w14_campaign_v4_2/integrate/{chain,rule}`) | 10 | `guide/probe_circuits/{PRB_ALIGN.qasm,PRB_MEMORY.qasm,PRB_PAT.qasm,PRB_PATC.qasm,make_probe_qasm.py,probe_manifest.json}`, `guide/ref/stub_runtime_src.py`, `protocol42/budget_v42.py`, `rule/RULE_V42_NOTE.md`, `secrets/REBLIND_V4X_RULE.json` |
| Single-fixer (`fix_integrity` only) | 13 | `guide/ref/verified_run.py` (new), `guide/ref/{api_smoke.py,s2_backend.py,s3c_calib.py,s4a_layout.py,s4b_prepare.py,s4e_fetch.py,s4f_analyst.py,s4p_order.py}`, `protocol42/referee_v42.py`, `rule/rule_v42_extras.py`, `secrets/{derive_check.py,reblind_v4x.py}` |
| Single-fixer (`fix_package` added, refined for integration) | 2 | `tools/check_user_package.py`, `tools/r6env.sh` |
| **Overlapping files (line-level merged)** | **11** | `guide/ref/{hwlib.py,s0_preflight.py,s3_probe.py,s4c_audit.py,s4d_submit.py,s4g_referee.py,s5_publish.py,s6_package.py,rehearsal_v42.py}`, `guide/{OPERATOR_GUIDE_KO.md,CHECKLIST_KO.md}` |
| **Total pinned regular files** | **36** | All 36 files verified regular, non-symlink, pinned in `campaign_v4_3_DRAFT.json` |

*(Note: 3 additional overlapping files beyond the 8 originally anticipated were identified during audit — `s4c_audit.py`, `s4d_submit.py`, `s6_package.py` all overlapped between `fix_integrity` and `fix_sigma` — and were line-level merged.)*

---

## 2. Explicit Line-Level Conflict Resolutions (All 11 Overlapping Files + Tool Refinements)

### 2.1 `guide/ref/hwlib.py` (`4b0f4622faa873ed...`)
- **Fixers:** `fix_probe` + `fix_integrity` + `fix_sigma`
- **Resolution:**
  - Applied `fix_probe`: `DEFAULT_SETTINGS["layout"]["sim_region"]` `t1_min_us: 176.6`, `t2_min_us: 90.6`, and `.1f` formatting in `score_layout` failure messages.
  - Applied `fix_integrity`: `LAUNCHER` path, `CODE_EXT`/`BAD_EXT`, `is_inside`, `walk_tree_problems`, `package_problems`, `boot_problems`, `integrity_problems`, `fresh_pycache_dir`, `launcher_cmd`, `load_config(ws, verify=True)` calling `integrity_problems`, `load_module` at-load bytes pin verification, `circuit_bound_keys` verifying `reblind_derivation.rule_file` pin at use.
  - Applied `fix_sigma`: S1 `RUN_FILES_FORM = "r6-hw-run-files/3"` public-only inventory (omitting unsalted operator manifest sha256 from `RUN_FILES.sha256` and `preflight.json`), S3 `verdict_due(ws)` (only True when Job B shots and decoded outputs exist) + `load_sigma_checked` burn-before-open, S4 `USE_LEDGER.jsonl` (`record_instance_use`, `instance_burn_reasons`, `submit_job` foreign-attempt burn refusal before `sampler.run`), S5 `sigma_dependent_digests` + `hygiene_scan`.
  - **Interaction verified:** `run_files_inventory` automatically includes `guide/ref/verified_run.py` as part of the pinned package files while excluding unsalted σ-dependent operator manifest digests (`r6-hw-run-files/3`).

### 2.2 `guide/ref/s3_probe.py` (`3ad98705d469bfff...`)
- **Fixers:** `fix_probe` + `fix_integrity` + `fix_package` (+ integration bug fix found in V6)
- **Resolution:**
  - Kept `fix_integrity` top-of-file `verified_run.py` re-exec guard (`_os.path.abspath(__file__)`).
  - Kept `fix_probe` exact 6-statistic F8 integer counts (`F8_STAT_KEYS = ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")`), `f8_counts()`, `probe_constants()` strict validation of `F8_expected_shots` / `F8_do_not_start_counts` / `F8_other_placement_counts`, and exact-count `DO_NOT_START` + advisory `other_placement_advised` logic.
  - Applied `fix_package` G8: both `fetch`/`usage` and `skip` print `PUBLISH NOW: publish/probe_<J>.json (sha256 <publish_sha>)` distinct from `operator/probe/<J>_report.json`.
  - **Integration bug fix (line 387, found by V6 real Qiskit Aer CLI smoke test):** `build()` returns `(plan, out)` where `out` is a `dict` `{cid: QuantumCircuit}`, whereas the pre-existing `offline` CLI branch iterated `[(c, None, s) for c, (_cid, s) in zip(circs, pubs)]`, passing string keys to `SamplerV2.run()` and raising `TypeError: circuit must be QuantumCircuit`. Fixed to `[(circs[cid], None, s) for cid, s in pubs]`, matching `submit` and enabling `s3_probe.py --ws $WS offline --job P1` on real Qiskit Aer through `verified_run.py`.

### 2.3 `guide/ref/s0_preflight.py` (`4c6478c21750bf65...`)
- **Fixers:** `fix_integrity` + `fix_sigma` + `fix_package`
- **Resolution:**
  - Kept `fix_integrity` entry-point guard, `BOOT = globals().get("__r6_verified__")`, `H.integrity_problems`, and `verified_boot` record in `preflight.json`.
  - Kept `fix_sigma` S1 (`run_files_form: r6-hw-run-files/3`) and S4 (`H.instance_burn_reasons` refusal before writing anything + `record_instance_use(..., "attempt_started", ...)` on preflight success).
  - Kept `fix_package` G4/G2: distinguishes rehearsal STUB (`guide 1.1` / `guide 1.2 (d)`) vs missing `qiskit-ibm-runtime` vs wrong version pin in non-rehearsal refusal messages, and updated docstring for `--rehearsal --instance`.

### 2.4 `guide/ref/s4c_audit.py` (`fb89c8031b6b2d17...`)
- **Fixers:** `fix_integrity` + `fix_sigma`
- **Resolution:** Applied `fix_integrity` entry-point guard on top of `fix_sigma` S2 (moved `isa_manifest_sha256` out of public `publish/audit_receipt_{A,B}.json` into private `operator/isa/audit_binding_{A,B}.json`, retaining σ-invariant `job_isa_digest` in the public receipt).

### 2.5 `guide/ref/s4d_submit.py` (`929a90c89ed59682...`)
- **Fixers:** `fix_integrity` + `fix_sigma`
- **Resolution:** Applied `fix_integrity` entry-point guard on top of `fix_sigma` S2 (verifies private `operator/isa/audit_binding_{job}.json` matches the ISA manifest sha256 and public audit receipt before allowing submission).

### 2.6 `guide/ref/s4g_referee.py` (`161e6ed4cac38169...`)
- **Fixers:** `fix_integrity` + `fix_sigma` + `fix_package`
- **Resolution:**
  - Kept `fix_integrity` entry-point guard + safe `rnd.get(...)` formatting when `p == "NOT COMPUTED"` (`p_float` absent).
  - Kept `fix_sigma` S3: `verdict_due = H.verdict_due(a.ws)` guard — when False, passes an empty/closed SIGMA opener that fails closed if target evaluation is ever reached, writes `sigma_seal: "closed"` in `outcome.json`, and does NOT create `opened_map.json`.
  - Kept `fix_package` G6/B3: `require_refetch(ws, job)` refuses `gate`/`final` BEFORE writing anything (attempt continues) when `publish/refetch_<job>.json` is missing (only when shots exist for that job — stopped attempts with no shots proceed straight to close-out!), prints exact `r6py` refetch command, and points gate `STOP` to `OPERATOR_GUIDE_KO.md` §6.4 table.

### 2.7 `guide/ref/s5_publish.py` (`783c32ef1f4c534d...`)
- **Fixers:** `fix_integrity` + `fix_package`
- **Resolution:** Applied `fix_integrity` entry-point guard on top of `fix_package` G5/m1/m3/G7 (`readback-instance` subcommand before `s0_preflight`, `INSTANCE_PUBLIC` 4 files + `refetch_{A,B}.json` + `r6py` hints in `list`, `shots_PRE.sha256` marked record-only). Confirmed `verified_run.py`'s `registration_source()` resolves `--instance` via `INSTANCE.json["base_registration"]` cleanly for `readback-instance`.

### 2.8 `guide/ref/s6_package.py` (`a7c592db7c9caeed...`)
- **Fixers:** `fix_integrity` + `fix_sigma`
- **Resolution:**
  - Kept `fix_integrity` entry-point guard and `H.launcher_cmd(cfg, a.python, LS)` so `leakscan` executes through `verified_run.py` with verified bytes and fresh empty `pycache_prefix`.
  - Kept `fix_sigma` S3 (`scan_map`: never opens SIGMA; when `opened_map.json` is absent, builds a temporary PSI + label-invariant binding map inside a `0700` temp dir under `referee_sealed/` and deletes it immediately after leak scan), S4 (`--record-burn` option), and S5 (split `return/SHA256SUMS` public-only vs private `return/operator_side/SHA256SUMS_PRIVATE` + `return/referee_sealed/SHA256SUMS_PRIVATE`, `H.hygiene_scan` writing `return/sigma_hygiene.json`).

### 2.9 `guide/ref/rehearsal_v42.py` (`581a19eff17504f6...`) — Branch ID Collision & `stubenv` Harmony
- **Fixers:** `fix_integrity` + `fix_sigma` + `fix_package`
- **Explicit Collision Resolutions:**
  1. **Branch ID collision (`B39`):** `fix_package` added `B39_gate_before_refetch_refused_attempt_continues`, `B40_final_before_refetch_refused_then_success`, `B41_gate_stop_closeout_with_A_data_and_package`; `fix_sigma` independently added `B39_instance_reuse_rule_sigma_closed_closeout`. **Resolution:** Kept ALL four branches with distinct IDs — `B39`, `B40`, `B41`, and renamed `fix_sigma`'s branch to **`B42_instance_reuse_rule_sigma_closed_closeout`** (using `inst_b42` and workspaces `b42_a1`/`b42_a2`/`b42_a3`). Total = **39 failure branches** (`B01`–`B32`, `B34`, `B37`–`B42`).
  2. **Launcher / `stubenv` harmony (`fix_integrity` vs `fix_package`):** `fix_integrity` replaced `_runner.py` with `verified_run.py --stub-path <stub_dir>`, while `fix_package` added `--phase stubenv` printing a manual `r6stub()` shell function. **Resolution:** Updated `--phase stubenv` to require `--registration` / `--registration-sha256` (satisfied via `verified_run.py`) and print `r6stub() { "$PY" -I -B <H.LAUNCHER> --stub-path <st> "$@"; }` so manual rehearsal steps run exclusively through `verified_run.py` with verified bytes and fresh empty 0700 `pycache_prefix` per call.
  3. **Probe F8 compatibility:** Checked all probe failure branches (`B09`–`B12`) against `fix_probe`'s new 6-stat F8 thresholds — `B09` uses bit-convention/order failure + `B10`/`B11`/`B12` test usage/cap/reconcile, all pass without needing synthetic threshold tweaks, and `B10`/`B15`/`B25` align with `operator_chain.settings.usage.max_reads == 30`.
  4. **`package_all` with SIGMA chmod 000:** Kept `fix_sigma`'s `package_all` step closing out and packaging every rehearsal workspace (37 workspaces across `inst`, `inst_b34`, `inst_b42`) with all `referee_sigma/*` files set to mode `000` (except `happy`, `b30`, `b40` where `verdict_due` legitimately opened SIGMA), verifying `sigma_hygiene.json` passes on every packaged return directory.

### 2.10 `guide/OPERATOR_GUIDE_KO.md` (`57b0962ab9414b4f...`) & `guide/CHECKLIST_KO.md` (`f1f5237342fe8c32...`)
- **Fixers:** all 4 (`fix_probe` + `fix_integrity` + `fix_sigma` + `fix_package`)
- **Resolution:**
  - Harmonized single `USER_PACKAGE/` (36 pinned files), `r6env.sh`/`r6py`, `check_user_package.py --show`, `readback-instance` (`$RB0`), `refetch` before `gate`/`final`, gate `STOP` §6.4 table, G8 `PUBLISH NOW` sha256, and `--phase stubenv` (with `--registration $REG --registration-sha256 $REG_SHA`).
  - Integrated `fix_probe` numbers: `T1 ≥ 176.6 µs, T2 ≥ 90.6 µs`, F8 6-statistic integer thresholds (`DO_NOT_START`: 41/73/583/659/303/357; `CHOOSE_ANOTHER_PLACEMENT`: 28/48/381/442/202/250).
  - Integrated `fix_integrity` rules: `verified_run.py` automatic re-exec, `-I -B -X pycache_prefix=<empty>`, zero `__pycache__`/`.pyc`/symlinks in package/workspace/instance.
  - Integrated `fix_sigma` S1–S5 rules: `r6-hw-run-files/3`, private `audit_binding_{A,B}.json`, split `SHA256SUMS` + `sigma_hygiene.json`, SIGMA kept closed on stopped close-outs, and harmonized instance reuse/burn rule (`USE_LEDGER.jsonl` code enforcement for burned instances + practical default of fresh instance per attempt).
  - Updated rehearsal branch count to 39 branches (`B01`–`B42`) + `package_all`.

### 2.11 Tool Refinements for Integration Harmony
- `tools/check_user_package.py` (`716e75c43c10c308...`): Left stdlib-only WITHOUT the `verified_run.py` re-exec guard (it IS the root-of-trust pre-check that verifies `verified_run.py`'s own pin and must observe the caller's actual `-I -B -X pycache_prefix` flags in R5). Extended R2 to also verify `operator_chain.package_check.{tool,env_helper}` and `operator_chain.integrity.launcher` lie inside `USER_PACKAGE/`, and extended R5 to refuse non-empty `pycache_prefix` directories.
- `tools/r6env.sh` (`1c2334a5df44981a...`): Defaults `R6_PYCACHE="$HOME/.r6_empty_pycache"` with `chmod 700` (and honors caller override via `: "${R6_PYCACHE:=...}"`).
- `integrate/tools/t_sigma_leak_enum.py` (unpinned, outside `USER_PACKAGE/`): Added `w15_campaign_v4_3/USER_PACKAGE/secrets` to its `SEC` search fallback alongside `R6_SIGMA_ENUM_SECRETS`.

---

## 3. Registration Merge (`campaign_v4_3_DRAFT.json`)

Built deterministically by `w15_campaign_v4_3/integrate/build_draft_registration.py` starting from `w14_campaign_v4_2/campaign_v4_2.json`:
- `campaign_version`: `"v4.3-DRAFT"`, `revision_reason` referencing Decision `H-D8` (items 1–5).
- `pins`: removed 33 `w14_campaign_v4_2/integrate/{chain,rule}/...` keys, added all **36** `w15_campaign_v4_3/USER_PACKAGE/...` keys (75 total pins, all verified on disk, 0 stale active paths).
- Applied all field updates from `fix_probe` (`sim_region` 176.6/90.6, `probe_rules.F8`, `probe_rules.thresholds` F8 counts, `probe_rules.F8_calibration`, `constants_note`), `fix_integrity` (`operator_chain.integrity`, `duplicate_key_block`, `randomisation_statistic` v3 `NOT COMPUTED` on every `Exception`, `operator_chain.modules.*`, `reblind_derivation`), `fix_sigma` (`operator_chain.sigma_hygiene`, `operator_chain.attempt_rules`, `operator_chain.close_out`), and `fix_package` (`operator_chain.package`, `operator_chain.documents`, `operator_chain.package_check`, `operator_chain.publication`, `operator_chain.export_fidelity.on_failure`, `hardware_package.package_tree`, `hardware_package.deprecated_copies`).
- Preserved `theory.supplement` pointing to `w14_campaign_v4_2/theory/THEOREM_v4_2.md` (`68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb`) unchanged for the main session / Freeze step.

---

## 4. `THEOREM_v4_2.md` Edit Unification (`integrate/out/theory_edits_unified.json`)

Built by `w15_campaign_v4_3/integrate/build_theory_edits.py` merging `fix_integrity/out/theorem_v4_2_edits.json` (16 edits), `fix_sigma/out/theorem_b4_edits.json` (8 edits), and `fix_package/out/registration_changes.json` (`theorem_v4_2_suggestions`), dynamically substituting actual integrated `USER_PACKAGE/` paths and `campaign_v4_3_DRAFT.json` sha256 pins:
- Resolved overlaps at **line 1292** (`T11` + `B4-1` → `U13`), **lines 1303–1314** (`T12` + `B4-2` → `U14`), **line 1330** (`T13` + `B4-3` → `U15`), and **lines 1338–1363** (`B4-4` → `U16`; `T14` + `B4-5..B4-8` split into surgical non-overlapping edits `U17`–`U21`).
- Added canonical `USER_PACKAGE/` path updates for line 765 (`U03`, §A6 item 13) and line 1206 (`U10`, §B2 `REBLIND_V4X_RULE.json`), and updated line 1392–1393 (`U22`, §B5) and line 1651 (`U23`, §E row 47) to reflect integrated v4.3 verification and exact module hashes.
- Dry-applied all **23 edits** sequentially in memory against `w14_campaign_v4_2/theory/THEOREM_v4_2.md`: **23/23** exact count == 1 in original and in sequence, 0 residual stale `package/` references, target file untouched on disk (`sha256` unchanged).
