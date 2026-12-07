"""f4_e2e.py -- w14 / PART freeze: the COMPLETE Korean-guide procedure end to end on the FROZEN campaign v4.2.

This is a thin wrapper around the w14 PART integrate harness (integrate/i3_e2e.py + i3_suite.py, read-only, imported
with bytecode writing off): it replaces the harness's registration path (the DRAFT) by the frozen registration
w14_campaign_v4_2/campaign_v4_2.json and runs the same phases on throw-away RE-BLINDED instances of it (pinned
reblind_v4x.py + derive_check.py), with the chain's STUB IBM runtime; Job A / Job B returns are drawn from the exact
dmsim laws of the submitted circuits (integrate/tools/stub_law.py; the law is recognised from the circuit, never from a
sealed map).  Nothing is submitted to IBM; no credential; no IBM account call.  Everything is written under --base
(outside the repository) and --out; no file ID, no key, no ID -> key pairing in any output.

  $PY -I -B f4_e2e.py --phase honest --setting K-median --reps 1 --base <scratch> --out <scratch>/h.json
  $PY -I -B f4_e2e.py --phase suite --only B01,B02 --base <scratch> --out <scratch>/s1.json
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
INTEG = os.path.join(W14, "integrate")
FROZEN = os.path.join(W14, "campaign_v4_2.json")
FROZEN_SHA = open(os.path.join(W14, "campaign_v4_2.sha256")).read().split()[0]
sys.path.insert(0, INTEG)
import i3_e2e as M  # noqa: E402  (integrate harness; module attribute DRAFT is the registration it drives)


def main(argv=None):
    if M.sha_f(FROZEN) != FROZEN_SHA:
        raise SystemExit("REFUSED: campaign_v4_2.json differs from campaign_v4_2.sha256")
    M.DRAFT = FROZEN                 # every harness function reads the module global at call time
    return M.main(argv)


if __name__ == "__main__":
    sys.exit(main())
