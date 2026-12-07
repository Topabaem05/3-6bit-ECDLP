"""c3c_public_ignored.py -- w13 package check (copy of w12 check c3c): what happens when the PUBLIC directory of the
re-blinding run is git-ignored (e.g. a leftover '*' .gitignore)?  w13 fix 3: prepare must REFUSE (--git-check require)
and leave nothing behind; with --git-check warn it reports warning_public.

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
RB = "research/r6_m4_redesign/w13_campaign_v4_1/package/secrets/reblind.py"
sealed_root = os.path.join(SR, "research", "r6_m4_redesign", "hw_sealed")
before_sealed = sorted(os.listdir(sealed_root)) if os.path.isdir(sealed_root) else []
r = subprocess.run([PY, "-I", "-B", RB, "prepare",
                    "--blinding", "analyst-blinded", "--run-label", label, "--leakscan", "off"],
                   cwd=SR, env=ENV, capture_output=True, text=True)
after_sealed = sorted(os.listdir(sealed_root)) if os.path.isdir(sealed_root) else []
rw = subprocess.run([PY, "-I", "-B", RB, "prepare", "--blinding", "analyst-blinded", "--run-label", label + "-warn",
                     "--leakscan", "off", "--git-check", "warn"], cwd=SR, env=ENV, capture_output=True, text=True)
try:
    ow = json.loads(rw.stdout[rw.stdout.index("{"):])
except ValueError:
    ow = {}
try:
    o = json.loads(r.stdout[r.stdout.index("{"):])
except ValueError:
    o = {}
s = subprocess.run(["/bin/bash", "tools/autosync.sh", "once", "chk"], cwd=SR, env=ENV, capture_output=True, text=True)
ls = subprocess.run(["git", "--git-dir", ORIGIN, "ls-tree", "-r", "--name-only", "main"], env=ENV,
                    capture_output=True, text=True).stdout.split("\n")
res = dict(prepare_rc=r.returncode, prepare_ok=o.get("ok"), git_check=o.get("git_check"), autosync_rc=s.returncode,
           refusal_message=[ln for ln in (r.stdout + r.stderr).splitlines() if "ignored by git" in ln][-1:],
           sealed_root_entries_unchanged=before_sealed == after_sealed,
           public_dir_of_this_run_exists=os.path.exists(os.path.join(pub_root, label)),
           public_files_of_this_run_in_remote=sum(1 for p in ls if f"hw_public/{label}/" in p),
           warn_mode=dict(rc=rw.returncode, ok=ow.get("ok"), public_dir_ignored=(ow.get("git_check") or {}).get(
               "public_dir_ignored"), warning_public=bool((ow.get("git_check") or {}).get("warning_public"))))
res["finding"] = (res["prepare_ok"] is True and res["public_files_of_this_run_in_remote"] == 0)
res["fixed"] = (r.returncode != 0 and not res["prepare_ok"] and res["sealed_root_entries_unchanged"]
                and not res["public_dir_of_this_run_exists"] and res["warn_mode"]["warning_public"])
res["note"] = ("w12: prepare reported public_dir_ignored but did not refuse (commitment never pushed).  w13 fix 3: "
               "--git-check require refuses before anything is written; --git-check warn completes and reports "
               "warning_public")
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
