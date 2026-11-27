#!/bin/bash
# Run 04: three chained SkillOpt steps with diagnostic feedback, one edit per step and a
# 2500-character Skill cap, gate off. The selection rollouts (initial Skill, then each step's
# Skill, on strat-00..07 x 2) are the only validation. A rerun skips finished trials.
#   bash rsi/run-04.sh      (KIT_PYTHON, PENGUIN_PREFIX, private/llm.key as in the README)
set -u
B=$(cd "$(dirname "$0")/.." && pwd)
cd $B
export EVAL_BUDGET=10 ROLLOUT_REPEATS=2 FEEDBACK=diagnostic MAX_SKILL_CHARS=2500
export SELECT_TARGETS="strat-00 strat-01 strat-02 strat-03 strat-04 strat-05 strat-06 strat-07"
mkdir -p runs
[ -f private/targets/strat-07.npz ] || (cd kit && $KIT_PYTHON -W ignore make_targets.py strat)
if ! curl -s --noproxy '*' -m 5 -o /dev/null http://127.0.0.1:18765/; then
  (cd kit && setsid nohup $KIT_PYTHON -W ignore eval_server.py > ../runs/eval_server.log 2>&1 < /dev/null &)
  sleep 5
fi
O=runs/skillopt/run-04
if [ ! -f $O/summary.json ]; then
  PYTHONUNBUFFERED=1 PYTHONPATH=external/SkillOpt envs/skillopt/bin/python rsi/run_skillopt.py \
    --config rsi/configs/run-04.yaml >> runs/skillopt-run-04.log 2>&1
fi
if [ ! -f $O/summary.json ]; then
  echo "SkillOpt did not finish, see runs/skillopt-run-04.log" >&2
  exit 1
fi
for s in 1 2 3; do
  [ -f $O/steps/step_000$s/candidate_skill.md ] && cp $O/steps/step_000$s/candidate_skill.md skills/run04-step$s.md
done
date -Is > runs/run-04-FINISHED
