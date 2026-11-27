#!/bin/bash
# One PenguinHarness trial: the agent tunes two forward-model parameters for one target.
#   agent/run_agent.sh <run_dir> <target> <skill_file> <budget> [<export_dir>]
# The agent runs as the unprivileged user pwagent in a mount namespace where /mnt is empty,
# /tmp is private to the trial and /home/pwagent/trials shows only the trial's own directory,
# and reaches the forward model only through the evaluation service (kit/eval_server.py).
#
# Settings, all optional (environment):
#   PENGUIN_PREFIX   PenguinHarness install made by agent/install.sh (default /opt/gd1-rsi-penguin)
#   KIT_PYTHON       Python of the forward-model environment (default python)
#   LLM_MODEL        model id (default DeepSeek-V4.1-Flash-1017)
#   LLM_BASE_URL     OpenAI-compatible endpoint (default SCNet)
#   LLM_CLIENT_TYPE  PenguinHarness client type (default deepseek-official)
#   AGENT_TIMEOUT    seconds per trial (default 54 x budget)
#   AGENT_MAX_TURNS  turn cap of the agent (default 4 x budget)
#   HTTPS_PROXY      handed to the agent when set
# The API key is read from private/llm.key.
set -u
# Absolute paths: the evaluation service and the scorer run from kit/.
RUN=$(realpath -m "$1"); TARGET="$2"; SKILL=$(realpath -m "$3"); BUDGET="$4"
EXPORT="${5:-}"
[ -n "$EXPORT" ] && EXPORT=$(realpath -m "$EXPORT")
B=$(cd "$(dirname "$0")/.." && pwd)
P=${PENGUIN_PREFIX:-/opt/gd1-rsi-penguin}
PY=${KIT_PYTHON:-python}
MODEL=${LLM_MODEL:-DeepSeek-V4.1-Flash-1017}
BASE_URL=${LLM_BASE_URL:-https://api.scnet.cn/api/llm/v1}
TIMEOUT=${AGENT_TIMEOUT:-$((54 * BUDGET))}
MAX_TURNS=${AGENT_MAX_TURNS:-$((4 * BUDGET))}
PROXY_ENV=""
if [ -n "${HTTPS_PROXY:-}" ]; then
  PROXY_ENV="HTTPS_PROXY=$HTTPS_PROXY HTTP_PROXY=${HTTP_PROXY:-$HTTPS_PROXY} NODE_USE_ENV_PROXY=1"
fi
# The hidden truth must stay out of the agent's reach.
if sudo -u pwagent test -r "$B/private/targets/truth.json"; then
  echo "pwagent can read $B/private; keep the repository in a directory pwagent cannot enter" >&2
  exit 2
fi
mkdir -p $B/private/tokens
# A trial that did not end as a finished or timed-out agent run (the server refused the
# turn cap, the server died, the model API failed) is set aside and started again.
for ATTEMPT in 1 2 3 4 5 6; do
  [ -f "$RUN/result.json" ] && break
  sleep $(( (RANDOM % 8) * (ATTEMPT > 1 ? 2 : 1) ))
  rm -rf "$RUN"; mkdir -p "$RUN"
  TOKEN=$(python3 -c 'import secrets;print(secrets.token_hex(12))')
  printf '{"target":"%s","ledger":"%s/ledger","budget":%s}\n' "$TARGET" "$RUN" "$BUDGET" > $B/private/tokens/$TOKEN.json
  A=/home/pwagent/trials/$TOKEN
  STATE=$A/home/default_project/agents/default_agent/agent_state
  sudo -u pwagent mkdir -p $A/work $A/prefix $A/logs $STATE
  sudo -u pwagent chmod 700 $A/home
  T=$(mktemp -d)
  tr -d '\r' < "$SKILL" > $T/AGENTS.md
  sed "s/at most 10 evaluations/at most $BUDGET evaluations/" $B/agent/instruction.md > $T/instruction.md
  printf '#!/bin/sh\ncurl -sS --noproxy "*" -m 180 "http://127.0.0.1:18765/eval?token=%s&phi1=$1&t=$2"\n' $TOKEN > $T/evaluate
  cat > $T/.project_config.toml <<EOF
default_model = { provider = "llm", model_id = "$MODEL" }

[providers]

[[models]]
provider = "llm"
model_id = "$MODEL"
client_type = "${LLM_CLIENT_TYPE:-deepseek-official}"
base_url = "$BASE_URL"
api_key = "$(cat $B/private/llm.key)"
EOF
  sudo install -o pwagent -g pwagent -m 600 $T/.project_config.toml $A/home/default_project/.project_config.toml
  sudo install -o pwagent -g pwagent -m 644 $T/AGENTS.md $B/agent/system_config.yaml $STATE/
  sudo install -o pwagent -g pwagent -m 755 $T/evaluate $A/work/evaluate
  sudo install -o pwagent -g pwagent -m 644 $B/agent/helper.mjs $T/instruction.md $A/prefix/
  sudo install -o pwagent -g pwagent -m 755 $B/agent/run.sh $A/prefix/run.sh
  sudo -u pwagent ln -s $P/node $A/prefix/node
  sudo -u pwagent ln -s $P/bin $A/prefix/bin
  rm -rf $T
  sudo unshare -m bash -c "mount -t tmpfs tmpfs /mnt && mount -t tmpfs tmpfs /tmp \
    && mkdir /mnt/own && mount --bind $A /mnt/own && mount -t tmpfs tmpfs /home/pwagent/trials \
    && mkdir -p $A && mount --move /mnt/own $A && exec sudo -u pwagent -H env -i HOME=/home/pwagent \
    PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 PENGUIN_HOME=$A/home PB_PREFIX=$A/prefix PB_LOGS=$A/logs \
    PB_PROJECT=default_project PB_AGENT=default_agent PB_PROVIDER=llm PB_MODEL=$MODEL PB_THINKING=high \
    PB_TIMEOUT=${TIMEOUT}s PB_ABORT_WAIT=60 PB_MAX_TURNS=$MAX_TURNS NO_PROXY=127.0.0.1,localhost $PROXY_ENV \
    bash -c 'cd $A/work && exec bash $A/prefix/run.sh'" > "$RUN/run.log" 2>&1
  echo $? > "$RUN/agent_exit"
  sudo cat $A/work/answer.json > "$RUN/answer.json" 2>/dev/null || rm -f "$RUN/answer.json"
  sudo rm -rf $A/home
  sudo cp -r $A/logs "$RUN/agent-logs"
  sudo chown -R $(id -un): "$RUN/agent-logs"
  sudo rm -rf $A
  rm -f $B/private/tokens/$TOKEN.json
  if ! grep -q -E '"status": "(completed|running|aborted|timeout)"' "$RUN/agent-logs/penguin-outcome.json" 2>/dev/null; then
    mkdir -p "$RUN.invalid-$ATTEMPT" && mv "$RUN"/* "$RUN.invalid-$ATTEMPT/"
    continue
  fi
  (cd $B/kit && $PY -W ignore score_answer.py "$RUN" "$TARGET") > "$RUN/score.log" 2>&1
done
if [ -n "$EXPORT" ]; then
  mkdir -p "$EXPORT"
  cp -r "$RUN/result.json" "$RUN/agent_exit" "$RUN/ledger/evaluations.jsonl" "$EXPORT/" 2>/dev/null
  cp "$RUN/answer.json" "$EXPORT/" 2>/dev/null
  cp "$RUN/agent-logs/penguin-outcome.json" "$RUN/agent-logs/penguin-cost-by-model.json" "$EXPORT/" 2>/dev/null
  rm -rf "$EXPORT/traces"; cp -r "$RUN/agent-logs/penguin/traces" "$EXPORT/traces" 2>/dev/null
fi
cat "$RUN/result.json"
