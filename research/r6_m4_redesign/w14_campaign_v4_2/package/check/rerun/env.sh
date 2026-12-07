# shared settings of the w13 package check reruns (sourced by run_*.sh).  S = scratch outside the repository.
S=${W13CHK:-/private/tmp/claude-501/s/460337186513/scratchpad/w13chk}
P=/Users/topamini/code/양자연구/.venv/bin/python
MA=$S/mirrorA/research/r6_m4_redesign          # mirror for the parts' own tests (c6)
MB=$S/mirrorB/research/r6_m4_redesign          # mirror for the guide dry run and tampers (c4, c4b)
PK=w13_campaign_v4_1/package
export OMP_NUM_THREADS=1 TMPDIR=$S/tmp
mkdir -p $TMPDIR
