"""xc5_rerun.py -- replicate one campaign point with a new seed (drive_0.003_x1.5 differed from the producer by z = -2.7).
Writes out/camp_rep/<scenario>_rep2.json."""
import hashlib, json, os, sys
sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
import numpy as np
import xccamp as CP, xccirc as XC
name, T = sys.argv[1], int(sys.argv[2])
c, _ = XC.campaign(); rs, KG = CP.load_rules(c)
z = np.load(os.path.join(HERE, "out", "laws", name + ".npz")); L = {k: z[k] / z[k].sum() for k in z.files}
seed = int(hashlib.sha256(("r9-crosstalk-checker-rep2:" + name).encode()).hexdigest()[:15], 16)
s = CP.summarize(CP.run(c, rs, KG, L, T, seed)); s.update(scenario=name, seed=seed)
os.makedirs(os.path.join(HERE, "out", "camp_rep"), exist_ok=True)
json.dump(s, open(os.path.join(HERE, "out", "camp_rep", name + "_rep2.json"), "w"), indent=1, default=float)
print(name, s["T"], s["n_success"], s["P_success"], s["wilson95"], s["stop_A"], s["invalid_B_after_runb"])
