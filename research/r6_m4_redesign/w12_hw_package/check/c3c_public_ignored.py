"""c3c_public_ignored.py -- check PART: what happens when the PUBLIC directory of the re-blinding run is git-ignored
(e.g. a leftover '*' .gitignore, which c3 case T2 shows a refused prepare can leave behind)?

Run: python -I -B c3c_public_ignored.py <c3_scratch_dir> <out_json>
Uses the scratch repository and bare origin that c3 built (<c3_scratch_dir>/r1).  git runs only there.
Output: return code, the git-check report fields, and the number of public files of this run in the remote.
"""
import json
import os
import subprocess
import sys

C3, OUT = (os.path.abspath(x) for x in sys.argv[1:3])
SR, ORIGIN = os.path.join(C3, "r1", "repo"), os.path.join(C3, "r1", "origin.git")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
ENV = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=os.path.join(C3, "home"), GIT_CEILING_DIRECTORIES=C3,
           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="chk",
           GIT_AUTHOR_EMAIL="chk@invalid", GIT_COMMITTER_NAME="chk", GIT_COMMITTER_EMAIL="chk@invalid",
           TMPDIR=os.path.join(C3, "tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True)
label = "chk-pubignored-2"
pub_root = os.path.join(SR, "research", "r6_m4_redesign", "hw_public")
os.makedirs(pub_root, exist_ok=True)
open(os.path.join(pub_root, ".gitignore"), "w").write("*\n")
r = subprocess.run([PY, "-I", "-B", "research/r6_m4_redesign/w12_hw_package/secrets/reblind.py", "prepare",
                    "--blinding", "analyst-blinded", "--run-label", label, "--leakscan", "off"],
                   cwd=SR, env=ENV, capture_output=True, text=True)
try:
    o = json.loads(r.stdout[r.stdout.index("{"):])
except ValueError:
    o = {}
s = subprocess.run(["/bin/bash", "tools/autosync.sh", "once", "chk"], cwd=SR, env=ENV, capture_output=True, text=True)
ls = subprocess.run(["git", "--git-dir", ORIGIN, "ls-tree", "-r", "--name-only", "main"], env=ENV,
                    capture_output=True, text=True).stdout.split("\n")
res = dict(prepare_rc=r.returncode, prepare_ok=o.get("ok"), git_check=o.get("git_check"), autosync_rc=s.returncode,
           public_files_of_this_run_on_disk=len(os.listdir(os.path.join(pub_root, label))) if o.get("ok") else 0,
           public_files_of_this_run_in_remote=sum(1 for p in ls if f"hw_public/{label}/" in p))
res["finding"] = (res["prepare_ok"] is True and res["public_files_of_this_run_in_remote"] == 0)
res["note"] = ("prepare reports public_dir_ignored but does not refuse; the commitment is then never pushed, so the "
               "pre-run publication silently fails unless the user checks the remote (secrets COMMANDS 2.1 asks "
               "for that manual check)")
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
