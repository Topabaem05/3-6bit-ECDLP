"""insert_guard.py -- one-off edit tool (fix_integrity): insert the v4.3 verified-launch guard into every chain R entry
point of the WORK copy, right after the module docstring (and `from __future__` when it follows).  Idempotent."""
import ast
import os
import sys

WORK = sys.argv[1]
REF = os.path.join(WORK, "chain", "guide", "ref")
SEC = os.path.join(WORK, "chain", "secrets")
MARK = "# v4.3 (H-D8 item 2): run only verified bytes"
G_REF = (MARK + "\n"
         "if __name__ == \"__main__\" and \"__r6_verified__\" not in globals():\n"
         "    import os as _os, sys as _sys\n"
         "    _os.execv(_sys.executable, [_sys.executable, \"-I\", \"-B\", _os.path.join(_os.path.dirname(\n"
         "        _os.path.realpath(__file__)), \"verified_run.py\"), _os.path.realpath(__file__)] + _sys.argv[1:])\n")
G_SEC = (MARK + "\n"
         "if __name__ == \"__main__\" and \"__r6_verified__\" not in globals():\n"
         "    import os as _os, sys as _sys\n"
         "    _os.execv(_sys.executable, [_sys.executable, \"-I\", \"-B\", _os.path.join(_os.path.dirname(_os.path.dirname(\n"
         "        _os.path.realpath(__file__))), \"guide\", \"ref\", \"verified_run.py\"), _os.path.realpath(__file__)]\n"
         "              + _sys.argv[1:])\n")
targets = [(os.path.join(REF, f), G_REF) for f in sorted(os.listdir(REF))
           if f.endswith(".py") and f not in ("hwlib.py", "stub_runtime_src.py", "verified_run.py")]
targets += [(os.path.join(SEC, f), G_SEC) for f in ("derive_check.py", "reblind_v4x.py")]
for path, guard in targets:
    src = open(path, encoding="utf-8").read()
    if MARK in src:
        print("already", os.path.basename(path)); continue
    tree = ast.parse(src)
    body = tree.body
    assert isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant), path
    end = body[0].end_lineno
    if len(body) > 1 and isinstance(body[1], ast.ImportFrom) and body[1].module == "__future__":
        end = body[1].end_lineno
    lines = src.splitlines(keepends=True)
    new = "".join(lines[:end]) + guard + "".join(lines[end:])
    ast.parse(new)
    open(path, "w", encoding="utf-8").write(new)
    print("guarded", os.path.relpath(path, WORK), "after line", end)
