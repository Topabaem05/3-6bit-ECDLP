#!/bin/sh
# Compare R1's original outputs with the re-run copies in rerun/ (numeric tolerance 1e-9 relative; 'seconds' ignored)
PY=/Users/topamini/code/양자연구/.venv/bin/python
cd "$(dirname "$0")/.."
for s in s1_parse s2_oracle s3_noiseless s4_blind_ml s5_resources s6_noise s7_claimed_level s8_breakeven s6b_aer_crosscheck; do
  echo "== $s"; $PY -I verification/jdiff.py out_$s.json verification/rerun/out_$s.json seconds
done
$PY -I -c "
import numpy as np
a=np.load('data_noise_P256.npz'); b=np.load('verification/rerun/data_noise_P256.npz')
print('npz files', len(a.files), 'max abs diff', max(float(np.abs(a[k]-b[k]).max()) for k in a.files))
print('noiseless npy max abs diff', float(np.abs(np.load('data_noiseless_P256.npy')-np.load('verification/rerun/data_noiseless_P256.npy')).max()))"
