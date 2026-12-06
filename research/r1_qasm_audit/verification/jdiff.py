import json, sys, math
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
diffs = []
def walk(x, y, p=""):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in set(x) | set(y):
            if k not in x or k not in y:
                diffs.append((p + "/" + str(k), "missing", k in x, k in y)); continue
            walk(x[k], y[k], p + "/" + str(k))
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y): diffs.append((p, "len", len(x), len(y))); return
        for i, (u, v) in enumerate(zip(x, y)): walk(u, v, p + f"[{i}]")
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
        if not (x == y or (abs(x - y) <= 1e-9 * max(1, abs(x), abs(y)))):
            diffs.append((p, x, y))
    else:
        if x != y: diffs.append((p, str(x)[:80], str(y)[:80]))
walk(a, b)
ign = [s for s in sys.argv[3:]]
diffs = [d for d in diffs if not any(s in d[0] for s in ign)]
print(len(diffs), "differences")
for d in diffs[:40]: print(d)
