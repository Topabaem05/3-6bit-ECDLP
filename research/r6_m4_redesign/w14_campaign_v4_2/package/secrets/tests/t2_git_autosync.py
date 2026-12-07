"""t2_git_autosync.py -- does autosync-style 'git add -A' + push pick up the sealed files?  (w12 secrets)

Every scenario builds a SCRATCH repository outside the real one (GIT_CEILING_DIRECTORIES, own HOME, no system/global
config) with a local bare repository as "origin", copies tools/autosync.sh byte for byte (sha256 checked), runs
reblind.py prepare inside it, then runs the copied autosync.sh "once" (exclude_unwanted, git add -A, commit, push) and
lists what reached origin/main.  The real repository is never touched by git.

  S1 nested_only        the sealed root's .gitignore '*' written by reblind.py; root .gitignore WITHOUT the new line
  S2 root_rule_only     root .gitignore WITH '/research/r6_m4_redesign/hw_sealed/'; nested .gitignore files deleted
  S3 both               both rules
  S4 neither            negative control: no rule at all -> the sealed files ARE pushed (the test can see a leak)
  S5 second_sync        S1 plus a new file and a modified file in the sealed directory, autosync again
  G1 tracked_guard      a file under the sealed root is already tracked -> prepare --git-check require refuses
  G2 bad_gitignore      the sealed root has a .gitignore without '*' -> prepare refuses (never overwrites it)
  L1 force_add          honest limit: 'git add -f' stages a sealed file (no ignore rule can stop a forced add)
Output: ../out/t2_git_autosync.json (counts only)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t2_git_autosync.py
"""
import json
import os
import shutil
import stat
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

AUTOSYNC = os.path.join(C.REPO, "tools", "autosync.sh")
ROOT_GITIGNORE = os.path.join(C.REPO, ".gitignore")
CFG = json.load(open(C.CONFIG))
LINE = CFG["gitignore_line_proposed"]
SEALED_REL = "research/r6_m4_redesign/hw_sealed"
PUBLIC_REL = "research/r6_m4_redesign/hw_public"
GIT = shutil.which("git")


def env_for(base):
    home = os.path.join(base, "home")
    os.makedirs(home, exist_ok=True)
    gcfg = os.path.join(home, ".gitconfig")
    with open(gcfg, "w") as fh:
        fh.write("[user]\n\tname = w12-test\n\temail = w12-test@example.invalid\n[init]\n\tdefaultBranch = main\n"
                 "[commit]\n\tgpgsign = false\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=home, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=gcfg, GIT_TERMINAL_PROMPT="0",
               GIT_CEILING_DIRECTORIES=os.path.dirname(base), LC_ALL="C")
    return env


def git(args, cwd, env, check=True):
    r = C.run([GIT] + args, cwd=cwd, env=env, timeout=120)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {r.stderr[-300:]}")
    return r


def make_repo(base, root_rule):
    env = env_for(base)
    origin = os.path.join(base, "origin.git")
    work = os.path.join(base, "work")
    os.makedirs(work)
    git(["init", "-q", "--bare", "-b", "main", origin], base, env)
    git(["init", "-q", "-b", "main"], work, env)
    git(["remote", "add", "origin", origin], work, env)
    top = git(["rev-parse", "--show-toplevel"], work, env).stdout.strip()
    assert os.path.realpath(top) == os.path.realpath(work), "scratch repository must be its own top level"
    os.makedirs(os.path.join(work, "tools"))
    shutil.copy2(AUTOSYNC, os.path.join(work, "tools", "autosync.sh"))
    os.chmod(os.path.join(work, "tools", "autosync.sh"), 0o755)
    gi = open(ROOT_GITIGNORE).read()
    if root_rule:
        gi = gi.rstrip("\n") + "\n# sealed material of hardware runs (w12_hw_package/secrets)\n" + LINE + "\n"
    with open(os.path.join(work, ".gitignore"), "w") as fh:
        fh.write(gi)
    os.makedirs(os.path.join(work, "research", "r6_m4_redesign"))
    with open(os.path.join(work, "research", "r6_m4_redesign", "README.md"), "w") as fh:
        fh.write("scratch\n")
    r = autosync(work, env, "initial")
    return work, origin, env, r


