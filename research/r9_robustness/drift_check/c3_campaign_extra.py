"""c3_campaign_extra.py -- more campaigns for X_e01_0.5_pubwin_B (fresh seed tag, 4,000 campaigns) to resolve the
difference between the producer's 10/1,000 and the first 2,000 checker campaigns.
Run: OMP_NUM_THREADS=1 python -I -B c3_campaign_extra.py"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chklib as C  # noqa: E402
import c3_campaign as K  # noqa: E402

res = K.run("X_e01_0.5_pubwin_B", 4000, seed_tag="X_e01_0.5_pubwin_B|extra")
C.dumpj(res, os.path.join(C.OUT, "c3x_X_e01_0.5_pubwin_B_more.json"))
print({k: v for k, v in res.items() if k != "raw_wrong_by_key"})
