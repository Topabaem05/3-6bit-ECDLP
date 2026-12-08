"""SPEC+ measurement-window relaxation extension of the read-only BranchDM baseline."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'research/r1_qasm_audit'))
import dmsim

class SpecPlusBranchDM(dmsim.BranchDM):
    """Apply T1/T2 during readout and support physical id gates in probe QASM."""
    def measure(self,q,b):
        # The readout result is acquired over the full measurement window. Apply
        # relaxation before the projective split so T1 can change the recorded
        # outcome as well as the post-measurement state.
        if self.nz.relax_on and self.nz.t_meas>0:
            self.flush(q)
            self.R=self._apply1(self.R,self.relax(self.nz.t_meas),q)
        super().measure(q,b)
        return self

    def run_ops(self,ops):
        """Run dmsim ops plus ('id', q, duration, zz_phase) physical idle ops."""
        for op in ops:
            k=op[0]
            if k=='id':
                q=int(op[1]); duration=float(op[2]) if len(op)>2 else self.nz.t1q
                phase=float(op[3]) if len(op)>3 else 0.0
                self.flush(q)
                t0=self.time[q]
                self.idle_to(q,t0+duration)
                self.flush(q)
                if phase:
                    # exp(-i phase Z_q Z_0 / 2), the integrated spectator ZZ
                    # Hamiltonian during this physical idle interval.
                    diag=np.ones(32,dtype=complex)
                    for basis in range(32):
                        za=1-2*((basis>>q)&1); zb=1-2*(basis&1)
                        diag[basis]=np.exp(-.5j*phase*za*zb)
                    self.full_unitary(np.diag(diag))
                continue
            if k=='cz': self.cz(op[1],op[2])
            elif k in ('rz','sx','x'): self.gate1(op)
            elif k=='measure': self.measure(op[1],dmsim.bitpos(op[2]))
            elif k=='if': self.cond(dmsim.bitpos(op[1]),op[2])
            else: raise ValueError(op)
        for q in range(dmsim.N): self.flush(q)
        return self

def spec_plus_delta_probability(p_excited,T1,t_meas):
    """Extra excited-state loss during readout, conditional on |1> at window start."""
    import math
    if T1 is None or T1<=0: return 0.0
    return p_excited*(1-math.exp(-t_meas/T1))
