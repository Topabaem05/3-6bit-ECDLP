OPENQASM 3.0;
include "stdgates.inc";
// R6/W7 campaign v3 MCM readout calibration CAL1: control qubit only; per cycle x; measure -> c; if (c) x (reset). 8 cycles, records ca[0..3], cb[0..3].
bit[4] ca;
bit[4] cb;
x $3;
measure $3 -> ca[0];
if (ca[0] == true) {
  x $3;
}
x $3;
measure $3 -> ca[1];
if (ca[1] == true) {
  x $3;
}
x $3;
measure $3 -> ca[2];
if (ca[2] == true) {
  x $3;
}
x $3;
measure $3 -> ca[3];
if (ca[3] == true) {
  x $3;
}
x $3;
measure $3 -> cb[0];
if (cb[0] == true) {
  x $3;
}
x $3;
measure $3 -> cb[1];
if (cb[1] == true) {
  x $3;
}
x $3;
measure $3 -> cb[2];
if (cb[2] == true) {
  x $3;
}
x $3;
measure $3 -> cb[3];
if (cb[3] == true) {
  x $3;
}
