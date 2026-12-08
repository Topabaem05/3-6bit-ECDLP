OPENQASM 3.0;
include "stdgates.inc";
// R6 campaign v4.4 calibration PRE-JOB probe PRE_Q23 (spec_plus calibrated circuit, converted to physical qubits)
// q[0..4] -> $2,$3,$4,$16,$23; expected record all zero (cell 0), noiseless P(cell 0) = 1; NOT part of the campaign
bit[4] ca;
bit[4] cb;
// PRE_Q23 (control-only readout): the spec_plus echo core on q[3] ($16) and q[4] ($23), then the PARITY of the two qubits is
// transferred onto the control q[1] ($3) by CNOT(q4->q3), CNOT(q3->q1); only the control is measured (hardened audit: measure on control only).
// Ideal record: all zero.
sx $16;
barrier $16;
sx $23;
barrier $23;
cz $16, $23;
barrier $16, $23;
cz $16, $23;
barrier $16, $23;
sx $16;
barrier $16;
sx $16;
barrier $16;
sx $16;
barrier $16;
sx $23;
barrier $23;
sx $23;
barrier $23;
sx $23;
barrier $23;
sx $23;
barrier $23;
sx $23;
barrier $23;
sx $23;
barrier $23;
sx $23;
barrier $23;
rz(1.5707963267948966) $16;
sx $16;
barrier $16;
rz(1.5707963267948966) $16;
cz $23, $16;
barrier $23, $16;
rz(1.5707963267948966) $16;
sx $16;
barrier $16;
rz(1.5707963267948966) $16;
rz(1.5707963267948966) $3;
sx $3;
barrier $3;
rz(1.5707963267948966) $3;
cz $16, $3;
barrier $16, $3;
rz(1.5707963267948966) $3;
sx $3;
barrier $3;
rz(1.5707963267948966) $3;
barrier $2, $3, $4, $16, $23;
measure $3 -> ca[0];
