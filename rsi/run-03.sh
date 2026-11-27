#!/bin/bash
# Run 03 end to end. Three chained SkillOpt steps at 10 forward-model evaluations per trial,
# gated on the 8 stratified selection targets (each attempted twice). Afterwards the initial
# Skill and the candidate of every step run on the 12 validation targets x 3 and on real
# GD-1 x 5, whatever the gate decided, so the step-by-step curve is measured directly.
# A rerun skips every trial that already has a result.
#   bash rsi/run-03.sh      (KIT_PYTHON, PENGUIN_PREFIX, private/llm.key as in the README)
set -u
B=$(cd "$(dirname "$0")/.." && pwd)
cd $B
export EVAL_BUDGET=10 ROLLOUT_REPEATS=2
export SELECT_TARGETS="strat-00 strat-01 strat-02 strat-03 strat-04 strat-05 strat-06 strat-07"
mkdir -p runs
[ -f private/targets/strat-07.npz ] || (cd kit && $KIT_PYTHON -W ignore make_targets.py strat)
if ! curl -s --noproxy '*' -m 5 -o /dev/null http://127.0.0.1:18765/; then
  (cd kit && setsid nohup $KIT_PYTHON -W ignore eval_server.py > ../runs/eval_server.log 2>&1 < /dev/null &)
  sleep 5
fi
O=runs/skillopt/run-03
if [ ! -f $O/summary.json ]; then
  PYTHONPATH=external/SkillOpt envs/skillopt/bin/python rsi/run_skillopt.py --config rsi/configs/run-03.yaml \
    >> runs/skillopt-run-03.log 2>&1
fi
if [ ! -f $O/summary.json ]; then
  echo "SkillOpt did not finish, see runs/skillopt-run-03.log" >&2
  exit 1
fi
SKILLS="initial"
for s in 1 2 3; do
  if [ -f $O/steps/step_000$s/candidate_skill.md ]; then
    cp $O/steps/step_000$s/candidate_skill.md skills/run03-step$s.md
    SKILLS="$SKILLS run03-step$s"
  fi
done
bash agent/run_validation.sh val04 10 3 $SKILLS
for skill in $SKILLS; do for r in 1 2 3 4 5; do echo "$skill $r"; done; done > runs/real04-jobs.txt
xargs -P ${PARALLEL:-9} -L 1 bash -c 'bash '$B'/agent/run_agent.sh '$B'/runs/real04/$0/r$1 gd1-real '$B'/skills/$0.md 10 > '$B'/runs/real04-$0-r$1.log 2>&1' \
  < runs/real04-jobs.txt
date -Is > runs/run-03-FINISHED
