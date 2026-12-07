"""s0_audit.py -- H5: registration facts that the per-key bound depends on (read from the FROZEN campaign_v4.json).

Checks (no sealed file is opened):
  * campaign_v4.json sha256 = campaign_v4.sha256 (start-of-work value is recorded in results.json by s9)
  * every pinned file's sha256 equals the pin; rule/prereg pins equal the files the analyst loads
  * N_T fixed (8,192) for every target PUB; targets appear only in the job of kind 'targets'
  * job graph: paths, 'second_attempt.registered', no job after RUN_SECOND_ATTEMPT, Job B after Job A RUN_B only
  * the referee code walks the graph with next_job(); the analyst blocks claims on incomplete jobs and on the
    order guard (static facts read from the pinned source text)
  * bound arithmetic b = max(alpha2, 9 alpha1) from the prereg file
Writes out/s0_audit.json.
"""
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5lib as H


def main():
    c_raw = open(H.CAMPAIGN, "rb").read()
    c_sha = hashlib.sha256(c_raw).hexdigest()
    frozen = open(os.path.join(H.ROOT, "w11_campaign_v4", "campaign_v4.sha256")).read().split()[0]
    c = json.loads(c_raw)
    pins = {}
    for rel, want in c["pins"].items():
        p = os.path.join(H.ROOT, rel)
        got = H.sha256_file(p) if os.path.exists(p) else None
        pins[rel] = dict(ok=(got == want), exists=got is not None)
    pre = json.load(open(H.PREREG))["rule"]
    a1, a2 = float(pre["alpha1"]), float(pre["alpha2"])
    jobs = {j["name"]: j for j in c["jobs"]}
    tgt_jobs = sorted({j["name"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "target"})
    tgt_shots = sorted({p["shots"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "target"})
    after = {j["name"]: j.get("after") for j in c["jobs"]}
    second = [n for n, a in after.items() if a and a.get("decision") == "RUN_SECOND_ATTEMPT"]
    ref_src = open(os.path.join(H.ROOT, "w10_tools", "referee", "referee.py")).read()
    an_src = open(os.path.join(H.ROOT, "w10_tools", "analyst", "analyst.py")).read()
    rv_src = open(os.path.join(H.ROOT, "w11_campaign_v4", "referee_v4.py")).read()
    rev_file = os.path.join(H.ROOT, "w11_campaign_v4", "campaign_v4_revisions.json")
    revisions = json.load(open(rev_file)) if os.path.exists(rev_file) else []
    # referee_v4 (rev 1) may only turn a VALID Job B into INVALID / no-conclusion: list every assignment it makes
    rv_assign = sorted(set(re.findall(r'(validity="[A-Z_]+"|outcome="[a-z-]+"|n_false_reported=0)', rv_src)))
    facts = dict(
        analyst_cert_requires_rule_and_no_guard="cert = bool(cert_s and not og[\"flag\"])" in an_src,
        analyst_blocks_incomplete_jobs="t[\"certified\"], t[\"cert_key\"] = False, 0" in an_src,
        analyst_uses_registered_index_split="rs.counts_from_cells(cells)" in an_src,
        analyst_rejects_short_tables="len(cells) != want" in an_src,
        referee_second_attempt_via_next_job="next_job(campaign, decode[\"job\"], \"RUN_SECOND_ATTEMPT\")" in ref_src,
        referee_false_cert_def="elif t[\"certified\"]:\n            out = \"FALSE_CERTIFICATION\"" in ref_src,
        referee_targets_only_in_kind_targets="if job.get(\"kind\") == \"targets\":" in ref_src,
        referee_v4_assignments=rv_assign,
        referee_v4_no_certified_or_cert_key_assignment=(
            re.search(r"\[\s*['\"](certified|cert_key)['\"]\s*\]\s*=", rv_src) is None and "cert_key" not in rv_src),
        referee_v4_outcomes_assigned=sorted(set(re.findall(r'outcome="([a-z-]+)"', rv_src))),
    )
    res = dict(
        campaign_sha256_at_start_of_H5="a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2",
        campaign_revision=c.get("revision", 0), campaign_revision_note=c.get("revision_note"),
        campaign_revisions_file=revisions,
        campaign_sha256_now=c_sha, campaign_sha256_frozen_file=frozen, campaign_matches_frozen=(c_sha == frozen),
        pins_all_ok=all(v["ok"] for v in pins.values()), pins=pins,
        rule_pins=dict(module=c["rule"]["module_sha256"], prereg=c["rule"]["prereg_sha256"],
                       prereg_file_ok=(H.sha256_file(H.PREREG) == c["rule"]["prereg_sha256"])),
        N_T=c["N_T"], target_shots_values=tgt_shots, jobs_with_targets=tgt_jobs,
        job_kinds={n: j["kind"] for n, j in jobs.items()},
        after={n: a for n, a in after.items()}, paths=c["paths"],
        second_attempt_registered=c["second_attempt"]["registered"], jobs_after_second_attempt=second,
        probes_registered=c["probes"]["registered"],
        gate_rules=c["gate"]["rules"], job_b_rules=c["job_b_validity"]["rules"],
        static_code_facts=facts,
        alpha1=a1, alpha2=a2, threshold_nats=math.log(1 / a1),
        per_key_bound=max(a2, 9 * a1), campaign_union_bound=10 * max(a2, 9 * a1),
        theory_in_campaign=c["theory"])
    os.makedirs(H.OUT, exist_ok=True)
    json.dump(res, open(os.path.join(H.OUT, "s0_audit.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "pins"}, indent=1))


if __name__ == "__main__":
    main()
