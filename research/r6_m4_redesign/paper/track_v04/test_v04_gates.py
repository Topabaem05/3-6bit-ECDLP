"""test_v04_gates.py -- isolated tests of the v0.4 gates in paper/scripts/make_numbers.py (no output file is written).

Correct case: the v4.1 gate fills every vfo macro.  Planted failures (by monkeypatching the reads,
never by editing evidence files): each must keep ALL vfo macros as placeholders in auto mode and
stop the build in require mode.  Theory status file: allowed / refused statuses from scratch files.
"""
import copy
import tempfile
import importlib.util
import json
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
SCR = Path(tempfile.mkdtemp(prefix="v04_gate_fixtures_"))   # status-file fixtures (outside the repository)
spec = importlib.util.spec_from_file_location("mn", PAPER / "scripts" / "make_numbers.py")
mn = importlib.util.module_from_spec(spec)
sys.modules["mn"] = mn
spec.loader.exec_module(mn)

base = mn.Numbers()
mn.build(base)
mn.build_paper(base)
print("base build ok:", len(base.items), "macros")


def fresh():
    nb = mn.Numbers()
    nb.items = copy.deepcopy(base.items)
    nb.names = set(base.names)
    return nb


def run(label, patch_get=None, patch_text=None, expect_used=False):
    res = {}
    for mode in ("auto", "require"):
        nb = fresh()
        orig_get, orig_text = nb.get, nb.rec.text
        if patch_get:
            nb.get = lambda f, keys, _o=orig_get: patch_get(f, tuple(keys), _o)
        if patch_text:
            nb.rec.text = lambda rel, _o=orig_text: patch_text(rel, _o)
        try:
            info = mn.add_v41(nb, mode)
            vfo = {it["name"]: it["tex"] for it in nb.items if it["name"].startswith("vfo")}
            placeholders = all(t == r"\VFourOnePending" for t in vfo.values())
            res[mode] = ("used" if info["used"] else "placeholders", len(vfo), placeholders, info.get("reason"))
        except SystemExit as e:
            res[mode] = ("SystemExit", str(e)[:110])
    ok = (res["auto"][0] == "used" and res["require"][0] == "used") if expect_used else \
        (res["auto"][0] == "placeholders" and res["auto"][2] and res["require"][0] == "SystemExit")
    print(("PASS " if ok else "FAIL ") + label + " :: " + json.dumps(res, ensure_ascii=False)[:260])
    return ok


def setv(target_f, target_keys, value):
    def g(f, keys, orig):
        if f == target_f and keys == target_keys:
            return value
        return orig(f, keys)
    return g


E4, P = mn.V_EVAL4, {h: mn.V_EVAL4_PART.format(h) for h in mn.V_EVAL4_PARTS}
results = [run("correct case", expect_used=True)]
results.append(run("judge status running", setv(E4, ("status",), "running")))
results.append(run("judge verdict NOT REACHED", setv(E4, ("verdict",), "NOT REACHED")))
results.append(run("registration sha differs", setv(E4, ("registration_sha256",), "0" * 64)))
results.append(run("H5 verifier saw another registration",
                   setv(P["H5"], ("registration", "sha256_end"), "f" * 64)))
results.append(run("H3 count differs from the judge string",
                   setv(P["H3"], ("scenarios", "K-median", "outcomes_v41", "success"), 19990)))
results.append(run("H8 rev-1 leak count differs", setv(P["H8"], ("pipeline", "scoped", "rev1_false_reported_same_samples"),
                                                     84)))
results.append(run("criterion H6 judged NOT MET", setv(E4, ("criteria", "H6", "verdict"), "NOT MET")))
results.append(run("unknown qualifier on H2", setv(E4, ("criteria", "H2", "verdict"), "MET (if lucky)")))
results.append(run("H-D6 recorded as complete", setv(E4, ("h_d6_complete",), True)))


def no_v41_record(rel, orig):
    t = orig(rel)
    if rel == mn.MILESTONE_H:
        return t.replace("### V-eval4 판정 — 기준 충족, 조건부", "### V-eval4 판정 — 도달")
    return t


def no_superseded(rel, orig):
    t = orig(rel)
    if rel == mn.MILESTONE_H:
        return t.replace(" — v4.1로 대체됨", "")
    return t


results.append(run("milestone record without 'conditionally'", patch_text=no_v41_record))
results.append(run("rev-1 record not marked superseded", patch_text=no_superseded))

# ---- theory status file -------------------------------------------------------------------------
thm_sha = mn.ev.sha256_file(mn.ev.RESEARCH / mn.THM42)
evid = "r6_m4_redesign/w14_campaign_v4_2/theory/THEOREM_v4_2.md"   # any existing file as stand-in evidence
cases = [
    ("under_verification", dict(status="under_verification"), "ok"),
    ("verified without evidence", dict(status="verified", document_sha256=thm_sha, evidence=[]), "stop"),
    ("verified, wrong document sha", dict(status="verified", document_sha256="0" * 64, evidence=[evid]), "stop"),
    ("verified, correct sha + evidence", dict(status="verified", document_sha256=thm_sha, evidence=[evid]), "ok"),
    ("failed_verification", dict(status="failed_verification"), "stop"),
    ("unknown status", dict(status="probably fine"), "stop"),
    ("other document", dict(status="under_verification", document="r6_m4_redesign/x.md"), "stop"),
]
orig_status = mn.TH42_STATUS
for label, body, want in cases:
    d = {"document": mn.THM42}
    d.update(body)
    fp = SCR / ("status_" + label.replace(" ", "_").replace(",", "") + ".json")
    fp.write_text(json.dumps(d), encoding="utf-8")
    mn.TH42_STATUS = str(fp)          # absolute path: RESEARCH / abs -> abs
    nb = mn.Numbers()
    try:
        code, text = mn._thq_status(nb)
        got = "ok"
        detail = text[:60]
    except SystemExit as e:
        got, detail = "stop", str(e)[:90]
    ok = got == want
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + f"theory status: {label} -> {got} ({detail})")
mn.TH42_STATUS = orig_status
print(f"{sum(map(bool, results))}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
