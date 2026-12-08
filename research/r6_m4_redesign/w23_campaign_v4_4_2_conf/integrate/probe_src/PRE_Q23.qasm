OPENQASM 3.0;
include "stdgates.inc";
qubit[5] q;
bit[4] ca;
bit[4] cb;
// PRE_Q23 (control-only readout): the spec_plus echo core on q[3] ($16) and q[4] ($23), then the PARITY of the two qubits is
// transferred onto the control q[1] ($3) by CNOT(q4->q3), CNOT(q3->q1); only the control is measured (hardened audit: measure on control only).
// Ideal record: all zero.
sx q[3];
sx q[4];
cz q[3], q[4];
cz q[3], q[4];
sx q[3];
sx q[3];
sx q[3];
sx q[4];
sx q[4];
sx q[4];
sx q[4];
sx q[4];
sx q[4];
sx q[4];
rz(1.5707963267948966) q[3];
sx q[3];
rz(1.5707963267948966) q[3];
cz q[4], q[3];
rz(1.5707963267948966) q[3];
sx q[3];
rz(1.5707963267948966) q[3];
rz(1.5707963267948966) q[1];
sx q[1];
rz(1.5707963267948966) q[1];
cz q[3], q[1];
rz(1.5707963267948966) q[1];
sx q[1];
rz(1.5707963267948966) q[1];
barrier q;
ca[0] = measure q[1];
