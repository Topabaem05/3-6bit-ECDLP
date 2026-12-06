#!/usr/bin/env python3
"""R5: STATIC audit of workbench/ecdlp_quantum_lab.html (read as text only; never executed or opened).
Output: out/html_audit.json.   Usage: python -I r5_html_audit.py
"""
import json, re, pathlib, hashlib, difflib

HERE = pathlib.Path(__file__).resolve().parent
PKG = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified")
H = PKG / "workbench/ecdlp_quantum_lab.html"
raw = H.read_bytes(); t = raw.decode("utf-8")
lines = t.split("\n")
def lno(pos): return t.count("\n", 0, pos) + 1
res = {"file": str(H), "bytes": len(raw), "lines": len(lines), "sha256": hashlib.sha256(raw).hexdigest()}

# 1. external resources
ext = []
for m in re.finditer(r"<(script|link|img|iframe|audio|video|source)\b[^>]*>", t, re.I):
    tag = m.group(0)
    url = re.search(r'(?:src|href)\s*=\s*"([^"]+)"', tag)
    ext.append(dict(line=lno(m.start()), tag=m.group(1).lower(), url=url.group(1) if url else None,
                    has_integrity="integrity=" in tag, has_crossorigin="crossorigin" in tag))
res["external_tags"] = [e for e in ext if e["url"] and e["url"].startswith("http")]
res["all_http_urls"] = sorted(set(re.findall(r"https?://[^\s\"'`<>)]+", t)))
res["has_csp_meta"] = "Content-Security-Policy" in t
res["inline_script_blocks"] = len(re.findall(r"<script>(?!\s*</script>)", t))

# 2. network / storage / credential / sink patterns (counts + line numbers)
pats = {
    "fetch(": r"\bfetch\s*\(", "XMLHttpRequest": r"XMLHttpRequest", "WebSocket": r"\bWebSocket\b",
    "EventSource": r"\bEventSource\b", "sendBeacon": r"sendBeacon", "dynamic import()": r"\bimport\s*\(",
    "Worker(": r"\bWorker\s*\(", "postMessage": r"postMessage", "window.open": r"window\.open",
    "localStorage": r"localStorage", "sessionStorage": r"sessionStorage", "indexedDB": r"indexedDB",
    "document.cookie": r"document\.cookie", "eval(": r"\beval\s*\(", "new Function": r"new\s+Function\b",
    "document.write": r"document\.write", "innerHTML=": r"\.innerHTML\s*=", "execCommand": r"execCommand",
    "createObjectURL": r"createObjectURL", "a.download": r"\.download\s*=",
    "token": r"(?i)\btoken\b", "api key": r"(?i)api[_-]?key", "bearer/authorization": r"(?i)bearer|authorization",
    "password": r"(?i)password", "IBM API host": r"(?i)quantum\.cloud\.ibm\.com|iam\.cloud\.ibm\.com|quantum-computing\.ibm\.com|auth\.quantum",
    "qiskit_ibm_runtime / QiskitRuntimeService": r"QiskitRuntimeService|qiskit_ibm_runtime",
    "word 'secret' (all are EC key variables secretD)": r"(?i)secret",
}
res["pattern_hits"] = {k: dict(count=len(re.findall(p, t)), lines=sorted({lno(m.start()) for m in re.finditer(p, t)})[:12])
                       for k, p in pats.items()}

# 3. hard-coded results / literals that are displayed as if computed
def find(snippet):
    i = t.find(snippet); return None if i < 0 else lno(i)
