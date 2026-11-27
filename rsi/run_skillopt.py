"""One SkillOpt optimisation of the stream-tuning Skill, with rollouts on PenguinHarness.

SkillOpt (github.com/microsoft/SkillOpt, commit 45f65ca) owns reflect, edit and the selection
gate. Each rollout item is one PenguinHarness trial (agent/run_agent.sh) that tunes two
forward-model parameters for one synthetic target with hidden truth.

Run from the repository root, with the evaluation service (kit/eval_server.py) running:

    PYTHONPATH=external/SkillOpt python rsi/run_skillopt.py --config rsi/configs/run-02.yaml

The optimizer uses the same model, endpoint and key as the agent (LLM_MODEL, LLM_BASE_URL,
private/llm.key). ROLLOUT_REPEATS sets how often each target is attempted per rollout:
1 for run 01, 2 (default) from run 02. EVAL_BUDGET is the forward-model budget per trial.
SELECT_TARGETS lists the gate's targets (default select-00..03; run 03 uses strat-00..07).
"""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts.train import load_config, parse_args
from skillopt.engine.trainer import ReflACTTrainer
from skillopt.envs.base import EnvAdapter
from skillopt.model.openai_compatible_backend import configure_openai_compatible, OPTIMIZER_CONFIG

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("LLM_MODEL", "DeepSeek-V4.1-Flash-1017")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.scnet.cn/api/llm/v1")
REPEATS = int(os.environ.get("ROLLOUT_REPEATS", "2"))
BUDGET = int(os.environ.get("EVAL_BUDGET", "10"))
TRAIN = [f"train-{i:02d}-r{r}" for r in range(1, REPEATS + 1) for i in range(8)]
SELECT_TARGETS = os.environ.get("SELECT_TARGETS", "select-00 select-01 select-02 select-03").split()
SELECT = [f"{target}-r{r}" for r in range(1, REPEATS + 1) for target in SELECT_TARGETS]


def conversation(trial, result):
    messages, loaded = [], False
    for trace in sorted((trial / "traces").glob("*/*/*.jsonl")):
        for line in trace.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            payload = event["payload"]
            if event["type"] == "session_meta":
                loaded |= "stream-parameter-tuning" in str(payload.get("system_prompt"))
            if event["type"] != "model_msg":
                continue
            if payload["type"] == "text":
                messages.append({"role": payload.get("role", "assistant"), "content": payload["text"][:4000]})
            elif payload["type"] == "tool_call":
                messages.append({"role": "assistant", "content": f"{payload['name']} {str(payload['arguments'])[:600]}"})
            elif payload["type"] == "tool_call_output":
                messages.append({"role": "tool", "content": str(payload["output"])[:900]})
    if not loaded:
        raise RuntimeError(f"{trial}: Skill missing from the PenguinHarness system prompt")
    if result.get("status") == "scored":
        position_ok = abs(result["phi1_error_deg"]) <= 2
        time_ok = 0.8 <= result["t_end_ratio"] <= 1.25
        feedback = (f"Verified outcome: success={result['hard']} (both parameters must be within tolerance). "
                    f"Progenitor position: submitted minus true = {result['phi1_error_deg']} deg, "
                    f"{'within' if position_ok else 'OUTSIDE'} the 2 deg tolerance. "
                    f"Dissolution time: submitted / true = {result['t_end_ratio']}, "
                    f"{'within' if time_ok else 'OUTSIDE'} the factor-1.25 tolerance. "
                    f"Evaluations used: {result['evaluations']}.")
    else:
        feedback = f"Verified outcome: no valid answer.json was submitted ({result.get('reason', '')})."
    messages.append({"role": "system", "content": feedback + " Suggest reusable search procedure. "
                     "Do not put any target-specific number into the Skill."})
    return messages


class StreamTuning(EnvAdapter):
    analyst_workers, failure_only, minibatch_size, edit_budget = 1, False, 4, 3

    def build_train_env(self, batch_size, seed, **kwargs):
        return TRAIN

    def build_eval_env(self, env_num, split, seed, **kwargs):
        if split != "valid_seen":
            raise ValueError("No test split is configured")
        return SELECT

    def get_task_types(self):
        return ["stream-parameter-tuning"]

    def rollout(self, env_manager, skill_content, out_dir, **kwargs):
        folder = Path(out_dir).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        skill = folder / "SKILL.md"
        skill.write_text(skill_content, encoding="utf-8", newline="\n")

        def one(item):
            target = item.rsplit("-r", 1)[0]
            export = folder / "trials" / item
            command = ["bash", str(ROOT / "agent/run_agent.sh"), str(folder / "agent-runs" / item), target,
                       str(skill), str(BUDGET), str(export)]
            done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=54 * BUDGET + 360)
            (folder / f"{item}.log").write_text(done.stdout[-3000:] + done.stderr[-3000:], encoding="utf-8")
            result = json.loads((export / "result.json").read_text(encoding="utf-8"))
            messages = conversation(export, result)
            prediction = folder / "predictions" / item
            prediction.mkdir(parents=True, exist_ok=True)
            (prediction / "conversation.json").write_text(json.dumps(messages, ensure_ascii=False, indent=2),
                                                          encoding="utf-8")
            print(f"  PenguinHarness {item}: hard={result['hard']} soft={result['soft']} "
                  f"evals={result.get('evaluations')} status={result['status']}", flush=True)
            return {"id": item, "hard": result["hard"], "soft": result["soft"],
                    "task_type": "stream-parameter-tuning", "question": "Tune two forward-model parameters.",
                    "fail_reason": "" if result["hard"] else json.dumps(
                        {k: result.get(k) for k in ("status", "phi1_error_deg", "t_end_ratio", "evaluations")})}

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(one, env_manager))
        (folder / "rollout_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return results


if __name__ == "__main__":
    args = parse_args()
    cfg = load_config(args)
    key = (ROOT / "private/llm.key").read_text(encoding="utf-8").strip()
    configure_openai_compatible(base_url=BASE_URL, api_key=key, model=MODEL, max_tokens=8192, timeout_seconds=150)
    assert OPTIMIZER_CONFIG.base_url == BASE_URL and OPTIMIZER_CONFIG.api_key
    cfg["out_root"] = str(Path(cfg["out_root"]).resolve())
    ReflACTTrainer(cfg, StreamTuning()).train()
