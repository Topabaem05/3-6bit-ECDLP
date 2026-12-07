OPENQASM 3.0;
include "stdgates.inc";
// R6 campaign v4.1 CALIBRATION PRE-JOB circuit CALT: control qubit $3.
// cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset).  p = 10101010 (ca[0..3], cb[0..3]); expected noiseless cell x = 16u+v = 85.
bit[4] ca;
bit[4] cb;
x $3;
measure $3 -> ca[0];
if (ca[0] == true) {
  x $3;
}
measure $3 -> ca[1];
if (ca[1] == true) {
  x $3;
}
x $3;
measure $3 -> ca[2];
if (ca[2] == true) {
  x $3;
}
measure $3 -> ca[3];
if (ca[3] == true) {
  x $3;
}
x $3;
measure $3 -> cb[0];
if (cb[0] == true) {
  x $3;
}
measure $3 -> cb[1];
if (cb[1] == true) {
  x $3;
}
x $3;
measure $3 -> cb[2];
if (cb[2] == true) {
  x $3;
}
measure $3 -> cb[3];
if (cb[3] == true) {
  x $3;
}