def autosync(work, env, msg):
    r = C.run(["bash", os.path.join(work, "tools", "autosync.sh"), "once", msg], cwd=work, env=env, timeout=300)
    return r.returncode


def pushed(origin, env):
    r = git(["--git-dir", origin, "ls-tree", "-r", "--name-only", "main"], os.path.dirname(origin), env, check=False)
    return [x for x in r.stdout.splitlines() if x]


def prepare_in(work, env, label, git_check="require"):
    return C.prepare(os.path.join(work, SEALED_REL), os.path.join(work, PUBLIC_REL), label, git_check=git_check,
                     env=env)


def sealed_files(work):
    return [os.path.relpath(p, work) for p in C.tree_files(os.path.join(work, SEALED_REL))]


def scenario(name, root_rule, nested, extra_sync=False):
    base = os.path.join(TMP, name)
    os.makedirs(base)
    work, origin, env, rc0 = make_repo(base, root_rule)
    rc, out = prepare_in(work, env, "run1")
    if not nested:
        for d in (os.path.join(work, SEALED_REL), os.path.join(work, SEALED_REL, "run1")):
            gi = os.path.join(d, ".gitignore")
            if os.path.exists(gi):
                os.remove(gi)
    files_sealed = sealed_files(work)
    n_ignored = 0
    for f in files_sealed:
        n_ignored += git(["check-ignore", "-q", "--", f], work, env, check=False).returncode == 0
    st = git(["status", "--porcelain", "--ignored", "--untracked-files=all"], work, env).stdout.splitlines()
    rc1 = autosync(work, env, "after prepare")
    if extra_sync:
        sm = os.path.join(work, SEALED_REL, "run1", "referee", "sealed_map.json")
        os.chmod(sm, 0o600)
        with open(sm, "a") as fh:
            fh.write(" ")
        with open(os.path.join(work, SEALED_REL, "run1", "referee", "notes_new.txt"), "w") as fh:
            fh.write("new sealed note\n")
        files_sealed = sealed_files(work)
        rc1 = autosync(work, env, "second sync")
        n_ignored = sum(git(["check-ignore", "-q", "--", f], work, env, check=False).returncode == 0
                        for f in files_sealed)
        st = git(["status", "--porcelain", "--ignored", "--untracked-files=all"], work, env).stdout.splitlines()
    tree = pushed(origin, env)
    n_sealed_pushed = sum(x.startswith(SEALED_REL + "/") for x in tree)
    n_public_pushed = sum(x.startswith(PUBLIC_REL + "/run1/") for x in tree)
    return dict(prepare_rc=rc, prepare_ok=bool(out.get("ok")), git_check=out.get("git_check"),
                autosync_rc=[rc0, rc1], n_sealed_files_on_disk=len(files_sealed),
                n_sealed_ignored_by_check_ignore=n_ignored,
                n_sealed_in_status_as_ignored=sum(x.startswith("!! " + SEALED_REL) for x in st),
                n_sealed_in_status_as_untracked=sum(x.startswith("?? " + SEALED_REL) for x in st),
                n_files_pushed=len(tree), n_sealed_pushed=n_sealed_pushed, n_public_pushed=n_public_pushed)


