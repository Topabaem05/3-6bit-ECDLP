OPENQASM 3.0;
include "stdgates.inc";
bit[4] ca;
bit[4] cb;
qubit[1] q;
ca[0] = measure q[0];
x q[0];
