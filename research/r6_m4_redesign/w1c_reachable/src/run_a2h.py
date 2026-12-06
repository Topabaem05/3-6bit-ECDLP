import sys, os, json, subprocess, time
sys.path.insert(0, '/Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable/src')
import s1_search as S
os.chdir('/Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable')
todo = []
for m in (3, 4):
    for lay in ("T5", "path5"):
        for rq in S.orbit_reps(lay):
            rec = S.load(m, 2, lay, rq)
            if S.best_sol(rec) is None:
                todo.append((m, lay, ''.join(map(str, rq))))
print("a2 cases without a solution:", todo, flush=True)
t0 = time.time()
for m, lay, rqs in todo:
    left = 900 - (time.time() - t0)
    if left < 30:
        print("cap reached; inconclusive:", m, lay, rqs, flush=True)
        continue
    env = dict(os.environ, W1C_THREADS="8", W1C_TLIM=str(int(min(300, left / 2))))
    try:
        subprocess.run(["/Users/topamini/code/양자연구/.venv/bin/python", "-I", "-u", "src/s1_search.py", str(m), "2", lay, "a2h", rqs],
                       env=env, timeout=left, check=False)
    except subprocess.TimeoutExpired:
        print("timeout; inconclusive:", m, lay, rqs, flush=True)
print("a2h done, elapsed", time.time() - t0, flush=True)