t0 = time.time()
TMP = C.scratch("w12s_t2_")
res = dict(autosync_sha256=C.sha256_file(AUTOSYNC), gitignore_line=LINE)
try:
    res["S1_nested_only"] = scenario("S1", root_rule=False, nested=True)
    res["S2_root_rule_only"] = scenario("S2", root_rule=True, nested=False)
    res["S3_both"] = scenario("S3", root_rule=True, nested=True)
    res["S4_neither_negative_control"] = scenario("S4", root_rule=False, nested=False)
    res["S5_second_sync"] = scenario("S5", root_rule=False, nested=True, extra_sync=True)
    # G1: a tracked file under the sealed root
    base = os.path.join(TMP, "G1")
    os.makedirs(base)
    work, origin, env, _ = make_repo(base, root_rule=False)
    os.makedirs(os.path.join(work, SEALED_REL))
    with open(os.path.join(work, SEALED_REL, "old_map.json"), "w") as fh:
        fh.write("{}\n")
    git(["add", "-f", os.path.join(SEALED_REL, "old_map.json")], work, env)
    git(["commit", "-q", "-m", "tracked sealed file"], work, env)
    rc, out = prepare_in(work, env, "run1")
    res["G1_tracked_guard"] = dict(prepare_rc=rc, refused=rc == 2, error_mentions_tracked="TRACKED" in out.get("error", ""),
                                   run_dir_created=os.path.exists(os.path.join(work, SEALED_REL, "run1")),
                                   public_dir_created=os.path.exists(os.path.join(work, PUBLIC_REL, "run1")))
    # G2: a sealed-root .gitignore without '*'
    base = os.path.join(TMP, "G2")
    os.makedirs(base)
    work, origin, env, _ = make_repo(base, root_rule=False)
    os.makedirs(os.path.join(work, SEALED_REL))
    with open(os.path.join(work, SEALED_REL, ".gitignore"), "w") as fh:
        fh.write("*.tmp\n")
    rc, out = prepare_in(work, env, "run1")
    res["G2_bad_gitignore"] = dict(prepare_rc=rc, refused=rc == 2,
                                   gitignore_unchanged=open(os.path.join(work, SEALED_REL, ".gitignore")).read() == "*.tmp\n",
                                   run_dir_created=os.path.exists(os.path.join(work, SEALED_REL, "run1")))
    # L1: forced add (documented limit)
    base = os.path.join(TMP, "L1")
    os.makedirs(base)
    work, origin, env, _ = make_repo(base, root_rule=True)
    rc, out = prepare_in(work, env, "run1")
    f = os.path.join(SEALED_REL, "run1", "referee", "sealed_map.json")
    git(["add", "-f", f], work, env)
    staged = git(["diff", "--cached", "--name-only"], work, env).stdout.split()
    res["L1_force_add_honest_limit"] = dict(prepare_ok=bool(out.get("ok")), forced_file_staged=f in staged,
                                            note="git add -f bypasses every ignore rule; reblind.py checks 'git "
                                                 "ls-files' (nothing tracked) at prepare time only")
finally:
    shutil.rmtree(TMP, ignore_errors=True)

ok_scen = ("S1_nested_only", "S2_root_rule_only", "S3_both", "S5_second_sync")
checks = {f"{k}_no_sealed_pushed": res[k]["prepare_ok"] and res[k]["n_sealed_pushed"] == 0 and
          res[k]["n_public_pushed"] >= 6 and res[k]["n_sealed_ignored_by_check_ignore"] == res[k]["n_sealed_files_on_disk"]
          and res[k]["autosync_rc"] == [0, 0] for k in ok_scen}
checks["S4_negative_control_detects_leak"] = res["S4_neither_negative_control"]["n_sealed_pushed"] > 0 and \
    res["S4_neither_negative_control"]["n_sealed_pushed"] == res["S4_neither_negative_control"]["n_sealed_files_on_disk"]
checks["G1_tracked_refused"] = res["G1_tracked_guard"]["refused"] and res["G1_tracked_guard"]["error_mentions_tracked"] and \
    not res["G1_tracked_guard"]["run_dir_created"] and not res["G1_tracked_guard"]["public_dir_created"]
checks["G2_bad_gitignore_refused"] = res["G2_bad_gitignore"]["refused"] and res["G2_bad_gitignore"]["gitignore_unchanged"] \
    and not res["G2_bad_gitignore"]["run_dir_created"]
checks["autosync_copy_is_verbatim"] = res["autosync_sha256"] == "ef58f6191f9ed3702f1fe06d4e8ca9b016a004e0a3e435ccc51c0922e7789eb9"
res["checks"] = checks
res["all_ok"] = all(checks.values())
res["sec"] = round(time.time() - t0, 1)
C.dumpj(res, "t2_git_autosync.json")
print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "git_check"})
                  for k, v in res.items()}, indent=1)[:4000])
print("ALL_OK", res["all_ok"], "sec", res["sec"])
