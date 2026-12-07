#!/bin/sh
. "$(dirname "$0")/env.sh"
cd $MA/$PK/guide/ref && mkdir -p ../out ../logs
rm -rf $S/g_*
( $P -I -B selftest_offline.py --ws $S/g_ws_off_r1 --out ../out/rerun_selftest_offline_r1.json > ../logs/rerun_selftest_offline_r1.log 2>&1; echo "offline r1 rc=$?" ) &
( $P -I -B selftest_offline.py --ws $S/g_ws_off_v41 --config-template ../v41_rehearsal_config.json --out ../out/rerun_selftest_offline_v41.json > ../logs/rerun_selftest_offline_v41.log 2>&1; echo "offline v41 rc=$?" ) &
( $P -I -B selftest_stub_runtime.py --ws $S/g_ws_stub_r1 --stub $S/g_stub_r1 --out ../out/rerun_selftest_stub_r1.json > ../logs/rerun_selftest_stub_r1.log 2>&1; echo "stub r1 rc=$?" ) &
( $P -I -B selftest_stub_runtime.py --ws $S/g_ws_stub_v41 --stub $S/g_stub_v41 --config-template ../v41_rehearsal_config.json --out ../out/rerun_selftest_stub_v41.json > ../logs/rerun_selftest_stub_v41.log 2>&1; echo "stub v41 rc=$?" ) &
wait
