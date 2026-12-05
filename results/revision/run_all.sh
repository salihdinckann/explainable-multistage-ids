#!/bin/bash
# Runs every revision experiment, one process per run; finished runs are skipped, so it can be restarted safely.
cd /d/bitirme-projesi
L=results/revision/logs
fail=0
go() { python -u src/16_revision_experiments.py "$1" "$2" "$3" > "$L/$1_$2_$3.log" 2>&1 && echo "OK   $1 $2 $3" || { echo "FAIL $1 $2 $3"; fail=1; }; }
for s in 43 44 45 46; do go datasense2025 random $s; done
for s in 42 43 44 45 46; do go datasense2025 time $s; done
for f in 0 1 2 3 4; do go datasense2025 device $f; done
for p in random time; do for s in 42 43 44 45 46; do go iomt2024 $p $s; done; done
for s in 42 43 44; do go ciciot2023 random $s; done
echo "finished, fail=$fail"
exit $fail
