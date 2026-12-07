OPENQASM 3.0;
include "stdgates.inc";
bit[4] ca;
bit[4] cb;
qubit[1] q;
ca[0] = measure q[0];
if (ca[0]) {
  x q[0];
}
x q[0];
ca[1] = measure q[0];
if (ca[1]) {
  x q[0];
}
x q[0];
ca[2] = measure q[0];
if (ca[2]) {
  x q[0];
}
x q[0];
ca[3] = measure q[0];
if (ca[3]) {
  x q[0];
}
x q[0];
cb[0] = measure q[0];
if (cb[0]) {
  x q[0];
}
cb[1] = measure q[0];
if (cb[1]) {
  x q[0];
}
cb[2] = measure q[0];
if (cb[2]) {
  x q[0];
}
cb[3] = measure q[0];
if (cb[3]) {
  x q[0];
}
