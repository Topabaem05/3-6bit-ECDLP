"""PART docs self-check (read-only on everything outside this folder's out/).

Usage:
  python -I check_docs.py <research_root> <out_json>

Checks
  C0  the saved originals still have the pre-edit sha256 recorded in orig/SHA256_PRE.txt
  C1  content checks on the edited reports: old false/stale sentences are gone, required new statements exist.
      The same checks are also run on the ORIGINAL copies; they must FAIL there (negative control).
  C2  reverse-applying diffs/*.diff to the edited files reproduces the originals byte for byte (uses `patch`).
  C3  leak scan: no registered PUB id token (pattern W8XXXX taken from the public registration) and no
      'id -> key' style line appears in any line added by this PART (diff '+' lines) or in this folder's .md files.
  C4  addendum scope: ADDENDUM_THEOREM_v3.md exists, says it is not the item (5) document, and names
      the five requested reading items and the THEOREM_FRAME status line.
The registration is read only to collect the public PUB ids (jobs[*].pubs[*].id).  No sealed file is read.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])
HERE = os.path.join(ROOT, "r6_m4_redesign", "w14_campaign_v4_2", "docs")
F1 = os.path.join(ROOT, "r8_followup", "REPORT_F1.md")
M4 = os.path.join(ROOT, "r6_m4_redesign", "REPORT_M4_재설계.md")
F1_ORIG = os.path.join(HERE, "orig", "REPORT_F1.md.orig")
M4_ORIG = os.path.join(HERE, "orig", "REPORT_M4_재설계.md.orig")
REG = os.path.join(ROOT, "r6_m4_redesign", "w13_campaign_v4_1", "campaign_v4_1.json")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def text(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


res = {"checks": {}, "files": {}}

# ---------------------------------------------------------------- C0
pre = {}
for line in open(os.path.join(HERE, "orig", "SHA256_PRE.txt"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    h, p = line.split(None, 1)
    pre[os.path.basename(p.strip())] = h
c0 = {
    "REPORT_F1.md.orig": sha(F1_ORIG) == pre["REPORT_F1.md"] == pre["REPORT_F1.md.orig"],
    "REPORT_M4_재설계.md.orig": sha(M4_ORIG) == pre["REPORT_M4_재설계.md"] == pre["REPORT_M4_재설계.md.orig"],
}
res["checks"]["C0_orig_unchanged"] = {"ok": all(c0.values()), "detail": c0}

# ---------------------------------------------------------------- C1
F1_GONE = [
    "하드웨어 출력에 키 정보가 있다는 통계적 증거는 공개 자료 어디에도 없었다",
    "우리 설계와 F-A 대상의 차이는 회로 상수에 d가 들어가지 않는다는 점이다",
    "r = 11 캠페인 v4를 먼저 실행하고",
    "r = 11 캠페인 v4를 준비하고 사용자가 결정한다",
    "KAT, 카나리아, 역할 분리가 반드시 필요하다",
    "이면 모든 r에서 키당 거짓 인증 상한이 9 × 10⁻⁷이다",
]
F1_NEED = [
    "1/720 ≈ 1.39 × 10⁻³ 수준에서 \"출력이 컴파일된 Q에 의존한다\"는 증거다",
    "CSPRNG 키 섞기가 실제 실행에도 쓰였다는 가정",
    "TEYGU와의 차이는 회로가 아니라 판정에 있다",
    "**가벼운 캠페인**",
    "검정력 후보, 안전성 미확인",
    "시뮬레이션한 키 2–3개에서만",
    "클래스 (i)/(ii)에 속할 때 모든 r에서 키당 거짓 인증 상한이 9 × 10⁻⁷이다",
    "독립 검증을 받지 않았다(V-F1은 검정력 시뮬레이션을 점검하지 않았다",
    "하드웨어 벤치마크이고 암호해독이 아니다",
    "같은 모델(Claude)의 에이전트이고, 사람의 검토는 없다",
    "캠페인 v4.1(등록 sha256 `ef50bd3b…4a56487`)",
    "캠페인 v4.2(결정 H-D7, 준비 중)",
    "1/10! ≈ 2.8 × 10⁻⁷",
    "규범 구현은 아직 정하지 않았다",
]
M4_GONE = [
    "(k) 키와 무관한 대조 회로(오라클 블록을 같은 시간의 항등으로 바꾼 회로",
    "틀린 수를 답으로 내놓을 확률은 수학적으로 아주 작게 묶고",
    "거짓 인증 확률에 증명된 상한을 붙여",
]
M4_NEED = [
    "**후속 상태 (2026-12-07 추가",
    "`MILESTONE_H.md`(마일스톤 M4H)",
    "sha256 `ef50bd3b…4a56487`",
    "캠페인 v4.2를 `w14_campaign_v4_2/`에서 준비 중",
    "**하드웨어 실행 준비는 끝나지 않았다.**",
    "(잡음이 가정한 두 부류 안에 있을 때)",
    "(잡음이 가정한 두 부류, 곧 클래스 (i)/(ii) 안에 있을 때; §1)",
    "원래 이 칸에 있던 v4 항목 (a)–(k)는 마일스톤 M4H의 판정 기준 H1–H8(`MILESTONE_H.md`)",
    "PRIOR_ART_CHECK.md",
    "같은 모델(Claude)의 별도 세션",
]


def content_check(f1_text, m4_text):
    out = {}
    out["F1_gone"] = {s: (s not in f1_text) for s in F1_GONE}
    out["F1_need"] = {s: (s in f1_text) for s in F1_NEED}
    out["M4_gone"] = {s: (s not in m4_text) for s in M4_GONE}
    out["M4_need"] = {s: (s in m4_text) for s in M4_NEED}
    ok = all(all(v.values()) for v in out.values())
    return ok, out


ok_new, det_new = content_check(text(F1), text(M4))
ok_old, det_old = content_check(text(F1_ORIG), text(M4_ORIG))
n_fail_old = sum(1 for v in det_old.values() for b in v.values() if not b)
res["checks"]["C1_content_edited"] = {"ok": ok_new, "detail": det_new}
res["checks"]["C1_negative_control_on_originals"] = {
    "ok": (not ok_old) and n_fail_old == len(F1_GONE) + len(F1_NEED) + len(M4_GONE) + len(M4_NEED),
    "n_items": len(F1_GONE) + len(F1_NEED) + len(M4_GONE) + len(M4_NEED),
    "n_fail_on_originals": n_fail_old,
    "note": "every check must fail on the pre-edit copies, otherwise the check would not detect the old text",
}

# ---------------------------------------------------------------- C2
c2 = {}
for name, cur, orig, dif in [
    ("REPORT_F1", F1, F1_ORIG, os.path.join(HERE, "diffs", "REPORT_F1.diff")),
    ("REPORT_M4", M4, M4_ORIG, os.path.join(HERE, "diffs", "REPORT_M4.diff")),
]:
    tmpd = tempfile.mkdtemp()
    tmp = os.path.join(tmpd, "f.md")
    shutil.copyfile(cur, tmp)
    r = subprocess.run(["patch", "-R", "-s", "-o", os.path.join(tmpd, "rev.md"), tmp, dif],
                       capture_output=True, text=True)
    same = r.returncode == 0 and sha(os.path.join(tmpd, "rev.md")) == sha(orig)
    c2[name] = {"patch_rc": r.returncode, "reverse_equals_original": same,
                "diff_sha256": sha(dif), "n_hunks": text(dif).count("\n@@")}
    shutil.rmtree(tmpd)
res["checks"]["C2_diffs_reproduce_originals"] = {"ok": all(v["reverse_equals_original"] for v in c2.values()),
                                                 "detail": c2}

# ---------------------------------------------------------------- C3
reg = json.load(open(REG, encoding="utf-8"))
ids = sorted({p["id"] for j in reg["jobs"] for p in j.get("pubs", []) if re.fullmatch(r"W8[A-Z0-9]{4}", p["id"])})
id_pat = re.compile(r"\bW8[A-Z0-9]{4}\b")
map_pat = re.compile(r"\b[A-Z0-9]{6}\b\s*(->|→|=|:)\s*(키|key|d)\s*=?\s*\d")
added = []
for dif in ("REPORT_F1.diff", "REPORT_M4.diff"):
    for line in text(os.path.join(HERE, "diffs", dif)).splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added.append((dif, line))
for fn in sorted(os.listdir(HERE)):
    if fn.endswith(".md"):
        for line in text(os.path.join(HERE, fn)).splitlines():
            added.append((fn, line))
hits_id = [(w, l[:120]) for w, l in added if id_pat.search(l)]
hits_map = [(w, l[:120]) for w, l in added if map_pat.search(l)]
res["checks"]["C3_leak_scan"] = {"ok": not hits_id and not hits_map, "n_registered_ids": len(ids),
                                 "n_lines_scanned": len(added), "id_hits": hits_id, "map_hits": hits_map}

# ---------------------------------------------------------------- C4
ad = text(os.path.join(HERE, "ADDENDUM_THEOREM_v3.md"))
c4 = {
    "not_item5_document": "H-D6 항목 (5)의 이론 문서(등록 `theory.item_5`, 상태 NOT DONE)가 아니고" in ad,
    "tie_rule": "tol = 1e-9 · max(1, |L_max|)" in ad,
    "zero_based_row_index": "t = 0, 1, …, N − 1은 0부터 세는 BitArray 행 색인" in ad,
    "dhat_implementation_defined": "d̂의 동률 처리는 구현 정의로 읽는다" in ad,
    "F0_wording": "## 4. F_0의 \"데이터와 독립\" 문구" in ad,
    "sup_stopping_time": "## 5. 정리 1의 4단계: sup과 정지 시각" in ad,
    "frame_not_adopted": "**v4.1에서 채택하지 않았다**" in ad and "**v4.2에서도 채택하지 않는다**" in ad,
}
res["checks"]["C4_addendum_scope"] = {"ok": all(c4.values()), "detail": c4}

# ---------------------------------------------------------------- files
for p in (F1, M4, F1_ORIG, M4_ORIG, os.path.join(HERE, "ADDENDUM_THEOREM_v3.md"),
          os.path.join(HERE, "DIFF_LOG.md")):
    res["files"][os.path.relpath(p, ROOT)] = sha(p)
res["all_ok"] = all(v["ok"] for v in res["checks"].values())
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps({k: v["ok"] for k, v in res["checks"].items()}, ensure_ascii=False))
print("all_ok", res["all_ok"])
