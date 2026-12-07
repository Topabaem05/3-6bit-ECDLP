# w10_tools — analyst, operator, referee, budget and leak-scan tools for campaign v4 (R6 / X3)

Simulation-only tools. Nothing here submits anything to IBM or needs credentials. Python:
`/Users/topamini/code/양자연구/.venv/bin/python -I <script>`.

| Role | Module | Opens a sealed map? | Needs |
|:--|:--|:--|:--|
| analyst | `analyst/analyst.py` (+ `rule_s_v3.py`, `prereg_rule_s_v3.json`, pinned copies of X2's files) | never | stdlib + numpy |
| operator | `operator/export_shots.py` | never | numpy (+ qiskit result objects) |
| referee | `referee/referee.py`, `referee/circuit_audit.py` | yes, path argument | numpy; the audit also needs qiskit (qasm3 parser) |
| budget | `budget/budget.py` | never | stdlib |
| anyone | `leakscan.py` | yes (input), prints paths and leak types only | numpy |

Directory note: `operator/` is a plain folder, not a package (the name would shadow the stdlib `operator`). Load the
modules by file path (`importlib.util.spec_from_file_location`) or add the folder itself to `sys.path`.

## 1. Campaign JSON (the v4 contract these tools read)

```json
{
 "design": {"policy": "H-direct", "layout": "T5", "ma": 4, "mb": 4, "r": 11, "rule_design": "H-direct/T5/(4,4)"},
 "registers": {"a": "ca", "b": "cb"},
 "rule": {"module_file": "rule_s_v3.py", "module_sha256": "b1f699dd…2fc9",
          "prereg_file": "prereg_rule_s_v3.json", "prereg_sha256": "f579e5e8…297d"},
 "analyst": {"module_file": "analyst.py", "module_sha256": "<sha256 of analyst/analyst.py>",
             "analyst_view_sha256": "<sha256 of analyst_view.json>", "allowlist_sha256": "<optional>"},
 "order_guard": {"z": 8.0, "frac": 0.01},
 "calibration": {"patterns": {"CALA": "01001101", "CALB": "10110010"}, "order": "ca[0..3], cb[0..3]"},
 "kat_key_set": [2, 3],
 "gate": {"require_kf": true},
 "jobs": [
  {"name": "A", "kind": "gate", "attempt": 1, "max_execution_time_s": 73,
   "pubs": [{"id": "<KAT id>", "role": "kat", "shots": 8192}, {"id": "CALA", "role": "cal", "shots": 8192}, …]},
  {"name": "B", "kind": "targets", "attempt": 1, "after": {"job": "A", "decision": "RUN_B"}, "max_execution_time_s": 210,
   "pubs": [{"id": "<target id>", "role": "target", "shots": 8192}, …]},
  {"name": "A2", "kind": "gate", "attempt": 2, "after": {"job": "A", "decision": "RUN_SECOND_ATTEMPT"}, …},
  {"name": "B2", "kind": "targets", "attempt": 2, "after": {"job": "A2", "decision": "RUN_B"}, …}
 ],
 "budget": {"limit_s": 480,
            "models": {"base": {"overhead_s": 2.0, "rep_delay_s": 0.00025}, "pess": {"overhead_s": 5.0, "rep_delay_s": 0.0005}},
            "durations_us": {"target": {"base": 42.7, "pess": 86.2}, "kat": {…}, "kf": {…}, "cal": {"base": 10.0, "pess": 29.2}}},
 "paths": [["A"], ["A", "B"], ["A", "A2"], ["A", "A2", "B2"]]
}
```

- Roles: `target`, `kat`, `kf`, `cal`. The PUB list order is the registered submission order.
- `after` links define the decision graph. The gate returns `RUN_B`, `RUN_SECOND_ATTEMPT` or `STOP`. `paths` is optional;
  if present it must be allowed by the graph.
- Leak rule: this file is analyst-visible. It must not contain per-key tables in file-ID order, per-ID CZ counts,
  per-ID circuit hashes, or anything else from `leakscan.py`'s list. Pin the circuit bundle on the operator side
  (for example the sha256 of `qasm/manifest.json`) instead of writing per-ID circuit hashes here. `leakscan.py` flags
  per-ID circuit hashes as `sealed_attribute`.

## 2. Analyst view (`analyst_view.json`)

W8 form (`target_ids`, `kat_ids`, `kat_key_set`, `kf_id`, `cal_ids`, `cal_patterns`) or W6b form (`targets`, `kats`).
IDs and roles only. The roles must agree with the campaign PUB roles (checked at load).

## 3. Operator: `operator/export_shots.py`

```python
pubs, ids = prepare_pubs(campaign_path, "A", circuits_by_id)   # registered order; metadata {"id": ID} on every circuit
result = sampler.run(pubs).result()                            # YOUR session (IBM Runtime) or qiskit-aer
export_shots(result, ids, "shots_A.json", "A", campaign_path=campaign_path, require_metadata_id=True)
```

- Reads `data.ca` / `data.cb` by name, converts every BitArray row to `Σ reg[i] 2^i` (cross-checked against
  `get_bitstrings()`), joins row by row into `x = 16u + v`, keeps the row order, writes base64 + sha256 per PUB.
- Refuses: register missing by name, wrong bit width, non-0-d PUB, different shot counts in ca/cb, IDs not in the
  registered order, circuit-metadata ID different from the expected ID (mis-paired results), missing metadata when
  `require_metadata_id=True`. Never uses `get_counts()`.
- Shot file: `{"format": "r6-campaign-v4-shots/1", "job", "campaign_sha256", "ma", "mb", "registers", "row_order",
  "exporter_sha256", "pubs": [{"index", "id", "n", "cells_b64", "cells_sha256", "metadata_id_checked",
  "shots_registered"}]}`.
- IBM Runtime: that rows come in acquisition order and that `circuit_metadata` is echoed in `PubResult.metadata` is
  NOT verified (offline). Aer echoes the metadata and keeps an outcome-independent order unless shot-branching
  sampling is enabled (then the rows come grouped and the order guard blocks certification).

## 4. Analyst: `analyst/analyst.py`

```python
analyze(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir,
        rule_module_path=None, expected_campaign_sha256=None) -> {job: decode}
```

- Load-time checks (refuses on any mismatch): campaign sha256 (if expected given); analyst view sha256 = campaign pin;
  analyst.py sha256 = campaign pin; rule module sha256 = b1f699dd… (checked before execution); prereg sha256 = f579e5e8…;
  geometry; view roles = campaign roles.
- Per job: unknown, duplicate, missing or short PUBs make the job INCOMPLETE. No claim comes from an incomplete job
  (truncated jobs give "no conclusion").
- Per table: rule S v3 (`decide_batch` of the pinned module) plus the pre-registered order guard (a flag only blocks
  certification). CAL tables: bit-order canary (modal cell = pattern cell) and first-cycle e01 / e10 with Wilson intervals.
  KF: alarm if rule S certifies a key, if the independence e-value reaches 1/α2, or if the order guard flags.
- Decode file `decode_<job>.json`: `tables{id: {role, status, N, certified, cert_key, d_hat, log_EI, pair_margin,
  indep_margin, d0_key, d0_eta, order_guard, …}}`, `calibration`, `job_flags{complete, canary_ok, kf_alarm, kf_reasons,
  n_order_guard_flags, …}`, `commitment_sha256`. Publish the commitment before the referee opens the sealed map.
- Allow-list: `analyst/ALLOWLIST.json` (fixed members with sha256; per-campaign members). Closure audit:
  `tests/t2_closure_audit.py`.

## 5. Referee: `referee/referee.py`

| Function | Result |
|:--|:--|
| `kat_verdict(cert_key, k)` | PASS / SWAP_ALARM (k⁻¹) / PIPELINE_ERROR / NOT_CERTIFIED |
| `referee_kat(decode, sealed, campaign)` | KAT rows of one job |
| `gate_decision(decode, kat_rows, campaign, canary_recheck)` | STOP on incomplete job, canary failure (analyst or referee recheck), SWAP_ALARM, PIPELINE_ERROR, KF missing or alarm, any order-guard flag; RUN_B iff all KATs PASS; otherwise RUN_SECOND_ATTEMPT if registered, else STOP |
| `job_b_validity(decode, kat_rows, campaign, canary_recheck)` | INVALID on incomplete job, canary failure, replica KAT wrong key, KF replica alarm, order guard on a non-target PUB; VALID_WITH_WARNING if a replica is not certified |
| `referee_targets(decode, sealed, campaign, validity)` | per target CERTIFIED_CORRECT / FALSE_CERTIFICATION / NOT_CERTIFIED / NOT_ANALYZED; `n_false_reported` (0 when invalid), `n_false_raw` |
| `campaign_referee(decodes, sealed, campaign, shot_files)` | walks the graph; outcome `success` (all targets correct, no false certification, valid), `failure-false-certification` (≥ 1 false certification in a valid job), `partial` (1–9 correct, none false), `no-conclusion` (gate STOP, invalid job, missing or cut job, export refused, or a valid job with no certification) |
| `referee_canary(shot_file, campaign)` | canary recomputed from the per-shot file (independent of the analyst) |
| `recheck_decisions(decode, shot_file, rule)` | IDs whose analyst decision differs from a referee re-run |
| `circuit_audit.referee_circuit_audit(qasm_by_id, load_sealed(path))` | exact noiseless law of every delivered circuit vs the sealed key (KF: product law); CIRCUIT_KEY_MISMATCH alarm. Run before submission. |

CLI: `python -I referee/referee.py --campaign C --sealed S --decode decode_A.json decode_B.json --shots shots_A.json …`
(the output pairs IDs with keys; redirect it into a `referee_sealed/` directory).

## 6. Budget: `budget/budget.py`

`allowed_paths`, `hard_cap_table` (H4: sum of `max_execution_time_s` over every allowed path, including every prefix),
`expected_costs` (R5 base / pessimistic × one sub-job per job / per PUB, and cap ≥ cost checks), `path_costs`,
`break_even` (per-shot cost at which a path reaches the limit and at which a job reaches its own cap),
`propose_caps(campaign, factor)`, `next_job_cap(campaign, job, spent, margin)` (rolling cap; probes may only lower caps).
CLI: `python -I budget/budget.py campaign.json [--propose-caps 1.5] [--next-job B --spent 30]`.

## 7. Leak scanner: `leakscan.py`

`python -I leakscan.py --sealed SEALED.json [--sealed …] PATH … [--json OUT] [--rel-to DIR]`. Exit code 1 if anything is
found. Types: `json_pair`, `json_reverse_pair`, `sealed_attribute`, `decodable_data`, `key_order_follows_id_order`,
`ids_in_key_order`, `text_pair`, `text_point`, `table_column`. Skips `referee_sealed/` and `referee_sim/` unless
`--include-sealed`. Decode outputs of the analyst pair IDs with certified keys by design; scan them only if you want
to confirm that.