hard = [
    ("Pillar-4 fault-table canary values are literals for 1A/2/3/4C (only clean & 1B computed)", "canary: 0.9866"),
    ("  ... fault 2 literal", "canary: 0.8912"), ("  ... fault 3 literal", "canary: 0.8840"), ("  ... fault 4C literal", "canary: 0.5120"),
    ("M4 'Sim-to-Real' TVD 0.412 -> 0.068 (-83.5%) are literals, no probe data exist", "tvdRaw: 0.412, tvdCal: 0.068"),
    ("QASM panel always prints 'QMDD 등가성: PASS' and |e^{iφ}|=1.000000 regardless of p2.pass", "카본 QMDD 등가성: PASS (rootId="),
    ("Static KPI text '93.8% 억제' (never updated by JS)", "MID 위상붕괴 93.8% 억제"),
    ("Static budget badge text", "활성 555.63s + 예비 44.37s = 600.00s"),
    ("Initial static badge 'ZeroSecretTaint: PASSED (0 bit)'", "ZeroSecretTaint: PASSED (0 bit)</div>"),
    ("M4 table prints '(일치)' for every row unconditionally", "(일치)</td>"),
    ("KPI LLR string always uses '≥' even if LLR < tau", "`LLR ${decResult.llr.toFixed(1)} ≥ τ_cert"),
    ("Pillar-3 fault 'fi_f13_fixed' fails only because of the flag itself (no circuit is changed)", "const pass = !injectOddBug &&"),
    ("Router returns hard-coded T5 set {3,2,4,16,23} for the default mode", "if (targetSize === 5 && mode === \"vf2_noise\" && seedOffset === 0)"),
    ("Heavy-hex 'ibm_kingston' map is synthetic: 8x16 grid + bridges, errors from mulberry32(156176)", "const rng = mulberry32(156176);"),
    ("Ridge 'R²' surrogate is fit to synthetic samples generated from its own formula (mulberry32(772026))", "rng = mulberry32(772026)"),
    ("Simulator for r>32 builds a full discrete-log table of <G> and reads off d (classical DLP)", "preset._pubLogTable = tbl;"),
    ("'ZeroSecretTaint' check compares G-stage permutations only (independent of Q by construction) -> always true", "if (c1.gStages[s].perm[i] !== c2.gStages[s].perm[i]) return false;"),
    ("'/dev/urandom' null control actually uses mulberry32 PRNG; default nullBest=2.8 when skipped", "const rngNull = mulberry32(99991"),
    ("Hand-set noise parameters for 'opt' pipelines (drift 0, readout 0.0028, pMid 0.00922)", "readoutErr = 0.0028; pMid = 0.00922;"),
    ("Simulated CZ counts derive from preset.optV2Cz (p=7: 145) not from the generated QASM", "let baseCz = preset.optV2Cz"),
    ("Bit-sliced Pillar 1 treats MARG (relative-phase Toffoli) as plain CCX -> phase leakage not checked", "else if (kind === \"CCX\" || kind === \"MARG\")"),
    ("Gatekeeper uses fixed seeds and one run per milestone; M9 may reuse window._lastLiveM9", "if (window._lastLiveM9)"),
    ("Final MAP key = argmax over ALL r-1 candidates (exhaustive); LLL/SE-CVP result is only displayed", "if (sumL > maxLLR) { maxLLR = sumL; mapKey = d; }"),
]
res["hardcoded_or_decorative"] = [dict(finding=a, line=find(b), snippet=b) for a, b in hard]

# 4. embedded milestones table vs roadmap doc
road = (PKG / "docs/MILESTONES_M1_TO_M9_ROADMAP.md").read_text(encoding="utf-8")
def table_cz(md, col_regex):
    out = {}
    for ln in md.splitlines():
        m = re.match(r"\|\s*\**(M\d)\**\s*\|", ln)
        if m:
            cz = re.search(col_regex, ln)
            out[m.group(1)] = cz.group(0) if cz else None
    return out
emb_start = t.find("milestones_md: `"); emb_end = t.find("`,", emb_start)
emb = t[emb_start:emb_end]
cz_re = r"`?([\d,]+)`? (?:논리 )?CZ[^|]*?/ `?(\d+)`?"
res["embedded_vs_roadmap_cz_depth"] = {"embedded_md_in_html": table_cz(emb, cz_re), "roadmap_doc": table_cz(road, cz_re)}
res["embedded_tau"] = re.findall(r"τ_cert=([\d.]+)", emb)
# presets in JS
res["js_curve_presets_optV2Cz_depth"] = {f"p={m.group(1)}": (int(m.group(2)), int(m.group(3))) for m in
    re.finditer(r"p:\s*(\d+),.*?optV2Cz:\s*(\d+),\s*optV2Depth:\s*(\d+)", t)}
res["js_heron_spec"] = dict(re.findall(r"(\w+):\s*([\d.e-]+),?\n", t[t.find("const HERON_R2_SPEC"):t.find("const CURVE_PRESETS")]))

# 5. embedded copies of package scripts vs files in the package
def extract_tpl(key):
    i = t.find(f"{key}: `")
    if i < 0: return None
    j = i + len(key) + 3; buf = []
    while j < len(t):
        c = t[j]
        if c == "\\" and j + 1 < len(t): buf.append(t[j + 1]); j += 2; continue
        if c == "`": break
        buf.append(c); j += 1
    return "".join(buf)
files = {"zig_p1": "verification_pillars/pillar1_bitsliced_verifier.zig", "qcec_p2": "verification_pillars/pillar2_qcec_qmdd_zx.py",
         "z3_p3": "verification_pillars/pillar3_z3_sat_subblocks.py", "aer_p4": "verification_pillars/pillar4_dynamic_qiskit_aer.py",
         "suite_py": "quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py"}
cmp = {}
for k, f in files.items():
    e = extract_tpl(k); p = (PKG / f).read_text(encoding="utf-8")
    sm = difflib.SequenceMatcher(None, e or "", p)
    cmp[k] = dict(package_file=f, embedded_chars=len(e or ""), package_chars=len(p), identical=(e == p),
                  similarity_ratio=round(sm.ratio(), 3), embedded_first_line=(e or "").splitlines()[0] if e else None)
res["embedded_scripts_vs_package"] = cmp
(HERE / "out/html_audit.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
print(json.dumps({k: res[k] for k in ("bytes", "lines", "sha256", "external_tags", "all_http_urls", "has_csp_meta")}, indent=1))
print({k: v["count"] for k, v in res["pattern_hits"].items()})
for h in res["hardcoded_or_decorative"]: print(h["line"], h["finding"])
print(json.dumps(res["embedded_vs_roadmap_cz_depth"], ensure_ascii=False, indent=1)); print(res["embedded_tau"])
print(res["js_curve_presets_optV2Cz_depth"]); print(res["js_heron_spec"])
print(json.dumps(cmp, indent=1, ensure_ascii=False))
