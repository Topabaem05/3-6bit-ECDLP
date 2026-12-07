"""V3-JUDGE spot checks for the parallel M4H verdict (own code, read-only on producer files).

Checks (all results aggregated; no file ID is written anywhere):
  1. campaign_v4.json sha256 now == published campaign_v4.sha256; revision history.
  2. all 'pins' and 'design_screens' of the campaign match the bytes on disk; latest pin mtime vs re-freeze time.
  3. delivered circuit files match the operator manifest (count only).
  4. per part: campaign sha256 at end of work == current; results.json written after the re-freeze.
  5. own R5 budget arithmetic straight from the campaign file (paths, cap sums, expected costs, cap rule).
  6. own per-key bound arithmetic from the prereg constants.
  7. ID hygiene: count of part report files / judge outputs that contain any registered file ID.
Usage: python -I judge_checks.py <out.json>
"""
import hashlib, json, math, os, sys, time

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PARTS = os.path.join(ROOT, "verification", "v_eval3_parts")
CAMP = os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.json")


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def ts(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def main(out_path):
    res = {}
    c_sha = sha(CAMP)
    published = open(os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.sha256")).read().split()[0]
    revs = json.load(open(os.path.join(ROOT, "w11_campaign_v4", "campaign_v4_revisions.json")))
    camp = json.load(open(CAMP))
    refreeze_t = os.path.getmtime(CAMP)
    res["campaign"] = dict(sha256_now=c_sha, published=published, equal=(c_sha == published),
                           revision=camp.get("revision"), file_mtime=ts(refreeze_t),
                           revisions=[dict(old=r["old_sha256"], new=r["new_sha256"]) for r in revs])

    # 2. pins
    ok, bad, latest = 0, [], 0.0
    for rel, h in camp["pins"].items():
        p = os.path.join(ROOT, rel)
        if sha(p) == h:
            ok += 1
        else:
            bad.append(rel)
        latest = max(latest, os.path.getmtime(p))
    sok = sum(sha(os.path.join(ROOT, rel)) == h for rel, h in camp["design_screens"].items())
    res["pins"] = dict(n=len(camp["pins"]), ok=ok, mismatched=bad, latest_pin_mtime=ts(latest),
                       latest_pin_not_after_campaign_mtime=(latest <= refreeze_t + 1e-6),
                       design_screens_ok=f"{sok}/{len(camp['design_screens'])}")

    # 3. circuits vs operator manifest (count only)
    man = json.load(open(os.path.join(ROOT, "w8_hdirect", "qasm", "manifest.json")))
    n_ok = 0
    for e in man["circuits"]:
        p = os.path.join(ROOT, "w8_hdirect", "qasm", os.path.basename(e["file"]))
        n_ok += (sha(p) == e["sha256"])
    res["circuits_vs_manifest"] = f"{n_ok}/{len(man['circuits'])}"
    cal_ok = sum(sha(os.path.join(ROOT, rel)) == camp["pins"][rel] for rel in camp["calibration"]["circuits"].values())
    res["cal_circuits_pinned_ok"] = f"{cal_ok}/{len(camp['calibration']['circuits'])}"

    # 4. parts
    keys_end = ["campaign_sha_end", "campaign_sha256_end", "campaign_v4_sha256_end", "campaign_sha256_at_end_of_work",
                "campaign_sha256_now"]
    parts = {}
    for part in sorted(os.listdir(PARTS)):
        rj = os.path.join(PARTS, part, "results.json")
        if part == "JUDGE" or not os.path.exists(rj):
            continue
        d = json.load(open(rj))
        end = None
        for k in keys_end:
            if k in d:
                end = d[k]
                break
        if end is None and isinstance(d.get("campaign_sha256"), dict):
            end = d["campaign_sha256"].get("at_report") or d["campaign_sha256"].get("at_audit_end")
        verdict = d.get("verdict")
        if verdict is None and isinstance(d.get("verdicts"), dict):
            verdict = {k: v.get("verdict") for k, v in d["verdicts"].items()}
        mt = os.path.getmtime(rj)
        parts[part] = dict(campaign_sha256_end=end, end_equals_current=(end == c_sha),
                           results_json_mtime=ts(mt), written_after_refreeze=(mt > refreeze_t),
                           verdict_field=verdict, stale=not (end == c_sha and mt > refreeze_t))
    res["parts"] = parts

    # 5. own budget arithmetic (R5 model: usage = subjobs*overhead + sum shots*(rep_delay+duration))
    B = camp["budget"]
    jobs = {j["name"]: j for j in camp["jobs"]}
    costs = {}
    for name, j in jobs.items():
        shots_dur = {m: 0.0 for m in ("base", "pess")}
        for pub in j["pubs"]:
            for m in ("base", "pess"):
                dur = B["durations_us"][pub["role"]][m] * 1e-6
                shots_dur[m] += pub["shots"] * (B["models"][m]["rep_delay_s"] + dur)
        n = len(j["pubs"])
        costs[name] = dict(
            n_pubs=n, shots=sum(p["shots"] for p in j["pubs"]), cap=j["max_execution_time_s"],
            base_per_job=B["models"]["base"]["overhead_s"] + shots_dur["base"],
            base_per_pub=n * B["models"]["base"]["overhead_s"] + shots_dur["base"],
            pess_per_job=B["models"]["pess"]["overhead_s"] + shots_dur["pess"],
            pess_per_pub=n * B["models"]["pess"]["overhead_s"] + shots_dur["pess"])
        costs[name]["cap_covers_all_variants"] = all(costs[name][k] <= j["max_execution_time_s"]
                                                     for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"))
    # paths from the 'after' graph: A alone (stop after gate) or A then B
    derived = []
    roots = [n for n, j in jobs.items() if "after" not in j]
    for r in roots:
        derived.append([r])
        for n, j in jobs.items():
            if j.get("after", {}).get("job") == r:
                derived.append([r, n])
    paths = {}
    for p in derived:
        paths["->".join(p)] = dict(sum_caps=sum(jobs[x]["max_execution_time_s"] for x in p),
                                   pess_per_pub=sum(costs[x]["pess_per_pub"] for x in p))
    c_star = (B["limit_s"] - camp["constants"]["caps_safety_s"] - 5 * sum(len(j["pubs"]) for j in jobs.values())) / \
        sum(costs[x]["shots"] for x in jobs)
    caps_rule = {n: math.floor(5 * costs[n]["n_pubs"] + costs[n]["shots"] * c_star) for n in jobs}
    res["budget_own"] = dict(jobs=costs, derived_paths=derived,
                             registered_paths=camp["paths"], paths_equal=(sorted(derived) == sorted(camp["paths"])),
                             paths=paths, worst_sum_caps=max(v["sum_caps"] for v in paths.values()),
                             limit=B["limit_s"], c_star_ms=c_star * 1e3, c_star_registered_ms=B["c_star_ms"],
                             caps_from_rule=caps_rule,
                             caps_rule_reproduced=all(caps_rule[n] == jobs[n]["max_execution_time_s"] for n in jobs),
                             second_attempt_registered=camp["second_attempt"]["registered"],
                             probes_registered=camp["probes"]["registered"])

    # 6. bound arithmetic from prereg constants
    pre = json.load(open(os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")))
    a1, a2 = pre["rule"]["alpha1"], pre["rule"]["alpha2"]
    per_key = max(a2, 9 * a1)
    res["bound_own"] = dict(alpha1=a1, alpha2=a2, per_key=per_key, per_key_le_1e6=(per_key <= 1e-6),
                            campaign_union_10_targets=10 * per_key,
                            registered_theory=camp["theory"]["per_key_bound"],
                            threshold_nats=math.log(1 / a1))

    # 7. ID hygiene (IDs are read in memory only, never written)
    ids = sorted({p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] != "cal"})
    hyg = {}
    for part in sorted(os.listdir(PARTS)):
        if part == "JUDGE":
            continue
        n_files = 0
        for fn in ("RESULTS.md", "results.json"):
            p = os.path.join(PARTS, part, fn)
            if os.path.exists(p):
                txt = open(p, encoding="utf-8", errors="replace").read()
                n_files += any(i in txt for i in ids)
        hyg[part] = n_files
    res["id_hygiene_main_reports_with_any_id"] = hyg
    res["n_registered_ids_checked"] = len(ids)
    res["campaign_sha256_at_end_of_checks"] = sha(CAMP)
    res["generated"] = ts(time.time())
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main(sys.argv[1])
