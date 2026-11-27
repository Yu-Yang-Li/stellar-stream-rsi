#!/bin/bash
# Skills on the 12 validation targets, several repetitions each, interleaved so that all
# Skills run under the same load. A rerun skips trials that already have a result.
#   agent/run_validation.sh <out_name> <budget> <repetitions> <skill> [<skill> ...]
# <skill> names skills/<skill>.md. Trials go to runs/<out_name>/<skill>-b<budget>/<target>/r<N>/.
# PARALLEL sets the number of simultaneous trials (default 9). The evaluation service
# (kit/eval_server.py) must be running.
set -u
B=$(cd "$(dirname "$0")/.." && pwd)
OUT=$B/runs/$1; BUDGET=$2; REPS=$3; shift 3
mkdir -p $OUT
for r in $(seq 1 $REPS); do for i in $(seq -w 0 11); do for arm in "$@"; do
  echo "$arm val-$i $r"
done; done; done > $OUT/jobs.txt
xargs -P ${PARALLEL:-9} -L 1 bash -c 'bash '$B'/agent/run_agent.sh '$OUT'/$0-b'$BUDGET'/$1/r$2 $1 '$B'/skills/$0.md '$BUDGET' > '$OUT'/$0-b'$BUDGET'-$1-r$2.log 2>&1' < $OUT/jobs.txt
date -Is > $OUT/FINISHED
