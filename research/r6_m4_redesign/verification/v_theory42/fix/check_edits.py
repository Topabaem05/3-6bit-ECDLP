import sys, json, hashlib
sys.path.insert(0, '.')
from edits_part5 import E
DOC = '/Users/topamini/code/양자연구/research/r6_m4_redesign/w14_campaign_v4_2/theory/THEOREM_v4_2.md'
raw = open(DOC, 'rb').read()
assert hashlib.sha256(raw).hexdigest().startswith('2c9eb27e'), 'target hash changed'
doc = raw.decode('utf-8')
spans, bad = [], []
for i, ed in enumerate(E):
    n = doc.count(ed['old_text'])
    if n != 1:
        bad.append((i, n, ed['old_text'][:80]))
        continue
    s = doc.index(ed['old_text']); spans.append((s, s + len(ed['old_text']), i))
spans.sort()
ovl = [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
print('edits', len(E), 'bad', bad, 'overlaps', ovl)
if bad or ovl: sys.exit(1)
out = doc
for s, t, i in sorted(spans, reverse=True):
    out = out[:s] + E[i]['new_text'] + out[t:]
open('THEOREM_v4_2.patched.md', 'w', encoding='utf-8').write(out)
json.dump(E, open('edits.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
# table sanity: every table row keeps its column count
def cols(l): return l.count('|')
lines = out.split('\n'); issues = []
for k, l in enumerate(lines):
    if l.startswith('|') and k > 0 and lines[k-1].startswith('|') and cols(l) != cols(lines[k-1]) and not set(lines[k-1]) <= set('|:- '):
        issues.append((k + 1, cols(lines[k-1]), cols(l), l[:70]))
print('table column mismatches', issues[:10])
print('patched lines', len(lines), 'sha', hashlib.sha256(out.encode()).hexdigest()[:16])
