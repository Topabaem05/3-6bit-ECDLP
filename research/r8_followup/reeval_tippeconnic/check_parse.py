# check_parse.py — confirms parsing against printed tables and BitArray vs counts JSON (own code)
import sys, json, collections
sys.path.insert(0, sys.argv[1])
from load_data import load_counts_grid, load_bitarray_keys
from math import gcd
f5, f6, fba = sys.argv[2], sys.argv[3], sys.argv[4]
G5, m5 = load_counts_grid(f5, 5)
print("5bit total", G5.sum(), m5)
printed5 = [((8,11),63),((12,9),58),((0,3),54),((1,9),54),((28,1),53),((0,11),53),((8,9),53),((8,3),53),((11,3),41),((25,1),32)]
print("5bit printed check", [(c, n, int(G5[c])) for c, n in printed5])
G6, m6 = load_counts_grid(f6, 6)
print("6bit total", G6.sum(), m6)
printed6 = [((6,5),17),((5,39),16),((38,53),16),((50,7),16),((36,55),15),((54,39),15),((39,59),14),((54,33),14),((38,5),14),((38,39),14),((6,45),13),((32,19),13),((2,35),13)]
print("6bit printed check", [(c, n, int(G6[c])) for c, n in printed6])
keys, shape, nb = load_bitarray_keys(fba)
cnt = collections.Counter(keys)
d6 = json.load(open(f6))["counts"]
print("bitarray shape", shape, nb, "nshots", len(keys), "distinct", len(cnt), "matches counts JSON:", dict(cnt) == {k: v for k, v in d6.items() if v})
