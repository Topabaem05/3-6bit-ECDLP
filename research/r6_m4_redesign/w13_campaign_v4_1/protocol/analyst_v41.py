"""analyst_v41.py -- blind ANALYST entry point of campaign v4.1 (H-D6 item 1: KF-G in the analyst path).

Runs in the analyst's EMPTY directory that holds only the v4.1 allow-list files (python -I -B, standard library + numpy):
  analyst.py, rule_s_v3.py, prereg_rule_s_v3.json, analyst_view.json   (rev 1 files, unchanged, sha256 checked)
  kfg_v41.py, analyst_v41.py                                            (v4.1 files, sha256 pinned in the registration)
  campaign_v4_1.json, shots_<job>.json                                  (per campaign)
What it does, per job:
  1. runs the PINNED rev-1 analyst (analyst.analyze) unchanged -> decode_<job>.json (byte-identical to rev 1 behaviour);
  2. for every KF-role PUB of the job computes KF-G (kfg_v41.kfg_table) on the same per-shot cells and the registered
     split, and writes kfg_<job>.json with its own commitment (bound to the decode commitment).
Both commitments are published BEFORE the referee opens the sealed map.  Nothing here sees a key, a circuit or a law.
A KF table that was not analysed (missing / short / malformed job) gets alarm = true (fail closed; the rev-1 gate
already stops on it).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os

KFG_FILE_FORMAT = "r6-campaign-v4.1-kfg/1"
ANALYST_SHA256 = "08e870bb4ed45db521185d19e4e69b1c9ffecfaf544ad7d4c1ef2f69bb74f191"


def _sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _load(path, name, sha):
    got = _sha256_file(path)
    if got != sha:
        raise RuntimeError(f"{os.path.basename(path)} sha256 {got} != pinned {sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def kfg_commitment(core):
    return hashlib.sha256(canonical(core)).hexdigest()


def _kfg_cfg(campaign):
    k = campaign.get("kf_g")
    if not isinstance(k, dict) or not k.get("enabled", False):
        raise RuntimeError("campaign file has no enabled kf_g block (not a v4.1 registration)")
    return k


def analyze_v41(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir, expected_campaign_sha256):
    """Blind analysis (rev-1 decode + KF-G) of one or more jobs.  Returns {job: dict(decode=..., kfg=...)}."""
    if isinstance(shot_files, (str, os.PathLike)):
        shot_files = [shot_files]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(campaign_path, "rb") as fh:
        raw = fh.read()
    csha = hashlib.sha256(raw).hexdigest()
    if expected_campaign_sha256 is None or csha != expected_campaign_sha256:
        raise RuntimeError("campaign sha256 must be given and must match")
    campaign = json.loads(raw.decode("utf-8"))
    cfg = _kfg_cfg(campaign)
    own = _sha256_file(os.path.abspath(__file__))
    if own != cfg["wrapper_sha256"]:
        raise RuntimeError("analyst_v41.py is not the file pinned in the registration")
    if campaign["analyst"]["module_sha256"] != ANALYST_SHA256:
        raise RuntimeError("registration does not pin the rev-1 analyst.py")
    AN = _load(os.path.join(here, "analyst.py"), "analyst_pinned_v41", ANALYST_SHA256)
    KG = _load(os.path.join(here, "kfg_v41.py"), "kfg_pinned_v41", cfg["module_sha256"])
    ctx = AN.verify_inputs(analyst_view_path, campaign_path, prereg_path, None, csha)
    rs = ctx["rs"]
    num, den = (int(x) for x in cfg["split"])
    if (num, den) != (int(rs.split_num), int(rs.split_den)):
        raise RuntimeError("kf_g split differs from the pre-registered rule-S split")
    if tuple(float(x) for x in cfg["lambdas"]) != tuple(KG.LAMBDAS):
        raise RuntimeError("kf_g lambdas differ from the pinned module")
    alpha = float(cfg["alpha_KF"])
    decs = AN.analyze(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir,
                      expected_campaign_sha256=csha)
    out = {}
    for sp in shot_files:
        with open(sp, "rb") as fh:
            sraw = fh.read()
        shots = json.loads(sraw.decode("utf-8"))
        jname = shots.get("job")
        dec = decs[jname]
        recs = {}
        for rec in shots.get("pubs", []):
            recs.setdefault(str(rec["id"]), rec)
        kf_ids = sorted(c for c, t in dec["tables"].items() if t["role"] == "kf")
        rows, reasons = {}, []
        for cid in kf_ids:
            t = dec["tables"][cid]
            if t.get("status") != "ANALYZED" or not dec["job_flags"]["complete"] or cid not in recs:
                rows[cid] = dict(status=t.get("status"), alarm=True, reason="KF_NOT_ANALYZED")
                reasons.append("KF_G_NOT_ANALYZED")
                continue
            cells = AN.cells_from_b64(recs[cid]["cells_b64"], recs[cid]["cells_sha256"])
            r = KG.kfg_table(cells, alpha, num, den)
            r["status"] = "ANALYZED"
            rows[cid] = r
            if r["alarm"]:
                reasons.append("KF_G_ALARM")
        if not kf_ids:
            reasons.append("KF_G_NO_KF_PUB")
        core = dict(format=KFG_FILE_FORMAT, job=jname, campaign_sha256=csha,
                    shot_file_sha256=hashlib.sha256(sraw).hexdigest(),
                    decode_commitment_sha256=dec["commitment_sha256"], kfg_module_sha256=cfg["module_sha256"],
                    wrapper_sha256=own, alpha_KF=alpha, kf=rows, alarm=bool(reasons), reasons=sorted(set(reasons)))
        kfg = dict(core, commitment_sha256=kfg_commitment(core))
        with open(os.path.join(out_dir, f"kfg_{jname}.json"), "w") as fh:
            json.dump(kfg, fh, indent=1, sort_keys=True)
        out[jname] = dict(decode=dec, kfg=kfg)
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="blind analyst (campaign v4.1): rev-1 decode + KF-G")
    ap.add_argument("--shots", nargs="+", required=True)
    ap.add_argument("--view", required=True)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--campaign-sha256", required=True)
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = analyze_v41(a.shots, a.view, a.campaign, a.prereg, a.out, a.campaign_sha256)
    for j, d in sorted(res.items()):
        print(j, "decode commitment", d["decode"]["commitment_sha256"], "kfg commitment", d["kfg"]["commitment_sha256"],
              "kfg alarm", d["kfg"]["alarm"])


if __name__ == "__main__":
    main()
