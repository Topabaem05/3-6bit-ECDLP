import json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import w1b_common as W
from collections import Counter
def power(D,k):
    out=list(range(16))
    for _ in range(k): out=W.compose(D,out)
    return out
for lay in ("T5","path5"):
    cores=json.load(open(f"out/core_{lay}.json"))
    cnt=Counter(); pres=0
    for g in cores["goals"]:
        c=W.reconstruct_core(g); A,D,S=c["A"],c["D"],set(c["S"])
        if set(A[s] for s in S)!=S: continue
        pres+=1
        ADA=W.compose(A,W.compose(D,W.inverse(A)))
        for k in range(1,11):
            if all(ADA[s]==power(D,k)[s] for s in S): cnt[k]+=1
    print(lay, "A preserves S:", pres, "of", len(cores["goals"]), "A D A^-1 = D^k counts:", dict(cnt))
