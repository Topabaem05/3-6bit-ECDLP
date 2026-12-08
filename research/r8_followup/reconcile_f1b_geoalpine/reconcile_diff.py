"""Auditable source and result comparison for the Aoki rule-S discrepancy."""
from __future__ import annotations
import ast, difflib, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROD = ROOT / "research/r8_followup/reeval_geoalpine"
VER = ROOT / "research/r8_followup/verification_f1b"

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def source_map():
    files = {
      "producer_rule": PROD / "geo_lib.py", "producer_driver": PROD / "g5_null_passrate.py",
      "producer_results": PROD / "results.json", "verifier_rule": VER / "vrs.py",
      "verifier_driver": VER / "v5_geo_nulls.py", "verifier_results": VER / "results.json",
      "producer_index": PROD / "g4b_rule_s_index.py", "verifier_merge": VER / "v7_merge.py",
    }
    return {k: {"path": str(p.relative_to(ROOT)), "sha256": sha(p)} for k,p in files.items()}

def compare():
    p=json.loads((PROD/"results.json").read_text()); v=json.loads((VER/"results.json").read_text())
    # Report values in the stored runs, retaining their denominators and semantics.
    pp=p["null_passrates"]["rule_s_index"]["N4_N512_eps0.2"]
    vv=v["RE-GEO"]["null_pass_rates"]["rule_s_B"]["N4_N512_eps0.2"]
    def row(run, key):
        x=run["null_passrates"]["rule_s_index"][key]
        return {"count": x["certified_other"]["count"], "reps":x["certified_other"]["reps"], "rate":x["certified_other"]["rate"]}
    producer=row(p,"N4_N512_eps0.2")
    verifier={"count":vv["cert_other"],"reps":vv["reps"],"rate":vv["cert_other"]/vv["reps"]}
    function_pairs=[]; unified=[]
    for rel_a,rel_b,cls_a,cls_b in (("geo_lib.py","vrs.py","RuleSGeo","RuleS"),("g5_null_passrate.py","v5_geo_nulls.py",None,None)):
        pa,pb=PROD/rel_a,VER/rel_b; sa,sb=pa.read_text().splitlines(),pb.read_text().splitlines()
        aa=ast.parse('\n'.join(sa)); ab=ast.parse('\n'.join(sb))
        def nodes(tree,cls):
            parent=next((n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls),None) if cls else None
            body=parent.body if parent else tree.body
            return {n.name:n for n in body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        na,nb=nodes(aa,cls_a),nodes(ab,cls_b)
        for fn in sorted(set(na)|set(nb)):
            xa=na.get(fn); xb=nb.get(fn)
            ra=sa[xa.lineno-1:xa.end_lineno] if xa else []; rb=sb[xb.lineno-1:xb.end_lineno] if xb else []
            ud=list(difflib.unified_diff(ra,rb,fromfile=f'{rel_a}:{fn}',tofile=f'{rel_b}:{fn}',lineterm=''))
            function_pairs.append({'files':[rel_a,rel_b],'function':fn,'producer_lines':[xa.lineno,xa.end_lineno] if xa else None,'verifier_lines':[xb.lineno,xb.end_lineno] if xb else None,'producer_sha256':hashlib.sha256('\n'.join(ra).encode()).hexdigest() if xa else None,'verifier_sha256':hashlib.sha256('\n'.join(rb).encode()).hexdigest() if xb else None,'identical_lines':ra==rb,'diff_line_count':len(ud)})
            if ud: unified.extend(ud)
    return {"producer":producer,"verifier":verifier,"delta_pp":100*(verifier["rate"]-producer["rate"]),"function_line_comparison":function_pairs,"unified_function_diff":"\n".join(unified),
      "source_sha256":source_map(),
      "code_differences":[
       "RuleSGeo uses safeguarded Newton profile_eta (40 iterations); vrs.RuleS uses bisection (_profile_eta, 80 iterations). Both optimize the same concave 1D mixture likelihood, up to floating-point tolerance.",
       "RuleSGeo's candidate tie selection uses np.argmax(boolean within tolerance); vrs.RuleS uses np.nonzero(...)[0][0]. Both select the first key under ties.",
       "Producer decide(cells, split_seed) constructs default_rng(split_seed) and takes a random 2/8 subset. Verifier split_counts_random uses a shared caller RNG to permute cells, then t mod 8 < 2. Marginal split law matches; realized splits and all later RNG draws differ.",
       "Both include every candidate key 1..6 in d_hat/certification; d_true=6 is used for scoring/reported certified-correct vs certified-other, not removed from candidates. The reported N4 metric is wrong-key certification (key 1), not any-certification.",
       "The APIs have different argument order: producer exact_law_uv(n,t,d), verifier exact_law_uvr(n,d,t). Their callers use the correct order, so both push forward the same full-width exact law; swapping the last two arguments silently changes shape/geometry and is a reproducibility hazard.",
       "The verifier additionally consumes RNG for permutation-test replicates before its rule-S subset; producer rule-S has a separate seed path. The 200-trial records therefore are independent Monte Carlo samples and cannot be compared as paired observations.",
       "Both displayed thresholds use alpha1=alpha2=5e-8 for n=7 index geometry. The production geolib driver builds an index RuleSGeo with budget-derived alpha; recorded N4 comparison uses its rule-S(B) path. No alpha mismatch in these stored N4 records was identified."
      ]}

if __name__ == "__main__":
    result=compare(); here=Path(__file__).resolve().parent
    (here/'SOURCE_DIFF.md').write_text('# Function-level source diff\n\nThe complete unified diff below compares same-named functions from the producer `RuleSGeo` and verifier `RuleS` classes, then same-named top-level driver functions. Function line ranges, source hashes, and diff-line counts are recorded in `results.json`.\n\n```diff\n'+result['unified_function_diff']+'\n```\n')
    out=here/'results.json'
    if out.exists():
        data=json.loads(out.read_text()); data['legacy'].update({k:v for k,v in result.items() if k!='unified_function_diff'}); data['sha256_scripts']['research/r8_followup/reconcile_f1b_geoalpine/reconcile_diff.py']=sha(Path(__file__)); out.write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='unified_function_diff'},indent=2))
