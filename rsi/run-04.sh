#!/bin/bash
# Run 04 end to end: SkillOpt as in run 03 with diagnostic feedback, one edit per step and a
# 2500-character Skill cap. Afterwards every Skill the gate accepted runs on the 12 validation
# targets x 3 and on real GD-1 x 5; if the gate accepted none, the candidate with the highest
# gate score does, to check the gate. The initial Skill's numbers come from run 03 (val04,
# real04), measured with the same budget and targets. A rerun skips finished trials.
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
STEPS=$(python3 - $O <<'EOF'
import glob, json, sys
records = [json.load(open(p)) for p in sorted(glob.glob(sys.argv[1] + '/steps/step_*/step_record.json'))]
accepted = [r['step'] for r in records if str(r.get('action', '')).startswith('accept')]
if not accepted and records:
    accepted = [max(records, key=lambda r: r.get('candidate_gate_score') or 0)['step']]
print(' '.join(str(s) for s in accepted))
EOF
)
SKILLS=""
for s in $STEPS; do
  cp $O/steps/step_000$s/candidate_skill.md skills/run04-step$s.md
  SKILLS="$SKILLS run04-step$s"
done
echo "checking: $SKILLS"
bash agent/run_validation.sh val05 10 3 $SKILLS
for skill in $SKILLS; do for r in 1 2 3 4 5; do echo "$skill $r"; done; done > runs/real05-jobs.txt
xargs -P ${PARALLEL:-9} -L 1 bash -c 'bash '$B'/agent/run_agent.sh '$B'/runs/real05/$0/r$1 gd1-real '$B'/skills/$0.md 10 > '$B'/runs/real05-$0-r$1.log 2>&1' \
  < runs/real05-jobs.txt
date -Is > runs/run-04-FINISHED
